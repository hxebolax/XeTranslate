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

import addonHandler
import api
import braille
import controlTypes
import speech
import wx
from logHandler import log
from speech.commands import CharacterModeCommand, LangChangeCommand
from speech.priorities import Spri

from . import configuracion
from .xetranslate import JOB_DONE, PRIO_NORMAL, TF_KEEP_TARGET, TF_MIXED, XeTranslateError

addonHandler.initTranslation()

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


class Interceptor:
	"""Filtro de voz con cola ordenada de traducciones aplazadas."""

	INTERVALO_MS = 12

	def __init__(self, plugin):
		self.plugin = plugin
		self._instalado = False
		self._reentrada = 0
		self._generacion = 0
		self._pendientes: collections.deque = collections.deque()
		self._cache: collections.OrderedDict = collections.OrderedDict()
		self._vocabulario = _vocabularioNVDA()
		self._temporizador: Optional[wx.Timer] = None
		self.ultimoOriginal = ""
		self.ultimaTraduccion = ""
		self.ultimoAviso = ""
		self._codigoSpeak = getattr(getattr(speech, "speech", speech), "speak").__code__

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

	def limpiarCache(self) -> None:
		self._cache.clear()

	# ------------------------------------------------------------ voz propia
	def anunciar(self, mensaje: str, interrumpir: bool = False) -> None:
		"""Pronuncia un mensaje del complemento sin traducirlo (y lo muestra en braille)."""
		try:
			braille.handler.message(mensaje)
		except Exception:
			pass
		self._hablarSinFiltro([mensaje], None, Spri.NOW if interrumpir else Spri.NORMAL)

	def _hablarSinFiltro(self, secuencia, nivel, prioridad) -> None:
		self._reentrada += 1
		try:
			speech.speak(secuencia, symbolLevel=nivel, priority=prioridad)
		finally:
			self._reentrada -= 1

	# ------------------------------------------------------------ cancelación
	def alCancelar(self) -> None:
		"""La voz se canceló: todo lo pendiente pasa a estar obsoleto."""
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
		if self._reentrada or not self.plugin.posibleTraducir:
			return secuencia
		try:
			return self._filtrar(secuencia)
		except Exception:
			log.error("XeTranslate: error en el filtro de voz; se conserva la voz original", exc_info=True)
			return secuencia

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

	def _traducible(self, texto: str, ctx: Contexto, minimo: int, omitirVocab: bool) -> bool:
		if _contarLetras(texto) < minimo:
			return False
		if omitirVocab and texto.strip().lower() in self._vocabulario:
			return False
		return True

	def _filtrar(self, secuencia):
		ctx = self.plugin.contextoActual()
		if ctx is None:
			return secuencia
		if any(isinstance(x, CharacterModeCommand) for x in secuencia):
			return secuencia  # deletreo: nunca se traduce
		c = configuracion.conf()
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
		claves = [(ctx.origen, ctx.destino, t) for _i, t in indices]
		cacheados = [self._cache.get(k) for k in claves]
		if all(v is not None for v in cacheados):
			for k in claves:
				self._cache.move_to_end(k)
			return self._reconstruir(secuencia, indices, cacheados, ctx)
		nucleo = self.plugin.nucleo
		if not nucleo.xt:
			return secuencia
		flags = (TF_KEEP_TARGET if c["conservarDestino"] else 0) | (TF_MIXED if c["mezclaIdiomas"] else 0)
		try:
			trabajo = nucleo.xt.translate_async(
				[t for _i, t in indices], ctx.origen, ctx.destino, flags, PRIO_NORMAL, self._generacion,
			)
		except XeTranslateError:
			log.debugWarning("XeTranslate: no se pudo encolar la traducción", exc_info=True)
			return secuencia
		prioridad, nivel = self._parametrosLlamada()
		espera = int(c["esperaSincrona"])
		if espera > 0 and not self._pendientes:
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
		self._pendientes.append(Pendiente(trabajo, list(secuencia), indices, prioridad, nivel, self._generacion, ctx))
		self._asegurarTemporizador()
		return []

	def _recoger(self, trabajo, claves) -> Optional[list]:
		"""Textos traducidos de un trabajo terminado, o None si falló."""
		try:
			res = trabajo.result()
		except XeTranslateError:
			return None
		items = res.get("items", [])
		if len(items) != len(claves):
			return None
		textos = []
		for k, it in zip(claves, items):
			t = it.get("text", "")
			textos.append(t if t else k[2])
			self._cache[k] = textos[-1]
			for w in it.get("warnings", []):
				self.ultimoAviso = w.get("message", "")
		while len(self._cache) > 3000:
			self._cache.popitem(last=False)
		return textos

	def _reconstruir(self, secuencia, indices, traducidos, ctx: Contexto):
		nueva = list(secuencia)
		for (i, _orig), trad in zip(indices, traducidos):
			nueva[i] = trad
		self.ultimaTraduccion = " ".join(traducidos)
		c = configuracion.conf()
		if c["cambiarIdiomaVoz"]:
			# La voz cambia al idioma destino; los cambios de idioma del original ya no aplican.
			nueva = [x for x in nueva if not isinstance(x, LangChangeCommand)]
			nueva.insert(0, LangChangeCommand(ctx.destino.replace("-", "_")))
		if c["brailleTraducido"]:
			try:
				braille.handler.message(self.ultimaTraduccion)
			except Exception:
				pass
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
				claves = [(p.contexto.origen, p.contexto.destino, t) for _i, t in p.indices]
				traducidos = self._recoger(p.trabajo, claves) if estado == JOB_DONE else None
				self._soltar(p)
				if traducidos is None:
					self._hablarSinFiltro(p.original, p.nivelSimbolos, p.prioridad)
				else:
					self._hablarSinFiltro(self._reconstruir(p.original, p.indices, traducidos, p.contexto), p.nivelSimbolos, p.prioridad)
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
	def _aviso(self, empezar: bool, clave, desde: float | None = None) -> None:
		"""Aviso sonoro de «traduciendo» (sonidos.AvisoTraduciendo del complemento)."""
		aviso = getattr(self.plugin, "aviso", None)
		if aviso is None:
			return
		try:
			if empezar:
				aviso.empezar(clave, desde)
			else:
				aviso.terminar(clave)
		except Exception:
			log.debugWarning("XeTranslate: error en el aviso sonoro", exc_info=True)

	def traducirTextoAsync(self, texto: str, origen: str, destino: str, alTerminar, conservar: bool = True) -> None:
		"""Traduce un texto arbitrario (selección, portapapeles, escribir traducido) y llama a
		alTerminar(texto, error) en el hilo principal.

		conservar=True deja sin traducir lo que ya está en el idioma destino (avisándolo); el
		diálogo de escribir y «Volver a traducir» lo desactivan porque la petición es explícita."""
		nucleo = self.plugin.nucleo
		if not nucleo.xt:
			alTerminar(None, nucleo.error or _("El núcleo de traducción no está disponible."))
			return
		try:
			trabajo = nucleo.xt.translate_async([texto], origen, destino, (TF_KEEP_TARGET if conservar else 0) | TF_MIXED, 2, -1)
		except XeTranslateError as e:
			alTerminar(None, str(e))
			return
		inicio = time.monotonic()
		clave = ("texto", trabajo.id)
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
					alTerminar(item.get("text", ""), avisos if item.get("status") == "kept" else "")
				else:
					if estado < JOB_DONE:
						trabajo.cancel()
					alTerminar(None, _("No se pudo completar la traducción."))
			except XeTranslateError as e:
				alTerminar(None, str(e))
			except Exception:
				log.error("XeTranslate: error al traducir un texto", exc_info=True)
				alTerminar(None, _("No se pudo completar la traducción."))
			# Solo se libera al terminar: liberarlo en cada consulta hacía que la siguiente
			# fallara con «Trabajo desconocido o ya liberado».
			self._aviso(False, clave)
			trabajo.release()

		wx.CallLater(50, comprobar)


class _Temporizador(wx.Timer):
	"""Temporizador del hilo principal que solo funciona mientras hay traducciones pendientes."""

	def __init__(self, funcion):
		super().__init__()
		self._funcion = funcion

	def Notify(self):
		self._funcion()
