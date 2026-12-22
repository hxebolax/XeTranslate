# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Piezas comunes de los formatos: documento traducible y lectura de texto con su codificación."""

from __future__ import annotations

import codecs
import os
import re
from dataclasses import dataclass
from typing import Callable


class ErrorFormato(Exception):
	"""El archivo no se puede leer o no tiene el formato esperado."""


@dataclass
class Documento:
	"""Segmentos que hay que traducir y la función que escribe el archivo traducido.

	escribir(traducciones, ruta, destino) recibe una traducción por segmento, en el mismo orden.
	"""

	formato: str
	segmentos: list
	escribir: Callable[[list, str, str], None]


@dataclass
class Texto:
	"""Texto leído de un archivo con lo necesario para escribirlo igual: codificación, BOM y saltos."""

	contenido: str
	codificacion: str
	bom: bytes
	salto: str

	def guardar(self, ruta: str, contenido: str) -> None:
		contenido = contenido.replace("\r\n", "\n").replace("\n", self.salto)
		cod = self.codificacion
		try:
			datos = contenido.encode(cod)
		except UnicodeEncodeError:
			# La traducción tiene caracteres que no caben en la codificación original (por ejemplo,
			# un texto en Windows-1252 traducido al ruso): se guarda en UTF-8 con BOM.
			datos = codecs.BOM_UTF8 + contenido.encode("utf-8")
			escribirBytes(ruta, datos)
			return
		escribirBytes(ruta, self.bom + datos)


def escribirBytes(ruta: str, datos: bytes) -> None:
	with open(ruta, "wb") as f:
		f.write(datos)


def decodificar(datos: bytes) -> Texto:
	"""Detecta la codificación: BOM, UTF-8 y, si no, Windows-1252 (que nunca falla)."""
	for bom, cod in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF32_LE, "utf-32-le"), (codecs.BOM_UTF32_BE, "utf-32-be"),
			(codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")):
		if datos.startswith(bom):
			contenido = datos[len(bom):].decode(cod, errors="replace")
			return Texto(contenido, cod, bom, _salto(contenido))
	# UTF-16 sin BOM: muchos ceros alternos.
	if len(datos) >= 4 and datos[1:200:2].count(0) > len(datos[1:200:2]) * 0.7:
		contenido = datos.decode("utf-16-le", errors="replace")
		return Texto(contenido, "utf-16-le", b"", _salto(contenido))
	try:
		contenido = datos.decode("utf-8")
		cod = "utf-8"
	except UnicodeDecodeError:
		contenido = datos.decode("cp1252", errors="replace")
		cod = "cp1252"
	return Texto(contenido, cod, b"", _salto(contenido))


def leerTexto(ruta: str) -> Texto:
	with open(ruta, "rb") as f:
		return decodificar(f.read())


def _salto(contenido: str) -> str:
	return "\r\n" if "\r\n" in contenido[:20000] else "\n"


def normalizarSaltos(texto: str) -> str:
	return texto.replace("\r\n", "\n").replace("\r", "\n")


def repartirLineas(texto: str, n: int) -> list:
	"""Reparte un texto en n líneas de longitud parecida, cortando entre palabras (subtítulos)."""
	palabras = texto.split()
	if n <= 1 or len(palabras) < 2:
		return [texto]
	n = min(n, len(palabras))
	# Posición (en caracteres) donde termina cada palabra, contando un espacio entre palabras.
	finales, pos = [], 0
	for p in palabras:
		pos += len(p)
		finales.append(pos)
		pos += 1
	total = finales[-1]
	cortes, desde = [], 0
	for k in range(1, n):
		objetivo = total * k / n
		mejor = min(range(desde, len(palabras) - (n - k)), key=lambda w: abs(finales[w] - objetivo))
		cortes.append(mejor + 1)
		desde = mejor + 1
	limites = [0] + cortes + [len(palabras)]
	return [" ".join(palabras[a:b]) for a, b in zip(limites, limites[1:])]


# Formatos cuya traducción se guarda como documento nuevo (HTML por defecto; se puede elegir otro).
EXT_IMAGEN = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff")
EXT_NUEVO_DOCUMENTO = (".pdf",) + EXT_IMAGEN


def nombreSalida(ruta: str, destino: str) -> str:
	"""«libro.epub» traducido al inglés: «libro (en).epub» junto al original, sin pisar nada."""
	base, ext = os.path.splitext(ruta)
	if ext.lower() in EXT_NUEVO_DOCUMENTO:
		ext = ".html"  # un PDF o una imagen no se reescriben: la traducción es un documento nuevo
	base = re.sub(r" \([a-z]{2,3}(-[A-Za-z]+)?\)$", "", base)
	candidato = f"{base} ({destino}){ext}"
	n = 2
	while os.path.exists(candidato):
		candidato = f"{base} ({destino}) {n}{ext}"
		n += 1
	return candidato
