# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Actualizador de XeTranslate desde las versiones publicadas en GitHub.

Seguridad (inspirado en el actualizador firmado de Phonon, sin copiar su código):
- Solo HTTPS con verificación de certificados (urllib con el almacén de Windows).
- Solo la última versión estable (ni borradores ni versiones previas).
- El manifiesto de la versión (xeTranslate-actualizacion.json) debe estar firmado con la clave privada
  del autor (actualizador_firma), nombrar este complemento, coincidir con la etiqueta de la versión y
  apuntar exactamente a la URL esperada del paquete.
- El paquete descargado debe tener el tamaño y el SHA-256 firmados, y su manifest.ini el mismo nombre
  y versión. Se instala con el mecanismo de NVDA (installAddonBundle) y se pide reiniciar.
- Límites de tamaño en todas las descargas, descarga cancelable y archivo temporal que se borra siempre.

Comportamiento:
- Si «Buscar actualizaciones automáticamente» está activado, comprueba 20 segundos después de arrancar
  NVDA y después una vez al día, sin molestar si no hay conexión o no hay novedades.
- Si falla, la hora del intento siguiente también se guarda: entre una hora y un día según el error (reintentos.py).
- «Buscar actualizaciones» del menú comprueba en el momento y siempre informa del resultado.
- La ventana de nueva versión muestra las novedades en el idioma de NVDA y permite instalar, recordar
  más tarde u omitir esa versión (no se volverá a avisar de ella, salvo al buscar a mano).
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request

import addonHandler
import globalVars
import gui
import wx
from gui import guiHelper
from logHandler import log

from . import configuracion
from .actualizador_firma import firmaValida
from .controles import instalarAyuda, ponerAyuda
from .reintentos import esperaTrasError, faltan, limiteDeGitHub, numero

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

NOMBRE = "xeTranslate"
REPO = "hxebolax/XeTranslate"
URL_API = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET_MANIFIESTO = "xeTranslate-actualizacion.json"
MAX_METADATOS = 512 * 1024
MAX_PAQUETE = 64 * 1024 * 1024
BLOQUE = 64 * 1024
INTERVALO_S = 24 * 3600
RETRASO_INICIO_MS = 20000
CABECERAS = {"User-Agent": "NVDA-addon-updater", "Accept": "application/vnd.github+json"}


class ErrorActualizacion(Exception):
	pass


def versionTupla(v: str) -> tuple:
	partes = [int(x) for x in re.findall(r"\d+", str(v))[:4]]
	return tuple(partes + [0] * (4 - len(partes)))


def _leer(url: str, maximo: int, timeout: int = 20) -> bytes:
	req = urllib.request.Request(url, headers=CABECERAS)
	with urllib.request.urlopen(req, timeout=timeout) as r:
		datos = r.read(maximo + 1)
	if len(datos) > maximo:
		raise ErrorActualizacion(_("La respuesta del servidor es demasiado grande."))
	return datos


