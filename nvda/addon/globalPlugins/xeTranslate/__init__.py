# -*- coding: utf-8 -*-
"""XeTranslate para NVDA: traducción simultánea offline de todo lo que NVDA verbaliza.

Arquitectura:
  - nucleo.py      puente con XeTranslate.dll (CTranslate2, OPUS-MT, Argos, fastText).
  - interceptor.py filtro de voz asíncrono con entrega ordenada y cancelación.
  - gui_gestor.py  gestor de modelos (descargas y eliminaciones por lotes).
  - gui_ajustes.py panel de opciones, opciones avanzadas, perfiles y glosario.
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

from . import configuracion, sonidos
from .idiomas import nombreIdioma, tamanoLegible
from .nucleo import Nucleo

addonHandler.initTranslation()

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
		self._perfiles = configuracion.perfiles()
		self._enCapa = False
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
		if configuracion.conf()["activarAlIniciar"] and self.nucleo.disponible():
			self._fijarActivo(True, anunciar=False)

	# ------------------------------------------------------------ estado
	@property
	def posibleTraducir(self) -> bool:
		"""Cierto si la traducción está activa o algún perfil la fuerza en una aplicación."""
		return self.activo or any(p.get("activo") is True for p in self._perfiles.values())

	def contextoActual(self):
		"""Idiomas para la voz actual o None si no debe traducirse."""
		from .interceptor import Contexto
		# No se mira si hay ventanas del complemento abiertas: el gestor no es modal y puede quedar
		# abierto descargando mientras se trabaja en otra aplicación. Las ventanas propias ya quedan
		# excluidas porque pertenecen a la aplicación «nvda».
		if not self.nucleo.disponible():
			return None
		try:
			foco = api.getFocusObject()
			app = foco.appModule.appName if foco and foco.appModule else ""
		except Exception:
			return None
		if app == "nvda":
			return None  # la interfaz de NVDA y sus complementos nunca se traducen
		self.ultimaApp = app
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
					return None
			except Exception:
				pass
		perfil = self._perfiles.get(app) or {}
		modo = perfil.get("activo")
		if modo is False or (modo is None and not self.activo):
			return None
		origen = perfil.get("origen") or c["origen"] or "auto"
		destino = perfil.get("destino") or configuracion.destino()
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
		candidatos = []
		if origen != "auto":
			candidatos = [origen]
		else:
			if c["origenReserva"]:
				candidatos.append(c["origenReserva"])
			try:
				for m in xt.installed().get("models", []):
					if m.get("tgt") == destino and m.get("src") not in candidatos and m.get("engine") == "ctranslate2":
						candidatos.append(m["src"])
			except Exception:
				pass
		cargables = []
		for o in candidatos:
			try:
				xt.resolve_route(o, destino)
				cargables.append(o)
			except Exception:
				pass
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

	# ------------------------------------------------------------ cambios de configuración
	def alCambiarConfiguracion(self) -> None:
		self._perfiles = configuracion.perfiles()
		self.nucleo.aplicarConfiguracion()
		self.interceptor.limpiarCache()
		if self.activo:
			self._precargar(anunciar=False)
		if getattr(self, "actualizador", None):
			self.actualizador.alCambiarConfiguracion()
		c = configuracion.conf()
		if getattr(self, "_recursos", None) and c["actualizarRecursos"] and c["red"]:
			self._recursos.comprobarActualizacion()  # respeta el intervalo de 24 horas

	def alCambiarModelos(self) -> None:
		self.interceptor.limpiarCache()

	def guardarPreferido(self, src: str, tgt: str, modelo: str) -> None:
		configuracion.guardarPreferido(src, tgt, modelo)
		self.interceptor.limpiarCache()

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
		menu.AppendSeparator()
		mGestor = menu.Append(wx.ID_ANY, _("&Gestor de modelos..."))
		mOpciones = menu.Append(wx.ID_ANY, _("&Opciones..."))
		mTeclas = menu.Append(wx.ID_ANY, _("Asignar &teclas (gestos de entrada)..."))
		menu.AppendSeparator()
		mBuscar = menu.Append(wx.ID_ANY, _("B&uscar actualizaciones..."))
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
		enlazar(wx.EVT_MENU, lambda e: self.abrirGestor(), mGestor)
		enlazar(wx.EVT_MENU, lambda e: self.abrirOpciones(), mOpciones)
		enlazar(wx.EVT_MENU, lambda e: wx.CallAfter(gui.mainFrame.onInputGesturesCommand, None), mTeclas)
		enlazar(wx.EVT_MENU, lambda e: self.buscarActualizaciones(), mBuscar)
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
				"OPUS-MT de la Universidad de Helsinki (CC-BY 4.0), Argos Translate (licencia de cada paquete) y fastText "
				"lid.176 (CC BY-SA 3.0)."),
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

	def abrirOpciones(self) -> None:
		wx.CallAfter(gui.mainFrame.popupSettingsDialog, NVDASettingsDialog, self._panel)

	# ------------------------------------------------------------ capa de órdenes
	def getScript(self, gesture):
		if not self._enCapa:
			return globalPluginHandler.GlobalPlugin.getScript(self, gesture)
		s = globalPluginHandler.GlobalPlugin.getScript(self, gesture)
		if s and getattr(s, "__name__", "") == "script_capa":
			# Pulsar otra vez la tecla de la capa la cierra (sin volver a abrirla).
			return lambda gesture: (self._salirCapa(), sonidos.reproducir("salirCapa"))
		if not s:
			s = self.script_teclaNoValida
		return self._envolverCapa(s)

	def _envolverCapa(self, s):
		def envoltorio(gesture):
			self._salirCapa()
			s(gesture)
		return envoltorio

	def _salirCapa(self) -> None:
		self._enCapa = False
		self.clearGestureBindings()
		self.bindGestures(self.__gestures)

	def script_teclaNoValida(self, gesture):
		sonidos.reproducir("salirCapa")

	@script(
		# Translators: Description of the command that enters the command layer.
		description=_("Capa de órdenes de XeTranslate; después pulse una letra (H muestra la ayuda)"),
	)
	def script_capa(self, gesture):
		if self._enCapa:
			self._salirCapa()
			return
		self._enCapa = True
		self.bindGestures(self.__capa)
		sonidos.reproducir("capa")

	__capa = {
		"kb:t": "alternar", "kb:o": "cambiarOrigen", "kb:d": "cambiarDestino", "kb:i": "intercambiar",
		"kb:r": "repetirOriginal", "kb:u": "repetirTraduccion", "kb:s": "traducirSeleccion",
		"kb:c": "traducirPortapapeles", "kb:m": "gestor", "kb:a": "opciones", "kb:e": "estado",
		"kb:p": "perfilApp", "kb:l": "detectar", "kb:w": "escribirTraducido", "kb:f": "traducirArchivo", "kb:x": "textoLargo", "kb:h": "ayudaCapa",
	}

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

	@script(description=_("Cambia al siguiente idioma de origen instalado (incluye automático)"))
	def script_cambiarOrigen(self, gesture):
		self._ciclarIdioma("origen", True)

	@script(description=_("Cambia al siguiente idioma de destino instalado"))
	def script_cambiarDestino(self, gesture):
		self._ciclarIdioma("destino", False)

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

	@script(description=_("Repite el último texto original antes de traducirlo"))
	def script_repetirOriginal(self, gesture):
		self.interceptor.anunciar(self.interceptor.ultimoOriginal or _("Nada que repetir"))

	@script(description=_("Repite la última traducción"))
	def script_repetirTraduccion(self, gesture):
		self.interceptor.anunciar(self.interceptor.ultimaTraduccion or _("Nada que repetir"))

	def _traducirTexto(self, texto: str, tipo: str) -> None:
		"""Traduce la selección o el portapapeles (tipo «seleccion» o «portapapeles»).

		Según las herramientas de texto, muestra el resultado en un diálogo y lo copia al portapapeles."""
		if not texto or not texto.strip():
			return
		c = configuracion.conf()
		origen = c["origen"] or "auto"
		destino = configuracion.destino()
		enDialogo = bool(c["dialogoSeleccion"] if tipo == "seleccion" else c["dialogoPortapapeles"])
		copiar = bool(c["copiarTraduccion"])

		def terminado(resultado, error):
			if not resultado:
				self.interceptor.anunciar(error or _("No se pudo traducir."))
				return
			copiado = copiar and api.copyToClip(resultado)
			if enDialogo:
				from .gui_texto import DialogoResultado
				# Translators: Titles of the translation result dialog.
				titulo = _("XeTranslate: traducción de la selección") if tipo == "seleccion" else _(
					"XeTranslate: traducción del portapapeles")
				aviso = error or (_("Traducción terminada y copiada al portapapeles.") if copiado else "")
				DialogoResultado.mostrar(self, texto, resultado, origen, destino, titulo, aviso)
				return
			self.interceptor.anunciar(resultado)
			if error:
				self.interceptor.anunciar(error)
			if copiado:
				# Translators: Announced after the translation was copied to the clipboard.
				self.interceptor.anunciar(_("Copiada al portapapeles"))

		nombre = _("traducción de la selección") if tipo == "seleccion" else _("traducción del portapapeles")
		if self.traducirTextoProtegido(nombre, texto, origen, destino, terminado):
			# Translators: Announced while translating a selection or the clipboard.
			self.interceptor.anunciar(_("Traduciendo..."))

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
		return bool(self.trabajoArchivo and self.trabajoArchivo.activa)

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

	@script(description=_("Abre el diálogo para escribir o pegar un texto largo, traducirlo y guardarlo con formato"))
	def script_textoLargo(self, gesture):
		wx.CallAfter(self.abrirTextoLargo)

	@script(description=_("Traduce un archivo completo (libros, documentos, subtítulos...) a otro idioma"))
	def script_traducirArchivo(self, gesture):
		wx.CallAfter(self.abrirArchivo)

	def traducirArchivo(self, ruta: str, salida: str, origen: str, destino: str) -> bool:
		if not self.empezarAccion(_("traducción de un archivo")):
			return False
		from .traductor_archivos import TraduccionArchivo
		self.ultimoResultado = None
		self.progresoArchivo = None
		self._nombreArchivo = os.path.basename(ruta)

		def progreso(p):
			wx.CallAfter(self._alProgresoArchivo, p)

		def terminado(r):
			wx.CallAfter(self._alTerminarArchivo, r)

		self.trabajoArchivo = TraduccionArchivo(self.nucleo.xt, ruta, salida, origen, destino, progreso, terminado)
		self.trabajoArchivo.start()
		# Translators: Announced when a file translation starts.
		self.interceptor.anunciar(_("Traduciendo {f}. Puede seguir trabajando: le avisaré al terminar.").format(f=self._nombreArchivo))
		self._refrescarDialogoArchivo()
		return True

	def cancelarArchivo(self) -> None:
		if self.archivoEnCurso():
			self.trabajoArchivo.cancelar()
			self.interceptor.anunciar(_("Cancelando la traducción..."))

	def _alProgresoArchivo(self, p) -> None:
		self.progresoArchivo = p
		self._refrescarDialogoArchivo()

	def _alTerminarArchivo(self, r) -> None:
		self.ultimoResultado = r
		self.terminarAccion()
		if r.correcto:
			self.ultimoArchivo = r.salida
		self.interceptor.anunciar(self.textoResultado())
		self._refrescarDialogoArchivo()

	def textoResultado(self) -> str:
		r = self.ultimoResultado
		if r is None:
			return ""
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

	@script(description=_("Escribe un texto en su idioma y lo pega traducido en el campo enfocado"))
	def script_escribirTraducido(self, gesture):
		wx.CallAfter(self.abrirEscribir)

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

	@script(description=_("Abre el gestor de modelos de XeTranslate"))
	def script_gestor(self, gesture):
		self.abrirGestor()

	@script(description=_("Abre las opciones de XeTranslate"))
	def script_opciones(self, gesture):
		self.abrirOpciones()

	@script(description=_("Anuncia el estado de la traducción, los idiomas y el modelo en uso"))
	def script_estado(self, gesture):
		c = configuracion.conf()
		origen = c["origen"] or "auto"
		destino = configuracion.destino()
		partes = [_("Traducción activada") if self.activo else _("Traducción desactivada"),
			_("{o} a {d}").format(o=nombreIdioma(origen), d=nombreIdioma(destino))]
		perfil = self._perfiles.get(self.ultimaApp)
		if perfil and perfil.get("activo") is not None:
			partes.append(_("perfil de {a}: {m}").format(a=self.ultimaApp, m=_("siempre") if perfil["activo"] else _("nunca")))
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
		self.interceptor.anunciar(". ".join(partes))

	@script(description=_("Cambia el modo de traducción para la aplicación actual: general, siempre o nunca"))
	def script_perfilApp(self, gesture):
		app = self.ultimaApp
		if not app:
			self.interceptor.anunciar(_("No se ha detectado ninguna aplicación."))
			return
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
		self.interceptor.anunciar(_("{a}: {t}").format(a=app, t=texto))

	@script(description=_("Detecta el idioma del último texto original"))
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
			("H", _("esta ayuda")),
		]
		# Translators: Introduction of the command layer help.
		intro = _("Pulse la tecla que haya asignado a la capa de órdenes y después una de estas letras. "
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
			self.aviso.parar()
			if self.archivoEnCurso():
				self.trabajoArchivo.cancelar()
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
