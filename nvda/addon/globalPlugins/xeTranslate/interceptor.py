# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Traducción simultánea de la voz de NVDA mediante el punto de extensión filter_speechSequence.

Estrategia (no bloquea el hilo principal):
  1. El filtro recibe la secuencia. Si todo está en la caché, la devuelve traducida al momento.
  2. Si no, encola un trabajo asíncrono en la DLL, devuelve una secuencia vacía (la voz original
     queda aplazada) y guarda la secuencia completa con todos sus comandos (índices, callbacks
     de lectura continua, cambios de tono, pausas...), su prioridad y su nivel de símbolos.
  3. Un temporizador del hilo principal recoge los resultados EN ORDEN DE LLEGADA y los
     pronuncia con speech.speak, marcando la reentrada para no volver a traducirlos.
  4. Cualquier cancelación de la voz (Control, cambio de foco...) invalida lo pendiente:
     las respuestas obsoletas se descartan y nunca reaparecen.
  5. Si hay error o vence el plazo, se pronuncia la secuencia original una sola vez, y solo si
     sigue vigente.
Las secuencias de deletreo (CharacterModeCommand) y las de NVDA en su propio idioma pasan intactas.
"""

from __future__ import annotations

import collections
import sys
import time
from dataclasses import dataclass, field
from typing import Optional

import api
import braille
import controlTypes
import speech
import wx
from logHandler import log
from speech.commands import CharacterModeCommand, LangChangeCommand
from speech.priorities import Spri

from . import configuracion, memoria, sonidos
from .historial import CacheApps, Historial
from .xetranslate import JOB_DONE, PRIO_NORMAL, TF_KEEP_TARGET, TF_MIXED, XeTranslateError

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

try:
	from speech.extensions import filter_speechSequence, pre_speechCanceled
except ImportError:  # compatibilidad defensiva
	filter_speechSequence = speech.filter_speechSequence
	pre_speechCanceled = speech.speech.pre_speechCanceled


@dataclass
class Contexto:
	app: str
	origen: str
	destino: str


@dataclass
class Pendiente:
	trabajo: object
	original: list
	indices: list
	prioridad: object
	nivelSimbolos: object
	generacion: int
	contexto: Contexto
	inicio: float = field(default_factory=time.monotonic)


def _contarLetras(texto: str) -> int:
	return sum(1 for c in texto if c.isalpha())


def _vocabularioNVDA() -> set:
	"""Roles, estados y negaciones que NVDA ya pronuncia en su idioma (no se vuelven a traducir)."""
	palabras = set()
	try:
		for rol in controlTypes.Role:
			palabras.add(rol.displayString.strip().lower())
		for estado in controlTypes.State:
			palabras.add(estado.displayString.strip().lower())
			try:
				palabras.add(estado.negativeDisplayString.strip().lower())
			except Exception:
				pass
	except Exception:
		log.debugWarning("XeTranslate: no se pudo obtener el vocabulario de NVDA", exc_info=True)
	palabras.discard("")
	return palabras


def _vozSilenciada() -> bool:
	"""Voz de NVDA desactivada o en pitidos: speech.speak no dirá nada, así que no se traduce.
	(NVDA aplica filter_speechSequence antes de mirar el modo de voz.)"""
	try:
		return speech.getState().speechMode in (speech.SpeechMode.off, speech.SpeechMode.beeps)
	except Exception:
		return False


def _modoAPeticion() -> bool:
	try:
		return speech.getState().speechMode == speech.SpeechMode.onDemand
	except Exception:
		return False


def _hablaAPeticion() -> bool:
	"""En modo de voz «a petición», la misma condición que usa speech.speak de NVDA para hablar:
	una orden marcada con speakOnDemand, la ayuda de entrada o una lectura continua iniciada por una orden."""
	try:
		import inputCore
		from scriptHandler import getCurrentScript
		from speech.sayAll import SayAllHandler
		s = getCurrentScript()
		return bool((s and getattr(s, "speakOnDemand", False)) or inputCore.manager.isInputHelpActive
			or (SayAllHandler.isRunning() and SayAllHandler.startedFromScript))
	except Exception:
		return True


# Espera máxima, en modo «a petición», a que llegue una traducción: allí no se puede aplazar la voz,
# porque al reinyectarla desde el temporizador ya no hay ninguna orden en curso y NVDA la descartaría.
ESPERA_A_PETICION_MS = 1500


class Interceptor:
	"""Filtro de voz con cola ordenada de traducciones aplazadas."""

	INTERVALO_MS = 12

	def __init__(self, plugin):
		self.plugin = plugin
		self._instalado = False
		self._reentrada = 0
		self._generacion = 0
		self._pendientes: collections.deque = collections.deque()
		self._cache = CacheApps()
		self.historial = Historial()
		self._vocabulario = _vocabularioNVDA()
		self._temporizador: Optional[wx.Timer] = None
		self.ultimoOriginal = ""
		self.ultimaTraduccion = ""
		self.ultimoAviso = ""
		self.ultimoItem = None
		self._dudosa = False
		self.correcciones = memoria.Correcciones()
		self._dicho: list = []  # lo último que dijo NVDA (solo en memoria), para traducirlo a petición
		self._horaDicho = 0.0
		self._horaBraille = 0.0
		self._codigoSpeak = getattr(getattr(speech, "speech", speech), "speak").__code__
		try:
			self._codigoMensaje = getattr(speech, "speech", speech).speakMessage.__code__
		except AttributeError:
			self._codigoMensaje = None

	# ------------------------------------------------------------ instalación
	def instalar(self) -> None:
		if self._instalado:
			return
		filter_speechSequence.register(self.filtrar)
		pre_speechCanceled.register(self.alCancelar)
		self._instalado = True

	def desinstalar(self) -> None:
		if not self._instalado:
			return
		try:
			filter_speechSequence.unregister(self.filtrar)
			pre_speechCanceled.unregister(self.alCancelar)
		except Exception:
			log.debugWarning("XeTranslate: error al quitar el filtro de voz", exc_info=True)
		self._instalado = False
		self.descartarTodo()
		if self._temporizador:
			self._temporizador.Stop()

	def limpiarCache(self, borrarDisco: bool = False) -> None:
		"""Vacía la caché. borrarDisco también borra la copia guardada (modelos o glosario cambiados)."""
		self._cache.vaciar(borrarDisco)

	def guardarCache(self) -> None:
		self._cache.guardar()

	def recordadas(self) -> list:
		return self._cache.recordadas()

	# ------------------------------------------------------------ voz propia
	def anunciar(self, mensaje: str, interrumpir: bool = False) -> None:
		"""Pronuncia un mensaje del complemento sin traducirlo (y lo muestra en braille)."""
		try:
			braille.handler.message(mensaje)
		except Exception:
			pass
		self._hablarSinFiltro([mensaje], None, Spri.NOW if interrumpir else Spri.NORMAL)

	def decirTraduccion(self, texto: str, destino: str, voz: bool = True, enBraille: bool = True) -> None:
		"""Dice una traducción pedida, con la voz de su idioma si está activado el cambio de voz, y la muestra en braille."""
		if enBraille:
			self.mostrarBraille(texto)
		if voz:
			secuencia = [texto]
			if configuracion.conf()["cambiarIdiomaVoz"] and destino:
				secuencia.insert(0, LangChangeCommand(destino.replace("-", "_")))
			self._hablarSinFiltro(secuencia, None, Spri.NORMAL)

	def _hablarSinFiltro(self, secuencia, nivel, prioridad) -> None:
		self._reentrada += 1
		try:
			speech.speak(secuencia, symbolLevel=nivel, priority=prioridad)
		finally:
			self._reentrada -= 1

	def mostrarBraille(self, texto: str, persistente: bool | None = None) -> None:
		"""Muestra una traducción en la línea braille.

		Usa el mensaje de NVDA (braille.handler.message). Si se pide persistente, se detiene el temporizador que
		lo quita: queda como con «Mostrar mensajes: indefinidamente», hasta que una pulsación del usuario haga que
		NVDA escriba otra cosa (cambio de foco, movimiento del cursor...). NVDA dice un objeto en varias partes
		(título del diálogo, control...): las que llegan seguidas se juntan para no perder la primera."""
		if persistente is None:
			persistente = bool(configuracion.conf()["braillePersistente"])
		try:
			h = braille.handler
			ahora = time.monotonic()
			if persistente:
				previo = getattr(self, "_textoBraille", "")
				if (previo and ahora - self._horaBraille < 0.6 and len(previo) < 1000
						and getattr(h, "buffer", None) is getattr(h, "messageBuffer", 0) and texto not in previo):
					texto = previo + " " + texto
			h.message(texto)
			self._textoBraille = texto
			self._horaBraille = ahora
			if persistente and getattr(h, "buffer", None) is getattr(h, "messageBuffer", 0):
				temporizador = getattr(h, "_messageCallLater", None)
				if temporizador:
					temporizador.Stop()
					h._messageCallLater = None
		except Exception:
			log.debugWarning("XeTranslate: no se pudo mostrar la traducción en braille", exc_info=True)

	# ------------------------------------------------------------ cancelación
	def alCancelar(self) -> None:
		"""La voz se canceló: todo lo pendiente pasa a estar obsoleto."""
		self._textoBraille = ""  # lo siguiente ya es de otro sitio: no se junta con lo anterior en braille
		if self._pendientes:
			self.descartarTodo()

	def descartarTodo(self) -> None:
		self._generacion += 1
		nucleo = self.plugin.nucleo
		while self._pendientes:
			p = self._pendientes.popleft()
			try:
				p.trabajo.cancel()
				p.trabajo.release()
			except Exception:
				pass
		if nucleo.xt:
			try:
				nucleo.xt.cancel_group(self._generacion - 1)
			except XeTranslateError:
				pass

	# ------------------------------------------------------------ filtro
	def filtrar(self, secuencia):
		"""Punto de extensión: debe volver de inmediato y no lanzar nunca."""
		if self._reentrada:
			return secuencia
		self._recordarDicho(secuencia)
		if not self.plugin.posibleTraducir:
			return secuencia
		try:
			return self._filtrar(secuencia)
		except Exception:
			log.error("XeTranslate: error en el filtro de voz; se conserva la voz original", exc_info=True)
			return secuencia

	def _recordarDicho(self, secuencia) -> None:
		"""Guarda lo último que dice NVDA, solo en memoria, para la orden «traducir lo último que dijo NVDA».

		No guarda deletreos, letras sueltas ni nada de un campo protegido (contraseñas)."""
		try:
			if any(isinstance(x, CharacterModeCommand) for x in secuencia):
				return
			texto = " ".join(x.strip() for x in secuencia if isinstance(x, str) and x.strip())
			if _contarLetras(texto) < 2:
				return
			foco = api.getFocusObject()
			if foco and (foco.role == getattr(controlTypes.Role, "PASSWORDEDIT", None)
					or getattr(controlTypes.State, "PROTECTED", None) in foco.states):
				return
			ahora = time.monotonic()
			# Un mismo cambio de foco llega en varias llamadas seguidas: se juntan.
			if ahora - self._horaDicho > 0.35 or sum(map(len, self._dicho)) > 1500:
				self._dicho = []
			self._dicho.append(texto)
			self._horaDicho = ahora
		except Exception:
			log.debugWarning("XeTranslate: no se pudo recordar el último texto hablado", exc_info=True)

	@property
	def ultimoDicho(self) -> str:
		return "\n".join(self._dicho)

	def _parametrosLlamada(self):
		"""Prioridad y nivel de símbolos de la llamada a speech.speak en curso.

		filter_speechSequence solo recibe la secuencia; para reinyectarla igual que llegó se
		leen los argumentos del marco de speech.speak (sin modificar ninguna función de NVDA).
		"""
		f = sys._getframe(2)
		for _i in range(10):
			if f is None:
				break
			if f.f_code is self._codigoSpeak:
				loc = f.f_locals
				return loc.get("priority") or Spri.NORMAL, loc.get("symbolLevel")
			f = f.f_back
		return Spri.NORMAL, None

	def _esMensaje(self) -> bool:
		"""Cierto si la voz en curso viene de ui.message o speech.speakMessage (avisos, notificaciones,
		mensajes de NVDA y de las aplicaciones), no de la navegación por objetos o documentos."""
		if self._codigoMensaje is None:
			return False
		f = sys._getframe(2)
		for _i in range(25):
			if f is None:
				return False
			if f.f_code is self._codigoMensaje:
				return True
			f = f.f_back
		return False

	def _traducible(self, texto: str, ctx: Contexto, minimo: int, omitirVocab: bool) -> bool:
		if _contarLetras(texto) < minimo:
			return False
		if omitirVocab and texto.strip().lower() in self._vocabulario:
			return False
		return True

	def _filtrar(self, secuencia):
		c = configuracion.conf()
		# Con la voz apagada solo se traduce si la traducción se muestra en braille.
		if _vozSilenciada() and not c["brailleTraducido"]:
			return secuencia
		aPeticion = _modoAPeticion()
		if aPeticion and not _hablaAPeticion():
			return secuencia  # NVDA la va a descartar: no se traduce para nada
		ctx = self.plugin.contextoActual()
		if ctx is None:
			return secuencia
		if any(isinstance(x, CharacterModeCommand) for x in secuencia):
			return secuencia  # deletreo: nunca se traduce
		if c["soloMensajes"] and not self._esMensaje():
			return secuencia
		minimo = int(c["longitudMinima"])
		omitirVocab = bool(c["omitirVocabularioNVDA"]) and configuracion.idiomaNVDA() == ctx.destino.split("-")[0].lower()
		indices = [
			(i, x) for i, x in enumerate(secuencia)
			if isinstance(x, str) and x.strip() and self._traducible(x, ctx, minimo, omitirVocab)
		]
		if not indices:
			return secuencia
		texto = " ".join(t for _i, t in indices)
		self.ultimoOriginal = texto
		claves = [(ctx.app, ctx.origen, ctx.destino, t) for _i, t in indices]
		cacheados = [self._conocida(k) for k in claves]
		if all(v is not None for v in cacheados):
			return self._reconstruir(secuencia, indices, cacheados, ctx)
		nucleo = self.plugin.nucleo
		if not nucleo.xt:
			return secuencia
		nucleo.usarGlosarioDe(ctx.app)
		flags = (TF_KEEP_TARGET if c["conservarDestino"] else 0) | (TF_MIXED if c["mezclaIdiomas"] else 0)
		try:
			trabajo = nucleo.xt.translate_async(
				[self._preparar(t) for _i, t in indices], ctx.origen, ctx.destino, flags, PRIO_NORMAL, self._generacion,
			)
		except XeTranslateError:
			log.debugWarning("XeTranslate: no se pudo encolar la traducción", exc_info=True)
			return secuencia
		prioridad, nivel = self._parametrosLlamada()
		espera = int(c["esperaSincrona"])
		if aPeticion:
			espera = max(espera, min(ESPERA_A_PETICION_MS, int(c["tiempoMaximo"])))
		if espera > 0 and (aPeticion or not self._pendientes):
			# Espera breve y acotada (opcional): si llega a tiempo se evita aplazar la voz.
			try:
				if trabajo.wait(espera) >= JOB_DONE:
					traducidos = self._recoger(trabajo, claves)
					trabajo.release()
					if traducidos is not None:
						return self._reconstruir(secuencia, indices, traducidos, ctx)
					return secuencia
			except XeTranslateError:
				trabajo.release()
				return secuencia
			if aPeticion:
				# No llegó a tiempo: se dice el original (aplazarla la dejaría muda).
				try:
					trabajo.cancel()
					trabajo.release()
				except XeTranslateError:
					pass
				return secuencia
		self._pendientes.append(Pendiente(trabajo, list(secuencia), indices, prioridad, nivel, self._generacion, ctx))
		self._asegurarTemporizador()
		return []

	@staticmethod
	def _preparar(texto: str) -> str:
		return memoria.limpiar(texto) if configuracion.conf()["guionesBajos"] else texto

	def _conocida(self, clave):
		"""Traducción ya conocida: corregida por el usuario, de la caché, o de un texto igual salvo los números."""
		app, origen, destino, texto = clave
		v = self.correcciones.buscar(app, origen, destino, texto)
		if v is None:
			v = self._cache.obtener(clave)
		if v is None and configuracion.conf()["patronesNumeros"]:
			p = memoria.clavePatron(texto)
			if p:
				plantilla = self._cache.obtener((app, origen, destino, p[0]))
				if plantilla is not None:
					v = memoria.rellenar(plantilla, p[1])
		return v

	def _guardar(self, clave, traduccion: str) -> None:
		self._cache.poner(clave, traduccion)
		if configuracion.conf()["patronesNumeros"] and traduccion != clave[-1]:
			p = memoria.hacerPlantilla(clave[-1], traduccion, clave[-2])
			if p:
				self._cache.poner(clave[:-1] + (p[0],), p[1])

	def _avisarFaltas(self, item: dict, destino: str) -> None:
		"""Si un tramo quedó sin traducir porque falta el modelo de su idioma, el complemento puede ofrecerlo."""
		avisar = getattr(self.plugin, "faltaIdioma", None)
		if avisar is None:
			return
		for s in item.get("segments", []):
			if s.get("reason") == "sin_modelo" and s.get("src"):
				avisar(s["src"], destino, int(s.get("end", 0)) - int(s.get("start", 0)), float(s.get("confidence", 1) or 0))
				return

	def _recoger(self, trabajo, claves) -> Optional[list]:
		"""Textos traducidos de un trabajo terminado, o None si falló.

		Aplica el filtro de idiomas («nunca traducir» o «traducir solo»): un texto en un idioma
		filtrado se devuelve tal cual. Marca self._dudosa si alguna traducción tiene poca confianza."""
		try:
			res = trabajo.result()
		except XeTranslateError:
			return None
		items = res.get("items", [])
		if len(items) != len(claves):
			return None
		textos = []
		self._dudosa = False
		for k, it in zip(claves, items):
			original = k[-1]
			idioma = (it.get("detected") or {}).get("lang") or k[-3]
			t = it.get("text", "")
			if not t or t == self._preparar(original) or configuracion.filtrarIdioma(idioma):
				t = original
			elif configuracion.esDudosa(it):
				self._dudosa = True
			textos.append(t)
			if t == original:
				self._avisarFaltas(it, k[-2])
			self._guardar(k, t)
			for w in it.get("warnings", []):
				self.ultimoAviso = w.get("message", "")
		return textos

	def _reconstruir(self, secuencia, indices, traducidos, ctx: Contexto):
		nueva = list(secuencia)
		cambiados = []
		for (i, orig), trad in zip(indices, traducidos):
			nueva[i] = trad
			if trad != orig:
				cambiados.append(orig)
		self.ultimaTraduccion = " ".join(traducidos)
		original = " ".join(t for _i, t in indices)
		if self.ultimaTraduccion != original:
			self.historial.anadir(ctx.app, ctx.origen, ctx.destino, original, self.ultimaTraduccion, getattr(self, "_dudosa", False))
		c = configuracion.conf()
		if c["cambiarIdiomaVoz"]:
			# La voz cambia al idioma destino; los cambios de idioma del original ya no aplican.
			nueva = [x for x in nueva if not isinstance(x, LangChangeCommand)]
			nueva.insert(0, LangChangeCommand(ctx.destino.replace("-", "_")))
		if c["modoBilingue"] and cambiados:
			# Modo bilingüe: primero el original (en su idioma, si se conoce) y después la traducción.
			prefijo = []
			if c["cambiarIdiomaVoz"] and ctx.origen and ctx.origen != "auto":
				prefijo.append(LangChangeCommand(ctx.origen.replace("-", "_")))
			nueva = prefijo + [" ".join(cambiados)] + nueva
		if c["brailleTraducido"]:
			self.mostrarBraille(self.ultimaTraduccion)
		return nueva

	# ------------------------------------------------------------ entrega en orden
	def _asegurarTemporizador(self) -> None:
		if self._temporizador is None:
			self._temporizador = _Temporizador(self._procesar)
		if not self._temporizador.IsRunning():
			self._temporizador.Start(self.INTERVALO_MS)

	def _procesar(self) -> None:
		"""Hilo principal: entrega los resultados listos en el orden en que se pidieron."""
		try:
			limite = int(configuracion.conf()["tiempoMaximo"]) / 1000.0
			ahora = time.monotonic()
			while self._pendientes:
				p = self._pendientes[0]
				if p.generacion != self._generacion:
					self._pendientes.popleft()
					self._soltar(p)
					continue
				try:
					estado = p.trabajo.poll()
				except XeTranslateError:
					estado = 4
				if estado < JOB_DONE:
					if ahora - p.inicio > limite:
						# Plazo vencido: se descarta la traducción y se dice el original una vez.
						self._pendientes.popleft()
						self._soltar(p)
						self._hablarSinFiltro(p.original, p.nivelSimbolos, p.prioridad)
						continue
					break  # el primero aún no está: se conserva el orden
				self._pendientes.popleft()
				claves = [(p.contexto.app, p.contexto.origen, p.contexto.destino, t) for _i, t in p.indices]
				traducidos = self._recoger(p.trabajo, claves) if estado == JOB_DONE else None
				self._soltar(p)
				if traducidos is None:
					self._hablarSinFiltro(p.original, p.nivelSimbolos, p.prioridad)
				else:
					self._hablarSinFiltro(self._reconstruir(p.original, p.indices, traducidos, p.contexto), p.nivelSimbolos, p.prioridad)
					if self._dudosa and configuracion.conf()["avisoDudoso"]:
						sonidos.reproducir("dudoso")
		except Exception:
			log.error("XeTranslate: error al entregar traducciones", exc_info=True)
		finally:
			# La voz simultánea no usa el aviso sonoro: solo las traducciones que pide el usuario.
			if not self._pendientes and self._temporizador:
				self._temporizador.Stop()

	@staticmethod
	def _soltar(p: Pendiente) -> None:
		try:
			p.trabajo.release()
		except Exception:
			pass

	# ------------------------------------------------------------ utilidades
	def _aviso(self, empezar: bool, clave, desde: float | None = None, error: bool = False) -> None:
		"""Aviso sonoro de «traduciendo» (sonidos.AvisoTraduciendo del complemento)."""
		aviso = getattr(self.plugin, "aviso", None)
		if aviso is None:
			return
		try:
			if empezar:
				aviso.empezar(clave, desde)
			else:
				aviso.terminar(clave, error) if error else aviso.terminar(clave)
		except Exception:
			log.debugWarning("XeTranslate: error en el aviso sonoro", exc_info=True)

	def traducirListaAsync(self, textos: list, origen: str, destino: str, alTerminar) -> None:
		"""Traduce varios textos en un solo trabajo (página completa) y llama a alTerminar(lista, error)
		en el hilo principal; lista es None si falla. Los textos en un idioma filtrado se conservan."""
		nucleo = self.plugin.nucleo
		if not nucleo.xt:
			alTerminar(None, nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		trabajo = nucleo.xt.translate_async(list(textos), origen, destino, TF_KEEP_TARGET | TF_MIXED, 2, -1)
		inicio = time.monotonic()
		limite = 120 + sum(len(t) for t in textos) / 150
		clave = ("lista", trabajo.id)
		self._aviso(True, clave)

		def comprobar():
			try:
				estado = trabajo.poll()
				if estado < JOB_DONE and time.monotonic() - inicio < limite:
					wx.CallLater(100, comprobar)
					return
				if estado == JOB_DONE:
					items = trabajo.result()["items"]
					resultado = ([
						t if configuracion.filtrarIdioma((it.get("detected") or {}).get("lang", "")) else (it.get("text") or t)
						for t, it in zip(textos, items)], "")
				else:
					if estado < JOB_DONE:
						trabajo.cancel()
					resultado = (None, _("No se pudo completar la traducción."))
			except XeTranslateError as e:
				resultado = (None, str(e))
			except Exception:
				log.error("XeTranslate: error al traducir una lista de textos", exc_info=True)
				resultado = (None, _("No se pudo completar la traducción."))
			self._aviso(False, clave, error=resultado[0] is None)
			trabajo.release()
			alTerminar(*resultado)

		wx.CallLater(100, comprobar)

	def traducirTextoAsync(self, texto: str, origen: str, destino: str, alTerminar, conservar: bool = True, aviso: bool = True) -> None:
		"""Traduce un texto arbitrario (selección, portapapeles, escribir traducido) y llama a
		alTerminar(texto, error) en el hilo principal.

		conservar=True deja sin traducir lo que ya está en el idioma destino (avisándolo); el
		diálogo de escribir y «Volver a traducir» lo desactivan porque la petición es explícita."""
		nucleo = self.plugin.nucleo
		if not nucleo.xt:
			alTerminar(None, nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		app = getattr(self.plugin, "ultimaApp", "")
		corregida = self.correcciones.buscar(app, origen, destino, texto)
		if corregida is not None:
			self.ultimoItem = None

			def entregar():
				self.historial.anadir(_("traducción pedida"), origen, destino, texto, corregida)
				alTerminar(corregida, "")
			wx.CallLater(10, entregar)
			return
		nucleo.usarGlosarioDe(app)
		try:
			trabajo = nucleo.xt.translate_async([self._preparar(texto)], origen, destino, (TF_KEEP_TARGET if conservar else 0) | TF_MIXED, 2, -1)
		except XeTranslateError as e:
			alTerminar(None, str(e))
			return
		inicio = time.monotonic()
		clave = ("texto", trabajo.id)
		if aviso:
			self._aviso(True, clave)

		def comprobar():
			try:
				estado = trabajo.poll()
				# Plazo según la longitud: un portapapeles enorme puede tardar varios minutos.
				if estado < JOB_DONE and time.monotonic() - inicio < 120 + len(texto) / 150:
					wx.CallLater(50, comprobar)
					return
				if estado == JOB_DONE:
					res = trabajo.result()
					item = res["items"][0]
					avisos = "; ".join(w.get("message", "") for w in item.get("warnings", []))
					resultado = (item.get("text", ""), avisos if item.get("status") == "kept" else "")
					self.ultimoItem = item
					if item.get("status") == "kept":
						self._avisarFaltas(item, destino)
						if resultado[0] == self._preparar(texto):
							resultado = (texto, resultado[1])
					if resultado[0] and resultado[0] != texto:
						dudosa = configuracion.esDudosa(item)
						self.historial.anadir(_("traducción pedida"), origen, destino, texto, resultado[0], dudosa)
						if dudosa and configuracion.conf()["avisoDudoso"]:
							sonidos.reproducir("dudoso")
				else:
					if estado < JOB_DONE:
						trabajo.cancel()
					resultado = (None, _("No se pudo completar la traducción."))
			except XeTranslateError as e:
				resultado = (None, str(e))
			except Exception:
				log.error("XeTranslate: error al traducir un texto", exc_info=True)
				resultado = (None, _("No se pudo completar la traducción."))
			# Solo se libera al terminar: liberarlo en cada consulta hacía que la siguiente
			# fallara con «Trabajo desconocido o ya liberado».
			if aviso:
				self._aviso(False, clave, error=not resultado[0])
			trabajo.release()
			alTerminar(*resultado)

		wx.CallLater(50, comprobar)


class _Temporizador(wx.Timer):
	"""Temporizador del hilo principal que solo funciona mientras hay traducciones pendientes."""

	def __init__(self, funcion):
		super().__init__()
		self._funcion = funcion

	def Notify(self):
		self._funcion()
