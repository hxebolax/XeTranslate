# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Traducción de archivos completos en segundo plano, con progreso y cancelación.

No depende de NVDA ni de wx: recibe el cliente de la DLL y dos funciones que se llaman desde el hilo
de trabajo (alProgreso y alTerminar); la interfaz las pasa al hilo principal con wx.CallAfter.

- Los segmentos repetidos (frecuentes en subtítulos y hojas de cálculo) se traducen una sola vez.
- Se envían lotes de segmentos con prioridad baja, varios a la vez, para aprovechar el núcleo sin
  frenar la traducción simultánea de la voz, que siempre pasa por delante.
- Con origen automático se detecta el idioma del documento una vez, con una muestra amplia, en vez
  de frase a frase (los nombres propios y las frases cortas engañarían a la detección).
- El archivo se escribe primero con un nombre temporal y solo al terminar se renombra: un error o
  una cancelación nunca dejan un archivo a medias.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass

from . import formatos
from .xetranslate import JOB_DONE, PRIO_LOW, TF_NO_CACHE, XeTranslateError

# Medido (i9-12900K, 2 traducciones simultáneas, que es el valor por defecto): con 3 lotes grandes en
# vuelo la voz simultánea llegaba a 2,1 s en el 5 % peor de los casos y superaba el tiempo máximo de
# espera. Con un solo lote pequeño en vuelo siempre queda un hilo libre para la voz: mediana de 51 ms
# y máximo de 86 ms durante toda la traducción de un documento de 468 000 caracteres (315 s).
LOTE_SEGMENTOS = 4
LOTE_CARACTERES = 1200
EN_VUELO = 1


@dataclass
class Progreso:
	fase: str              # "leyendo", "detectando", "traduciendo", "guardando"
	hechos: int = 0        # caracteres traducidos
	total: int = 0         # caracteres que hay que traducir
	segmentos: int = 0     # segmentos únicos terminados
	totalSegmentos: int = 0
	origen: str = ""
	formato: str = ""
	segundos: float = 0.0

	@property
	def porcentaje(self) -> int:
		return int(self.hechos * 100 / self.total) if self.total else (100 if self.fase == "guardando" else 0)

	@property
	def restante(self) -> float | None:
		"""Segundos estimados que faltan (None hasta tener datos suficientes)."""
		if self.hechos <= 0 or self.segundos < 2 or self.hechos >= self.total:
			return None
		return self.segundos * (self.total - self.hechos) / self.hechos


@dataclass
class Resultado:
	correcto: bool
	salida: str = ""
	error: str = ""
	cancelado: bool = False
	texto: str = ""        # traducción de un texto en memoria (sin archivo)
	segmentos: int = 0
	caracteres: int = 0
	segundos: float = 0.0
	origen: str = ""


