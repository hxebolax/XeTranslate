# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Texto plano y Markdown, conservando párrafos, sangrías, viñetas, codificación y saltos de línea."""

from __future__ import annotations

import re

from .base import Documento, leerTexto, normalizarSaltos
from .marcado import hayLetras

_VINETA = re.compile(r"^(\s*(?:[-*+•·–—]|\d{1,3}[.)]|[a-zA-Z][.)])\s+)")


def _prefijo(linea: str) -> tuple:
	"""(prefijo que se conserva: sangría y viñeta, resto de la línea)."""
	m = _VINETA.match(linea)
	if m:
		return m.group(1), linea[m.end():]
	resto = linea.lstrip()
	return linea[:len(linea) - len(resto)], resto


def _esAjustado(lineas: list) -> bool:
	"""Párrafo con saltos de línea solo por el ancho (texto «ajustado» a 70-80 columnas)."""
	if len(lineas) < 2:
		return False
	if any(_VINETA.match(x) for x in lineas[1:]):
		return False
	largas = sum(1 for x in lineas[:-1] if len(x.strip()) >= 45)
	return largas >= (len(lineas) - 1) * 0.7


# ====================================================================== texto plano
def abrirTxt(ruta: str) -> Documento:
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	unidades = []   # ("txt", indices de líneas, prefijo, unir)
	segmentos = []
	i = 0
	while i < len(lineas):
		if not lineas[i].strip():
			i += 1
			continue
		j = i
		while j < len(lineas) and lineas[j].strip():
			j += 1
		parrafo = list(range(i, j))
		if _esAjustado([lineas[k] for k in parrafo]):
			prefijo, _resto = _prefijo(lineas[i])
			texto = " ".join(lineas[k].strip() for k in parrafo)
			texto = texto[len(prefijo.strip()):].strip() if prefijo.strip() and texto.startswith(prefijo.strip()) else texto
			if hayLetras(texto):
				unidades.append((parrafo, prefijo, len(segmentos)))
				segmentos.append(texto)
		else:
			for k in parrafo:
				prefijo, resto = _prefijo(lineas[k])
				if hayLetras(resto):
					unidades.append(([k], prefijo, len(segmentos)))
					segmentos.append(resto.strip())
		i = j

	def escribir(trad, ruta_salida, destino):
		salida = list(lineas)
		for indices, prefijo, n in unidades:
			salida[indices[0]] = prefijo + trad[n]
			for k in indices[1:]:
				salida[k] = None
		t.guardar(ruta_salida, "\n".join(x for x in salida if x is not None))

	return Documento("Texto", segmentos, escribir)


# ====================================================================== Markdown
_EN_LINEA_MD = re.compile(
	r"(`+)(.+?)\1"                          # código en línea
	r"|!?\[([^\]]*)\]\(([^)]*)\)"            # enlaces e imágenes [texto](destino)
	r"|<https?://[^>]+>|https?://\S+"        # direcciones
	r"|<[^>]+>")                             # HTML en línea


def _piezasMd(texto: str) -> list:
	"""Divide una línea en piezas: ("t", texto traducible) o ("f", texto fijo)."""
	piezas = []
	pos = 0
	for m in _EN_LINEA_MD.finditer(texto):
		if m.start() > pos:
			piezas.append(("t", texto[pos:m.start()]))
		if m.group(3) is not None:  # enlace: se traduce el texto, se conserva el destino
			inicio = "![" if m.group(0).startswith("!") else "["
			piezas.append(("f", inicio))
			piezas.append(("t", m.group(3)))
			piezas.append(("f", "](" + m.group(4) + ")"))
		else:
			piezas.append(("f", m.group(0)))
		pos = m.end()
	if pos < len(texto):
		piezas.append(("t", texto[pos:]))
	return piezas


