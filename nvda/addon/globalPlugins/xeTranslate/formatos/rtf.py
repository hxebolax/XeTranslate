# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""RTF (texto enriquecido) sin bibliotecas: se conserva todo el formato y solo se cambia el texto.

El documento se divide en piezas (grupos, palabras de control y texto). Se saltan los destinos que no
son texto visible (tablas de fuentes y colores, estilos, imágenes, campos, metadatos...). Cada párrafo
(hasta \\par, \\line, \\cell, \\row, \\tab...) es un segmento; su traducción va en la primera pieza de
texto, escrita con \\uN para cualquier carácter que no sea ASCII, y las demás piezas se vacían.
"""

from __future__ import annotations

import re

from .base import Documento, ErrorFormato

_SALTAR = frozenset((
	"fonttbl colortbl stylesheet info pict object listtable listoverridetable rsidtbl generator xmlnstbl mmathPr "
	"themedata colorschememapping datastore latentstyles fldinst bkmkstart bkmkend pgdsctbl filetbl revtbl "
	"operator author title subject keywords comment company doccomm header footer headerl headerr headerf footerl "
	"footerr footerf private userprops passwordhash protusertbl wgrffmtfilter").split())
# header y footer se saltan para no mezclar su texto con el del cuerpo.
_CORTES = frozenset(("par", "line", "cell", "row", "sect", "page", "tab", "nestcell", "nestrow"))
_SIMBOLOS = {"emdash": "\u2014", "endash": "\u2013", "lquote": "\u2018", "rquote": "\u2019", "ldblquote": "\u201c",
	"rdblquote": "\u201d", "bullet": "\u2022", "emspace": " ", "enspace": " ", "qmspace": " "}
_PIEZA = re.compile(rb"\\([a-zA-Z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|([\r\n]+)|([^\\{}\r\n]+)", re.S)


def _codificar(texto: str) -> bytes:
	salida = []
	for c in texto:
		o = ord(c)
		if c in "\\{}":
			salida.append("\\" + c)
		elif 32 <= o < 128:
			salida.append(c)
		elif o >= 0x10000:
			o -= 0x10000
			for s in (0xD800 + (o >> 10), 0xDC00 + (o & 0x3FF)):
				salida.append("\\u%d?" % (s - 65536))
		else:
			salida.append("\\u%d?" % (o if o < 32768 else o - 65536))
	return ("{\\uc1 " + "".join(salida) + "}").encode("ascii")


class DocumentoRtf:
	def __init__(self, datos: bytes):
		if not datos.lstrip().startswith(b"{\\rtf"):
			raise ErrorFormato("El archivo no es un RTF válido.")
		self.piezas: list = []
		self.tramos: list = []  # (índices de piezas, texto)
		m = re.search(rb"\\ansicpg(\d+)", datos[:2000])
		self.pagina = "cp%d" % int(m.group(1)) if m else "cp1252"
		try:
			"".encode(self.pagina)
		except LookupError:
			self.pagina = "cp1252"
		self._analizar(datos)

	def _analizar(self, datos: bytes) -> None:
		piezas = self.piezas
		pila = []                 # (saltando, uc) por grupo
		saltando = False
		uc = 1
		pendientes = 0            # caracteres de reserva tras \uN que hay que omitir
		primeraDelGrupo = False
		actual: list = []         # (índice, texto)
		bytesHex: list = []       # índices de \'hh seguidos (se decodifican juntos)

		def cerrarHex():
			if not bytesHex:
				return
			texto = b"".join(bytes.fromhex(piezas[i][2:].decode("ascii")) for i in bytesHex).decode(self.pagina, errors="replace")
			actual.append((bytesHex[0], texto))
			for i in bytesHex[1:]:
				actual.append((i, ""))
			bytesHex.clear()

		def cerrarTramo():
			cerrarHex()
			if actual:
				texto = re.sub(r"\s+", " ", "".join(t for _i, t in actual)).strip()
				if any(c.isalpha() for c in texto):
					self.tramos.append(([i for i, _t in actual], texto))
			actual.clear()

		pos = 0
		n = len(datos)
		while pos < n:
			m = _PIEZA.match(datos, pos)
			if not m:
				piezas.append(datos[pos:pos + 1])
				pos += 1
				continue
			bruto = m.group(0)
			palabra, param, hexa, simbolo, llave, saltos, texto = m.groups()
			idx = len(piezas)
			piezas.append(bruto)
			pos = m.end()
			if palabra == b"bin" and param:  # datos binarios: se copian tal cual
				longitud = int(param)
				piezas.append(datos[pos:pos + longitud])
				pos += longitud
				continue
			if llave == b"{":
				cerrarHex()
				pila.append((saltando, uc))
				primeraDelGrupo = True
				continue
			if llave == b"}":
				cerrarHex()
				if pila:
					saltando, uc = pila.pop()
				primeraDelGrupo = False
				pendientes = 0
				continue
			eraPrimera = primeraDelGrupo
			primeraDelGrupo = False
			if saltos:
				continue
			if simbolo == b"*" and eraPrimera:
				saltando = True
				continue
			if palabra is not None:
				p = palabra.decode("ascii")
				if eraPrimera and p in _SALTAR:
					saltando = True
				if saltando:
					continue
				if p == "uc" and param:
					uc = int(param)
				elif p == "u" and param:
					cerrarHex()
					v = int(param)
					actual.append((idx, chr(v + 65536 if v < 0 else v) if 0 <= (v + 65536 if v < 0 else v) < 0x110000 else ""))
					pendientes = uc
				elif p in _CORTES:
					cerrarTramo()
				elif p in _SIMBOLOS:
					cerrarHex()
					actual.append((idx, _SIMBOLOS[p]))
				continue
			if saltando:
				continue
			if hexa is not None:
				if pendientes:
					pendientes -= 1
					actual.append((idx, ""))
					continue
				bytesHex.append(idx)
				continue
			cerrarHex()
			if simbolo is not None:
				s = simbolo.decode("latin-1")
				if s == "~":
					actual.append((idx, "\u00a0"))
				elif s in "\\{}":
					actual.append((idx, s))
				elif s in "-_":
					actual.append((idx, "" if s == "-" else "-"))
				continue
			if texto is not None:
				t = texto.decode(self.pagina, errors="replace")
				if pendientes:
					omitir = min(pendientes, len(t))
					pendientes -= omitir
					# La pieza se divide: los caracteres de reserva van con el \uN anterior.
					piezas[idx] = texto[:omitir]
					piezas.append(texto[omitir:])
					if omitir:
						actual.append((idx, ""))
					if t[omitir:]:
						actual.append((idx + 1, t[omitir:]))
					continue
				actual.append((idx, t))
		cerrarTramo()

	def segmentos(self) -> list:
		return [t for _i, t in self.tramos]

	def reconstruir(self, traducciones: list) -> bytes:
		piezas = list(self.piezas)
		for (indices, _orig), trad in zip(self.tramos, traducciones):
			piezas[indices[0]] = _codificar(trad)
			for i in indices[1:]:
				piezas[i] = b""
		return b"".join(piezas)


def abrirRtf(ruta: str) -> Documento:
	with open(ruta, "rb") as f:
		doc = DocumentoRtf(f.read())

	def escribir(trad, ruta_salida, destino):
		with open(ruta_salida, "wb") as f:
			f.write(doc.reconstruir(trad))

	return Documento("RTF", doc.segmentos(), escribir)
