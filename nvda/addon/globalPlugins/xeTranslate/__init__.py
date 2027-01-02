# -*- coding: utf-8 -*-
"""XeTranslate para NVDA: traducción simultánea offline de todo lo que NVDA verbaliza.

Arquitectura:
  - nucleo.py      puente con XeTranslate.dll (CTranslate2, OPUS-MT, Argos, fastText).
  - interceptor.py filtro de voz asíncrono con entrega ordenada y cancelación.
  - gui_gestor.py  gestor de modelos (descargas y eliminaciones por lotes).
  - gui_ajustes.py panel de opciones (en pestañas), perfiles y glosario.
  - funciones.py   bilingüe, alternativas, OCR, modo juego, diccionario y página completa.
  - gui_extras.py  historial, alternativas y diccionarios sin conexión.
  - ordenes.py     traducir a petición, favoritos, dos sentidos y sustituir la selección.
  - vigilantes.py  portapapeles, subtítulos y objeto vigilado.
  - memoria.py     traducciones corregidas, patrones con números y paquetes.
  - gui_correcciones.py, gui_asistente.py, planes.py: sus diálogos y qué modelos descargar.
Ampliaciones futuras (traducir archivos, frases, etc.) se añaden como módulos nuevos que usan
el mismo núcleo: este archivo solo conecta órdenes, menú y ciclo de vida.

Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>
Licencia: GPL-2.0-or-later (ver COPYING.txt).

Recuperación: si algo fallase, NVDA puede iniciarse sin complementos (Mayúsculas al iniciar
NVDA o la opción «Reiniciar con complementos desactivados» del menú Salir).
"""

from __future__ import annotations

import os
import threading

import addonHandler
import api
import controlTypes
import globalPluginHandler
import globalVars
import gui
import textInfos
import ui
import core
import wx
from gui.settingsDialogs import NVDASettingsDialog
from logHandler import log
from scriptHandler import script

try:
	from winAPI.sessionTracking import isLockScreenModeActive
except ImportError:
	isLockScreenModeActive = None

from . import configuracion, diagnostico, funciones, ordenes, planes, sonidos, vigilantes
from .idiomas import DETECTORES, nombreIdioma, tamanoLegible
from .nucleo import Nucleo

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

# Translators: Category of the add-on commands in the Input Gestures dialog.
CATEGORIA = _("XeTranslate (traductor simultáneo)")

# El complemento no asigna teclas: cada usuario elige las suyas en Preferencias, Gestos de entrada,
# categoría «XeTranslate (traductor simultáneo)», para no chocar con NVDA ni con otros complementos.


def _desactivadoEnModoSeguro(cls):
	"""En el escritorio seguro y en modo seguro el complemento no hace nada."""
	if globalVars.appArgs.secure:
		return globalPluginHandler.GlobalPlugin
	return cls


# Página de donaciones del autor (la misma que en sus otros proyectos).
URL_CAFE = "https://www.paypal.com/paypalme/hjbcdonaciones"


