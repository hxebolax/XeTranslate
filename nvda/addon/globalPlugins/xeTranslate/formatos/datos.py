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


# Formas plurales por idioma (tabla de gettext, plural-table.c, y del manual de GNU gettext).
_PLURALES = {
	"nplurals=1; plural=0;": ("ja", "ko", "zh", "vi", "th", "id", "ms", "lo", "km", "my", "jv", "su", "ka", "fa", "tt", "ug", "bo", "dz"),
	"nplurals=2; plural=(n != 1);": ("en", "de", "nl", "sv", "da", "no", "nb", "nn", "fi", "et", "it", "es", "el", "bg", "hu", "eu", "ca",
		"gl", "eo", "he", "tr", "af", "az", "sq", "hy", "fy", "lb", "ur", "hi", "bn", "ta", "te", "kn", "ml", "mr", "gu", "pa", "ne", "si",
		"sw", "kk", "ky", "mn", "uz", "ast", "fo", "ps", "so", "am", "ha", "yo", "zu", "xh", "or", "as"),
	"nplurals=2; plural=(n > 1);": ("fr", "pt_BR", "oc", "br", "fil", "tl", "ln", "ti", "wa", "mg", "ach", "ak", "tg"),
	"nplurals=2; plural=(n != 1 && n != 0);": ("pt",),
	"nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);": ("ru", "uk", "be", "sr", "hr", "bs"),
	"nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);": ("pl",),
	"nplurals=3; plural=(n==1) ? 0 : (n>=2 && n<=4) ? 1 : 2;": ("cs", "sk"),
	"nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && (n%100<10 || n%100>=20) ? 1 : 2);": ("lt",),
	"nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n != 0 ? 1 : 2);": ("lv",),
	"nplurals=3; plural=(n==1 ? 0 : (n==0 || (n%100 > 0 && n%100 < 20)) ? 1 : 2);": ("ro",),
	"nplurals=4; plural=(n%100==1 ? 0 : n%100==2 ? 1 : n%100==3 || n%100==4 ? 2 : 3);": ("sl",),
	"nplurals=5; plural=(n==1 ? 0 : n==2 ? 1 : n<7 ? 2 : n<11 ? 3 : 4);": ("ga",),
	"nplurals=6; plural=(n==0 ? 0 : n==1 ? 1 : n==2 ? 2 : n%100>=3 && n%100<=10 ? 3 : n%100>=11 ? 4 : 5);": ("ar",),
	"nplurals=4; plural=(n==1 || n==11) ? 0 : (n==2 || n==12) ? 1 : (n > 2 && n < 20) ? 2 : 3;": ("gd",),
	"nplurals=4; plural=(n==1) ? 0 : (n==2) ? 1 : (n != 8 && n != 11) ? 2 : 3;": ("cy",),
	"nplurals=2; plural=(n%10!=1 || n%100==11);": ("is",),
	"nplurals=2; plural=(n==1 || n%10==1 ? 0 : 1);": ("mk",),
}


def formasPlurales(destino: str) -> str | None:
	"""Cabecera Plural-Forms del idioma (pt_BR antes que pt); None si no se conoce."""
	cod = destino.replace("-", "_")
	for clave in (cod, cod.split("_")[0]):
		for forma, idiomas in _PLURALES.items():
			if clave in idiomas:
				return forma
	return None


# Letra de acceso: «&» (Windows, wx, Qt) delante de una letra o número, también en medio de una palabra
# («con&tenido»), salvo entidades («&amp;»); o «_» (GTK) al principio de una palabra («_Abrir»): en medio
# de una palabra un guion bajo suele ser un identificador («file_name»).
_ACELERADOR = re.compile(r"(?:(?<!&)&(?=[^\W_])(?![A-Za-z]+;|#\d+;)|(?<![\w&])_(?=[^\W_]))")


def _separarPo(texto: str) -> tuple:
	"""(texto limpio para traducir, datos para recomponerlo): espacios de los extremos, letra de
	acceso y atajo tras tabulador («&Abrir...\tCtrl+O»). Las entidades HTML (&amp;) no son aceleradores."""
	m = re.match(r"^(\s*)(.*?)(\s*)$", texto, re.S)
	izq, centro, der = m.group(1), m.group(2), m.group(3)
	atajo = ""
	if "\t" in centro:
		centro, sep, resto = centro.partition("\t")
		atajo = sep + resto
	acel = ""
	escapado = "&&" in centro
	if escapado:
		centro = centro.replace("&&", "\x00")
	candidatos = list(_ACELERADOR.finditer(centro))
	if len(candidatos) == 1:
		c = candidatos[0]
		acel = c.group(0) + centro[c.end()]  # marca y letra elegida, por ejemplo «&G»
		centro = centro[:c.start()] + centro[c.end():]
	if escapado:
		centro = centro.replace("\x00", "&")
	return centro, (izq, der, atajo, acel, escapado)


_PROTEGIDO = re.compile(r"<[^>]*>|&[A-Za-z]+;|&#\d+;|\{[^{}]*\}|%(?:\(\w+\))?[-+#0]*\d*(?:\.\d+)?[a-zA-Z%]|\$\{\w+\}")