class TraduccionArchivo:
	"""Una traducción de archivo. start() la lanza en un hilo; cancelar() la detiene."""

	def __init__(self, xt, entrada: str, salida: str, origen: str, destino: str, alProgreso, alTerminar, documento=None,
			comparar=None):
		"""Con documento (por ejemplo formatos.texto.documentoDeTexto) y salida None se traduce en memoria
		y el resultado trae el texto traducido en Resultado.texto.

		comparar = (título, «Original», «Traducción») escribe además «<salida> (comparación).html»: una
		tabla con cada fragmento original junto a su traducción, que se recorre con las órdenes de
		tabla del lector de pantalla."""
		self.documento = documento
		self.comparar = comparar
		self.xt = xt
		self.entrada = entrada
		self.salida = salida
		self.origen = origen or "auto"
		self.destino = destino
		self.alProgreso = alProgreso
		self.alTerminar = alTerminar
		self._cancelar = threading.Event()
		self._hilo = None
		self._inicio = 0.0

	def start(self) -> None:
		self._hilo = threading.Thread(target=self._ejecutar, name="XeTranslate-archivo", daemon=True)
		self._hilo.start()

	def cancelar(self) -> None:
		self._cancelar.set()

	@property
	def activa(self) -> bool:
		return bool(self._hilo and self._hilo.is_alive())

	def esperar(self, segundos: float | None = None) -> None:
		if self._hilo:
			self._hilo.join(segundos)

	# ------------------------------------------------------------ hilo de trabajo
	def _ejecutar(self) -> None:
		self._inicio = time.monotonic()
		temporal = (self.salida + ".xtparcial") if self.salida else ""
		try:
			resultado = self._traducir(temporal)
		except formatos.ErrorFormato as e:
			resultado = Resultado(False, error=str(e))
		except XeTranslateError as e:
			resultado = Resultado(False, error=e.message if hasattr(e, "message") else str(e))
		except MemoryError:
			resultado = Resultado(False, error="Memoria insuficiente para este archivo.")
		except OSError as e:
			resultado = Resultado(False, error=f"No se pudo leer o escribir el archivo: {e.strerror or e}")
		except Exception as e:  # nunca se deja la interfaz esperando
			resultado = Resultado(False, error=f"Error inesperado: {e}")
		if not resultado.correcto and temporal and os.path.exists(temporal):
			try:
				os.remove(temporal)
			except OSError:
				pass
		resultado.segundos = time.monotonic() - self._inicio
		self.alTerminar(resultado)

	def _avisar(self, p: Progreso) -> None:
		p.segundos = time.monotonic() - self._inicio
		self.alProgreso(p)

	def _traducir(self, temporal: str) -> Resultado:
		self._avisar(Progreso("leyendo"))
		doc = self.documento or formatos.abrir(self.entrada)
		if self._cancelar.is_set():
			return Resultado(False, cancelado=True)
		unicos = list(dict.fromkeys(doc.segmentos))
		total = sum(len(s) for s in unicos)
		origen = self.origen
		if origen == "auto" and unicos:
			self._avisar(Progreso("detectando", total=total, formato=doc.formato))
			origen = self._detectar(unicos)
		if origen != "auto" and origen.split("-")[0] == self.destino.split("-")[0]:
			raise formatos.ErrorFormato("El archivo ya está en el idioma de destino.")
		if unicos and origen != "auto":
			self.xt.resolve_route(origen, self.destino)  # sin modelo para el par: error claro antes de empezar
		traducidos = self._traducirSegmentos(unicos, origen, total, doc.formato)
		if traducidos is None:
			return Resultado(False, cancelado=True, origen=origen)
		self._avisar(Progreso("guardando", total, total, len(unicos), len(unicos), origen, doc.formato))
		mapa = dict(zip(unicos, traducidos))
		if not self.salida:
			texto = doc.escribir([mapa[s] for s in doc.segmentos], None, self.destino)
			return Resultado(True, texto=texto, segmentos=len(doc.segmentos), caracteres=total, origen=origen)
		doc.escribir([mapa[s] for s in doc.segmentos], temporal, self.destino)
		if self._cancelar.is_set():
			os.remove(temporal)
			return Resultado(False, cancelado=True, origen=origen)
		os.replace(temporal, self.salida)
		if self.comparar:
			escribirComparacion(rutaComparacion(self.salida), doc.segmentos, [mapa[s] for s in doc.segmentos], self.comparar,
				origen, self.destino)
		return Resultado(True, salida=self.salida, segmentos=len(doc.segmentos), caracteres=total, origen=origen)

	def _detectar(self, segmentos: list) -> str:
		"""Idioma del documento con una muestra de segmentos repartidos por todo el texto."""
		paso = max(1, len(segmentos) // 60)
		muestra = " ".join(segmentos[::paso])[:6000]
		try:
			r = self.xt.detect(muestra)
			if r.get("lang") and r.get("confidence", 0) >= 0.5:
				return r["lang"]
		except XeTranslateError:
			pass
		return "auto"

	def _lotes(self, segmentos: list):
		lote, caracteres = [], 0
		for i, s in enumerate(segmentos):
			if lote and (len(lote) >= LOTE_SEGMENTOS or caracteres + len(s) > LOTE_CARACTERES):
				yield lote
				lote, caracteres = [], 0
			lote.append(i)
			caracteres += len(s)
		if lote:
			yield lote

	def _traducirSegmentos(self, segmentos: list, origen: str, total: int, formato: str):
		resultado = [None] * len(segmentos)
		pendientes = list(self._lotes(segmentos))
		enVuelo = []   # (trabajo, índices)
		hechos = 0
		terminados = 0
		banderas = TF_NO_CACHE  # no se ensucia la caché de la voz con el contenido del archivo
		self._avisar(Progreso("traduciendo", 0, total, 0, len(segmentos), origen, formato))
		try:
			while pendientes or enVuelo:
				if self._cancelar.is_set():
					return None
				while pendientes and len(enVuelo) < EN_VUELO:
					indices = pendientes.pop(0)
					trabajo = self.xt.translate_async([segmentos[i] for i in indices], origen, self.destino, banderas, PRIO_LOW)
					enVuelo.append((trabajo, indices))
				trabajo, indices = enVuelo[0]
				estado = trabajo.wait(150)
				if estado < JOB_DONE:
					continue
				enVuelo.pop(0)
				try:
					items = trabajo.result().get("items", [])
				finally:
					trabajo.release()
				if len(items) != len(indices):
					raise XeTranslateError(0, "El núcleo devolvió un número de traducciones distinto del esperado.", "archivo")
				for i, it in zip(indices, items):
					resultado[i] = it.get("text") or segmentos[i]
					hechos += len(segmentos[i])
				terminados += len(indices)
				self._avisar(Progreso("traduciendo", hechos, total, terminados, len(segmentos), origen, formato))
		finally:
			for trabajo, _i in enVuelo:
				try:
					trabajo.cancel()
					trabajo.release()
				except Exception:
					pass
		return resultado


def rutaComparacion(salida: str) -> str:
	base, _ext = os.path.splitext(salida)
	return base + " (comparación).html" if not base.endswith(")") else base + " comparación.html"


def escribirComparacion(ruta: str, originales: list, traducciones: list, textos: tuple, origen: str, destino: str) -> None:
	"""Tabla HTML accesible: una fila por fragmento (sin repetir fragmentos seguidos iguales)."""
	from html import escape
	titulo, cabOriginal, cabTraduccion = textos
	filas = []
	anterior = None
	for o, t in zip(originales, traducciones):
		if (o, t) == anterior:
			continue
		anterior = (o, t)
		filas.append(f'<tr><td lang="{escape(origen)}">{escape(o)}</td><td lang="{escape(destino)}">{escape(t)}</td></tr>')
	html = (f'<!DOCTYPE html>\n<html lang="{escape(destino)}">\n<head>\n<meta charset="utf-8">\n<title>{escape(titulo)}</title>\n'
		"<style>table{border-collapse:collapse;width:100%}td,th{border:1px solid #888;padding:4px;vertical-align:top}</style>\n"
		f"</head>\n<body>\n<h1>{escape(titulo)}</h1>\n<table>\n<caption>{escape(titulo)}</caption>\n"
		f'<thead><tr><th scope="col">{escape(cabOriginal)}</th><th scope="col">{escape(cabTraduccion)}</th></tr></thead>\n'
		"<tbody>\n" + "\n".join(filas) + "\n</tbody>\n</table>\n</body>\n</html>\n")
	tmp = ruta + ".xtparcial"
	with open(tmp, "w", encoding="utf-8") as f:
		f.write(html)
	os.replace(tmp, ruta)
