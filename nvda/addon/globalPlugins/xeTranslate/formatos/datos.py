# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Datos y archivos de localización: CSV/TSV, JSON, YAML, PO/POT, .properties y .strings de Apple.

Solo se traducen los valores con letras que parecen texto para personas; nunca las claves, los
números, las direcciones, los identificadores ni los nombres de archivo.
"""

from __future__ import annotations

import csv
import io
import json
import re

from .base import Documento, ErrorFormato, leerTexto, normalizarSaltos
from .marcado import hayLetras

_NO_TEXTO = re.compile(
	r"^(?:[a-z]+://\S+|www\.\S+|\S+@\S+\.\w+|#[0-9a-fA-F]{3,8}|[\w.-]+\.(?:png|jpe?g|gif|svg|css|js|json|html?|xml|mp3|wav|ttf)"
	r"|[A-Za-z_][\w.]*_[\w.]+|[a-z]+[A-Z]\w*|[A-Z0-9_]{2,}|\d[\d\s.,:/%-]*)$")


def esTextoHumano(valor: str) -> bool:
	v = valor.strip()
	return bool(v) and hayLetras(v) and not _NO_TEXTO.match(v)


# ====================================================================== CSV y TSV
def abrirCsv(ruta: str, tabulador: bool = False) -> Documento:
	t = leerTexto(ruta)
	contenido = t.contenido
	if tabulador:
		dialecto = csv.excel_tab
	else:
		try:
			dialecto = csv.Sniffer().sniff(contenido[:20000], delimiters=",;\t|")
		except csv.Error:
			dialecto = csv.excel
	filas = list(csv.reader(io.StringIO(contenido, newline=""), dialecto))
	segmentos, posiciones = [], []
	for f, fila in enumerate(filas):
		for c, celda in enumerate(fila):
			if esTextoHumano(celda):
				posiciones.append((f, c))
				segmentos.append(celda.strip())

	def escribir(trad, ruta_salida, destino):
		for (f, c), tr in zip(posiciones, trad):
			filas[f][c] = tr
		salida = io.StringIO(newline="")
		w = csv.writer(salida, delimiter=dialecto.delimiter, quotechar=dialecto.quotechar or '"',
			quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
		w.writerows(filas)
		t.guardar(ruta_salida, salida.getvalue())

	return Documento("TSV" if tabulador else "CSV", segmentos, escribir)


def abrirTsv(ruta):
	return abrirCsv(ruta, tabulador=True)


# ====================================================================== JSON
def abrirJson(ruta: str) -> Documento:
	t = leerTexto(ruta)
	try:
		datos = json.loads(t.contenido)
	except ValueError as e:
		raise ErrorFormato(f"JSON no válido: {e}") from e
	segmentos, rutas = [], []

	def recorrer(nodo, camino):
		if isinstance(nodo, dict):
			for k, v in nodo.items():
				recorrer(v, camino + [k])
		elif isinstance(nodo, list):
			for i, v in enumerate(nodo):
				recorrer(v, camino + [i])
		elif isinstance(nodo, str) and esTextoHumano(nodo) and (" " in nodo.strip() or len(nodo) > 3):
			rutas.append(camino)
			segmentos.append(nodo.strip())

	recorrer(datos, [])
	m = re.search(r"\n([ \t]+)\S", t.contenido)
	sangria = m.group(1) if m else None

	def escribir(trad, ruta_salida, destino):
		for camino, tr in zip(rutas, trad):
			nodo = datos
			for paso in camino[:-1]:
				nodo = nodo[paso]
			nodo[camino[-1]] = tr
		t.guardar(ruta_salida, json.dumps(datos, ensure_ascii=False, indent=sangria) + ("\n" if t.contenido.endswith("\n") else ""))

	return Documento("JSON", segmentos, escribir)


# ====================================================================== por líneas: YAML, properties y strings
def _abrirPorLineas(ruta: str, nombre: str, analizar, componer=None) -> Documento:
	"""analizar(línea, estado) -> (antes, valor, después) o None. El valor ya viene sin escapes."""
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	segmentos, plan = [], []
	estado = {}
	for k, linea in enumerate(lineas):
		r = analizar(linea, estado)
		if r and esTextoHumano(r[1]):
			plan.append((k, r))
			segmentos.append(r[1].strip())

	def escribir(trad, ruta_salida, destino):
		salida = list(lineas)
		for (k, (antes, _v, despues, *extra)), tr in zip(plan, trad):
			salida[k] = componer(antes, tr, despues, *extra) if componer else antes + tr + despues
		t.guardar(ruta_salida, "\n".join(salida))

	return Documento(nombre, segmentos, escribir)


def _analizarYaml(linea, estado):
	if estado.get("bloque") is not None:
		sangria = len(linea) - len(linea.lstrip())
		if linea.strip() and sangria > estado["bloque"]:
			return (linea[:sangria], linea.strip(), "", "")
		if linea.strip():
			estado["bloque"] = None
	m = re.match(r"^(\s*(?:-\s+)?(?:[^:#\s][^:#]*:\s+|-\s+))(.*?)(\s+#.*)?$", linea)
	if not m:
		return None
	antes, valor, comentario = m.group(1), m.group(2), m.group(3) or ""
	if valor in ("|", ">", "|-", ">-", "|+", ">+"):
		estado["bloque"] = len(linea) - len(linea.lstrip())
		return None
	if not valor or valor.startswith(("&", "*", "!", "{", "[")) or valor.lower() in ("true", "false", "yes", "no", "null", "~", "on", "off"):
		return None
	if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
		return (antes, valor[1:-1], comentario, valor[0])
	return (antes, valor, comentario, "")


def _componerYaml(antes, tr, despues, comilla):
	if comilla == '"':
		tr = tr.replace("\\", "\\\\").replace('"', '\\"')
	elif comilla == "'":
		tr = tr.replace("'", "''")
	elif re.search(r"[:#]\s|^[-?&*!|>'\"%@`{\[]", tr):
		comilla = '"'
		tr = tr.replace("\\", "\\\\").replace('"', '\\"')
	return antes + comilla + tr + comilla + despues


def abrirYaml(ruta):
	return _abrirPorLineas(ruta, "YAML", _analizarYaml, _componerYaml)


def _desescaparProperties(v: str) -> str:
	return re.sub(r"\\u([0-9a-fA-F]{4})|\\(.)", lambda m: chr(int(m.group(1), 16)) if m.group(1) else
		{"n": "\n", "t": "\t", "r": "\r"}.get(m.group(2), m.group(2)), v)


def _escaparProperties(v: str, ascii: bool) -> str:
	v = v.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
	if ascii:
		v = "".join(c if ord(c) < 128 else "\\u%04x" % ord(c) for c in v.encode("utf-16-le", "surrogatepass").decode("utf-16-le"))
	return v


def abrirProperties(ruta):
	t = leerTexto(ruta)
	usaEscapes = "\\u" in t.contenido or all(ord(c) < 128 for c in t.contenido[:50000])

	def analizar(linea, estado):
		if not linea.strip() or linea.lstrip().startswith(("#", "!")) or linea.rstrip().endswith("\\"):
			return None
		m = re.match(r"^(\s*(?:\\.|[^=:\s\\])+\s*[=:\s]\s*)(.*)$", linea)
		if not m:
			return None
		return (m.group(1), _desescaparProperties(m.group(2)), "")

	return _abrirPorLineas(ruta, "Java .properties", analizar,
		lambda antes, tr, despues: antes + _escaparProperties(tr, usaEscapes) + despues)


def abrirStrings(ruta):
	def analizar(linea, estado):
		m = re.match(r'^(\s*"(?:\\.|[^"\\])*"\s*=\s*")((?:\\.|[^"\\])*)("\s*;.*)$', linea)
		if not m:
			return None
		return (m.group(1), m.group(2).replace('\\"', '"').replace("\\n", "\n"), m.group(3))

	return _abrirPorLineas(ruta, "Apple .strings", analizar,
		lambda antes, tr, despues: antes + tr.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + despues)


# ====================================================================== PO y POT (gettext)
def _cadenaPo(lineas: list, i: int) -> tuple:
	"""Lee una cadena PO que empieza en lineas[i] (con su palabra clave) y sigue en líneas «"..."»."""
	m = re.match(r'^\s*\S+\s+"(.*)"\s*$', lineas[i])
	partes = [m.group(1)] if m else [""]
	j = i + 1
	while j < len(lineas) and lineas[j].strip().startswith('"'):
		partes.append(lineas[j].strip()[1:-1])
		j += 1
	texto = "".join(partes)
	texto = re.sub(r'\\(["\\nt])', lambda x: {"n": "\n", "t": "\t"}.get(x.group(1), x.group(1)), texto)
	return texto, j


def _lineaPo(clave: str, texto: str) -> list:
	esc = texto.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t")
	if "\n" not in esc.rstrip("\n"):
		unaLinea = esc.replace("\n", "\\n")
		return [f'{clave} "{unaLinea}"']
	trozos = esc.split("\n")
	salida = [f'{clave} ""']
	for k, trozo in enumerate(trozos):
		if k < len(trozos) - 1:
			salida.append(f'"{trozo}\\n"')
		elif trozo:
			salida.append(f'"{trozo}"')
	return salida


def abrirPo(ruta: str) -> Documento:
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	entradas = []  # dict: inicio, fin, msgid, plural, posiciones de msgstr
	i = 0
	actual = None
	while i < len(lineas):
		s = lineas[i].strip()
		if s.startswith("msgctxt") or (s.startswith("msgid ") and (actual is None or actual.get("cerrada"))):
			actual = {"msgstr": []}
			entradas.append(actual)
		if s.startswith("msgid_plural"):
			actual["plural"], i = _cadenaPo(lineas, i)
			continue
		if s.startswith("msgid "):
			actual["msgid"], i = _cadenaPo(lineas, i)
			continue
		if s.startswith("msgstr"):
			clave = s.split()[0]
			inicio = i
			_texto, i = _cadenaPo(lineas, i)
			actual["msgstr"].append((clave, inicio, i))
			actual["cerrada"] = True
			continue
		i += 1
	segmentos, plan = [], []
	for e in entradas:
		if not e.get("msgid") or not e["msgstr"] or not hayLetras(e["msgid"]):
			continue
		ids = [len(segmentos)]
		segmentos.append(e["msgid"])
		if e.get("plural") and hayLetras(e["plural"]):
			ids.append(len(segmentos))
			segmentos.append(e["plural"])
		plan.append((e, ids))
	cabecera = next((e for e in entradas if e.get("msgid") == "" and e["msgstr"]), None)

	def escribir(trad, ruta_salida, destino):
		cambios = []  # (inicio, fin, líneas nuevas)
		for e, ids in plan:
			for clave, ini, fin in e["msgstr"]:
				n = ids[0] if (clave in ("msgstr", "msgstr[0]") or len(ids) == 1) else ids[1]
				cambios.append((ini, fin, _lineaPo(clave, trad[n])))
		if cabecera:
			clave, ini, fin = cabecera["msgstr"][0]
			texto, _ = _cadenaPo(lineas, ini)
			if re.search(r"^Language:.*$", texto, re.M):
				texto = re.sub(r"^Language:.*$", "Language: " + destino.replace("-", "_"), texto, flags=re.M)
			else:
				texto += "Language: " + destino.replace("-", "_") + "\n"
			cambios.append((ini, fin, _lineaPo(clave, texto)))
		salida = list(lineas)
		for ini, fin, nuevas in sorted(cambios, reverse=True):
			salida[ini:fin] = nuevas
		t.guardar(ruta_salida, "\n".join(salida))

	return Documento("gettext PO", segmentos, escribir)