def abrirMd(ruta: str) -> Documento:
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	segmentos = []
	plan = []  # (índice de línea, prefijo, piezas con su segmento, líneas que se unen)
	enCodigo = False
	cerca = ""
	i = 0
	if lineas and lineas[0].strip() == "---":  # cabecera YAML
		for k in range(1, len(lineas)):
			if lineas[k].strip() in ("---", "..."):
				i = k + 1
				break

	def anotar(k, prefijo, texto, unidas=()):
		piezas = []
		for tipo, valor in _piezasMd(texto):
			if tipo == "t" and hayLetras(valor):
				lead = valor[:len(valor) - len(valor.lstrip())]
				trail = valor[len(valor.rstrip()):]
				piezas.append(("t", len(segmentos), lead, trail))
				segmentos.append(valor.strip())
			else:
				piezas.append(("f", valor))
		if any(p[0] == "t" for p in piezas):
			plan.append((k, prefijo, piezas, list(unidas)))

	anterior = ""
	while i < len(lineas):
		linea = lineas[i]
		marca = re.match(r"^\s*(```+|~~~+)", linea)
		if marca:
			if not enCodigo:
				enCodigo, cerca = True, marca.group(1)[0] * 3
			elif linea.strip().startswith(cerca):
				enCodigo = False
			anterior = linea
			i += 1
			continue
		if enCodigo or not linea.strip() or re.match(r"^\s*\[[^\]]+\]:\s", linea) \
				or (re.match(r"^( {4}|\t)", linea) and not anterior.strip()) or re.match(r"^\s*([-*_]\s*){3,}$", linea):
			anterior = linea if linea.strip() else ""
			i += 1
			continue
		if linea.lstrip().startswith("|"):  # tabla: cada celda por separado
			if re.match(r"^\s*\|?\s*:?-+", linea):
				i += 1
				continue
			anotar(i, "", linea)
			i += 1
			continue
		m = re.match(r"^(\s*(?:#{1,6}\s+|>\s*)*(?:[-*+]\s+(?:\[[ xX]\]\s+)?|\d{1,3}[.)]\s+)?)", linea)
		prefijo = m.group(1) if m else ""
		resto = linea[len(prefijo):]
		if prefijo.lstrip().startswith("#"):
			anotar(i, prefijo, resto.rstrip("# ").rstrip() if resto.rstrip().endswith("#") else resto)
			i += 1
			continue
		# Párrafo: las líneas siguientes sin marca se unen a esta.
		unidas = []
		j = i + 1
		while j < len(lineas) and lineas[j].strip() and not re.match(r"^\s*(#|>|[-*+]\s|\d{1,3}[.)]\s|\||```|~~~)", lineas[j]):
			unidas.append(j)
			resto += " " + lineas[j].strip()
			j += 1
		anotar(i, prefijo, resto, unidas)
		anterior = lineas[j - 1]
		i = j

	def escribir(trad, ruta_salida, destino):
		salida = list(lineas)
		for k, prefijo, piezas, unidas in plan:
			texto = "".join(p[2] + trad[p[1]] + p[3] if p[0] == "t" else p[1] for p in piezas)
			salida[k] = prefijo + texto
			for u in unidas:
				salida[u] = None
		t.guardar(ruta_salida, "\n".join(x for x in salida if x is not None))

	return Documento("Markdown", segmentos, escribir)


# ====================================================================== texto en memoria
_MARCA_LINEA = re.compile(r"^(\s*(?:#{1,6}\s+|[-*+•·]\s+|\d{1,3}[.)]\s+)?)(.*)$")


def documentoDeTexto(texto: str) -> Documento:
	"""Texto escrito o pegado: cada línea es un segmento; se conservan sangrías, títulos «#» y viñetas.

	escribir(traducciones, None, destino) devuelve el texto traducido (no escribe ningún archivo)."""
	lineas = normalizarSaltos(texto).split("\n")
	plan, segmentos = [], []
	for k, linea in enumerate(lineas):
		m = _MARCA_LINEA.match(linea)
		resto = m.group(2)
		if hayLetras(resto):
			plan.append((k, m.group(1), resto[len(resto.rstrip()):]))
			segmentos.append(resto.strip())

	def escribir(trad, ruta_salida, destino):
		salida = list(lineas)
		for (k, prefijo, cola), tr in zip(plan, trad):
			salida[k] = prefijo + tr + cola
		return "\n".join(salida)

	return Documento("Texto", segmentos, escribir)