def _textoReal(texto: str) -> bool:
	"""Cierto si queda texto con letras al quitar los marcadores («%(n)s» o «{0}» solos no se traducen)."""
	return hayLetras(_PROTEGIDO.sub("", texto))


def _unirPo(traduccion: str, datos: tuple) -> str:
	izq, der, atajo, acel, escapado = datos
	t = traduccion.strip()
	if escapado:
		t = t.replace("&", "&&")
	if acel:
		marca, letra = acel[0], acel[1]
		# Nunca dentro de una etiqueta, una entidad o un marcador de programación.
		protegidas = set()
		for m in _PROTEGIDO.finditer(t):
			protegidas.update(range(m.start(), m.end()))
		libres = [k for k in range(len(t)) if k not in protegidas]
		# La misma letra (mejor al principio de una palabra): así no se repiten letras en un diálogo;
		# si no está, la primera letra o número.
		pos = next((k for k in libres if t[k].lower() == letra.lower() and (k == 0 or not t[k - 1].isalnum())), -1)
		if pos < 0:
			pos = next((k for k in libres if t[k].lower() == letra.lower()), -1)
		if pos < 0:
			pos = next((k for k in libres if t[k].isalnum()), -1)
		if pos >= 0:
			t = t[:pos] + marca + t[pos:]
	return izq + t + atajo + der


def abrirPo(ruta: str) -> Documento:
	"""Archivos gettext (.po y .pot). Se traduce cada msgid (y msgid_plural) a su msgstr.

	- msgctxt, comentarios, marcas («#, c-format»...), referencias y entradas obsoletas («#~») no se tocan.
	- La letra de acceso (& o _), el atajo tras tabulador y los espacios y saltos de línea de los
	  extremos se apartan antes de traducir y se reponen después (msgfmt --check exige que msgid y
	  msgstr empiecen y acaben igual con «\n»).
	- Los marcadores de programación (%s, %(nombre)s, {0}, {nombre}, <b>, &amp;...) los protege la DLL.
	- Las formas plurales se adaptan al idioma de destino: cabecera Plural-Forms y tantos msgstr[n]
	  como pida (msgstr[0] el singular y el resto el plural).
	- Se guarda en UTF-8 y la cabecera indica «charset=UTF-8» y el idioma nuevo."""
	t = leerTexto(ruta)
	lineas = normalizarSaltos(t.contenido).split("\n")
	entradas = []  # dict: msgid, plural, msgstr [(clave, inicio, fin)]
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
		if not e.get("msgid") or not e["msgstr"]:
			continue  # la cabecera (msgid vacío) se trata aparte
		ids = []
		for fuente in (e["msgid"], e.get("plural")):
			if fuente is None:
				continue
			limpio, datos = _separarPo(fuente)
			if _textoReal(limpio):
				ids.append((len(segmentos), datos, fuente))
				segmentos.append(limpio)
			else:
				ids.append((None, datos, fuente))  # solo marcadores o símbolos: se copia tal cual
		plan.append((e, ids))
	cabecera = next((e for e in entradas if e.get("msgid") == "" and e["msgstr"]), None)

	def escribir(trad, ruta_salida, destino):
		formas = formasPlurales(destino)
		n = int(re.search(r"nplurals=(\d+)", formas).group(1)) if formas else None
		cambios = []  # (inicio, fin, líneas nuevas)

		def texto(item):
			k, datos, fuente = item
			return fuente if k is None else _unirPo(trad[k], datos)

		for e, ids in plan:
			singular = texto(ids[0])
			if len(ids) == 1 or not e["msgstr"][0][0].startswith("msgstr["):
				clave, ini, fin = e["msgstr"][0]
				cambios.append((ini, fin, _lineaPo(clave, singular)))
				continue
			plural = texto(ids[1])
			ini, fin = e["msgstr"][0][1], e["msgstr"][-1][2]
			total = n or len(e["msgstr"])
			nuevas = []
			for k in range(total):
				nuevas += _lineaPo(f"msgstr[{k}]", plural if (k > 0 or total == 1) else singular)
			cambios.append((ini, fin, nuevas))
		if cabecera:
			clave, ini, fin = cabecera["msgstr"][0]
			cab, _ = _cadenaPo(lineas, ini)
			idioma = destino.replace("-", "_")
			for campo, valor in (("Language", idioma), ("Content-Type", "text/plain; charset=UTF-8"),
					("Content-Transfer-Encoding", "8bit")) + ((("Plural-Forms", formas),) if formas else ()):
				if re.search(rf"^{campo}:.*$", cab, re.M):
					cab = re.sub(rf"^{campo}:.*$", lambda _m: f"{campo}: {valor}", cab, flags=re.M)
				else:
					cab += ("" if cab.endswith("\n") or not cab else "\n") + f"{campo}: {valor}\n"
			cambios.append((ini, fin, _lineaPo(clave, cab)))
		salida = list(lineas)
		for ini, fin, nuevas in sorted(cambios, reverse=True):
			salida[ini:fin] = nuevas
		t.codificacion, t.bom = "utf-8", b""
		t.guardar(ruta_salida, "\n".join(salida))

	return Documento("gettext PO", segmentos, escribir)
