# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Formatos de archivo que XeTranslate puede traducir, todos sin bibliotecas externas.

Cada formato se abre con abrir(ruta), que devuelve un Documento con los segmentos que hay que
traducir y la función que escribe el archivo traducido conservando su estructura y formato.
Este paquete no depende de NVDA ni de wx: se prueba con Python normal.
"""

from __future__ import annotations

import os

from . import datos, documentos, pdf, rtf, subtitulos, texto
from .base import Documento, ErrorFormato, nombreSalida

# (grupo, descripción, extensiones, función)
FORMATOS = [
	("Libros", "EPUB", (".epub",), documentos.abrirEpub),
	("Libros", "FictionBook", (".fb2",), documentos.abrirFb2),
	("Documentos", "Word", (".docx", ".docm", ".dotx", ".dotm"), lambda r: documentos.abrirOffice(r, "docx")),
	("Documentos", "OpenDocument texto", (".odt", ".ott"), documentos.abrirOdf),
	("Documentos", "OpenDocument plano", (".fodt", ".fods", ".fodp"), documentos.abrirOdfPlano),
	("Documentos", "RTF", (".rtf",), rtf.abrirRtf),
	("Documentos", "Texto", (".txt", ".text", ".nfo", ".me"), texto.abrirTxt),
	("Documentos", "Markdown", (".md", ".markdown", ".mdown", ".mkd"), texto.abrirMd),
	("Documentos", "PDF", (".pdf",), pdf.abrirPdf),
	("Presentaciones y hojas", "PowerPoint", (".pptx", ".pptm", ".ppsx", ".potx"), lambda r: documentos.abrirOffice(r, "pptx")),
	("Presentaciones y hojas", "Excel", (".xlsx", ".xlsm", ".xltx"), lambda r: documentos.abrirOffice(r, "xlsx")),
	("Presentaciones y hojas", "OpenDocument hoja y presentación", (".ods", ".odp", ".ots", ".otp"), documentos.abrirOdf),
	("Presentaciones y hojas", "CSV", (".csv",), datos.abrirCsv),
	("Presentaciones y hojas", "TSV", (".tsv", ".tab"), datos.abrirTsv),
	("Web", "HTML", (".html", ".htm", ".xhtml", ".xht", ".shtml"), documentos.abrirHtml),
	("Web", "SVG", (".svg",), documentos.abrirSvg),
	("Web", "XML", (".xml",), documentos.abrirXml),
	("Subtítulos", "SubRip", (".srt",), subtitulos.abrirSrt),
	("Subtítulos", "WebVTT", (".vtt",), subtitulos.abrirVtt),
	("Subtítulos", "YouTube SBV", (".sbv",), subtitulos.abrirSbv),
	("Subtítulos", "ASS/SSA", (".ass", ".ssa"), subtitulos.abrirAss),
	("Subtítulos", "MicroDVD", (".sub",), subtitulos.abrirSub),
	("Subtítulos", "Letras LRC", (".lrc",), subtitulos.abrirLrc),
	("Localización", "gettext", (".po", ".pot"), datos.abrirPo),
	("Localización", "XLIFF", (".xliff", ".xlf"), documentos.abrirXliff),
	("Localización", "Qt Linguist", (".ts",), documentos.abrirTs),
	("Localización", ".NET RESX", (".resx",), documentos.abrirResx),
	("Localización", "Java properties", (".properties",), datos.abrirProperties),
	("Localización", "Apple strings", (".strings",), datos.abrirStrings),
	("Localización", "JSON", (".json",), datos.abrirJson),
	("Localización", "YAML", (".yaml", ".yml"), datos.abrirYaml),
]

_POR_EXTENSION = {ext: f for _g, _d, exts, f in FORMATOS for ext in exts}


def extensiones() -> list:
	return sorted(_POR_EXTENSION)


def admitido(ruta: str) -> bool:
	return os.path.splitext(ruta)[1].lower() in _POR_EXTENSION


def abrir(ruta: str) -> Documento:
	"""Abre un archivo y devuelve sus segmentos. Lanza ErrorFormato si no se puede."""
	ext = os.path.splitext(ruta)[1].lower()
	funcion = _POR_EXTENSION.get(ext)
	if funcion is None:
		raise ErrorFormato(f"El formato {ext or 'sin extensión'} no está admitido.")
	try:
		return funcion(ruta)
	except ErrorFormato:
		raise
	except (UnicodeDecodeError, ValueError, KeyError, IndexError) as e:
		raise ErrorFormato(f"No se pudo leer el archivo: {e}") from e


def comodinDialogo(todos: str, porGrupo: bool = True) -> str:
	"""Filtro para wx.FileDialog: primero todos los admitidos, después un filtro por formato."""
	partes = [f"{todos}|" + ";".join("*" + e for e in extensiones())]
	for _g, desc, exts, _f in FORMATOS:
		partes.append(f"{desc} ({', '.join(exts)})|" + ";".join("*" + e for e in exts))
	return "|".join(partes)


__all__ = ["FORMATOS", "Documento", "ErrorFormato", "abrir", "admitido", "comodinDialogo", "extensiones", "nombreSalida"]
