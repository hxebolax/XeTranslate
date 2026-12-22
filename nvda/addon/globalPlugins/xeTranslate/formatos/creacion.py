# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Crear documentos nuevos con formato a partir de un texto (sin bibliotecas).

Se usa para guardar la traducción de un texto escrito o pegado. El texto se interpreta así:
- Cada línea con texto es un párrafo; las líneas en blanco separan bloques.
- Una línea que empieza por «#», «##» o «###» es un título de ese nivel (como en Markdown).
- Una línea que empieza por «- », «* » o «• » es un elemento de lista.

Formatos: texto (.txt), Markdown (.md), HTML (.html), Word (.docx), OpenDocument (.odt), RTF (.rtf) y
EPUB (.epub). Los archivos generados se abren en Word, LibreOffice, navegadores y lectores de libros.
"""

from __future__ import annotations

import datetime
import re
import uuid
import zipfile

from .marcado import escaparXml
from .rtf import _codificar

FORMATOS_GUARDAR = [
	("Texto", ".txt"), ("Word", ".docx"), ("OpenDocument", ".odt"), ("RTF", ".rtf"),
	("HTML", ".html"), ("EPUB", ".epub"), ("Markdown", ".md"),
]


def bloques(texto: str) -> list:
	"""[(tipo, nivel, texto)] con tipo «t» (título), «l» (lista) o «p» (párrafo)."""
	res = []
	for linea in texto.replace("\r\n", "\n").split("\n"):
		s = linea.strip()
		if not s:
			continue
		m = re.match(r"^(#{1,3})\s+(.*)$", s)
		if m:
			res.append(("t", len(m.group(1)), m.group(2).strip()))
			continue
		m = re.match(r"^[-*•]\s+(.*)$", s)
		if m:
			res.append(("l", 0, m.group(1).strip()))
			continue
		res.append(("p", 0, s))
	return res


def crear(ruta: str, texto: str, titulo: str, idioma: str, ext: str = "") -> None:
	"""ext: formato que se quiere (sin punto); por defecto, la extensión de ruta. Hace falta cuando se
	escribe primero en un archivo temporal («libro (es).html.xtparcial»)."""
	ext = (ext or (ruta.lower().rsplit(".", 1)[-1] if "." in ruta else "txt")).lower().lstrip(".")
	funcion = {"txt": _txt, "md": _md, "html": _html, "htm": _html, "docx": _docx, "odt": _odt, "rtf": _rtf, "epub": _epub}.get(ext, _txt)
	funcion(ruta, bloques(texto), titulo or "XeTranslate", idioma or "und")


def _escribir(ruta: str, datos: bytes) -> None:
	with open(ruta, "wb") as f:
		f.write(datos)


def _txt(ruta, bs, titulo, idioma):
	lineas = []
	for tipo, _n, t in bs:
		lineas.append(("- " + t) if tipo == "l" else t)
		if tipo != "l":
			lineas.append("")
	_escribir(ruta, b"\xef\xbb\xbf" + "\r\n".join(lineas).rstrip().encode("utf-8") + b"\r\n")


def _md(ruta, bs, titulo, idioma):
	lineas = []
	for tipo, n, t in bs:
		lineas.append(("#" * n + " " + t) if tipo == "t" else ("- " + t) if tipo == "l" else t)
		if tipo != "l":
			lineas.append("")
	_escribir(ruta, ("\n".join(lineas).rstrip() + "\n").encode("utf-8"))


def _cuerpoHtml(bs) -> str:
	partes, enLista = [], False
	for tipo, n, t in bs:
		if tipo == "l" and not enLista:
			partes.append("<ul>")
			enLista = True
		elif tipo != "l" and enLista:
			partes.append("</ul>")
			enLista = False
		etiqueta = f"h{n}" if tipo == "t" else "li" if tipo == "l" else "p"
		partes.append(f"<{etiqueta}>{escaparXml(t)}</{etiqueta}>")
	if enLista:
		partes.append("</ul>")
	return "\n".join(partes)


def _html(ruta, bs, titulo, idioma):
	html = (f'<!DOCTYPE html>\n<html lang="{idioma}">\n<head>\n<meta charset="utf-8">\n<title>{escaparXml(titulo)}</title>\n'
		f"</head>\n<body>\n{_cuerpoHtml(bs)}\n</body>\n</html>\n")
	_escribir(ruta, html.encode("utf-8"))


# ---------------------------------------------------------------------- DOCX
def _docx(ruta, bs, titulo, idioma):
	parrafos = []
	for tipo, n, t in bs:
		estilo = f'<w:pPr><w:pStyle w:val="Ttulo{n}"/></w:pPr>' if tipo == "t" else \
			'<w:pPr><w:pStyle w:val="Lista"/></w:pPr>' if tipo == "l" else ""
		texto = ("• " + t) if tipo == "l" else t
		parrafos.append(f'<w:p>{estilo}<w:r><w:t xml:space="preserve">{escaparXml(texto)}</w:t></w:r></w:p>')
	ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
	documento = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {ns}><w:body>{"".join(parrafos)}'
		'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1417" w:right="1701" w:bottom="1417" w:left="1701" '
		'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
	titulos = "".join(
		f'<w:style w:type="paragraph" w:styleId="Ttulo{n}"><w:name w:val="heading {n}"/><w:basedOn w:val="Normal"/>'
		f'<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/>'
		f'<w:outlineLvl w:val="{n - 1}"/></w:pPr><w:rPr><w:b/><w:sz w:val="{36 - 4 * n}"/></w:rPr></w:style>' for n in (1, 2, 3))
	estilos = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:styles {ns}><w:docDefaults><w:rPrDefault><w:rPr>'
		f'<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:lang w:val="{idioma}"/>'
		'</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
		'</w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
		f'{titulos}<w:style w:type="paragraph" w:styleId="Lista"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/>'
		'<w:pPr><w:ind w:left="720"/></w:pPr></w:style></w:styles>')
	tipos = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
		'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
		'<Default Extension="xml" ContentType="application/xml"/>'
		'<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
		'<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
		'<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
	rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
		'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
		'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
		'</Relationships>')
	relsDoc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
		'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
		'</Relationships>')
	ahora = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
	core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties '
		'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
		'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
		f'<dc:title>{escaparXml(titulo)}</dc:title><dc:language>{idioma}</dc:language><dc:creator>XeTranslate</dc:creator>'
		f'<dcterms:created xsi:type="dcterms:W3CDTF">{ahora}</dcterms:created></cp:coreProperties>')
	with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
		z.writestr("[Content_Types].xml", tipos)
		z.writestr("_rels/.rels", rels)
		z.writestr("word/document.xml", documento)
		z.writestr("word/styles.xml", estilos)
		z.writestr("word/_rels/document.xml.rels", relsDoc)
		z.writestr("docProps/core.xml", core)


# ---------------------------------------------------------------------- ODT
def _odt(ruta, bs, titulo, idioma):
	cuerpo, enLista = [], False
	for tipo, n, t in bs:
		if tipo == "l" and not enLista:
			cuerpo.append("<text:list>")
			enLista = True
		elif tipo != "l" and enLista:
			cuerpo.append("</text:list>")
			enLista = False
		if tipo == "t":
			cuerpo.append(f'<text:h text:style-name="Heading_20_{n}" text:outline-level="{n}">{escaparXml(t)}</text:h>')
		elif tipo == "l":
			cuerpo.append(f'<text:list-item><text:p text:style-name="Standard">{escaparXml(t)}</text:p></text:list-item>')
		else:
			cuerpo.append(f'<text:p text:style-name="Standard">{escaparXml(t)}</text:p>')
	if enLista:
		cuerpo.append("</text:list>")
	ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
		'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
		'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" office:version="1.3"')
	lengua, _s, pais = idioma.partition("-")
	contenido = (f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-content {ns}><office:body><office:text>'
		f'{"".join(cuerpo)}</office:text></office:body></office:document-content>')
	titulos = "".join(
		f'<style:style style:name="Heading_20_{n}" style:display-name="Heading {n}" style:family="paragraph" '
		f'style:parent-style-name="Standard" style:next-style-name="Standard" style:default-outline-level="{n}">'
		f'<style:paragraph-properties fo:margin-top="0.4cm" fo:margin-bottom="0.2cm" fo:keep-with-next="always"/>'
		f'<style:text-properties fo:font-size="{20 - 2 * n}pt" fo:font-weight="bold"/></style:style>' for n in (1, 2, 3))
	estilos = (f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-styles {ns}><office:styles>'
		'<style:default-style style:family="paragraph"><style:text-properties '
		f'fo:language="{lengua}"' + (f' fo:country="{pais.upper()}"' if pais else "") + '/></style:default-style>'
		'<style:style style:name="Standard" style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.2cm"/>'
		f'</style:style>{titulos}</office:styles></office:document-styles>')
	meta = (f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-meta {ns}><office:meta><dc:title>{escaparXml(titulo)}</dc:title>'
		f'<dc:language>{idioma}</dc:language><meta:generator>XeTranslate</meta:generator></office:meta></office:document-meta>')
	manifiesto = ('<?xml version="1.0" encoding="UTF-8"?>\n<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
		'manifest:version="1.3"><manifest:file-entry manifest:full-path="/" manifest:version="1.3" '
		'manifest:media-type="application/vnd.oasis.opendocument.text"/>'
		'<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
		'<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>'
		'<manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/></manifest:manifest>')
	with zipfile.ZipFile(ruta, "w") as z:
		z.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.oasis.opendocument.text", zipfile.ZIP_STORED)
		for n, d in (("content.xml", contenido), ("styles.xml", estilos), ("meta.xml", meta), ("META-INF/manifest.xml", manifiesto)):
			z.writestr(n, d, zipfile.ZIP_DEFLATED)


# ---------------------------------------------------------------------- RTF
def _rtf(ruta, bs, titulo, idioma):
	partes = [rb"{\rtf1\ansi\ansicpg1252\deff0{\fonttbl{\f0\fswiss Calibri;}}\viewkind4\uc1" + b"\n"]
	for tipo, n, t in bs:
		if tipo == "t":
			partes.append(b"\\pard\\sb240\\sa120\\keepn\\outlinelevel%d\\b\\fs%d " % (n - 1, 36 - 4 * n) + _codificar(t) + b"\\b0\\fs22\\par\n")
		elif tipo == "l":
			partes.append(b"\\pard\\li720\\sa80\\fs22 \\bullet  " + _codificar(t) + b"\\par\n")
		else:
			partes.append(b"\\pard\\sa160\\fs22 " + _codificar(t) + b"\\par\n")
	partes.append(b"}")
	_escribir(ruta, b"".join(partes))


# ---------------------------------------------------------------------- EPUB
def _epub(ruta, bs, titulo, idioma):
	ident = "urn:uuid:" + str(uuid.uuid4())
	ahora = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
	xhtml = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
		f'xmlns:epub="http://www.idpf.org/2007/ops" lang="{idioma}" xml:lang="{idioma}">\n<head><title>{escaparXml(titulo)}</title></head>\n'
		f"<body>\n{_cuerpoHtml(bs)}\n</body>\n</html>\n")
	titulosIndice = [t for tipo, n, t in bs if tipo == "t" and n == 1] or [titulo]
	nav = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
		f'xmlns:epub="http://www.idpf.org/2007/ops" lang="{idioma}" xml:lang="{idioma}"><head><title>{escaparXml(titulo)}</title></head>'
		f'<body><nav epub:type="toc"><ol>' + "".join(f'<li><a href="texto.xhtml">{escaparXml(t)}</a></li>' for t in titulosIndice[:50])
		+ "</ol></nav></body></html>")
	opf = ('<?xml version="1.0" encoding="utf-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
		'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
		f'<dc:identifier id="id">{ident}</dc:identifier><dc:title>{escaparXml(titulo)}</dc:title><dc:language>{idioma}</dc:language>'
		f'<meta property="dcterms:modified">{ahora}</meta></metadata><manifest>'
		'<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
		'<item id="texto" href="texto.xhtml" media-type="application/xhtml+xml"/></manifest>'
		'<spine><itemref idref="texto"/></spine></package>')
	contenedor = ('<?xml version="1.0" encoding="utf-8"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
		'<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
	with zipfile.ZipFile(ruta, "w") as z:
		z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", zipfile.ZIP_STORED)
		for n, d in (("META-INF/container.xml", contenedor), ("OEBPS/content.opf", opf), ("OEBPS/nav.xhtml", nav),
				("OEBPS/texto.xhtml", xhtml)):
			z.writestr(n, d, zipfile.ZIP_DEFLATED)
