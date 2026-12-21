# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Subtítulos y letras: SRT, WebVTT, SBV (YouTube), ASS/SSA, MicroDVD (SUB) y LRC.

Se conservan los tiempos, los números, los estilos y las etiquetas que envuelven el texto. Cada
subtítulo se traduce entero (aunque ocupe dos líneas) y la traducción se reparte en el mismo número
de líneas, con longitud parecida.
"""

from __future__ import annotations

import re

from .base import Documento, leerTexto, normalizarSaltos, repartirLineas
from .marcado import hayLetras

_ETIQUETAS = re.compile(r"<[^>]+>|\{\\[^}]*\}")
_ENVOLTURA = re.compile(r"^((?:\{\\[^}]*\}|<(?:i|b|u|font[^>]*|c[.\w]*|v[^>]*|lang[^>]*)>)*)(.*?)((?:</(?:i|b|u|font|c|v|lang)>)*)$", re.S)


def _partes(texto: str) -> tuple:
	"""(apertura, texto limpio, cierre): las etiquetas que envuelven todo el subtítulo se conservan."""
	m = _ENVOLTURA.match(texto)
	apertura, centro, cierre = (m.group(1), m.group(2), m.group(3)) if m else ("", texto, "")
	return apertura, re.sub(r"\s+", " ", _ETIQUETAS.sub("", centro)).strip(), cierre


# ====================================================================== SRT, VTT y SBV (por bloques)
_TIEMPO_SRT = re.compile(r"-->")
_TIEMPO_SBV = re.compile(r"^\d+:\d{2}:\d{2}[.,]\d{3},\d+:\d{2}:\d{2}[.,]\d{3}\s*$")


def _abrirBloques(ruta: str, nombre: str, esTiempo, vtt: bool = False) -> Documento:
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	segmentos = []
	plan = []  # (primera línea de texto, número de líneas, apertura, cierre, segmento)
	i = 0
	if vtt:  # cabecera WEBVTT hasta la primera línea en blanco
		while i < len(lineas) and lineas[i].strip():
			i += 1
	while i < len(lineas):
		if not lineas[i].strip():
			i += 1
			continue
		if vtt and re.match(r"^(NOTE|STYLE|REGION)\b", lineas[i]):
			while i < len(lineas) and lineas[i].strip():
				i += 1
			continue
		j = i
		while j < len(lineas) and lineas[j].strip():
			j += 1
		bloque = list(range(i, j))
		tiempo = next((k for k in bloque if esTiempo(lineas[k])), None)
		if tiempo is not None and tiempo + 1 < j:
			textos = [lineas[k] for k in range(tiempo + 1, j)]
			apertura, limpio, cierre = _partes("\n".join(textos))
			if hayLetras(limpio):
				plan.append((tiempo + 1, j - tiempo - 1, apertura, cierre, len(segmentos)))
				segmentos.append(limpio)
		i = j

	def escribir(trad, ruta_salida, destino):
		salida = list(lineas)
		for inicio, n, apertura, cierre, s in plan:
			nuevas = repartirLineas(trad[s], min(n, 2))
			nuevas[0] = apertura + nuevas[0]
			nuevas[-1] += cierre
			salida[inicio:inicio + n] = nuevas + [None] * (n - len(nuevas))
		t.guardar(ruta_salida, "\n".join(x for x in salida if x is not None))

	return Documento(nombre, segmentos, escribir)


def abrirSrt(ruta):
	return _abrirBloques(ruta, "SubRip (SRT)", lambda x: bool(_TIEMPO_SRT.search(x)))


def abrirVtt(ruta):
	return _abrirBloques(ruta, "WebVTT", lambda x: bool(_TIEMPO_SRT.search(x)), vtt=True)


def abrirSbv(ruta):
	return _abrirBloques(ruta, "YouTube (SBV)", lambda x: bool(_TIEMPO_SBV.match(x)))


# ====================================================================== por líneas: ASS/SSA, SUB y LRC
def _abrirLineas(ruta: str, nombre: str, analizar, componer) -> Documento:
	"""analizar(línea, estado) -> (cabeza, texto, cola) o None; componer(cabeza, traducción, cola, original)."""
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	segmentos = []
	plan = []
	estado = {}
	for k, linea in enumerate(lineas):
		r = analizar(linea, estado)
		if r and hayLetras(r[1]):
			plan.append((k, r, len(segmentos)))
			segmentos.append(r[1])

	def escribir(trad, ruta_salida, destino):
		salida = list(lineas)
		for k, (cabeza, _texto, cola, original), s in plan:
			salida[k] = componer(cabeza, trad[s], cola, original)
		t.guardar(ruta_salida, "\n".join(salida))

	return Documento(nombre, segmentos, escribir)


def _analizarAss(linea, estado):
	s = linea.strip()
	if s.startswith("["):
		estado["eventos"] = s.lower() == "[events]"
		return None
	if not estado.get("eventos"):
		return None
	if s.lower().startswith("format:"):
		estado["campos"] = len(s.split(":", 1)[1].split(","))
		return None
	if not s.startswith("Dialogue:"):
		return None
	campos = estado.get("campos", 10)
	cabeza, _, resto = linea.partition(":")
	partes = resto.split(",", campos - 1)
	if len(partes) < campos:
		return None
	texto = partes[-1]
	m = re.match(r"^((?:\{[^}]*\})*)(.*)$", texto)
	inicial, cuerpo = m.group(1), m.group(2)
	lineasOrig = len(re.split(r"\\[Nn]", cuerpo))
	limpio = re.sub(r"\s+", " ", re.sub(r"\\[Nnh]", " ", re.sub(r"\{[^}]*\}", "", cuerpo))).strip()
	return (cabeza + ":" + ",".join(partes[:-1]) + "," + inicial, limpio, "", lineasOrig)


def _componerAss(cabeza, trad, cola, lineasOrig):
	return cabeza + "\\N".join(repartirLineas(trad, min(lineasOrig, 2))) + cola


def abrirAss(ruta):
	return _abrirLineas(ruta, "Advanced SubStation (ASS/SSA)", _analizarAss, _componerAss)


def _analizarSub(linea, estado):
	m = re.match(r"^(\{\d+\}\{\d*\}(?:\{[^}]*\})*)(.*)$", linea)
	if not m:
		return None
	texto = m.group(2)
	return (m.group(1), re.sub(r"\s+", " ", re.sub(r"\{[^}]*\}", "", texto.replace("|", " "))).strip(), "", texto.count("|") + 1)


def abrirSub(ruta):
	return _abrirLineas(ruta, "MicroDVD (SUB)", _analizarSub,
		lambda c, t, cola, n: c + "|".join(repartirLineas(t, min(n, 2))))


def _analizarLrc(linea, estado):
	m = re.match(r"^((?:\[\d+:\d+(?:[.:]\d+)?\])+)(.*)$", linea)
	if not m:
		return None
	return (m.group(1), re.sub(r"\s+", " ", re.sub(r"<\d+:\d+(?:[.:]\d+)?>", "", m.group(2))).strip(), "", 1)


def abrirLrc(ruta):
	return _abrirLineas(ruta, "Letras LRC", _analizarLrc, lambda c, t, cola, n: c + t)
