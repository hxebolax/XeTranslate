# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Texto de los PDF (capa de texto) sin bibliotecas, y documentos de páginas (PDF u OCR).

Lo que se lee:
- Objetos normales y flujos de objetos (/ObjStm, PDF 1.5 o posterior), con FlateDecode.
- El árbol de páginas desde el catálogo (/Root → /Pages → /Kids), en orden.
- El contenido de cada página: operadores de texto Tj, TJ, ', ", Td, TD, T*, Tm, BT/ET y Tf.
- Las tablas /ToUnicode de las fuentes (bfchar y bfrange, códigos de 1 o 2 bytes), que dan el texto
  real de las fuentes incrustadas; sin tabla, los bytes se leen como Windows-1252.

Lo que no: PDF cifrados (con /Encrypt), texto dentro de formularios XObject anidados con otra fuente,
ni la maquetación (columnas, tablas). Un PDF sin texto (escaneado) se traduce con el OCR de Windows
desde el complemento (ocr.imagenesPdf), no aquí.

El PDF no se reescribe: la traducción se guarda como documento nuevo (HTML, Word, ODT, texto...)
con una sección por página.
"""

from __future__ import annotations

import os
import re
import zlib

from .base import Documento, ErrorFormato

_OBJ = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.S)
_REF = rb"(\d+)\s+\d+\s+R"


def _flujo(cuerpo: bytes) -> tuple:
	"""(diccionario, datos del flujo decodificados o None)."""
	m = re.search(rb"stream\r?\n", cuerpo)
	if not m:
		return cuerpo, None
	dic = cuerpo[:m.start()]
	datos = cuerpo[m.end():]
	fin = datos.rfind(b"endstream")
	if fin >= 0:
		datos = datos[:fin]
	datos = datos.rstrip(b"\r\n")
	if b"/FlateDecode" in dic or b"/Fl " in dic or b"/Fl]" in dic:
		try:
			datos = zlib.decompressobj().decompress(datos)
		except zlib.error:
			return dic, None
	elif b"/Filter" in dic:
		return dic, None  # otros filtros (DCT de imágenes, LZW...): no son texto
	return dic, datos


class _Pdf:
	def __init__(self, datos: bytes):
		if not datos.startswith(b"%PDF"):
			raise ErrorFormato("El archivo no es un PDF.")
		if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R|/Encrypt\s*<<", datos):
			raise ErrorFormato("El PDF está protegido (cifrado) y no se puede leer su texto.")
		self.obj = {}
		for m in _OBJ.finditer(datos):
			self.obj[int(m.group(1))] = m.group(3)  # la última versión de cada objeto gana
		# Objetos comprimidos dentro de flujos de objetos.
		for num, cuerpo in list(self.obj.items()):
			if b"/ObjStm" not in cuerpo[:400]:
				continue
			dic, flujo = _flujo(cuerpo)
			if flujo is None:
				continue
			n = re.search(rb"/N\s+(\d+)", dic)
			primero = re.search(rb"/First\s+(\d+)", dic)
			if not n or not primero:
				continue
			cabecera = flujo[:int(primero.group(1))].split()
			pares = [(int(cabecera[i]), int(cabecera[i + 1])) for i in range(0, min(len(cabecera) - 1, 2 * int(n.group(1))), 2)]
			for k, (objnum, desp) in enumerate(pares):
				ini = int(primero.group(1)) + desp
				fin = int(primero.group(1)) + pares[k + 1][1] if k + 1 < len(pares) else len(flujo)
				self.obj.setdefault(objnum, flujo[ini:fin])
		self._cmaps = {}

	def ref(self, texto: bytes, clave: bytes):
		m = re.search(rb"/" + clave + rb"\s+" + _REF, texto)
		return int(m.group(1)) if m else None

	def valor(self, texto: bytes, clave: bytes) -> bytes:
		"""Valor de una clave: diccionario directo o el objeto al que apunta."""
		m = re.search(rb"/" + clave + rb"\s*(<<|" + _REF + rb")", texto)
		if not m:
			return b""
		if m.group(1) == b"<<":
			return _dicAnidado(texto, m.start(1))
		return self.obj.get(int(m.group(2)), b"")

	def paginas(self) -> list:
		catalogo = next((c for c in self.obj.values() if re.search(rb"/Type\s*/Catalog\b", c)), None)
		raiz = self.ref(catalogo, b"Pages") if catalogo else None
		res, vistos = [], set()

		def recorrer(num, recursos):
			if num in vistos or num not in self.obj:
				return
			vistos.add(num)
			c = self.obj[num]
			r = self.valor(c, b"Resources") or recursos
			kids = re.search(rb"/Kids\s*\[(.*?)\]", c, re.S)
			if kids and not re.search(rb"/Type\s*/Page\b", c):
				for k in re.findall(_REF, kids.group(1)):
					recorrer(int(k), r)
			else:
				res.append((c, r))

		if raiz:
			recorrer(raiz, b"")
		if not res:  # sin árbol legible: páginas en el orden del archivo
			res = [(c, self.valor(c, b"Resources")) for _n, c in sorted(self.obj.items()) if re.search(rb"/Type\s*/Page\b", c)]
		return res

	def contenido(self, pagina: bytes) -> bytes:
		m = re.search(rb"/Contents\s*(\[(.*?)\]|" + _REF + rb")", pagina, re.S)
		if not m:
			return b""
		refs = re.findall(_REF, m.group(2)) if m.group(2) is not None else [m.group(3)]
		partes = []
		for r in refs:
			_dic, flujo = _flujo(self.obj.get(int(r), b""))
			if flujo:
				partes.append(flujo)
		return b"\n".join(partes)

	def fuentes(self, recursos: bytes) -> dict:
		"""{nombre de recurso: tabla ToUnicode o None}."""
		dicFuentes = self.valor(recursos, b"Font")
		res = {}
		for nombre, num in re.findall(rb"/([^\s/<>\[\]()]+)\s+" + _REF, dicFuentes):
			num = int(num)
			if num not in self._cmaps:
				fuente = self.obj.get(num, b"")
				tu = self.ref(fuente, b"ToUnicode")
				self._cmaps[num] = _cmap(_flujo(self.obj.get(tu, b""))[1]) if tu else None
			res[nombre.decode("latin-1")] = self._cmaps[num]
		return res


def _dicAnidado(texto: bytes, inicio: int) -> bytes:
	nivel, i = 0, inicio
	while i < len(texto) - 1:
		par = texto[i:i + 2]
		if par == b"<<":
			nivel += 1
			i += 2
			continue
		if par == b">>":
			nivel -= 1
			i += 2
			if nivel == 0:
				return texto[inicio:i]
			continue
		i += 1
	return texto[inicio:]


def _hexUtf16(h: bytes) -> str:
	h = re.sub(rb"\s", b"", h)
	if len(h) % 4:
		h = h.ljust(len(h) + 4 - len(h) % 4, b"0")
	try:
		return bytes.fromhex(h.decode()).decode("utf-16-be", errors="replace")
	except ValueError:
		return ""


def _cmap(datos) -> dict | None:
	"""Tabla ToUnicode: {"bytes": n, código: texto}."""
	if not datos:
		return None
	tabla = {}
	longitudes = [len(re.sub(rb"\s", b"", a)) // 2 for a in re.findall(rb"<([0-9A-Fa-f\s]+)>\s*<[0-9A-Fa-f\s]+>", b"".join(
		re.findall(rb"begincodespacerange(.*?)endcodespacerange", datos, re.S)))]
	tabla["bytes"] = max(longitudes) if longitudes else 2
	for bloque in re.findall(rb"beginbfchar(.*?)endbfchar", datos, re.S):
		for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", bloque):
			tabla[int(src, 16)] = _hexUtf16(dst)
	for bloque in re.findall(rb"beginbfrange(.*?)endbfrange", datos, re.S):
		for lo, hi, resto in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", bloque):
			lo, hi = int(lo, 16), int(hi, 16)
			if hi - lo > 65535:
				continue
			if resto.startswith(b"["):
				for k, d in enumerate(re.findall(rb"<([0-9A-Fa-f]*)>", resto)):
					tabla[lo + k] = _hexUtf16(d)
			else:
				base = _hexUtf16(resto[1:-1])
				if not base:
					continue
				for k in range(hi - lo + 1):
					tabla[lo + k] = base[:-1] + chr(ord(base[-1]) + k) if ord(base[-1]) + k < 0x110000 else ""
	return tabla


def _decodificar(cadena: bytes, cmap) -> str:
	if not cmap:
		return cadena.decode("cp1252", errors="replace")
	n = cmap.get("bytes", 2)
	res = []
	for i in range(0, len(cadena) - n + 1, n):
		res.append(cmap.get(int.from_bytes(cadena[i:i + n], "big"), ""))
	return "".join(res)


_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}


def _tokens(datos: bytes):
	"""Fichas del contenido: ("s", bytes), ("n", número), ("a", lista), ("op", nombre), ("name", nombre)."""
	i, n = 0, len(datos)
	pila = []
	actual = None
	while i < n:
		c = datos[i:i + 1]
		if c in b" \t\r\n\f\x00":
			i += 1
			continue
		if c == b"%":
			while i < n and datos[i:i + 1] not in b"\r\n":
				i += 1
			continue
		tok = None
		if c == b"(":
			nivel, j, buf = 1, i + 1, bytearray()
			while j < n and nivel:
				d = datos[j:j + 1]
				if d == b"\\":
					e = datos[j + 1:j + 2]
					if e in _ESCAPES:
						buf += _ESCAPES[e]
						j += 2
						continue
					m = re.match(rb"[0-7]{1,3}", datos[j + 1:j + 4])
					if m:
						buf.append(int(m.group(0), 8) & 0xFF)
						j += 1 + len(m.group(0))
						continue
					j += 2  # salto de línea escapado u otro: se omite
					continue
				if d == b"(":
					nivel += 1
				elif d == b")":
					nivel -= 1
					if not nivel:
						break
				buf += d
				j += 1
			tok = ("s", bytes(buf))
			i = j + 1
		elif c == b"<" and datos[i + 1:i + 2] != b"<":
			j = datos.find(b">", i)
			j = n if j < 0 else j
			h = re.sub(rb"\s", b"", datos[i + 1:j])
			if len(h) % 2:
				h += b"0"
			try:
				tok = ("s", bytes.fromhex(h.decode()))
			except ValueError:
				tok = ("s", b"")
			i = j + 1
		elif c == b"<":
			fin = _dicAnidado(datos, i)
			i += len(fin)
			continue
		elif c == b"[":
			pila.append(actual)
			actual = []
			i += 1
			continue
		elif c == b"]":
			lista = actual if actual is not None else []
			actual = pila.pop() if pila else None
			tok = ("a", lista)
			i += 1
		elif c == b"/":
			m = re.match(rb"/[^\s/<>\[\]()%{}]*", datos[i:])
			tok = ("name", m.group(0)[1:].decode("latin-1"))
			i += len(m.group(0))
		else:
			m = re.match(rb"[+-]?(\d+\.?\d*|\.\d+)", datos[i:])
			if m:
				tok = ("n", float(m.group(0)))
				i += len(m.group(0))
			else:
				m = re.match(rb"[^\s/<>\[\]()%{}]+", datos[i:])
				if not m:
					i += 1
					continue
				tok = ("op", m.group(0).decode("latin-1"))
				i += len(m.group(0))
		if actual is not None and tok[0] != "op":
			actual.append(tok)
		elif tok is not None:
			yield tok


def textoPagina(contenido: bytes, fuentes: dict) -> list:
	"""Líneas de texto de una página.

	Los generadores parten las líneas en trozos para el ajuste entre letras, así que un cambio de
	posición horizontal no siempre es un espacio. Se estima dónde acaba el trozo anterior (medio
	cuerpo de letra por carácter, en las mismas unidades que Td y Tm) y solo se pone un espacio si
	el trozo nuevo empieza claramente más allá."""
	lineas, linea = [], []
	args = []
	cmap = None
	tam = 1.0            # tamaño de la fuente (Tf)
	xLinea = 0.0         # inicio de la línea actual (Td es relativo a él)
	yLinea = None
	xTrozo = 0.0         # inicio del trozo actual
	letras = 0           # caracteres escritos desde xTrozo

	def salto():
		t = "".join(linea).strip()
		if t:
			lineas.append(" ".join(t.split()))
		linea.clear()

	def mover(x):
		nonlocal xTrozo, letras
		# Con pocas letras la anchura real varía mucho (una «W» ocupa casi un cuerpo entero, una «i» un
		# cuarto): se usa una cota alta para no partir palabras como «W elcome».
		fin = xTrozo + letras * tam * (0.95 if letras <= 3 else 0.55)
		if linea and not linea[-1].endswith(" ") and x - fin > tam * 0.2:
			linea.append(" ")
		xTrozo, letras = x, 0

	def escribir(texto):
		nonlocal letras
		linea.append(texto)
		letras += len(texto)

	for tipo, v in _tokens(contenido):
		if tipo != "op":
			args.append((tipo, v))
			continue
		op = v
		if op == "Tf" and len(args) >= 2 and args[-2][0] == "name":
			cmap = fuentes.get(args[-2][1])
			if args[-1][0] == "n" and args[-1][1]:
				tam = abs(args[-1][1])
		elif op == "Tj" and args and args[-1][0] == "s":
			escribir(_decodificar(args[-1][1], cmap))
		elif op in ("'", '"') and args and args[-1][0] == "s":
			salto()
			xTrozo, letras = xLinea, 0
			escribir(_decodificar(args[-1][1], cmap))
		elif op == "TJ" and args and args[-1][0] == "a":
			for t, x in args[-1][1]:
				if t == "s":
					escribir(_decodificar(x, cmap))
				elif t == "n" and x < -180:
					linea.append(" ")  # un desplazamiento grande entre palabras es un espacio
		elif op in ("Td", "TD") and len(args) >= 2 and args[-1][0] == "n" and args[-2][0] == "n":
			tx, ty = args[-2][1], args[-1][1]
			if abs(ty) > 0.1:
				salto()
				xLinea += tx
				xTrozo, letras = xLinea, 0
			else:
				xLinea += tx
				mover(xLinea)
		elif op == "Tm" and len(args) >= 6 and all(a[0] == "n" for a in args[-6:]):
			e, f = args[-2][1], args[-1][1]
			escala = abs(args[-6][1]) or 1.0
			if yLinea is not None and abs(f - yLinea) < 0.5 * escala * tam:
				# Misma línea: Tm está en unidades de página; se pasa a unidades de texto.
				mover(e / escala if escala else e)
			else:
				salto()
				xTrozo, letras = (e / escala if escala else e), 0
			xLinea, yLinea = (e / escala if escala else e), f
		elif op == "T*":
			salto()
			xTrozo, letras = xLinea, 0
		elif op == "BT":
			xLinea, xTrozo, letras = 0.0, 0.0, 0
		elif op == "ET":
			salto()
		args = []
	salto()
	return lineas


def parrafos(lineas: list) -> list:
	"""Une las líneas de una página en párrafos: corta tras punto final o en líneas cortas, y une
	las palabras partidas con guion al final de línea."""
	if not lineas:
		return []
	largas = sorted(len(l) for l in lineas)
	tipica = largas[len(largas) * 3 // 4] or 1
	res, actual = [], ""
	for l in lineas:
		if actual.endswith("-") and l[:1].islower():
			actual = actual[:-1] + l
		else:
			actual = (actual + " " + l).strip()
		if re.search(r"[.!?:;»\"”)]$", l) or len(l) < tipica * 0.6:
			res.append(actual)
			actual = ""
	if actual:
		res.append(actual)
	return res


def _tieneLetras(t: str) -> bool:
	return any(c.isalpha() for c in t)


def paginasPdf(ruta: str) -> list:
	"""Lista de páginas; cada página es una lista de párrafos."""
	with open(ruta, "rb") as f:
		pdf = _Pdf(f.read())
	res = []
	for pagina, recursos in pdf.paginas():
		lineas = textoPagina(pdf.contenido(pagina), pdf.fuentes(recursos))
		res.append(parrafos(lineas))
	return res


def tieneTexto(ruta: str) -> bool:
	try:
		return any(_tieneLetras(p) for pag in paginasPdf(ruta) for p in pag)
	except ErrorFormato:
		raise
	except Exception:
		return False


def documentoPaginas(paginas: list, titulo: str, formato: str = "PDF") -> Documento:
	"""Documento traducible a partir de páginas de párrafos; escribe un documento nuevo según la
	extensión de la salida (HTML, DOCX, ODT, RTF, EPUB, Markdown o texto), una sección por página."""
	from . import creacion
	plan, segmentos = [], []
	for n, pag in enumerate(paginas, 1):
		for p in pag:
			if _tieneLetras(p):
				plan.append((n, len(segmentos)))
				segmentos.append(p)
	if not segmentos:
		raise ErrorFormato("El documento no tiene texto que traducir.")

	def escribir(trad, ruta_salida, destino):
		lineas = []
		anterior = 0
		for (n, i), t in zip(plan, trad):
			if n != anterior and len(paginas) > 1:
				lineas.append(f"## — {n} —")
				anterior = n
			lineas.append(" ".join(t.split()))
		texto = "\n".join(lineas)
		if ruta_salida is None:
			return texto
		final = ruta_salida[:-len(".xtparcial")] if ruta_salida.endswith(".xtparcial") else ruta_salida
		creacion.crear(ruta_salida, texto, titulo, destino, os.path.splitext(final)[1])

	return Documento(formato, segmentos, escribir)


def abrirPdf(ruta: str) -> Documento:
	paginas = paginasPdf(ruta)
	if not any(_tieneLetras(p) for pag in paginas for p in pag):
		raise ErrorFormato("El PDF no tiene capa de texto (parece escaneado).")
	return documentoPaginas(paginas, os.path.splitext(os.path.basename(ruta))[0])