def validarManifiesto(info: dict, etiqueta: str) -> dict:
	"""Comprueba firma y contenido del manifiesto. Devuelve el manifiesto o lanza ErrorActualizacion."""
	if not isinstance(info, dict) or not firmaValida(info):
		raise ErrorActualizacion(_("La firma de la actualización no es válida."))
	version = info.get("version")
	if info.get("addon") != NOMBRE or not isinstance(version, str) or not re.fullmatch(r"\d+(\.\d+){1,3}", version):
		raise ErrorActualizacion(_("La actualización firmada no corresponde a XeTranslate."))
	if etiqueta.lstrip("vV") != version:
		raise ErrorActualizacion(_("La versión firmada no coincide con la publicada."))
	if info.get("url") != f"https://github.com/{REPO}/releases/download/v{version}/{NOMBRE}-{version}.nvda-addon":
		raise ErrorActualizacion(_("La dirección del paquete no es la esperada."))
	if type(info.get("tamano")) is not int or not 0 < info["tamano"] <= MAX_PAQUETE:
		raise ErrorActualizacion(_("El tamaño firmado del paquete no es válido."))
	if not isinstance(info.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", info["sha256"]):
		raise ErrorActualizacion(_("El SHA-256 firmado del paquete no es válido."))
	return info


def buscar() -> dict | None:
	"""Consulta la última versión estable. Devuelve su manifiesto validado o None si no hay versión."""
	try:
		datos = json.loads(_leer(URL_API, MAX_METADATOS).decode("utf-8"))
	except urllib.error.HTTPError as e:
		if e.code == 404:
			return None
		raise
	if datos.get("draft") or datos.get("prerelease"):
		return None
	etiqueta = str(datos.get("tag_name", ""))
	asset = next((a for a in datos.get("assets", []) if a.get("name") == ASSET_MANIFIESTO), None)
	if not asset:
		return None  # versión antigua, publicada antes del actualizador
	esperado = f"https://github.com/{REPO}/releases/download/{etiqueta}/{ASSET_MANIFIESTO}"
	if asset.get("browser_download_url") != esperado:
		raise ErrorActualizacion(_("El manifiesto no procede de la versión esperada."))
	info = json.loads(_leer(esperado, MAX_METADATOS).decode("utf-8"))
	return validarManifiesto(info, etiqueta)


def descargar(info: dict, destino: str, alProgreso, cancelado: threading.Event) -> bool:
	"""Descarga y verifica el paquete. alProgreso(porcentaje). Devuelve False si se canceló."""
	import hashlib
	import hmac
	req = urllib.request.Request(info["url"], headers=CABECERAS)
	h = hashlib.sha256()
	leidos = 0
	with urllib.request.urlopen(req, timeout=60) as r, open(destino, "wb") as f:
		while True:
			if cancelado.is_set():
				return False
			bloque = r.read(BLOQUE)
			if not bloque:
				break
			leidos += len(bloque)
			if leidos > info["tamano"]:
				raise ErrorActualizacion(_("El paquete descargado es mayor de lo firmado."))
			h.update(bloque)
			f.write(bloque)
			alProgreso(int(leidos * 100 / info["tamano"]))
	if leidos != info["tamano"] or not hmac.compare_digest(h.hexdigest(), info["sha256"]):
		raise ErrorActualizacion(_("El paquete descargado no coincide con el firmado (tamaño o SHA-256)."))
	return True


def novedadesEnIdioma(info: dict) -> str:
	notas = info.get("novedades") or {}
	if isinstance(notas, str):
		return notas
	idioma = configuracion.idiomaNVDA()
	return notas.get(idioma) or notas.get("en") or notas.get("es") or _("Esta versión no incluye notas de novedades.")


# ====================================================================== gestor
class Actualizador:
	def __init__(self, plugin):
		self.plugin = plugin
		self._ocupado = False
		self._parado = False
		self._temporizador = None
		self._proxima = None  # también en memoria, por si no se puede escribir en el disco
		self._rutaEstado = os.path.join(configuracion.carpetaDatos(), "actualizacion.json")

	# ------------------------------------------------------------ estado
	def _estado(self) -> dict:
		try:
			with open(self._rutaEstado, encoding="utf-8") as f:
				e = json.load(f)
			return e if isinstance(e, dict) else {}
		except Exception:
			return {}

	def _guardarEstado(self, **cambios) -> None:
		e = self._estado()
		e.update(cambios)
		try:
			os.makedirs(os.path.dirname(self._rutaEstado), exist_ok=True)
			with open(self._rutaEstado, "w", encoding="utf-8") as f:
				json.dump(e, f)
		except OSError:
			log.debugWarning("XeTranslate: no se pudo guardar el estado del actualizador", exc_info=True)

	def _faltan(self) -> float:
		"""Segundos hasta la próxima comprobación automática; 0 si ya toca."""
		if self._proxima is not None:
			return faltan(self._proxima)
		e = self._estado()
		return faltan(numero(e, "proximaComprobacion") or numero(e, "ultimaComprobacion") + INTERVALO_S)

	def _aplazar(self, segundos: float, **cambios) -> None:
		self._proxima = time.time() + segundos
		self._guardarEstado(proximaComprobacion=self._proxima, **cambios)

	@staticmethod
	def versionInstalada() -> str:
		addon = addonHandler.getCodeAddon()
		return addon.version if addon else "0"

	# ------------------------------------------------------------ programación
	def iniciar(self) -> None:
		import config
		if globalVars.appArgs.secure or getattr(config, "isAppX", False):
			return
		self._parado = False
		self._programar(RETRASO_INICIO_MS)

	def detener(self) -> None:
		self._parado = True
		if self._temporizador:
			try:
				self._temporizador.Stop()
			except Exception:
				pass
			self._temporizador = None

	def _programar(self, retrasoMs: int | None = None) -> None:
		if self._parado or not configuracion.conf()["buscarActualizaciones"]:
			return
		if retrasoMs is None:
			retrasoMs = int(max(60, self._faltan()) * 1000)
		from core import callLater
		if self._temporizador:
			try:
				self._temporizador.Stop()
			except Exception:
				pass
		self._temporizador = callLater(retrasoMs, self._automatica)

	def alCambiarConfiguracion(self) -> None:
		"""Activa o desactiva la búsqueda automática al cambiar la opción, sin reiniciar NVDA."""
		if configuracion.conf()["buscarActualizaciones"]:
			if not self._temporizador:
				self._parado = False
				self._programar()
		else:
			self.detener()
			self._parado = False

	def _automatica(self) -> None:
		self._temporizador = None
		if self._faltan() > 60:
			self._programar()
			return
		self.comprobar(manual=False)

	# ------------------------------------------------------------ comprobación
	def comprobar(self, manual: bool) -> None:
		if self._ocupado:
			if manual:
				self.plugin.interceptor.anunciar(_("Ya se están buscando actualizaciones."))
			return
		if not configuracion.conf()["red"]:
			if manual:
				gui.messageBox(_("La conexión a Internet está desactivada en las opciones de XeTranslate."),
					_("Buscar actualizaciones"), wx.OK | wx.ICON_INFORMATION)
			return
		self._ocupado = True
		if manual:
			self.plugin.interceptor.anunciar(_("Buscando actualizaciones..."))
		threading.Thread(target=self._hilo, args=(manual,), name="XeTranslate-actualizador", daemon=True).start()

	def _hilo(self, manual: bool) -> None:
		try:
			info, error = buscar(), None
		except Exception as e:  # sin conexión, GitHub caído, firma mala...
			info, error = None, e
		wx.CallAfter(self._resultado, manual, info, error)

	def _resultado(self, manual: bool, info, error) -> None:
		self._ocupado = False
		if self._parado and not manual:
			return
		if error is not None:
			fallos = int(numero(self._estado(), "fallos")) + 1
			espera = esperaTrasError(error, fallos, (ErrorActualizacion, ValueError))
			self._aplazar(espera, fallos=fallos)
			log.info(f"XeTranslate: no se pudo buscar actualizaciones: {error}. Próximo intento automático en {round(espera / 60)} min")
			if manual:
				if isinstance(error, ErrorActualizacion):
					texto = str(error)
				elif limiteDeGitHub(error) is not None:
					# Translators: Shown when GitHub refuses the check because too many requests came from this connection.
					texto = _("GitHub ha limitado por un tiempo las consultas que llegan desde su conexión. Inténtelo más tarde.")
				else:
					texto = _("No se pudo conectar con GitHub. Compruebe la conexión e inténtelo más tarde.")
				gui.messageBox(texto, _("Buscar actualizaciones"), wx.OK | wx.ICON_ERROR)
		else:
			self._aplazar(INTERVALO_S, ultimaComprobacion=time.time(), fallos=0)
			instalada = self.versionInstalada()
			hayNueva = info is not None and versionTupla(info["version"]) > versionTupla(instalada)
			omitida = info is not None and self._estado().get("omitida") == info["version"]
			if hayNueva and (manual or not omitida):
				DialogoNuevaVersion.mostrar(self, info, instalada)
			elif manual:
				gui.messageBox(_("Tiene la última versión de XeTranslate ({v}).").format(v=instalada),
					_("Buscar actualizaciones"), wx.OK | wx.ICON_INFORMATION)
		self._programar()

	def omitir(self, version: str) -> None:
		self._guardarEstado(omitida=version)

	# ------------------------------------------------------------ instalación
	def instalar(self, rutaPaquete: str, info: dict) -> bool:
		"""Instala el paquete ya verificado con el mecanismo de NVDA. Devuelve True si queda listo."""
		try:
			from systemUtils import ExecAndPump
		except ImportError:
			from gui import ExecAndPump
		bundle = addonHandler.AddonBundle(rutaPaquete)
		if bundle.manifest.get("name") != NOMBRE or str(bundle.manifest.get("version")) != info["version"]:
			raise ErrorActualizacion(_("El paquete descargado no es la versión esperada de XeTranslate."))
		if not getattr(bundle, "_hasGotRequiredSupport", True):
			raise ErrorActualizacion(_("Esta versión necesita una versión más moderna de NVDA."))
		for a in addonHandler.getAvailableAddons():
			if a.name == NOMBRE and (a.isPendingInstall or a.isPendingRemove):
				raise ErrorActualizacion(_("Reinicie NVDA para terminar una instalación de XeTranslate pendiente."))
		anterior = next((a for a in addonHandler.getAvailableAddons() if a.name == NOMBRE and not a.isPendingRemove), None)
		instalado = ExecAndPump(addonHandler.installAddonBundle, bundle).funcRes
		if bundle._installExceptions or instalado is None:
			for e in bundle._installExceptions:
				log.error("XeTranslate: error al instalar la actualización", exc_info=e)
			raise ErrorActualizacion(_("NVDA no pudo instalar el paquete."))
		if anterior:
			try:
				from addonStore.dataManager import addonDataManager
				addonDataManager._deleteCacheInstalledAddon(anterior.name)
			except Exception:
				pass
			anterior.requestRemove()
		try:
			instalado._cleanupAddonImports()
		except Exception:
			pass
		return True


# ====================================================================== diálogos
class DialogoNuevaVersion(wx.Dialog):
	_instancia = None

	@classmethod
	def mostrar(cls, actualizador, info, instalada):
		if cls._instancia:
			cls._instancia.Raise()
			return
		from . import sonidos
		sonidos.reproducir("novedad")
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, actualizador, info, instalada)
		cls._instancia = d
		d.Show()
		d.Raise()
		gui.mainFrame.postPopup()

	def __init__(self, parent, actualizador, info, instalada):
		# Translators: Title of the dialog shown when a new version of the add-on is available.
		super().__init__(parent, title=_("XeTranslate: nueva versión disponible"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.actualizador = actualizador
		self.info = info
		self._cancelado = threading.Event()
		self._trabajando = False
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Summary of the new version dialog.
		resumen = _("Hay una nueva versión de XeTranslate: {nueva}. Tiene instalada la {actual}. Tamaño de la descarga: {mb} MB.").format(
			nueva=info["version"], actual=instalada, mb=round(info["tamano"] / 1048576, 1))
		# Translators: Labels of the new version dialog.
		self.resumen = sh.addLabeledControl(_("&Versión:"), wx.TextCtrl, value=resumen, style=wx.TE_READONLY | wx.TE_MULTILINE,
			size=(600, 50))
		self.novedades = sh.addLabeledControl(_("&Novedades de esta versión:"), wx.TextCtrl, value=novedadesEnIdioma(info),
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(600, 260))
		sh.addItem(wx.StaticText(self, label=_("Progreso:")))
		self.progreso = sh.addItem(wx.Gauge(self, range=100, size=(600, -1), name=_("Progreso")))
		self.estado = sh.addLabeledControl(_("&Estado:"), wx.TextCtrl, style=wx.TE_READONLY, size=(600, -1),
			value=_("Pulse «Descargar e instalar» para actualizar. La firma y el SHA-256 del paquete se comprueban antes de instalarlo."))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the new version dialog.
		self.bInstalar = botones.addButton(self, label=_("&Descargar e instalar"))
		self.bLuego = botones.addButton(self, id=wx.ID_CANCEL, label=_("&Recordar más tarde"))
		self.bOmitir = botones.addButton(self, label=_("&Omitir esta versión"))
		self.bInstalar.SetDefault()
		sh.addDialogDismissButtons(botones, separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, proportion=1, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.resumen, _("Versión nueva, versión instalada y tamaño de la descarga."))
		A(self.novedades, _("Qué cambia en la nueva versión: novedades y correcciones. Puede recorrerlo con las flechas."))
		A(self.progreso, _("Porcentaje descargado de la nueva versión."))
		A(self.estado, _("Qué está haciendo el actualizador: descargando, comprobando o instalando, o el error si lo hay."))
		A(self.bInstalar, _("Descarga la nueva versión, comprueba que es auténtica y está completa, la instala y le ofrece "
			"reiniciar NVDA. Se conservan los modelos y la configuración."))
		A(self.bLuego, _("Cierra sin instalar. Se volverá a avisar en la próxima comprobación. Si hay una descarga en curso, la cancela."))
		A(self.bOmitir, _("No volver a avisar de esta versión. Podrá instalarla cuando quiera con «Buscar actualizaciones»."))
		self.bInstalar.Bind(wx.EVT_BUTTON, self._instalar)
		self.bOmitir.Bind(wx.EVT_BUTTON, self._omitir)
		self.Bind(wx.EVT_BUTTON, lambda e: self.Close(), id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)
		instalarAyuda(self)
		self.CentreOnScreen()
		self.novedades.SetFocus()

	def _omitir(self, evt) -> None:
		self.actualizador.omitir(self.info["version"])
		self.Close()

	def _instalar(self, evt) -> None:
		if self._trabajando:
			return
		self._trabajando = True
		self.bInstalar.Disable()
		self.bOmitir.Disable()
		self.estado.SetValue(_("Descargando..."))
		carpeta = os.path.join(globalVars.appArgs.configPath, "updates")
		os.makedirs(carpeta, exist_ok=True)
		fd, self._ruta = tempfile.mkstemp(prefix="xeTranslate-", suffix=".nvda-addon", dir=carpeta)
		os.close(fd)
		ultimo = [-1]

		def progreso(p):
			if p != ultimo[0]:
				ultimo[0] = p
				wx.CallAfter(self._alProgreso, p)

		def hilo():
			try:
				ok, error = descargar(self.info, self._ruta, progreso, self._cancelado), None
			except Exception as e:
				ok, error = False, e
			wx.CallAfter(self._alDescargado, ok, error)

		threading.Thread(target=hilo, name="XeTranslate-descarga", daemon=True).start()

	def _alProgreso(self, p) -> None:
		if self:
			self.progreso.SetValue(p)
			self.estado.SetValue(_("Descargando: {p} %").format(p=p))

	def _borrarTemporal(self) -> None:
		try:
			os.remove(self._ruta)
		except (OSError, AttributeError):
			pass

	def _alDescargado(self, ok, error) -> None:
		if not self:
			self._borrarTemporal()
			return
		if not ok:
			self._trabajando = False
			self._borrarTemporal()
			if error is None:  # cancelada
				return
			log.error(f"XeTranslate: fallo al descargar la actualización: {error}")
			mensaje = str(error) if isinstance(error, ErrorActualizacion) else _("No se pudo descargar: compruebe la conexión.")
			self.estado.SetValue(_("Error: {e}").format(e=mensaje))
			self.bInstalar.Enable()
			self.bOmitir.Enable()
			self.actualizador.plugin.interceptor.anunciar(self.estado.GetValue())
			return
		self.estado.SetValue(_("Descarga verificada. Instalando..."))
		try:
			self.actualizador.instalar(self._ruta, self.info)
		except Exception as e:
			log.error("XeTranslate: fallo al instalar la actualización", exc_info=True)
			mensaje = str(e) if isinstance(e, ErrorActualizacion) else _("NVDA no pudo instalar el paquete.")
			self.estado.SetValue(_("Error: {e}").format(e=mensaje))
			self._trabajando = False
			self._borrarTemporal()
			self.actualizador.plugin.interceptor.anunciar(self.estado.GetValue())
			return
		self._borrarTemporal()
		self._trabajando = False
		DialogoNuevaVersion._instancia = None
		self.Destroy()
		try:
			from gui.addonGui import promptUserForRestart
			wx.CallAfter(promptUserForRestart)
		except ImportError:
			gui.messageBox(_("La actualización está instalada. Reinicie NVDA para usarla."), _("XeTranslate"), wx.OK)

	def _alCerrar(self, evt) -> None:
		if self._trabajando:
			self._cancelado.set()
		DialogoNuevaVersion._instancia = None
		self.Destroy()
