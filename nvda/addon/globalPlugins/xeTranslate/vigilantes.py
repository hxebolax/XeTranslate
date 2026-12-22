# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Vigilancia de textos que cambian solos: portapapeles, subtítulos y un objeto elegido.

- Portapapeles: consulta el número de secuencia de Windows (no lee nada hasta que cambia) y traduce lo que
  se copia, por orden. Respeta la marca con la que los gestores de contraseñas piden que no se lea.
- Subtítulos: lee los de un reproductor web (YouTube, Netflix, Vimeo...) en el búfer virtual de NVDA, o la
  ventana «Subtítulos en directo» de Windows 11, que transcribe cualquier audio del equipo.
- Objeto: lee cada poco el objeto del navegador elegido; sirve para reproductores, chats o juegos con texto.

Los subtítulos crecen palabra a palabra y se corrigen mientras se habla. FlujoTexto decide qué parte es
nueva y espera a que la frase termine (o deje de cambiar) antes de mandarla a traducir.
"""

from __future__ import annotations

import collections
import ctypes
import re
import threading
import time

import api
import controlTypes
import wx
from baseObject import AutoPropertyObject
from logHandler import log

from . import configuracion, memoria, sonidos
from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


class _Pulso(wx.Timer):
	def __init__(self, funcion):
		super().__init__()
		self._funcion = funcion

	def Notify(self):
		try:
			self._funcion()
		except Exception:
			log.error("XeTranslate: error en la vigilancia", exc_info=True)


def _appActual() -> str:
	try:
		return api.getFocusObject().appModule.appName
	except Exception:
		return ""


# ====================================================================== cola de traducciones
class ColaTraduccion:
	"""Traduce por orden los textos que llegan solos. Si se acumulan, descarta los más antiguos."""

	MAXIMO = 12

	def __init__(self, plugin, alLlegar):
		self.plugin = plugin
		self.alLlegar = alLlegar  # alLlegar(original, traducción, destino)
		self._cola: collections.deque = collections.deque(maxlen=self.MAXIMO)
		self._enCurso = False
		self._viva = True

	def anadir(self, texto: str) -> None:
		self._cola.append(texto)
		self._siguiente()

	def cerrar(self) -> None:
		self._viva = False
		self._cola.clear()

	def _siguiente(self) -> None:
		if self._enCurso or not self._cola or not self._viva:
			return
		texto = self._cola.popleft()
		from .ordenes import idiomasPara
		origen, destino = idiomasPara(self.plugin, texto)
		self._enCurso = True

		def terminado(resultado, error):
			self._enCurso = False
			if self._viva:
				if resultado:
					try:
						self.alLlegar(texto, resultado, destino)
					except Exception:
						log.error("XeTranslate: error al decir un texto vigilado", exc_info=True)
				self._siguiente()

		try:
			self.plugin.interceptor.traducirTextoAsync(texto, origen, destino, terminado, aviso=False)
		except Exception:
			self._enCurso = False
			raise


# ====================================================================== portapapeles
# Formatos con los que una aplicación pide que no se vigile lo copiado (contraseñas).
_FORMATOS_PRIVADOS = ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore")


def _portapapelesPrivado() -> bool:
	u = ctypes.windll.user32
	return any(u.IsClipboardFormatAvailable(u.RegisterClipboardFormatW(f)) for f in _FORMATOS_PRIVADOS)


class VigilantePortapapeles:
	INTERVALO_MS = 300
	MAX_TEXTO = 20_000

	def __init__(self, plugin, app: str = ""):
		self.plugin = plugin
		self.app = app  # vacío: todas
		self._ignorarHasta = 0.0
		self._ultimo = ""
		self._secuencia = self._numero()
		self._cola = ColaTraduccion(plugin, self._decir)
		self._pulso = _Pulso(self.mirar)

	@staticmethod
	def _numero() -> int:
		return ctypes.windll.user32.GetClipboardSequenceNumber()

	def iniciar(self) -> None:
		self._pulso.Start(self.INTERVALO_MS)

	def detener(self) -> None:
		self._pulso.Stop()
		self._cola.cerrar()

	def ignorar(self, segundos: float) -> None:
		"""El propio complemento va a usar el portapapeles."""
		self._ignorarHasta = time.monotonic() + segundos

	def mirar(self) -> None:
		n = self._numero()
		if n == self._secuencia:
			return
		self._secuencia = n
		if time.monotonic() < self._ignorarHasta:
			return
		app = _appActual()
		if app == "nvda" or (self.app and app != self.app) or _portapapelesPrivado():
			return
		try:
			texto = api.getClipData()
		except Exception:
			return  # otra aplicación lo tiene abierto, o no hay texto
		texto = texto.strip()
		# Algunos programas escriben dos veces el mismo texto al copiar.
		if not texto or len(texto) > self.MAX_TEXTO or texto == self._ultimo or texto == self.plugin.interceptor.ultimaTraduccion:
			return
		self._ultimo = texto
		if any(c.isalpha() for c in texto):
			self._cola.anadir(texto)

	def _decir(self, original: str, traduccion: str, destino: str) -> None:
		if memoria.normalizar(original) == memoria.normalizar(traduccion):
			return  # ya estaba en su idioma
		self.plugin.interceptor.ultimoOriginal, self.plugin.interceptor.ultimaTraduccion = original, traduccion
		self.plugin.interceptor.decirTraduccion(traduccion, destino)


# ====================================================================== texto que crece
_FIN_FRASE = re.compile(r"[.!?…。！？؟।]+[\"'»”’)\]]*(?=\s|$)|[。！？]")
_FIN_LINEA = re.compile(r"\n")


def _palabras(texto: str) -> list:
	return [(m.group().casefold().strip(".,;:!?…¡¿\"'«»“”()-"), m.start(), m.end()) for m in re.finditer(r"\S+", texto)]


class FlujoTexto:
	"""Convierte lecturas sucesivas de un texto que crece, se desplaza o se corrige en frases nuevas."""

	COLA = 40  # palabras ya entregadas que se recuerdan para reconocerlas en la lectura siguiente

	def __init__(self, espera: float, porLineas: bool = False):
		self.espera = espera
		# En un chat o un registro cada línea es un mensaje; en un subtítulo, la frase sigue en la línea siguiente.
		self._fin = _FIN_LINEA if porLineas else _FIN_FRASE
		self._vacias = 0
		self._entregadas: list = []
		self._anterior = ""
		self._pendiente = ""
		self._desde = 0.0

	def _nuevo(self, texto: str) -> str:
		"""Parte del texto que todavía no se ha entregado."""
		if not self._entregadas:
			return texto
		pals = _palabras(texto)
		actuales = [p[0] for p in pals]
		ult = self._entregadas
		# Mayor final de lo entregado que aparece en el texto: lo nuevo es lo que va detrás.
		for n in range(min(len(ult), len(actuales)), 0, -1):
			final = ult[-n:]
			if n < 3 and n < len(ult) and n < len(actuales):
				continue  # una o dos palabras sueltas («de la») coinciden por casualidad
			for i in range(len(actuales) - n, -1, -1):
				if actuales[i:i + n] == final:
					return texto[pals[i + n - 1][2]:]
		# Lo entregado se corrigió después: se busca el trozo común más avanzado.
		for n in range(min(6, len(ult), len(actuales)), 3, -1):
			for salto in range(1, min(6, len(ult) - n) + 1):
				trozo = ult[-n - salto: -salto]
				for i in range(len(actuales) - n, -1, -1):
					if actuales[i:i + n] == trozo:
						j = min(len(pals), i + n + salto) - 1
						return texto[pals[j][2]:]
		return texto

	def _entregar(self, trozo: str) -> str:
		self._entregadas = (self._entregadas + [p[0] for p in _palabras(trozo)])[-self.COLA:]
		return " ".join(trozo.split())

	def leer(self, texto: str, ahora: float) -> list:
		"""Frases listas para traducir después de una lectura."""
		texto = (texto or "").strip()
		listas = []
		if not texto:
			# El subtítulo ha desaparecido: lo que faltaba por decir ya está completo.
			if self._pendiente.strip():
				listas.append(self._entregar(self._pendiente))
			self._pendiente = self._anterior = ""
			self._vacias += 1
			if self._vacias >= 2:
				# De verdad no hay subtítulo (no es un parpadeo): si vuelve el mismo texto, se ha dicho otra vez.
				self._entregadas = []
			return listas
		self._vacias = 0
		if texto != self._anterior:
			nuevo = self._nuevo(texto)
			if self._pendiente.strip():
				a, b = [p[0] for p in _palabras(self._pendiente)], [p[0] for p in _palabras(nuevo)]
				comunes = sum(1 for x, y in zip(a, b) if x == y)
				if comunes * 2 < min(len(a), len(b)) or not b:
					# Otro subtítulo ha sustituido al anterior antes de que se dijera.
					listas.append(self._entregar(self._pendiente))
					nuevo = self._nuevo(texto)
			self._anterior = texto
			self._pendiente = nuevo
			self._desde = ahora
		if not self._pendiente.strip():
			return listas
		if ahora - self._desde >= self.espera:
			listas.append(self._entregar(self._pendiente))
			self._pendiente = ""
			return listas
		# Frases ya terminadas, aunque después siga hablando.
		fin = 0
		for m in self._fin.finditer(self._pendiente):
			if m.end() < len(self._pendiente.rstrip()):
				fin = m.end()
		if fin and self._pendiente[:fin].strip():
			listas.append(self._entregar(self._pendiente[:fin]))
			self._pendiente = self._pendiente[fin:]
		return listas


# ====================================================================== fuentes de subtítulos
# Clases del contenedor de subtítulos de los reproductores web más usados.
CLASES_WEB = (
	"ytp-caption-window-container",  # YouTube
	"player-timedtext",  # Netflix
	"atvwebplayersdk-captions-text",  # Prime Video
	"vp-captions",  # Vimeo
	"dss-subtitle-renderer-cue", "hive-subtitle-renderer-cue",  # Disney+
	"vjs-text-track-display",  # video.js
	"jw-captions", "jw-text-track-container",  # JW Player
	"shaka-text-container", "plyr__captions", "bmpui-ui-subtitle-overlay", "theo-text-track-display",
	"mejs__captions-layer", "fp-captions", "html5-captions-text",
)


def leerWeb() -> str | None:
	"""Subtítulo visible en la página actual, "" si el reproductor no muestra ninguno o None si no hay reproductor."""
	arbol = getattr(api.getFocusObject(), "treeInterceptor", None)
	if not arbol or not hasattr(arbol, "_iterNodesByAttribs") or not getattr(arbol, "isReady", False):
		return None
	from virtualBuffers import VBufStorage_findMatch_word
	criterio = [VBufStorage_findMatch_word(c) for c in CLASES_WEB]
	partes: list = []
	fin = -1
	encontrado = False
	for n, nodo in enumerate(arbol._iterNodesByAttribs({"IAccessible2::attribute_class": criterio})):
		encontrado = True
		info = nodo.textInfo
		if info._endOffset <= fin:
			continue  # dentro de uno ya leído
		fin = info._endOffset
		t = " ".join((info.text or "").split())
		if t:
			partes.append(t)
		if n > 20:
			break
	return "\n".join(partes) if encontrado else None


CLASE_DIRECTOS = "LiveCaptionsDesktopWindow"
ID_TEXTO_DIRECTOS = "CaptionsTextBlock"


def ventanaDirectos() -> int:
	return ctypes.windll.user32.FindWindowW(CLASE_DIRECTOS, None)


class LectorDirectos(threading.Thread):
	"""Lee la ventana «Subtítulos en directo» de Windows en un hilo propio: es otra aplicación y, si se
	bloquea, NVDA no debe esperarla."""

	def __init__(self, intervalo: float):
		super().__init__(name="XeTranslate-subtitulos", daemon=True)
		self._intervalo = intervalo
		self._parar = threading.Event()
		self.texto: str | None = None

	def detener(self) -> None:
		self._parar.set()

	def run(self) -> None:
		ole32 = ctypes.windll.ole32
		ole32.CoInitializeEx(None, 0)  # multihilo, como el de NVDA
		try:
			self._leer()
		except Exception:
			log.error("XeTranslate: no se pudieron leer los subtítulos en directo", exc_info=True)
			self.texto = None
		finally:
			ole32.CoUninitialize()

	def _leer(self) -> None:
		import comtypes.client
		import UIAHandler
		cliente = comtypes.client.CreateObject(UIAHandler.UIA.CUIAutomation._reg_clsid_, interface=UIAHandler.UIA.IUIAutomation)
		condicion = cliente.createPropertyCondition(UIAHandler.UIA.UIA_AutomationIdPropertyId, ID_TEXTO_DIRECTOS)
		elemento, ventana = None, 0
		while not self._parar.wait(self._intervalo):
			try:
				hwnd = ventanaDirectos()
				if not hwnd:
					elemento, ventana, self.texto = None, 0, None
					continue
				if elemento is None or hwnd != ventana:
					ventana = hwnd
					elemento = cliente.ElementFromHandle(hwnd).FindFirst(UIAHandler.UIA.TreeScope_Descendants, condicion)
					if not elemento:  # puntero COM nulo: aún no ha transcrito nada
						elemento = None
						self.texto = ""
						continue
				# La ventana guarda todo lo dicho: con el final basta.
				self.texto = (elemento.CurrentName or "")[-1500:]
			except Exception:
				elemento = None
				self.texto = ""


# ====================================================================== vigilante de subtítulos
class VigilanteSubtitulos:
	"""Traduce los subtítulos según aparecen. Con objeto, vigila ese objeto en lugar de los subtítulos."""

	FALLOS_MAX = 20

	def __init__(self, plugin, objeto=None):
		c = configuracion.conf()
		self.plugin = plugin
		self.objeto = objeto
		self.fuente = c["subtitulosFuente"]
		self.intervalo = int(c["subtitulosIntervalo"])
		self._flujos = {k: FlujoTexto(int(c["subtitulosEspera"]) / 1000.0, k == "objeto") for k in ("web", "directos", "objeto")}
		self._cola = ColaTraduccion(plugin, self._decir)
		self._pulso = _Pulso(self.mirar)
		self._directos = None
		self._fallos = 0
		self._primera = objeto is not None
		self._webHasta = 0.0

	def iniciar(self) -> None:
		if self.objeto is None and self.fuente in ("auto", "directos"):
			self._directos = LectorDirectos(self.intervalo / 1000.0)
			self._directos.start()
		self._pulso.Start(self.intervalo)

	def detener(self) -> None:
		self._pulso.Stop()
		self._cola.cerrar()
		if self._directos:
			self._directos.detener()

	def _texto(self) -> tuple:
		"""(fuente, texto) de esta lectura; texto None si no hay nada que leer."""
		if self.objeto is not None:
			from .ordenes import contenidoDeObjeto
			return "objeto", contenidoDeObjeto(self.objeto, 1500)
		if self.fuente in ("auto", "web"):
			t = leerWeb()
			ahora = time.monotonic()
			if t:
				self._webHasta = ahora + 10
			# Con las dos fuentes a la vez se diría todo dos veces: manda el reproductor si muestra subtítulos.
			if self.fuente == "web" or t or ahora < self._webHasta:
				return "web", t or ""
		return "directos", self._directos.texto if self._directos else None

	def mirar(self) -> None:
		if self.plugin.pantallaBloqueada():
			return
		# NVDA guarda las propiedades de los objetos hasta su siguiente ciclo, y este reloj puede dispararse sin que
		# haya habido ninguno: sin esto se leería siempre el mismo texto.
		AutoPropertyObject.invalidateCaches()
		try:
			fuente, texto = self._texto()
			self._fallos = 0
		except Exception:
			self._fallos += 1
			log.debugWarning("XeTranslate: no se pudo leer el texto vigilado", exc_info=True)
			if self._fallos >= self.FALLOS_MAX:
				self.plugin.detenerSubtitulos()
				# Translators: Announced when the watched object or player no longer exists.
				self.plugin.interceptor.anunciar(_("Lo que se vigilaba ha desaparecido. Vigilancia terminada."))
			return
		if texto is None:
			return
		flujo = self._flujos[fuente]
		if self._primera:
			# De un objeto elegido solo interesa lo que aparezca a partir de ahora.
			self._primera = False
			flujo._entregar(texto)
			flujo._anterior = texto.strip()
			return
		for frase in flujo.leer(texto, time.monotonic()):
			if any(c.isalpha() for c in frase):
				self._cola.anadir(frase)

	def _decir(self, original: str, traduccion: str, destino: str) -> None:
		c = configuracion.conf()
		igual = memoria.normalizar(original) == memoria.normalizar(traduccion)
		if igual and not c["subtitulosPropios"]:
			return
		self.plugin.interceptor.ultimoOriginal, self.plugin.interceptor.ultimaTraduccion = original, traduccion
		salida = c["subtitulosSalida"]
		self.plugin.interceptor.decirTraduccion(traduccion, destino, voz=salida != "braille", enBraille=salida != "voz")


# ====================================================================== órdenes
def alternarPortapapeles(plugin) -> None:
	if plugin.vigilantePortapapeles:
		plugin.vigilantePortapapeles.detener()
		plugin.vigilantePortapapeles = None
		sonidos.reproducir("desactivar")
		# Translators: Announced when clipboard watching is turned off.
		plugin.interceptor.anunciar(_("Vigilancia del portapapeles desactivada"))
		return
	if not plugin.nucleo.xt:
		plugin.interceptor.anunciar(plugin.nucleo.error or _("El núcleo de traducción no está disponible."))
		return
	app = _appActual() if configuracion.conf()["portapapelesAmbito"] == "aplicacion" else ""
	plugin.vigilantePortapapeles = VigilantePortapapeles(plugin, app)
	plugin.vigilantePortapapeles.iniciar()
	sonidos.reproducir("activar")
	if app:
		# Translators: Announced when clipboard watching is turned on for one application.
		plugin.interceptor.anunciar(_("Se traducirá lo que copie en {a}").format(a=app))
	else:
		plugin.interceptor.anunciar(_("Se traducirá lo que copie en cualquier aplicación"))


def alternarSubtitulos(plugin) -> None:
	if plugin.vigilanteSubtitulos:
		plugin.detenerSubtitulos()
		sonidos.reproducir("desactivar")
		# Translators: Announced when subtitle translation is turned off.
		plugin.interceptor.anunciar(_("Traducción de subtítulos desactivada"))
		return
	if not plugin.nucleo.xt:
		plugin.interceptor.anunciar(plugin.nucleo.error or _("El núcleo de traducción no está disponible."))
		return
	fuente = configuracion.conf()["subtitulosFuente"]
	plugin.vigilanteSubtitulos = VigilanteSubtitulos(plugin)
	plugin.vigilanteSubtitulos.iniciar()
	sonidos.reproducir("activar")
	mensaje = _("Traducción de subtítulos activada")
	try:
		web = leerWeb() is not None if fuente != "directos" else False
	except Exception:
		web = False
	directos = bool(ventanaDirectos()) if fuente != "web" else False
	if not web and not directos:
		mensaje += ". " + {
			"web": _("Active los subtítulos en el reproductor de la página."),
			"directos": _("Abra los subtítulos en directo de Windows con Windows+Control+L."),
		}.get(fuente, _("Active los subtítulos en el reproductor de la página o abra los subtítulos en directo de Windows con Windows+Control+L."))
	plugin.interceptor.anunciar(mensaje)


def alternarObjeto(plugin) -> None:
	if plugin.vigilanteSubtitulos and plugin.vigilanteSubtitulos.objeto is not None:
		plugin.detenerSubtitulos()
		sonidos.reproducir("desactivar")
		plugin.interceptor.anunciar(_("Vigilancia del objeto desactivada"))
		return
	if not plugin.nucleo.xt:
		plugin.interceptor.anunciar(plugin.nucleo.error or _("El núcleo de traducción no está disponible."))
		return
	obj = api.getNavigatorObject()
	if obj is None or controlTypes.State.PROTECTED in obj.states:
		plugin.interceptor.anunciar(_("Este objeto no se puede vigilar."))
		return
	plugin.detenerSubtitulos()
	plugin.vigilanteSubtitulos = VigilanteSubtitulos(plugin, obj)
	plugin.vigilanteSubtitulos.iniciar()
	sonidos.reproducir("activar")
	# Translators: Announced when the navigator object starts being watched.
	plugin.interceptor.anunciar(_("Se traducirá el texto nuevo que aparezca en este objeto"))