@_desactivadoEnModoSeguro
class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = CATEGORIA

	def __init__(self):
		super().__init__()
		configuracion.registrar()
		self.nucleo = Nucleo()
		self.activo = False
		self.ventanaAbierta = 0
		self.ultimaApp = ""
		self.motivoSinContexto = ""  # por qué la última voz no debía traducirse
		self._leerPerfiles()
		self._enCapa = False
		self._subcapa = ""  # «favoritos» o «recientes»: las cifras eligen un número
		self._digito = 0
		self.vigilantePortapapeles = None
		self.vigilanteSubtitulos = None
		self.idiomaPendiente = None  # (origen, destino) del último texto sin modelo
		self._faltasAvisadas: set = set()
		self.consejoSentidos = False  # ya se aconsejó en esta sesión la traducción en los dos sentidos
		self._vigiladas: dict = {}
		self._temporizadorTareas = None
		self.aviso = sonidos.AvisoTraduciendo()
		# Acción larga en curso (archivo, selección, portapapeles, escribir traducido): solo una a la vez,
		# para que siempre quede un hilo de traducción libre para la voz simultánea.
		self.accionLarga = ""
		self.trabajoArchivo = None
		self.progresoArchivo = None
		self.ultimoResultado = None
		self.ultimoArchivo = ""
		self._dlgArchivo = None
		self.modoJuego = None
		self.ocrArchivo = None
		self.colaCarpeta: list = []
		self.resumenCarpeta = None
		self._firma = self._firmaTraduccion()
		from .interceptor import Interceptor
		self.interceptor = Interceptor(self)
		from .controles import configurarVoz
		configurarVoz(self.interceptor.anunciar)
		if not self.nucleo.iniciar():
			log.error("XeTranslate: el complemento queda inactivo: %s", self.nucleo.error)
		self.interceptor.instalar()
		from .gui_ajustes import PanelAjustes
		PanelAjustes.plugin = self
		self._panel = PanelAjustes
		NVDASettingsDialog.categoryClasses.append(PanelAjustes)
		self._crearMenu()
		self._iniciarActualizadores()
		self._cargarCacheNucleo()
		configuracion.sincronizarMarcaBorrado()
		# Cada minuto: descarga los modelos sin uso y guarda la caché de traducciones cada diez.
		self._minutos = 0
		self._temporizadorInactivos = wx.Timer()
		self._temporizadorInactivos.Bind(wx.EVT_TIMER, lambda e: self._cadaMinuto())
		self._temporizadorInactivos.Start(60_000)
		if configuracion.conf()["activarAlIniciar"] and self.nucleo.disponible():
			self._fijarActivo(True, anunciar=False)
		if self._esPrimeraVez():
			core.callLater(8000, self._ofrecerAsistente)

	# ------------------------------------------------------------ primera vez e idioma que falta
	@staticmethod
	def _marcaAsistente() -> str:
		return os.path.join(configuracion.carpetaDatos(), "asistente_visto")

	def _hayModelos(self) -> bool:
		try:
			return any(m.get("engine") not in DETECTORES for m in self.nucleo.xt.installed().get("models", []))
		except Exception:
			return True  # ante la duda no se molesta

	def _esPrimeraVez(self) -> bool:
		"""Cierto en el primer arranque sin ningún modelo. Se recuerda con un archivo en la carpeta de datos porque la
		configuración de NVDA puede no guardarse al salir."""
		return self.nucleo.disponible() and not os.path.exists(self._marcaAsistente()) and not self._hayModelos()

	def _ofrecerAsistente(self) -> None:
		if self.pantallaBloqueada() or not self.nucleo.disponible() or self._hayModelos():
			return
		try:
			with open(self._marcaAsistente(), "w", encoding="utf-8") as f:
				f.write("El asistente de idiomas de XeTranslate ya se mostró una vez.\n")
		except OSError:
			log.debugWarning("XeTranslate: no se pudo recordar que el asistente ya se mostró", exc_info=True)
		self.abrirAsistente()

	def faltaIdioma(self, origen: str, destino: str, longitud: int, confianza: float) -> None:
		"""El núcleo no ha podido traducir un texto por falta de modelo: se ofrece una vez por idioma y sesión."""
		modo = configuracion.conf()["idiomaFaltante"]
		# Un texto corto o dudoso puede estar mal detectado: no se ofrece un idioma por una palabra suelta.
		if modo == "no" or longitud < 12 or confianza < 0.6 or not configuracion.conf()["red"]:
			return
		par = (origen.split("-")[0].lower(), destino)
		if par in self._faltasAvisadas or par[0] == destino.split("-")[0].lower():
			return
		self._faltasAvisadas.add(par)
		wx.CallAfter(self._ofrecerIdioma, par, modo)

	def _planIdioma(self, par: tuple) -> list:
		try:
			return planes.plan(self.nucleo.xt.catalog_list().get("entries", []), par[0], par[1]) or []
		except Exception:
			log.debugWarning("XeTranslate: no se pudo consultar el catálogo", exc_info=True)
			return []

	def _ofrecerIdioma(self, par: tuple, modo: str) -> None:
		modelos = self._planIdioma(par)
		if not modelos:
			return  # no hay ningún modelo ligero para ese idioma
		self.idiomaPendiente = par
		if modo == "dialogo":
			self.descargarIdiomaPendiente()
			return
		self.interceptor.anunciar(self._textoFalta(par, modelos))

	@staticmethod
	def _textoFalta(par: tuple, modelos: list) -> str:
		# Translators: Announced once when a text is in a language without an installed model; {t} is the download size.
		return _("Falta el modelo para traducir de {o} a {d}, {t}. Para descargarlo use la orden "
			"«Descargar el idioma que falta».").format(o=nombreIdioma(par[0]), d=nombreIdioma(par[1]),
			t=tamanoLegible(sum(planes.tamano(e) for e in modelos)))

	def comprobarSegundoIdioma(self) -> str:
		"""Aviso si no se puede traducir del idioma de destino al segundo (dos sentidos), o vacío si todo está listo.

		Si el modelo se puede descargar, queda pendiente para la orden «Descargar el idioma que falta»."""
		a, b = configuracion.destino(), configuracion.segundoIdioma()
		if not b:
			# Translators: Warning when two-way translation is on but there is no second language different from the target.
			return _("Falta el segundo idioma: elija en las opciones de XeTranslate, pestaña General, uno distinto del de destino.")
		if not self.nucleo.xt or self.nucleo.origenesConRuta(a, "", b):
			return ""
		par = (a.split("-")[0].lower(), b)
		modelos = self._planIdioma(par) if configuracion.conf()["red"] else []
		if not modelos:
			# Translators: Warning when two-way translation lacks the model from the target to the second language.
			return _("No hay ningún modelo instalado para traducir de {a} a {b}. Búsquelo en el gestor de modelos.").format(
				a=nombreIdioma(a), b=nombreIdioma(b))
		self.idiomaPendiente = par
		self._faltasAvisadas.add(par)
		return self._textoFalta(par, modelos)

	def avisarSegundoIdioma(self) -> None:
		"""Tras activar los dos sentidos en las opciones: dice lo que falta, si falta algo."""
		aviso = self.comprobarSegundoIdioma()
		if aviso:
			self.interceptor.anunciar(aviso)

	def descargarIdiomaPendiente(self) -> None:
		"""Pregunta y descarga lo que falta para el último idioma sin modelo."""
		par = self.idiomaPendiente
		modelos = self._planIdioma(par) if par and self.nucleo.xt else []
		if not modelos:
			self.interceptor.anunciar(_("No falta ningún idioma. Puede añadir más con el asistente de idiomas."))
			return
		# Translators: Question before downloading the missing language models.
		pregunta = _("¿Descargar lo necesario para traducir de {o} a {d}? Modelos: {n}. Tamaño aproximado: {t}.").format(
			o=nombreIdioma(par[0]), d=nombreIdioma(par[1]), n=len(modelos), t=tamanoLegible(sum(planes.tamano(e) for e in modelos)))
		self.ventanaAbierta += 1
		try:
			respuesta = gui.messageBox(pregunta, "XeTranslate", wx.YES_NO | wx.ICON_QUESTION)
		finally:
			self.ventanaAbierta = max(0, self.ventanaAbierta - 1)
		if respuesta != wx.YES:
			return
		try:
			self.nucleo.xt.download([e["id"] for e in modelos])
		except Exception as e:
			self.interceptor.anunciar(str(e))
			return
		self.idiomaPendiente = None
		self.vigilarTareas()
		self.interceptor.anunciar(_("Descargando {n} modelos. Le avisaré al terminar.").format(n=len(modelos)))

	# ------------------------------------------------------------ vigilantes
	@staticmethod
	def pantallaBloqueada() -> bool:
		return isLockScreenModeActive is not None and isLockScreenModeActive()

	def ignorarPortapapeles(self, segundos: float = 2.0) -> None:
		"""El complemento va a usar el portapapeles: el vigilante no debe traducir lo suyo."""
		if self.vigilantePortapapeles:
			self.vigilantePortapapeles.ignorar(segundos)

	def detenerSubtitulos(self) -> None:
		if self.vigilanteSubtitulos:
			self.vigilanteSubtitulos.detener()
			self.vigilanteSubtitulos = None

	# ------------------------------------------------------------ estado
	@property
	def posibleTraducir(self) -> bool:
		"""Cierto si la traducción está activa o algún perfil la fuerza en una aplicación."""
		return self.activo or any(p.get("activo") is True for p in self._perfiles.values())

	@staticmethod
	def sitioActual(foco=None) -> str:
		"""Dominio de la página web en la que está el foco, o vacío. La dirección la da el documento de NVDA."""
		try:
			foco = foco or api.getFocusObject()
			documento = getattr(foco, "treeInterceptor", None)
			if documento is None:
				return ""
			return (configuracion.sitioDe(getattr(documento, "documentConstantIdentifier", None))
				or configuracion.sitioDe(getattr(documento, "documentURL", None)))
		except Exception:
			log.debugWarning("XeTranslate: no se pudo leer la dirección de la página", exc_info=True)
			return ""

	def contextoActual(self):
		"""Idiomas para la voz actual o None si no debe traducirse (motivoSinContexto dice por qué)."""
		from .interceptor import Contexto
		# No se mira si hay ventanas del complemento abiertas: el gestor no es modal y puede quedar
		# abierto descargando mientras se trabaja en otra aplicación. Las ventanas propias ya quedan
		# excluidas porque pertenecen a la aplicación «nvda».
		self.motivoSinContexto = "bloqueada"
		if self.pantallaBloqueada():
			return None
		self.motivoSinContexto = "nucleo"
		if not self.nucleo.disponible():
			return None
		self.motivoSinContexto = "desactivada"
		try:
			foco = api.getFocusObject()
			app = foco.appModule.appName if foco and foco.appModule else ""
		except Exception:
			return None
		if app == "nvda":
			self.motivoSinContexto = "nvda"
			return None  # la interfaz de NVDA y sus complementos nunca se traducen
		self.ultimaApp = app
		self.motivoSinContexto = "protegido"
		try:
			if foco.role == controlTypes.Role.PASSWORDEDIT or controlTypes.State.PROTECTED in foco.states:
				return None
		except Exception:
			return None
		c = configuracion.conf()
		if not c["traducirLecturaContinua"]:
			try:
				from speech.sayAll import SayAllHandler
				if SayAllHandler.isRunning():
					self.motivoSinContexto = "lectura"
					return None
			except Exception:
				pass
		perfil = self._perfiles.get(app) or {}
		# El perfil del sitio web manda sobre el del navegador, y este sobre las opciones generales.
		sitio = self._perfiles.get(configuracion.claveSitio(self._perfiles, self.sitioActual(foco)), {}) if self._haySitios else {}
		modo = perfil.get("activo") if sitio.get("activo") is None else sitio["activo"]
		if modo is False or (modo is None and not self.activo):
			self.motivoSinContexto = "nuncaSitio" if sitio.get("activo") is False else "nunca" if modo is False else "desactivada"
			return None
		self.motivoSinContexto = ""
		origen = sitio.get("origen") or perfil.get("origen") or c["origen"] or "auto"
		destino = sitio.get("destino") or perfil.get("destino") or configuracion.destino()
		return Contexto(app, origen, destino)

	def _fijarActivo(self, valor: bool, anunciar: bool = True) -> None:
		self.activo = valor
		if not valor:
			self.interceptor.descartarTodo()
		sonidos.reproducir("activar" if valor else "desactivar")
		if valor:
			self._precargar(anunciar)
		elif anunciar:
			# Translators: Announced when simultaneous translation is turned off.
			self.interceptor.anunciar(_("Traducción simultánea desactivada"))

	def _precargar(self, anunciar: bool) -> None:
		"""Comprueba que hay ruta para los idiomas actuales y carga el modelo en segundo plano."""
		c = configuracion.conf()
		origen = c["origen"] or "auto"
		destino = configuracion.destino()
		xt = self.nucleo.xt
		aviso = ""
		cargables = self.nucleo.origenesConRuta(origen, c["origenReserva"], destino)
		if not cargables:
			# Translators: Warning when there is no installed model for the configured languages.
			aviso = _("No hay modelos instalados para traducir a {d}. Abra el gestor de modelos.").format(d=nombreIdioma(destino))
		if anunciar:
			# Translators: Announced when simultaneous translation is turned on.
			mensaje = _("Traducción simultánea activada: {o} a {d}").format(o=nombreIdioma(origen), d=nombreIdioma(destino))
			self.interceptor.anunciar(mensaje + (". " + aviso if aviso else ""))
		if cargables:
			def cargar():
				for o in cargables[: int(c["maxModelos"])]:
					try:
						xt.load(o, destino)
					except Exception:
						log.debugWarning("XeTranslate: no se pudo precargar %s>%s", o, destino, exc_info=True)
			threading.Thread(target=cargar, name="XeTranslate-precarga", daemon=True).start()

	# ------------------------------------------------------------ memoria y caché
	def _rutaCacheNucleo(self) -> str:
		return os.path.join(configuracion.carpetaDatos(), "cache", "nucleo.json")

	def _cargarCacheNucleo(self) -> None:
		if self.nucleo.xt and configuracion.conf()["cachePersistente"] and os.path.isfile(self._rutaCacheNucleo()):
			try:
				self.nucleo.xt.cache_load(self._rutaCacheNucleo())
			except Exception:
				log.debugWarning("XeTranslate: no se pudo cargar la caché del núcleo", exc_info=True)

	def _guardarCaches(self) -> None:
		self.interceptor.guardarCache()
		# Con el glosario propio de una aplicación activo, la caché de la DLL no vale para las demás.
		if self.nucleo.xt and configuracion.conf()["cachePersistente"] and not self.nucleo.glosarioApp:
			try:
				os.makedirs(os.path.dirname(self._rutaCacheNucleo()), exist_ok=True)
				self.nucleo.xt.cache_save(self._rutaCacheNucleo())
			except Exception:
				log.debugWarning("XeTranslate: no se pudo guardar la caché del núcleo", exc_info=True)

	def _borrarCaches(self) -> None:
		"""Modelos, glosario o preferencias cambiados: las traducciones guardadas dejan de valer."""
		self.interceptor.limpiarCache(borrarDisco=True)
		try:
			os.remove(self._rutaCacheNucleo())
		except OSError:
			pass

	def _cadaMinuto(self) -> None:
		self._minutos += 1
		minutos = int(configuracion.conf()["descargarInactivos"])
		if minutos and self.nucleo.xt and not self.accionLarga and not self.archivoEnCurso():
			try:
				liberados = self.nucleo.xt.unload_idle(minutos * 60)
				if liberados:
					log.debug(f"XeTranslate: {liberados} modelos sin uso descargados de la memoria")
			except Exception:
				log.debugWarning("XeTranslate: no se pudieron descargar los modelos inactivos", exc_info=True)
		if self._minutos % 10 == 0:
			self._guardarCaches()

	@staticmethod
	def _firmaTraduccion() -> tuple:
		"""Opciones que cambian el resultado de una traducción ya guardada en la caché."""
		c = configuracion.conf()
		return (c["familia"], c["pivote"], c["haz"], c["preferidos"],
			c["conservarDestino"], c["mezclaIdiomas"], c["umbralDeteccion"],
			# También cambian lo guardado: un texto en un idioma filtrado se guarda sin traducir, y el
			# idioma supuesto decide si se traduce un texto que no se detecta.
			c["filtroIdiomas"], c["idiomasFiltro"], c["origenReserva"])

	# ------------------------------------------------------------ cambios de configuración
	def _leerPerfiles(self) -> None:
		self._perfiles = configuracion.perfiles()
		self._haySitios = any(configuracion.esSitio(k) for k in self._perfiles)

	def alCambiarConfiguracion(self) -> None:
		self._leerPerfiles()
		configuracion.sincronizarMarcaBorrado()
		self.nucleo.aplicarConfiguracion()
		firma = self._firmaTraduccion()
		if firma != self._firma:
			self._firma = firma
			self._borrarCaches()
		else:
			self.interceptor.limpiarCache()
		if self.activo:
			self._precargar(anunciar=False)
		if getattr(self, "actualizador", None):
			self.actualizador.alCambiarConfiguracion()
		c = configuracion.conf()
		if getattr(self, "_recursos", None) and c["actualizarRecursos"] and c["red"]:
			self._recursos.comprobarActualizacion()  # respeta el intervalo de 24 horas y las esperas tras un error

	def alCambiarModelos(self) -> None:
		self._borrarCaches()

	def guardarPreferido(self, src: str, tgt: str, modelo: str) -> None:
		configuracion.guardarPreferido(src, tgt, modelo)
		self._firma = self._firmaTraduccion()
		self._borrarCaches()

	# ------------------------------------------------------------ avisos de tareas
	def vigilarTareas(self) -> None:
		"""Anuncia el final (y, si se pide, los hitos) de las descargas aunque el gestor esté cerrado."""
		if self._temporizadorTareas is None:
			self._temporizadorTareas = wx.Timer()
			self._temporizadorTareas.Bind(wx.EVT_TIMER, lambda e: self._revisarTareas())
		if not self._temporizadorTareas.IsRunning():
			self._temporizadorTareas.Start(1000)

	def _revisarTareas(self) -> None:
		xt = self.nucleo.xt
		if not xt:
			self._temporizadorTareas.Stop()
			return
		try:
			tareas = xt.tasks()
		except Exception:
			return
		modo = configuracion.conf()["avisosDescarga"]
		activas = 0
		for t in tareas:
			previo = self._vigiladas.get(t["id"])
			estado = t["state"]
			if estado in ("queued", "running"):
				activas += 1
				if modo == "hitos" and t.get("total"):
					hito = int(t["fraction"] * 4)
					if previo and hito > previo.get("hito", 0) and hito < 4:
						# Translators: Download milestone announcement.
						self.interceptor.anunciar(_("{m}: {p} %").format(m=t["target"], p=hito * 25))
					t["hito"] = max(hito, previo.get("hito", 0) if previo else 0)
				self._vigiladas[t["id"]] = t
				continue
			if previo and previo["state"] in ("queued", "running"):
				self.alCambiarModelos()
				if modo != "ninguno":
					if estado == "done":
						if t["kind"] == "catalog":
							mensaje = _("Catálogo actualizado.")
						elif t["kind"] == "export":
							mensaje = _("Paquete exportado: {m}").format(m=t["target"])
						else:
							tam = (t.get("data") or {}).get("size_on_disk")
							mensaje = _("Modelo instalado: {m}").format(m=t["target"])
							if tam:
								mensaje += " (" + tamanoLegible(int(tam)) + ")"
					elif estado == "cancelled":
						mensaje = _("Cancelado: {m}").format(m=t["target"])
					elif estado == "paused":
						mensaje = _("En pausa: {m}").format(m=t["target"])
					else:
						mensaje = _("Error en {m}: {e}").format(m=t["target"], e=t.get("error", ""))
					if estado == "done" and t["kind"] not in ("catalog", "export"):
						sonidos.reproducir("descarga")
					elif estado == "failed":
						sonidos.reproducir("error")
					self.interceptor.anunciar(mensaje)
				self._vigiladas[t["id"]] = t
		if activas == 0:
			self._temporizadorTareas.Stop()

	# ------------------------------------------------------------ menú
	def _crearMenu(self) -> None:
		menu = wx.Menu()
		# Translators: Items of the add-on menu in the NVDA Tools menu.
		self._mActivar = menu.Append(wx.ID_ANY, _("&Activar o desactivar la traducción simultánea"))
		mEscribir = menu.Append(wx.ID_ANY, _("&Escribir traducido..."))
		mArchivo = menu.Append(wx.ID_ANY, _("Traducir un a&rchivo..."))
		mLargo = menu.Append(wx.ID_ANY, _("Traducir un te&xto largo..."))
		mHistorial = menu.Append(wx.ID_ANY, _("&Historial de traducciones..."))
		menu.AppendSeparator()
		mAsistente = menu.Append(wx.ID_ANY, _("Asistente de idio&mas..."))
		mGestor = menu.Append(wx.ID_ANY, _("&Gestor de modelos..."))
		mDiccionarios = menu.Append(wx.ID_ANY, _("Diccio&narios sin conexión..."))
		mCorrecciones = menu.Append(wx.ID_ANY, _("Traducciones corregida&s..."))
		mVelocidad = menu.Append(wx.ID_ANY, _("Medir la &velocidad de los modelos..."))
		mOpciones = menu.Append(wx.ID_ANY, _("&Opciones..."))
		mTeclas = menu.Append(wx.ID_ANY, _("Asignar &teclas (gestos de entrada)..."))
		menu.AppendSeparator()
		mBuscar = menu.Append(wx.ID_ANY, _("B&uscar actualizaciones..."))
		mInforme = menu.Append(wx.ID_ANY, _("In&forme para pedir ayuda..."))
		mDoc = menu.Append(wx.ID_ANY, _("&Documentación"))
		mCafe = menu.Append(wx.ID_ANY, _("&Invítame a un café si te gusta mi trabajo"))
		mAcerca = menu.Append(wx.ID_ANY, _("A&cerca de XeTranslate..."))
		herramientas = gui.mainFrame.sysTrayIcon.toolsMenu
		self._menu = menu
		self._itemMenu = herramientas.AppendSubMenu(menu, "&XeTranslate")
		enlazar = gui.mainFrame.sysTrayIcon.Bind
		enlazar(wx.EVT_MENU, lambda e: self._fijarActivo(not self.activo), self._mActivar)
		# Desde el menú se espera a que el foco vuelva a la aplicación antes de recordar el campo.
		enlazar(wx.EVT_MENU, lambda e: core.callLater(400, self.abrirEscribir), mEscribir)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirArchivo), mArchivo)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirTextoLargo), mLargo)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirHistorial), mHistorial)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirAsistente), mAsistente)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirCorrecciones), mCorrecciones)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirVelocidad), mVelocidad)
		enlazar(wx.EVT_MENU, lambda e: self.abrirGestor(), mGestor)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.abrirDiccionarios), mDiccionarios)
		enlazar(wx.EVT_MENU, lambda e: self.abrirOpciones(), mOpciones)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(gui.mainFrame.onInputGesturesCommand, None), mTeclas)
		enlazar(wx.EVT_MENU, lambda e: self.buscarActualizaciones(), mBuscar)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(diagnostico.mostrarInforme, self), mInforme)
		enlazar(wx.EVT_MENU, lambda e: self._abrirDocumentacion(), mDoc)
		enlazar(wx.EVT_MENU, lambda e: self._invitarCafe(), mCafe)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(self.acercaDe), mAcerca)

	# ------------------------------------------------------------ actualizaciones
	def _iniciarActualizadores(self) -> None:
		"""Actualizador del complemento (versiones firmadas) y de recursos (idiomas y documentación).

		Los recursos se actualizan con el método de Actualizador-Recursos-NVDA: el workflow del
		repositorio publica un paquete con las traducciones y los manuales cada vez que cambian, sin
		necesidad de publicar una versión nueva del complemento."""
		self.actualizador = None
		self._recursos = None
		if globalVars.appArgs.secure:
			return
		try:
			from .actualizador import Actualizador
			self.actualizador = Actualizador(self)
			self.actualizador.iniciar()
		except Exception:
			log.error("XeTranslate: no se pudo iniciar el actualizador", exc_info=True)
		try:
			from .actualizadorRecursos import ActualizadorRecursos
			c = configuracion.conf()
			addon = addonHandler.getCodeAddon()
			# La primera comprobación tras instalar trae los mismos recursos que el paquete: no se anuncia.
			self._recursosPrevios = bool(addon and os.path.exists(os.path.join(addon.path, "recursos_estado.json")))
			self._recursos = ActualizadorRecursos(
				"hxebolax", "XeTranslate",
				modo_comprobacion="inicio" if (c["actualizarRecursos"] and c["red"]) else "manual",
				intervalo_horas=24, notificar_usuario=False,
				callback_finalizado=lambda exito, r: wx.CallAfter(self._alActualizarRecursos, exito, r),
			)
		except Exception:
			log.error("XeTranslate: no se pudo iniciar el actualizador de recursos", exc_info=True)

	def _alActualizarRecursos(self, exito, resultado) -> None:
		manual = getattr(self, "_recursosManual", False)
		self._recursosManual = False
		if exito and resultado.get("instalados", 0) > 0 and (self._recursosPrevios or manual):
			# Translators: Announced when translations or documentation were updated from GitHub.
			self.interceptor.anunciar(_("Se han actualizado las traducciones o la documentación de XeTranslate. "
				"Reinicie NVDA para verlas."))
		self._recursosPrevios = True

	def buscarActualizaciones(self) -> None:
		"""Menú «Buscar actualizaciones»: versión nueva del complemento y, además, idiomas y documentación."""
		if self.actualizador:
			self.actualizador.comprobar(manual=True)
		if self._recursos and configuracion.conf()["red"]:
			self._recursosManual = True
			self._recursos.forzarActualizacion()

	def _invitarCafe(self) -> None:
		"""Abre la página de donaciones del autor en el navegador predeterminado."""
		import webbrowser
		try:
			webbrowser.open(URL_CAFE)
		except Exception:
			log.error("XeTranslate: no se pudo abrir la página de donaciones", exc_info=True)
			ui.message(URL_CAFE)

	def acercaDe(self) -> None:
		"""Diálogo «Acerca de»: autoría, licencia, componentes y licencias de los modelos."""
		from .gui_gestor import DialogoTexto
		addon = addonHandler.getCodeAddon()
		version = addon.manifest["version"] if addon else ""
		version_dll = ""
		if self.nucleo.xt:
			try:
				version_dll = self.nucleo.xt.version()
			except Exception:
				version_dll = ""
		texto = "\n".join([
			_("XeTranslate {v}: traductor simultáneo offline para NVDA.").format(v=version),
			_("Autor: {autor}.").format(autor="Héctor J. Benítez Corredera <xebolax@gmail.com>"),
			_("Copyright (C) 2026 Héctor J. Benítez Corredera."),
			_("Página del proyecto y código fuente: {url}").format(url="https://github.com/hxebolax/XeTranslate"),
			"",
			_("Este programa es software libre: puede redistribuirlo y modificarlo según los términos de la Licencia Pública "
				"General de GNU publicada por la Free Software Foundation, versión 2 o (a su elección) cualquier versión "
				"posterior (GPL-2.0-or-later), la misma familia de licencias que NVDA. Se distribuye sin ninguna garantía. "
				"Consulte COPYING.txt."),
			"",
			_("Núcleo nativo: {v}").format(v=version_dll or "XeTranslate.dll"),
			_("Componentes de terceros enlazados en XeTranslate.dll: CTranslate2 (MIT), oneDNN (Apache 2.0), SentencePiece "
				"(Apache 2.0), fastText (MIT), zstd (BSD), miniz (MIT), nlohmann/json (MIT), cpu_features (Apache 2.0), "
				"spdlog (MIT); tokenizador Moses y BPE portados de sacremoses (MIT) y subword-nmt (MIT). Textos completos en "
				"AVISOS_TERCEROS.txt."),
			"",
			_("Modelos (se descargan desde sus autores, no se incluyen): Firefox Translations de Mozilla (MPL 2.0), "
				"OPUS-MT de la Universidad de Helsinki (CC-BY 4.0), Argos Translate (licencia de cada paquete), HPLT "
				"(CC-BY 4.0), Softcatalà (MIT), NLLB-200 de Meta (CC-BY-NC 4.0, solo uso no comercial), M2M-100 de Meta (MIT), "
				"SMaLL-100 (MIT), fastText lid.176 (CC BY-SA 3.0) y el detector ELD de Nito T.M. (Apache 2.0)."),
			_("Diccionarios FreeDict (se descargan aparte): cada uno con su licencia libre, normalmente GPL."),
			_("Sonidos: OpenGameArt.org, licencia CC0 (dominio público); detalle en sonidos/CREDITOS.txt."),
		])
		self.ventanaAbierta += 1
		try:
			d = DialogoTexto(gui.mainFrame, _("Acerca de XeTranslate"), texto)
			d.ShowModal()
			d.Destroy()
		finally:
			self.ventanaAbierta = max(0, self.ventanaAbierta - 1)

	def _abrirDocumentacion(self) -> None:
		"""Muestra el manual en el visor HTML de NVDA (sin lanzar procesos ni el shell)."""
		import os
		import re
		addon = addonHandler.getCodeAddon()
		ruta = addon.getDocFilePath() if addon else None
		if not ruta or not os.path.isfile(ruta):
			return
		try:
			with open(ruta, "r", encoding="utf-8") as f:
				html = f.read()
			cuerpo = re.search(r"<body[^>]*>(.*)</body>", html, re.S | re.I)
			ui.browseableMessage(cuerpo.group(1) if cuerpo else html, _("Manual de XeTranslate"), isHtml=True)
		except OSError:
			log.error("XeTranslate: no se pudo abrir el manual", exc_info=True)

	def abrirGestor(self) -> None:
		if not self.nucleo.disponible():
			ui.message(_("El núcleo de traducción no está disponible: {e}").format(e=self.nucleo.error))
			return
		from .gui_gestor import GestorModelos
		wx.CallAfter(GestorModelos.mostrar, self)

	def _abrirDialogo(self, modulo: str, clase: str, *args) -> None:
		"""Abre un diálogo de los módulos de la versión 1.1.3 (se importan al usarlos)."""
		if not self.nucleo.xt:
			self.interceptor.anunciar(self.nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		import importlib
		getattr(importlib.import_module("." + modulo, __package__), clase).mostrar(self, *args)

	def abrirAsistente(self, origenes: tuple = ()) -> None:
		self._abrirDialogo("gui_asistente", "DialogoAsistente", origenes)

	def abrirVelocidad(self) -> None:
		self._abrirDialogo("gui_asistente", "DialogoVelocidad")

	def abrirCorrecciones(self, original: str = "", traduccion: str = "", app: str = "", destino: str = "") -> None:
		self._abrirDialogo("gui_correcciones", "DialogoCorrecciones", original, traduccion, app, destino)

	def abrirOpciones(self) -> None:
		wx.CallAfter(gui.mainFrame.popupSettingsDialog, NVDASettingsDialog, self._panel)

	# ------------------------------------------------------------ capa de órdenes
	def getScript(self, gesture):
		s = globalPluginHandler.GlobalPlugin.getScript(self, gesture)
		if not self._enCapa or getattr(gesture, "isModifier", False):
			return s
		nombre = getattr(s, "__name__", "")
		if nombre == "script_capa":
			# Pulsar otra vez la tecla de la capa la cierra (sin volver a abrirla).
			return lambda gesture: self._salirCapa(sonido="salirCapa")
		if not s:
			return lambda gesture: self._salirCapa(sonido="error_tecla")
		if nombre == "script_digito":
			return s  # decide ella si se cierra
		return self._envolverCapa(s)

	def _envolverCapa(self, s):
		def envoltorio(gesture):
			# Toda salida de la capa suena: antes, al ejecutar una orden, la capa se cerraba en silencio.
			self._salirCapa(sonido="salirCapa")
			s(gesture)
		# Se conserva la marca de NVDA para el modo de voz «a petición».
		envoltorio.speakOnDemand = getattr(s, "speakOnDemand", False)
		return envoltorio

	def _salirCapa(self, sonido: str = "") -> None:
		self._enCapa = False
		self._subcapa = ""
		self.clearGestureBindings()
		self.bindGestures(self.__gestures)
		if sonido:
			sonidos.reproducir(sonido)

	@script(
		# Translators: Description of the command that enters the command layer.
		description=_("Capa de órdenes de XeTranslate; después pulse una tecla (H muestra la ayuda)"),
	)
	def script_capa(self, gesture):
		if self._enCapa:
			self._salirCapa(sonido="salirCapa")
			return
		self._enCapa = True
		self.bindGestures(self.__capa)
		sonidos.reproducir("capa")

	__capa = {
		"kb:t": "alternar", "kb:o": "cambiarOrigen", "kb:d": "cambiarDestino", "kb:i": "intercambiar",
		"kb:r": "repetirOriginal", "kb:u": "repetirTraduccion", "kb:s": "traducirSeleccion",
		"kb:c": "traducirPortapapeles", "kb:m": "gestor", "kb:a": "opciones", "kb:e": "estado",
		"kb:p": "perfilApp", "kb:l": "detectar", "kb:w": "escribirTraducido", "kb:f": "traducirArchivo", "kb:x": "textoLargo", "kb:h": "ayudaCapa",
		"kb:b": "bilingue", "kb:k": "copiarUltima", "kb:y": "historial", "kb:n": "alternativas", "kb:q": "masCalidad",
		"kb:g": "ocrObjeto", "kb:v": "ocrVentana", "kb:z": "ocrPantalla", "kb:j": "modoJuego",
		"kb:1": "diccionario", "kb:2": "paginaCompleta", "kb:3": "diccionarios",
		"kb:4": "traducirUltimoHablado", "kb:5": "traducirObjeto", "kb:6": "traducirPalabra", "kb:7": "traducirLinea",
		"kb:8": "traducirParrafo", "kb:9": "siguienteFavorito", "kb:0": "elegirFavorito",
		"kb:shift+s": "sustituirSeleccion", "kb:shift+c": "vigilarPortapapeles", "kb:shift+v": "traducirSubtitulos",
		"kb:shift+o": "vigilarObjeto", "kb:shift+u": "repasarUltimas", "kb:shift+e": "corregirUltima",
		"kb:shift+d": "descargarIdiomaFalta", "kb:shift+a": "asistente", "kb:shift+b": "braillePersistente",
		"kb:shift+i": "dosSentidos", "kb:shift+m": "medirVelocidad",
		"kb:shift+q": "porQue", "kb:shift+p": "perfilSitio", "kb:shift+r": "informe",
	}
	__cifras = {f"kb:{n}": "digito" for n in range(10)}

	# ------------------------------------------------------------ elegir un número
	def _abrirCifras(self, modo: str, mensaje: str) -> None:
		"""Espera una cifra después de una orden (número de favorito o de traducción reciente)."""
		self._salirCapa()
		self._subcapa = modo
		self._digito = 0
		self._enCapa = True
		self.bindGestures(self.__cifras)
		sonidos.reproducir("capa")
		self.interceptor.anunciar(mensaje)

	def script_digito(self, gesture):
		n = int(gesture.mainKeyName[-1])
		if self._subcapa == "favoritos":
			self._salirCapa(sonido="salirCapa")
			ordenes.usarFavorito(self, n)
			return
		n = n or 10
		# La misma cifra otra vez copia esa traducción; la capa sigue abierta para repasar otras.
		copiar = n == self._digito
		self._digito = 0 if copiar else n
		ordenes.decirReciente(self, n, copiar)
	script_digito.speakOnDemand = True

	@script(
		# Translators: Description of the toggle command.
		description=_("Activa o desactiva la traducción simultánea"),
	)
	def script_alternar(self, gesture):
		if not self.nucleo.disponible():
			ui.message(_("El núcleo de traducción no está disponible: {e}").format(e=self.nucleo.error))
			return
		self._fijarActivo(not self.activo)

	def _ciclarIdioma(self, clave: str, incluirAuto: bool) -> None:
		xt = self.nucleo.xt
		if not xt:
			return
		c = configuracion.conf()
		try:
			idiomas = xt.languages()
		except Exception:
			idiomas = []
		campo = "installed_as_source" if clave == "origen" else "installed_as_target"
		codigos = sorted({i["code"] for i in idiomas if i.get(campo)})
		if incluirAuto:
			codigos = ["auto"] + codigos
		if not codigos:
			self.interceptor.anunciar(_("No hay modelos instalados."))
			return
		actual = c[clave] or (configuracion.destino() if clave == "destino" else "auto")
		siguiente = codigos[(codigos.index(actual) + 1) % len(codigos)] if actual in codigos else codigos[0]
		c[clave] = siguiente
		self.alCambiarConfiguracion()
		etiqueta = _("Origen") if clave == "origen" else _("Destino")
		self.interceptor.anunciar(f"{etiqueta}: {nombreIdioma(siguiente)}")

	# Translators: Description of the command that cycles through the installed source languages.
	@script(description=_("Cambia al siguiente idioma de origen instalado (incluye automático)"))
	def script_cambiarOrigen(self, gesture):
		self._ciclarIdioma("origen", True)

	# Translators: Description of the command that cycles through the installed target languages.
	@script(description=_("Cambia al siguiente idioma de destino instalado"))
	def script_cambiarDestino(self, gesture):
		self._ciclarIdioma("destino", False)

	# Translators: Description of the command that swaps the source and target languages.
	@script(description=_("Intercambia los idiomas de origen y destino"))
	def script_intercambiar(self, gesture):
		c = configuracion.conf()
		origen = c["origen"] or "auto"
		if origen == "auto":
			self.interceptor.anunciar(_("Con el origen automático no se puede intercambiar; elija un idioma de origen."))
			return
		destino = configuracion.destino()
		c["origen"], c["destino"] = destino, origen
		self.alCambiarConfiguracion()
		self.interceptor.anunciar(_("{o} a {d}").format(o=nombreIdioma(destino), d=nombreIdioma(origen)))

	# Translators: Description of the command that repeats the last original text.
	@script(description=_("Repite el último texto original antes de traducirlo"), speakOnDemand=True)
	def script_repetirOriginal(self, gesture):
		self.interceptor.anunciar(self.interceptor.ultimoOriginal or _("Nada que repetir"))

	# Translators: Description of the command that repeats the last translation.
	@script(description=_("Repite la última traducción"), speakOnDemand=True)
	def script_repetirTraduccion(self, gesture):
		self.interceptor.anunciar(self.interceptor.ultimaTraduccion or _("Nada que repetir"))

	def _traducirTexto(self, texto: str, tipo: str) -> None:
		"""Traduce la selección o el portapapeles (tipo «seleccion» o «portapapeles»).

		Según las herramientas de texto, muestra el resultado en un diálogo y lo copia al portapapeles."""
		if not texto or not texto.strip():
			return
		c = configuracion.conf()
		origen, destino = ordenes.idiomasPara(self, texto)
		enDialogo = bool(c["dialogoSeleccion"] if tipo == "seleccion" else c["dialogoPortapapeles"])
		copiar = bool(c["copiarTraduccion"])

		def terminado(resultado, error):
			if not resultado:
				self.interceptor.anunciar(error or _("No se pudo traducir."))
				return
			if copiar:
				self.ignorarPortapapeles()
			copiado = copiar and api.copyToClip(resultado)
			self.interceptor.ultimoOriginal, self.interceptor.ultimaTraduccion = texto, resultado
			if enDialogo:
				from .gui_texto import DialogoResultado
				# Translators: Titles of the translation result dialog.
				titulo = _("XeTranslate: traducción de la selección") if tipo == "seleccion" else _(
					"XeTranslate: traducción del portapapeles")
				aviso = error or " ".join(filter(None, (
					_("Traducción terminada y copiada al portapapeles.") if copiado else "",
					ordenes.avisoDosSentidos(self, destino, siempre=True))))
				DialogoResultado.mostrar(self, texto, resultado, origen, destino, titulo, aviso)
				return
			self.interceptor.decirTraduccion(resultado, destino)
			if error:
				self.interceptor.anunciar(error)
			if copiado:
				# Translators: Announced after the translation was copied to the clipboard.
				self.interceptor.anunciar(_("Copiada al portapapeles"))
			consejo = "" if error else ordenes.avisoDosSentidos(self, destino)
			if consejo:
				self.interceptor.anunciar(consejo)

		nombre = _("traducción de la selección") if tipo == "seleccion" else _("traducción del portapapeles")
		if self.traducirTextoProtegido(nombre, texto, origen, destino, terminado):
			# Translators: Announced while translating a selection or the clipboard.
			ordenes.avisarInicio(self, _("Traduciendo..."))

	# ------------------------------------------------------------ acciones largas (una a la vez)
	def empezarAccion(self, nombre: str) -> bool:
		"""Reserva la acción larga. Si ya hay una en curso, lo dice y devuelve False."""
		if self.accionLarga or self.archivoEnCurso():
			actual = self.accionLarga or _("traducción de un archivo")
			# Translators: Announced when another long translation is still running.
			mensaje = _("Espere: ya hay una traducción en curso ({a}). Cuando termine podrá empezar otra.").format(a=actual)
			if self.archivoEnCurso():
				mensaje += " " + _("Puede ver su progreso o cancelarla en Traducir un archivo.")
			self.interceptor.anunciar(mensaje)
			return False
		self.accionLarga = nombre
		return True

	def terminarAccion(self) -> None:
		self.accionLarga = ""

	def traducirTextoProtegido(self, nombre: str, texto: str, origen: str, destino: str, alTerminar, conservar: bool = True) -> bool:
		"""Traduce un texto como acción larga: no empieza si hay otra en curso y libera la reserva al terminar."""
		if not self.empezarAccion(nombre):
			return False

		def terminado(resultado, error):
			self.terminarAccion()
			alTerminar(resultado, error)

		try:
			self.interceptor.traducirTextoAsync(texto, origen, destino, terminado, conservar=conservar)
		except Exception:
			self.terminarAccion()
			raise
		return True

	# ------------------------------------------------------------ traducción de archivos
	def archivoEnCurso(self) -> bool:
		return bool((self.trabajoArchivo and self.trabajoArchivo.activa) or (self.ocrArchivo and self.ocrArchivo.activa)
			or self.colaCarpeta)

	def suscribirArchivo(self, dialogo) -> None:
		self._dlgArchivo = dialogo

	def abrirArchivo(self) -> None:
		if not self.nucleo.xt:
			self.interceptor.anunciar(self.nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		from .gui_archivo import DialogoArchivo
		DialogoArchivo.mostrar(self)

	def abrirTextoLargo(self) -> None:
		if not self.nucleo.xt:
			self.interceptor.anunciar(self.nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		from .gui_textolargo import DialogoTextoLargo
		DialogoTextoLargo.mostrar(self)

	# Translators: Description of the command that opens the long text dialog.
	@script(description=_("Abre el diálogo para escribir o pegar un texto largo, traducirlo y guardarlo con formato"))
	def script_textoLargo(self, gesture):
		wx.CallAfter(self.abrirTextoLargo)

	# Translators: Description of the command that translates a whole file.
	@script(description=_("Traduce un archivo completo (libros, documentos, subtítulos...) a otro idioma"))
	def script_traducirArchivo(self, gesture):
		wx.CallAfter(self.abrirArchivo)

	def traducirArchivo(self, ruta: str, salida: str, origen: str, destino: str, comparar: bool = False) -> bool:
		if not self.empezarAccion(_("traducción de un archivo")):
			return False
		self.ultimoResultado = None
		self.resumenCarpeta = None
		self._empezarArchivo(ruta, salida, origen, destino, comparar)
		# Translators: Announced when a file translation starts.
		self.interceptor.anunciar(_("Traduciendo {f}. Puede seguir trabajando: le avisaré al terminar.").format(f=self._nombreArchivo))
		return True

	def traducirCarpeta(self, carpeta: str, salidaCarpeta: str, origen: str, destino: str, comparar: bool = False) -> bool:
		"""Traduce uno tras otro todos los archivos admitidos de una carpeta (y sus subcarpetas),
		conservando la estructura en la carpeta de salida."""
		from . import formatos
		from .formatos.base import EXT_IMAGEN
		salidaAbs = os.path.normcase(os.path.abspath(salidaCarpeta))
		cola = []
		for raiz, dirs, archivos in os.walk(carpeta):
			if os.path.normcase(os.path.abspath(raiz)).startswith(salidaAbs):
				dirs[:] = []
				continue
			dirs.sort()
			for nombre in sorted(archivos):
				ruta = os.path.join(raiz, nombre)
				if formatos.admitido(ruta) or os.path.splitext(nombre)[1].lower() in EXT_IMAGEN:
					rel = os.path.relpath(ruta, carpeta)
					salida = formatos.nombreSalida(os.path.join(salidaCarpeta, rel), destino)
					cola.append((ruta, salida))
		if not cola:
			self.interceptor.anunciar(_("La carpeta no tiene archivos que se puedan traducir."))
			return False
		if not self.empezarAccion(_("traducción de una carpeta")):
			return False
		self.ultimoResultado = None
		self.resumenCarpeta = {"total": len(cola), "correctos": 0, "errores": [], "carpeta": salidaCarpeta, "cancelado": False}
		self.colaCarpeta = cola
		self._parametrosCarpeta = (origen, destino, comparar)
		self.interceptor.anunciar(_("Traduciendo {n} archivos de la carpeta. Puede seguir trabajando: le avisaré al terminar.").format(n=len(cola)))
		self._siguienteDeCarpeta()
		return True

	def _siguienteDeCarpeta(self) -> None:
		ruta, salida = self.colaCarpeta.pop(0)
		origen, destino, comparar = self._parametrosCarpeta
		os.makedirs(os.path.dirname(salida), exist_ok=True)
		self._empezarArchivo(ruta, salida, origen, destino, comparar)

	def _empezarArchivo(self, ruta, salida, origen, destino, comparar) -> None:
		from .traductor_archivos import TraduccionArchivo
		self.progresoArchivo = None
		self._nombreArchivo = os.path.basename(ruta)
		textosComparacion = (_("Comparación: {f}").format(f=self._nombreArchivo), _("Original"), _("Traducción")) if comparar else None

		def progreso(p):
			wx.CallAfter(self._alProgresoArchivo, p)

		def terminado(r):
			wx.CallAfter(self._alTerminarArchivo, r)

		def lanzar(documento=None):
			self.trabajoArchivo = TraduccionArchivo(self.nucleo.xt, ruta, salida, origen, destino, progreso, terminado,
				documento=documento, comparar=textosComparacion)
			self.trabajoArchivo.start()
			self._refrescarDialogoArchivo()

		from . import ocr_archivos
		try:
			ocrNecesario = ocr_archivos.necesitaOcr(ruta)
		except Exception as e:  # PDF protegido o dañado: lo dirá la traducción
			log.debugWarning(f"XeTranslate: {e}")
			ocrNecesario = False
		if not ocrNecesario:
			lanzar()
			return
		from .traductor_archivos import Progreso, Resultado
		from .formatos import pdf

		def alProgresoOcr(hechas, total):
			self._alProgresoArchivo(Progreso("reconociendo", hechas, total))

		def alTerminarOcr(paginas, error):
			self.ocrArchivo = None
			if paginas is None:
				self._alTerminarArchivo(Resultado(False, error=error, cancelado=not error))
				return
			try:
				documento = pdf.documentoPaginas(paginas, os.path.splitext(self._nombreArchivo)[0], "OCR")
			except Exception as e:
				self._alTerminarArchivo(Resultado(False, error=str(e)))
				return
			lanzar(documento)

		self.ocrArchivo = ocr_archivos.ReconocimientoArchivo(ruta, origen, alProgresoOcr, alTerminarOcr)
		sonidos.reproducir("captura")
		self.ocrArchivo.iniciar()
		self._refrescarDialogoArchivo()

	def cancelarArchivo(self) -> None:
		if self.archivoEnCurso():
			if self.resumenCarpeta:
				self.resumenCarpeta["cancelado"] = True
			self.colaCarpeta = []
			if self.ocrArchivo:
				self.ocrArchivo.cancelar()
			if self.trabajoArchivo and self.trabajoArchivo.activa:
				self.trabajoArchivo.cancelar()
			self.interceptor.anunciar(_("Cancelando la traducción..."))

	def _alProgresoArchivo(self, p) -> None:
		r = self.resumenCarpeta
		if r:
			hecho = r["total"] - len(self.colaCarpeta)
			p.prefijo = _("Archivo {i} de {n} ({f}): ").format(i=hecho, n=r["total"], f=self._nombreArchivo)
		self.progresoArchivo = p
		self._refrescarDialogoArchivo()

	def _alTerminarArchivo(self, r) -> None:
		resumen = self.resumenCarpeta
		if resumen is not None:
			if r.correcto:
				resumen["correctos"] += 1
			elif not r.cancelado:
				resumen["errores"].append(f"{self._nombreArchivo}: {r.error}")
			if self.colaCarpeta and not resumen["cancelado"]:
				self._siguienteDeCarpeta()
				return
			self.colaCarpeta = []
			r.correcto = resumen["correctos"] > 0 and not resumen["cancelado"]
			r.salida = resumen["carpeta"]
		self.ultimoResultado = r
		self.terminarAccion()
		if not r.cancelado:
			sonidos.reproducir("terminado" if r.correcto else "error")
		if r.correcto:
			self.ultimoArchivo = r.salida
		self.interceptor.anunciar(self.textoResultado())
		self._refrescarDialogoArchivo()

	def textoResultado(self) -> str:
		r = self.ultimoResultado
		if r is None:
			return ""
		resumen = self.resumenCarpeta
		if resumen is not None:
			if resumen["cancelado"]:
				texto = _("Traducción de la carpeta cancelada: {c} de {n} archivos traducidos.").format(c=resumen["correctos"], n=resumen["total"])
			else:
				texto = _("Carpeta traducida: {c} de {n} archivos. Guardados en {s}.").format(
					c=resumen["correctos"], n=resumen["total"], s=resumen["carpeta"])
			if resumen["errores"]:
				texto += " " + _("Con errores: {e}").format(e="; ".join(resumen["errores"][:5]))
			return texto
		nombre = getattr(self, "_nombreArchivo", "")
		if r.cancelado:
			return _("Traducción de {f} cancelada. No se ha guardado nada.").format(f=nombre)
		if not r.correcto:
			return _("No se pudo traducir {f}: {e}").format(f=nombre, e=r.error)
		from .idiomas import tiempoLegible
		return _("Traducción terminada: {f} ({n} fragmentos en {t}). Guardada en {s}.").format(
			f=nombre, n=r.segmentos, t=tiempoLegible(r.segundos), s=r.salida)

	def _refrescarDialogoArchivo(self) -> None:
		d = self._dlgArchivo
		if d:
			try:
				d.actualizar()
			except RuntimeError:  # el diálogo ya se destruyó
				self._dlgArchivo = None

	def abrirEscribir(self) -> None:
		if not self.nucleo.xt:
			self.interceptor.anunciar(self.nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		from .gui_texto import DialogoEscribir
		DialogoEscribir.mostrar(self)

	# Translators: Description of the command that types a text and pastes it translated.
	@script(description=_("Escribe un texto en su idioma y lo pega traducido en el campo enfocado"))
	def script_escribirTraducido(self, gesture):
		wx.CallAfter(self.abrirEscribir)

	# Translators: Description of the command that translates the selected text.
	@script(description=_("Traduce el texto seleccionado"))
	def script_traducirSeleccion(self, gesture):
		texto = ""
		try:
			obj = api.getFocusObject()
			tree = getattr(obj, "treeInterceptor", None)
			if tree and not getattr(tree, "passThrough", True):
				obj = tree
			info = obj.makeTextInfo(textInfos.POSITION_SELECTION)
			texto = info.text
		except Exception:
			texto = ""
		if not texto.strip():
			self.interceptor.anunciar(_("No hay texto seleccionado."))
			return
		self._traducirTexto(texto, "seleccion")

	# Translators: Description of the command that translates the clipboard text.
	@script(description=_("Traduce el texto del portapapeles"))
	def script_traducirPortapapeles(self, gesture):
		try:
			texto = api.getClipData()
		except Exception:
			texto = ""
		if not texto.strip():
			self.interceptor.anunciar(_("El portapapeles no contiene texto."))
			return
		self._traducirTexto(texto, "portapapeles")

	# Translators: Description of the command that opens the model manager.
	@script(description=_("Abre el gestor de modelos de XeTranslate"))
	def script_gestor(self, gesture):
		self.abrirGestor()

	# Translators: Description of the command that opens the add-on settings.
	@script(description=_("Abre las opciones de XeTranslate"))
	def script_opciones(self, gesture):
		self.abrirOpciones()

	# Translators: Description of the command that announces the translation status.
	@script(description=_("Anuncia el estado de la traducción, los idiomas y el modelo en uso"), speakOnDemand=True)
	def script_estado(self, gesture):
		c = configuracion.conf()
		origen = c["origen"] or "auto"
		destino = configuracion.destino()
		partes = [_("Traducción activada") if self.activo else _("Traducción desactivada"),
			_("{o} a {d}").format(o=nombreIdioma(origen), d=nombreIdioma(destino))]
		perfil = self._perfiles.get(self.ultimaApp)
		if perfil and perfil.get("activo") is not None:
			partes.append(_("perfil de {a}: {m}").format(a=self.ultimaApp, m=_("siempre") if perfil["activo"] else _("nunca")))
		sitio = configuracion.claveSitio(self._perfiles, self.sitioActual()) if self._haySitios else ""
		if sitio and self._perfiles[sitio].get("activo") is not None:
			partes.append(_("perfil de {a}: {m}").format(a=sitio.removeprefix(configuracion.PREFIJO_SITIO),
				m=_("siempre") if self._perfiles[sitio]["activo"] else _("nunca")))
		if self.nucleo.xt and origen != "auto":
			try:
				ruta = self.nucleo.xt.active_model(origen, destino)
				partes.append(_("modelo: {m}").format(m=", ".join(s["model"] for s in ruta.get("stages", []))))
			except Exception:
				partes.append(_("sin modelo instalado para este par"))
		if self.interceptor.ultimoAviso:
			partes.append(_("último aviso: {a}").format(a=self.interceptor.ultimoAviso))
		if self.archivoEnCurso():
			from .gui_archivo import textoProgreso
			partes.append(_("archivo en curso: {e}").format(e=textoProgreso(self.progresoArchivo) or _("preparando")))
		elif self.accionLarga:
			partes.append(_("en curso: {a}").format(a=self.accionLarga))
		if c["dosSentidos"]:
			partes.append(_("en los dos sentidos con {l}").format(l=nombreIdioma(configuracion.segundoIdioma())))
		if self.vigilantePortapapeles:
			partes.append(_("vigilando el portapapeles"))
		if self.vigilanteSubtitulos:
			partes.append(_("vigilando un objeto") if self.vigilanteSubtitulos.objeto is not None else _("traduciendo subtítulos"))
		self.interceptor.anunciar(". ".join(partes))

	# Translators: Description of the command that changes the profile of the current application.
	@script(description=_("Cambia el modo de traducción para la aplicación actual: general, siempre o nunca"))
	def script_perfilApp(self, gesture):
		app = self.ultimaApp
		if not app:
			self.interceptor.anunciar(_("No se ha detectado ninguna aplicación."))
			return
		self._ciclarPerfil(app, app)

	# Translators: Description of the command that changes the profile of the current website.
	@script(description=_("Cambia el modo de traducción para el sitio web actual: general, siempre o nunca"))
	def script_perfilSitio(self, gesture):
		sitio = self.sitioActual()
		if not sitio:
			# Translators: Announced when the command for websites is used outside a web page.
			self.interceptor.anunciar(_("No está en una página web."))
			return
		clave = configuracion.claveSitio(self._perfiles, sitio) or configuracion.PREFIJO_SITIO + sitio
		self._ciclarPerfil(clave, clave.removeprefix(configuracion.PREFIJO_SITIO))

	# Translators: Description of the command that explains why the last text was not translated.
	@script(description=_("Explica por qué no se ha traducido el último texto, o con qué modelo se ha traducido"), speakOnDemand=True)
	def script_porQue(self, gesture):
		diagnostico.explicarUltimo(self)

	# Translators: Description of the command that shows a report to ask for help.
	@script(description=_("Muestra un informe para pedir ayuda, sin textos ni datos personales"))
	def script_informe(self, gesture):
		wx.CallAfter(diagnostico.mostrarInforme, self)

	def _ciclarPerfil(self, app: str, nombre: str) -> None:
		"""Pasa el perfil de una aplicación o un sitio a general, siempre o nunca, y lo dice."""
		perfiles = configuracion.perfiles()
		p = perfiles.get(app, {"activo": None, "origen": "", "destino": ""})
		ciclo = [None, True, False]
		p["activo"] = ciclo[(ciclo.index(p.get("activo")) + 1) % 3]
		if p["activo"] is None and not p.get("origen") and not p.get("destino"):
			perfiles.pop(app, None)
		else:
			perfiles[app] = p
		configuracion.guardarPerfiles(perfiles)
		self.alCambiarConfiguracion()
		texto = {None: _("según la configuración general"), True: _("siempre traducir"), False: _("nunca traducir")}[p["activo"]]
		self.interceptor.anunciar(_("{a}: {t}").format(a=nombre, t=texto))

	# Translators: Description of the command that detects the language of the last original text.
	@script(description=_("Detecta el idioma del último texto original"), speakOnDemand=True)
	def script_detectar(self, gesture):
		texto = self.interceptor.ultimoOriginal
		if not texto or not self.nucleo.xt:
			self.interceptor.anunciar(_("Nada que detectar"))
			return
		try:
			d = self.nucleo.xt.detect(texto)
		except Exception as e:
			self.interceptor.anunciar(str(e))
			return
		if not d.get("lang"):
			self.interceptor.anunciar(_("Idioma indeterminado"))
			return
		self.interceptor.anunciar(_("{l}, confianza {c} %").format(l=nombreIdioma(d["lang"]), c=int(d["confidence"] * 100)))

	# ------------------------------------------------------------ órdenes de la versión 1.1
	def abrirHistorial(self) -> None:
		from .gui_extras import DialogoHistorial
		DialogoHistorial.mostrar(self)

	def abrirDiccionarios(self) -> None:
		from .gui_extras import DialogoDiccionarios
		DialogoDiccionarios.mostrar(self)

	# Translators: Description of the command that toggles bilingual mode.
	@script(description=_("Activa o desactiva el modo bilingüe: dice el original y después la traducción"))
	def script_bilingue(self, gesture):
		funciones.alternarBilingue(self)

	# Translators: Description of the command that copies the last translation to the clipboard.
	@script(description=_("Copia la última traducción al portapapeles"), speakOnDemand=True)
	def script_copiarUltima(self, gesture):
		funciones.copiarUltima(self)

	# Translators: Description of the command that shows the translation history.
	@script(description=_("Muestra el historial de traducciones"))
	def script_historial(self, gesture):
		wx.CallAfter(self.abrirHistorial)

	# Translators: Description of the command that shows alternative translations.
	@script(description=_("Muestra otras traducciones posibles del último texto"))
	def script_alternativas(self, gesture):
		funciones.alternativas(self, soloLaMejor=False)

	# Translators: Description of the command that translates the last text again with more quality.
	@script(description=_("Vuelve a traducir el último texto con más calidad (más lento)"))
	def script_masCalidad(self, gesture):
		funciones.alternativas(self, soloLaMejor=True)

	# Translators: Description of the command that runs OCR on the navigator object.
	@script(description=_("Reconoce el texto del objeto del navegador (OCR) y lo traduce"))
	def script_ocrObjeto(self, gesture):
		funciones.ocr(self, "navegador")

	# Translators: Description of the command that runs OCR on the current window.
	@script(description=_("Reconoce el texto de la ventana actual (OCR) y lo traduce"))
	def script_ocrVentana(self, gesture):
		funciones.ocr(self, "ventana")

	# Translators: Description of the command that runs OCR on the whole screen.
	@script(description=_("Reconoce el texto de toda la pantalla (OCR) y lo traduce"))
	def script_ocrPantalla(self, gesture):
		funciones.ocr(self, "pantalla")

	# Translators: Description of the command that toggles game mode.
	@script(description=_("Activa o desactiva el modo juego: traduce el texto nuevo que aparece en la ventana (OCR repetido)"))
	def script_modoJuego(self, gesture):
		funciones.alternarModoJuego(self)

	# Translators: Description of the command that looks up a word in the offline dictionary.
	@script(description=_("Busca en el diccionario sin conexión la palabra seleccionada o la del cursor de revisión"))
	def script_diccionario(self, gesture):
		funciones.buscarPalabra(self)

	# Translators: Description of the command that translates the whole browse mode page.
	@script(description=_("Traduce la página completa del modo exploración y la muestra en una ventana"))
	def script_paginaCompleta(self, gesture):
		funciones.traducirPagina(self)

	# Translators: Description of the command that opens the offline dictionary manager.
	@script(description=_("Abre el gestor de diccionarios sin conexión"))
	def script_diccionarios(self, gesture):
		wx.CallAfter(self.abrirDiccionarios)

	# ------------------------------------------------------------ órdenes de la versión 1.1.3
	# Translators: Description of the command that translates what NVDA said last.
	@script(description=_("Traduce lo último que dijo NVDA, aunque la traducción simultánea esté desactivada"), speakOnDemand=True)
	def script_traducirUltimoHablado(self, gesture):
		ordenes.ultimoHablado(self)

	# Translators: Description of the command that translates the navigator object.
	@script(description=_("Traduce el objeto del navegador"), speakOnDemand=True)
	def script_traducirObjeto(self, gesture):
		ordenes.traducirObjeto(self)

	# Translators: Description of the command that translates the word at the review cursor.
	@script(description=_("Traduce la palabra del cursor de revisión"), speakOnDemand=True)
	def script_traducirPalabra(self, gesture):
		ordenes.traducirUnidad(self, textInfos.UNIT_WORD)

	# Translators: Description of the command that translates the line at the review cursor.
	@script(description=_("Traduce la línea del cursor de revisión"), speakOnDemand=True)
	def script_traducirLinea(self, gesture):
		ordenes.traducirUnidad(self, textInfos.UNIT_LINE)

	# Translators: Description of the command that translates the paragraph at the review cursor.
	@script(description=_("Traduce el párrafo del cursor de revisión"), speakOnDemand=True)
	def script_traducirParrafo(self, gesture):
		ordenes.traducirUnidad(self, textInfos.UNIT_PARAGRAPH)

	# Translators: Description of the command that replaces the selected text with its translation.
	@script(description=_("Sustituye el texto seleccionado en un campo de edición por su traducción"))
	def script_sustituirSeleccion(self, gesture):
		ordenes.sustituirSeleccion(self)

	# Translators: Description of the command that waits for the number of a favourite language pair.
	@script(description=_("Elige un par de idiomas favorito: después pulse su número"), speakOnDemand=True)
	def script_elegirFavorito(self, gesture):
		pares = configuracion.favoritos()
		if not pares:
			ordenes.usarFavorito(self, 1)  # explica cómo añadirlos
			return
		self._abrirCifras("favoritos", _("Pulse el número del favorito.") + " " + ". ".join(
			f"{n}, {ordenes.nombrePar(o, d)}" for n, (o, d) in enumerate(pares, 1)))

	# Translators: Description of the command that switches to the next favourite language pair.
	@script(description=_("Cambia al siguiente par de idiomas favorito"), speakOnDemand=True)
	def script_siguienteFavorito(self, gesture):
		ordenes.siguienteFavorito(self)

	# Translators: Description of the command that toggles two-way translation.
	@script(description=_("Activa o desactiva la traducción en los dos sentidos de los textos que se piden"), speakOnDemand=True)
	def script_dosSentidos(self, gesture):
		c = configuracion.conf()
		c["dosSentidos"] = not c["dosSentidos"]
		if not c["dosSentidos"]:
			# Translators: Announced when two-way translation is turned off.
			self.interceptor.anunciar(_("Traducción en los dos sentidos desactivada"))
			return
		aviso = self.comprobarSegundoIdioma()
		segundo = configuracion.segundoIdioma()
		if not segundo:
			self.interceptor.anunciar(aviso)
			return
		mensaje = _("Traducción en los dos sentidos activada: lo que ya esté en {a} se traducirá a {b}").format(
			a=nombreIdioma(configuracion.destino()), b=nombreIdioma(segundo))
		self.interceptor.anunciar(mensaje + (". " + aviso if aviso else ""))

	# Translators: Description of the command that toggles clipboard watching.
	@script(description=_("Activa o desactiva la traducción automática de lo que se copia al portapapeles"), speakOnDemand=True)
	def script_vigilarPortapapeles(self, gesture):
		vigilantes.alternarPortapapeles(self)

	# Translators: Description of the command that toggles subtitle translation.
	@script(description=_("Activa o desactiva la traducción de subtítulos de vídeos y de los subtítulos en directo de Windows"), speakOnDemand=True)
	def script_traducirSubtitulos(self, gesture):
		vigilantes.alternarSubtitulos(self)

	# Translators: Description of the command that toggles watching the navigator object.
	@script(description=_("Activa o desactiva la vigilancia del objeto del navegador: traduce el texto nuevo que aparezca en él"), speakOnDemand=True)
	def script_vigilarObjeto(self, gesture):
		vigilantes.alternarObjeto(self)

	# Translators: Description of the command that reviews recent translations with number keys.
	@script(description=_("Repasa las últimas traducciones con las cifras; la misma cifra dos veces copia la traducción"), speakOnDemand=True)
	def script_repasarUltimas(self, gesture):
		if not self.interceptor.historial.entradas():
			self.interceptor.anunciar(_("Todavía no hay ninguna traducción."))
			return
		self._abrirCifras("recientes", _("Pulse una cifra: 1 es la última traducción, 0 la décima. Repita la cifra para copiarla."))

	# Translators: Description of the command that corrects the last translation.
	@script(description=_("Corrige la última traducción: abre las traducciones corregidas con el último texto"))
	def script_corregirUltima(self, gesture):
		original, _origen, destino = funciones.ultimaEntrada(self)
		traduccion = self.interceptor.ultimaTraduccion
		entradas = self.interceptor.historial.entradas()
		if entradas:
			traduccion = entradas[0].traduccion
		wx.CallAfter(self.abrirCorrecciones, original, traduccion, self.ultimaApp if original else "", destino)

	# Translators: Description of the command that downloads the missing language.
	@script(description=_("Descarga el idioma que falta para traducir el último texto que no se pudo traducir"))
	def script_descargarIdiomaFalta(self, gesture):
		wx.CallAfter(self.descargarIdiomaPendiente)

	# Translators: Description of the command that opens the language assistant.
	@script(description=_("Abre el asistente de idiomas: elegir de qué idiomas traducir y descargarlos"))
	def script_asistente(self, gesture):
		wx.CallAfter(self.abrirAsistente)

	# Translators: Description of the command that toggles persistent braille translations.
	@script(description=_("Activa o desactiva la traducción fija en la línea braille"), speakOnDemand=True)
	def script_braillePersistente(self, gesture):
		c = configuracion.conf()
		c["braillePersistente"] = not (c["braillePersistente"] and c["brailleTraducido"])
		if c["braillePersistente"]:
			c["brailleTraducido"] = True
			# Translators: Announced when persistent braille translation is turned on or off.
			self.interceptor.anunciar(_("La traducción se queda en la línea braille hasta que cambie de sitio"))
		else:
			self.interceptor.anunciar(_("La traducción se muestra en braille como un mensaje pasajero"))

	# Translators: Description of the command that opens the speed measurement dialog.
	@script(description=_("Mide la velocidad de los modelos instalados en este equipo"))
	def script_medirVelocidad(self, gesture):
		wx.CallAfter(self.abrirVelocidad)

	# Translators: Description of the command that shows the keys of the command layer.
	@script(description=_("Muestra las teclas de la capa de órdenes"))
	def script_ayudaCapa(self, gesture):
		import html
		teclas = [
			# Translators: Keys of the command layer help, one per line.
			("T", _("activar o desactivar la traducción")),
			("O", _("siguiente idioma de origen instalado")),
			("D", _("siguiente idioma de destino instalado")),
			("I", _("intercambiar los idiomas de origen y destino")),
			("R", _("repetir el último texto original")),
			("U", _("repetir la última traducción")),
			("S", _("traducir la selección")),
			("C", _("traducir el portapapeles")),
			("W", _("escribir traducido")),
			("F", _("traducir un archivo")),
			("X", _("traducir un texto largo")),
			("M", _("gestor de modelos")),
			("A", _("opciones")),
			("E", _("estado, idiomas y modelo en uso")),
			("P", _("modo para la aplicación actual")),
			("L", _("detectar el idioma del último texto original")),
			("B", _("modo bilingüe: original y traducción")),
			("K", _("copiar la última traducción")),
			("Y", _("historial de traducciones")),
			("N", _("alternativas de la última traducción")),
			("Q", _("volver a traducir con más calidad")),
			("G", _("reconocer y traducir el objeto del navegador (OCR)")),
			("V", _("reconocer y traducir la ventana (OCR)")),
			("Z", _("reconocer y traducir la pantalla (OCR)")),
			("J", _("modo juego: traducir el texto nuevo de la ventana")),
			("1", _("buscar la palabra en el diccionario")),
			("2", _("traducir la página completa")),
			("3", _("gestor de diccionarios")),
			("4", _("traducir lo último que dijo NVDA")),
			("5", _("traducir el objeto del navegador")),
			("6", _("traducir la palabra del cursor de revisión")),
			("7", _("traducir la línea del cursor de revisión")),
			("8", _("traducir el párrafo del cursor de revisión")),
			("9", _("siguiente par de idiomas favorito")),
			("0", _("elegir un favorito por su número")),
			(_("Mayús+{letra}").format(letra="S"), _("sustituir la selección por su traducción")),
			(_("Mayús+{letra}").format(letra="C"), _("traducir lo que se copie al portapapeles")),
			(_("Mayús+{letra}").format(letra="V"), _("traducir los subtítulos de vídeos")),
			(_("Mayús+{letra}").format(letra="O"), _("vigilar el objeto del navegador")),
			(_("Mayús+{letra}").format(letra="U"), _("repasar las últimas traducciones con las cifras")),
			(_("Mayús+{letra}").format(letra="E"), _("corregir la última traducción")),
			(_("Mayús+{letra}").format(letra="D"), _("descargar el idioma que falta")),
			(_("Mayús+{letra}").format(letra="A"), _("asistente de idiomas")),
			(_("Mayús+{letra}").format(letra="B"), _("traducción fija en la línea braille")),
			(_("Mayús+{letra}").format(letra="I"), _("traducción en los dos sentidos")),
			(_("Mayús+{letra}").format(letra="M"), _("medir la velocidad de los modelos")),
			(_("Mayús+{letra}").format(letra="Q"), _("explicar por qué no se ha traducido el último texto")),
			(_("Mayús+{letra}").format(letra="P"), _("modo para el sitio web actual")),
			(_("Mayús+{letra}").format(letra="R"), _("informe para pedir ayuda")),
			("H", _("esta ayuda")),
		]
		# Translators: Introduction of the command layer help.
		intro = _("Pulse la tecla que haya asignado a la capa de órdenes y después una de estas teclas. "
			"Cualquier otra tecla, o la de la capa otra vez, la cierra.")
		elementos = "".join(f"<li>{html.escape(t)}: {html.escape(d)}</li>" for t, d in teclas)
		titulo = _("Capa de órdenes de XeTranslate")
		ui.browseableMessage(f"<h1>{html.escape(titulo)}</h1><p>{html.escape(intro)}</p><ul>{elementos}</ul>",
			_("Ayuda de XeTranslate"), isHtml=True, closeButton=True)

	__gestures = {}

	# ------------------------------------------------------------ cierre
	def terminate(self):
		try:
			if getattr(self, "actualizador", None):
				self.actualizador.detener()
			if getattr(self, "_recursos", None):
				self._recursos.detener()
		except Exception:
			log.debugWarning("XeTranslate: error al detener los actualizadores", exc_info=True)
		try:
			self._temporizadorInactivos.Stop()
			if self.modoJuego:
				self.modoJuego.detener()
			if self.vigilantePortapapeles:
				self.vigilantePortapapeles.detener()
				self.vigilantePortapapeles = None
			self.detenerSubtitulos()
			self._guardarCaches()
		except Exception:
			log.debugWarning("XeTranslate: error al guardar la caché", exc_info=True)
		try:
			self.aviso.parar()
			if self.archivoEnCurso():
				self.cancelarArchivo()
			self.interceptor.desinstalar()
			if self._temporizadorTareas:
				self._temporizadorTareas.Stop()
			try:
				NVDASettingsDialog.categoryClasses.remove(self._panel)
			except ValueError:
				pass
			try:
				gui.mainFrame.sysTrayIcon.toolsMenu.Remove(self._itemMenu)
				self._menu.Destroy()
			except Exception:
				pass
		finally:
			self.nucleo.cerrar()
		super().terminate()
