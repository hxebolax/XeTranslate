# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Documentos con marcado: HTML, XHTML, XML, SVG, FB2, XLIFF, Qt TS, RESX, Office Open XML
(DOCX, PPTX, XLSX), OpenDocument (ODT, ODS, ODP y sus versiones planas) y EPUB.

Todo con zipfile y expresiones regulares de la biblioteca estándar. Los archivos ZIP se vuelven a
escribir con las mismas entradas, en el mismo orden y con la misma compresión; solo cambian las
partes con texto. El archivo «mimetype» de EPUB y OpenDocument queda el primero y sin comprimir,
como exigen esos formatos.
"""

from __future__ import annotations

import fnmatch
import html
import posixpath
import re
import zipfile

from .base import Documento, ErrorFormato, escribirBytes, leerTexto
from .datos import esTextoHumano
from .marcado import (
	CRUDOS_HTML, EN_LINEA_HTML, SALTAR_HTML, DocumentoMarcado, Reglas, escaparXml, fijarIdiomaHtml, hayLetras,
)

REGLAS_HTML = Reglas(html=True, enLinea=EN_LINEA_HTML | frozenset(("img", "wbr")), saltar=SALTAR_HTML,
	rupturas=frozenset(("br", "hr")), atributos=frozenset(("alt", "title", "placeholder", "aria-label")))


def _documentoCompuesto(nombre: str, partes: list, escribirPartes) -> Documento:
	"""Une varios DocumentoMarcado (partes de un ZIP) en un solo Documento.

	partes: [(clave, DocumentoMarcado)]; escribirPartes(dict clave -> texto traducido, ruta, destino)."""
	segmentos, cortes = [], []
	for clave, doc in partes:
		seg = doc.segmentos()
		cortes.append((clave, doc, len(segmentos), len(segmentos) + len(seg)))
		segmentos.extend(seg)

	def escribir(trad, ruta, destino):
		textos = {clave: doc.reconstruir(trad[a:b]) for clave, doc, a, b in cortes}
		escribirPartes(textos, ruta, destino)

	return Documento(nombre, segmentos, escribir)


def _reescribirZip(entrada: str, salida: str, cambios: dict) -> None:
	"""Copia un ZIP cambiando solo las entradas indicadas (nombre -> bytes)."""
	with zipfile.ZipFile(entrada) as zin, zipfile.ZipFile(salida, "w") as zout:
		infos = zin.infolist()
		infos.sort(key=lambda i: 0 if i.filename == "mimetype" else 1)  # estable: el resto conserva su orden
		for info in infos:
			datos = cambios.get(info.filename)
			if datos is None:
				datos = zin.read(info.filename)
			nueva = zipfile.ZipInfo(info.filename, date_time=info.date_time)
			nueva.external_attr = info.external_attr
			nueva.compress_type = zipfile.ZIP_STORED if info.filename == "mimetype" else (
				info.compress_type if info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) else zipfile.ZIP_DEFLATED)
			zout.writestr(nueva, datos)


def _abrirZip(ruta: str) -> zipfile.ZipFile:
	try:
		return zipfile.ZipFile(ruta)
	except zipfile.BadZipFile as e:
		raise ErrorFormato("El archivo está dañado o no es del formato que indica su extensión.") from e


# ====================================================================== HTML y XML sueltos
def abrirHtml(ruta: str) -> Documento:
	t = leerTexto(ruta)
	doc = DocumentoMarcado(t.contenido, REGLAS_HTML)

	def escribir(trad, ruta_salida, destino):
		t.guardar(ruta_salida, fijarIdiomaHtml(doc.reconstruir(trad), destino))

	return Documento("HTML", doc.segmentos(), escribir)


def _abrirMarcado(ruta: str, nombre: str, reglas: Reglas, retoque=None) -> Documento:
	t = leerTexto(ruta)
	doc = DocumentoMarcado(t.contenido, reglas)

	def escribir(trad, ruta_salida, destino):
		texto = doc.reconstruir(trad)
		t.guardar(ruta_salida, retoque(texto, destino) if retoque else texto)

	return Documento(nombre, doc.segmentos(), escribir)


def abrirXml(ruta: str) -> Documento:
	# XML genérico (por ejemplo strings.xml de Android): cada elemento con texto es un segmento.
	return _abrirMarcado(ruta, "XML", Reglas(saltarSi={"translatable": "false"}, saltar=frozenset(("script", "style"))))


def abrirSvg(ruta: str) -> Documento:
	reglas = Reglas(enLinea=frozenset(("tspan", "textPath", "a")), textoEn=frozenset(("text", "title", "desc")),
		saltar=frozenset(("style", "script", "metadata")))
	return _abrirMarcado(ruta, "SVG", reglas)


_SALTAR_FB2 = frozenset((
	"binary first-name middle-name last-name nickname home-page email id date version program-used src-url "
	"src-ocr lang src-lang isbn publisher city year genre keywords custom-info").split())


def _idiomaFb2(texto: str, destino: str) -> str:
	return re.sub(r"(<title-info>.*?<lang>)[^<]*(</lang>)", lambda m: m.group(1) + destino + m.group(2), texto, count=1, flags=re.S)


def abrirFb2(ruta: str) -> Documento:
	reglas = Reglas(enLinea=frozenset(("strong", "emphasis", "style", "a", "strikethrough", "sub", "sup", "code")),
		saltar=_SALTAR_FB2)
	return _abrirMarcado(ruta, "FictionBook (FB2)", reglas, _idiomaFb2)


# ====================================================================== XLIFF, Qt TS y RESX
def _textoInterior(fragmento: str) -> str:
	return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragmento))).strip()


def _abrirUnidades(ruta: str, nombre: str, buscar, poner, retoque=None) -> Documento:
	"""buscar(contenido) -> [(inicio, fin, texto original)]; poner(fragmento, traducción) -> fragmento."""
	t = leerTexto(ruta)
	unidades = [u for u in buscar(t.contenido) if hayLetras(u[2])]

	def escribir(trad, ruta_salida, destino):
		texto = t.contenido
		for (ini, fin, _o), tr in sorted(zip(unidades, trad), key=lambda x: -x[0][0]):
			texto = texto[:ini] + poner(texto[ini:fin], tr) + texto[fin:]
		t.guardar(ruta_salida, retoque(texto, destino) if retoque else texto)

	return Documento(nombre, [u[2] for u in unidades], escribir)


def abrirXliff(ruta: str) -> Documento:
	def buscar(c):
		res = []
		for m in re.finditer(r"<(trans-unit|segment)\b[^>]*>.*?</\1>", c, re.S):
			fuente = re.search(r"<source\b[^>]*>(.*?)</source>", m.group(0), re.S)
			if fuente:
				res.append((m.start(), m.end(), _textoInterior(fuente.group(1))))
		return res

	def poner(frag, tr):
		if re.search(r"<target\b", frag):
			return re.sub(r"(<target\b[^>]*?)(?:/>|>.*?</target>)", lambda m: m.group(1) + ">" + escaparXml(tr) + "</target>",
				frag, count=1, flags=re.S)
		return re.sub(r"(</source>)", lambda m: m.group(1) + "<target>" + escaparXml(tr) + "</target>", frag, count=1)

	def retoque(texto, destino):
		texto = re.sub(r"(<file\b[^>]*?)(\s+target-language=\"[^\"]*\")?(\s*/?>)",
			lambda m: m.group(1) + f' target-language="{destino}"' + m.group(3), texto, count=0)
		return re.sub(r"(<xliff\b[^>]*?)(?:\s+trgLang=\"[^\"]*\")?(\s*>)",
			lambda m: m.group(1) + (f' trgLang="{destino}"' if 'version="2' in m.group(1) else "") + m.group(2), texto, count=1)

	return _abrirUnidades(ruta, "XLIFF", buscar, poner, retoque)


def abrirTs(ruta: str) -> Documento:
	t = leerTexto(ruta)
	if "<TS" not in t.contenido[:2000]:
		raise ErrorFormato("Este .ts no es un archivo de traducción de Qt (puede ser TypeScript o vídeo MPEG-TS).")

	def buscar(c):
		res = []
		for m in re.finditer(r"<message\b[^>]*>.*?</message>", c, re.S):
			fuente = re.search(r"<source>(.*?)</source>", m.group(0), re.S)
			if fuente and "<translation" in m.group(0):
				res.append((m.start(), m.end(), _textoInterior(fuente.group(1))))
		return res

	def poner(frag, tr):
		if "<numerusform" in frag:
			return re.sub(r"(<numerusform\b[^>]*>).*?(</numerusform>)", lambda m: m.group(1) + escaparXml(tr) + m.group(2), frag, flags=re.S)
		return re.sub(r"(<translation\b[^>]*?)(?:/>|>.*?</translation>)", lambda m: m.group(1) + ">" + escaparXml(tr) + "</translation>",
			frag, count=1, flags=re.S)

	def retoque(texto, destino):
		return re.sub(r"(<TS\b[^>]*?)(?:\s+language=\"[^\"]*\")?(\s*>)", lambda m: m.group(1) + f' language="{destino}"' + m.group(2),
			texto, count=1)

	return _abrirUnidades(ruta, "Qt Linguist (TS)", buscar, poner, retoque)


def abrirResx(ruta: str) -> Documento:
	def buscar(c):
		res = []
		for m in re.finditer(r"<data\b([^>]*)>.*?</data>", c, re.S):
			atributos = m.group(1)
			if re.search(r"\s(type|mimetype)=", atributos) or re.search(r'name="(>>|\$this\.)', atributos):
				continue
			valor = re.search(r"<value>(.*?)</value>", m.group(0), re.S)
			if valor and esTextoHumano(_textoInterior(valor.group(1))):
				res.append((m.start(), m.end(), html.unescape(valor.group(1)).strip()))
		return res

	def poner(frag, tr):
		return re.sub(r"(<value>).*?(</value>)", lambda m: m.group(1) + escaparXml(tr) + m.group(2), frag, count=1, flags=re.S)

	return _abrirUnidades(ruta, ".NET RESX", buscar, poner)


# ====================================================================== Office Open XML
def _wt(texto: str, destino: str) -> str:
	# Los textos de Word con espacios al principio o al final necesitan xml:space="preserve".
	return texto.replace("<w:t>", '<w:t xml:space="preserve">')


_OFFICE = {
	"docx": ("Word", ["word/document.xml", "word/header*.xml", "word/footer*.xml", "word/footnotes.xml",
		"word/endnotes.xml", "word/comments.xml"],
		Reglas(bloques=frozenset(("w:p",)), textoEn=frozenset(("w:t",)), saltar=frozenset(("w:instrText", "w:delText")),
			rupturas=frozenset(("w:br", "w:tab", "w:cr"))), _wt),
	"pptx": ("PowerPoint", ["ppt/slides/slide*.xml", "ppt/notesSlides/notesSlide*.xml", "ppt/diagrams/data*.xml"],
		Reglas(bloques=frozenset(("a:p",)), textoEn=frozenset(("a:t",)), rupturas=frozenset(("a:br",))), None),
	"xlsx": ("Excel", ["xl/sharedStrings.xml"],
		Reglas(bloques=frozenset(("si",)), textoEn=frozenset(("t",)), saltar=frozenset(("rPh", "phoneticPr"))), None),
}
_OFFICE_HOJAS = Reglas(bloques=frozenset(("is",)), textoEn=frozenset(("t",)))


def abrirOffice(ruta: str, tipo: str) -> Documento:
	nombre, patrones, reglas, retoque = _OFFICE[tipo]
	with _abrirZip(ruta) as z:
		nombres = z.namelist()
		partes = []
		for patron in patrones:
			for n in sorted(fnmatch.filter(nombres, patron)):
				partes.append((n, DocumentoMarcado(z.read(n).decode("utf-8"), reglas)))
		if tipo == "xlsx":
			for n in sorted(fnmatch.filter(nombres, "xl/worksheets/sheet*.xml")):
				contenido = z.read(n).decode("utf-8")
				if "<is>" in contenido:
					partes.append((n, DocumentoMarcado(contenido, _OFFICE_HOJAS)))
	if not partes:
		raise ErrorFormato(f"No se encontró el contenido de {nombre} en el archivo.")

	def escribirPartes(textos, ruta_salida, destino):
		cambios = {n: (retoque(t, destino) if retoque else t).encode("utf-8") for n, t in textos.items()}
		_reescribirZip(ruta, ruta_salida, cambios)

	return _documentoCompuesto(nombre, partes, escribirPartes)


# ====================================================================== OpenDocument
REGLAS_ODF = Reglas(
	bloques=frozenset(("text:p", "text:h")),
	saltar=frozenset(("text:tracked-changes", "office:annotation", "text:note-citation", "text:page-number", "text:page-count",
		"text:date", "text:time", "text:file-name", "text:author-name", "text:sequence", "text:chapter", "dc:creator",
		"dc:date", "office:meta", "office:settings", "office:font-face-decls", "office:automatic-styles")),
	rupturas=frozenset(("text:tab", "text:line-break")),
	espaciadores=frozenset(("text:s",)),
)


def abrirOdf(ruta: str) -> Documento:
	with _abrirZip(ruta) as z:
		nombres = z.namelist()
		partes = [(n, DocumentoMarcado(z.read(n).decode("utf-8"), REGLAS_ODF)) for n in ("content.xml", "styles.xml") if n in nombres]
	if not partes:
		raise ErrorFormato("No se encontró content.xml: el archivo no es un documento OpenDocument válido.")

	def escribirPartes(textos, ruta_salida, destino):
		_reescribirZip(ruta, ruta_salida, {n: t.encode("utf-8") for n, t in textos.items()})

	return _documentoCompuesto("OpenDocument", partes, escribirPartes)


def abrirOdfPlano(ruta: str) -> Documento:
	return _abrirMarcado(ruta, "OpenDocument plano", REGLAS_ODF)


# ====================================================================== EPUB
REGLAS_NCX = Reglas(bloques=frozenset(("text",)), textoEn=frozenset(("text",)), saltar=frozenset(("docAuthor",)))
REGLAS_OPF = Reglas(textoEn=frozenset(("dc:title", "dc:description", "dc:subject")))


def _idiomaOpf(texto: str, destino: str) -> str:
	return re.sub(r"(<dc:language\b[^>]*>)[^<]*(</dc:language>)", lambda m: m.group(1) + destino + m.group(2), texto)


def abrirEpub(ruta: str) -> Documento:
	with _abrirZip(ruta) as z:
		nombres = set(z.namelist())
		if "META-INF/container.xml" not in nombres:
			raise ErrorFormato("Falta META-INF/container.xml: el EPUB está dañado.")
		contenedor = z.read("META-INF/container.xml").decode("utf-8", errors="replace")
		m = re.search(r"full-path=\"([^\"]+)\"", contenedor)
		if not m or m.group(1) not in nombres:
			raise ErrorFormato("El EPUB no indica dónde está su paquete (OPF).")
		rutaOpf = m.group(1)
		opf = z.read(rutaOpf).decode("utf-8", errors="replace")
		carpeta = posixpath.dirname(rutaOpf)
		partes = [(rutaOpf, DocumentoMarcado(opf, REGLAS_OPF))]
		for item in re.finditer(r"<item\b[^>]*>", opf):
			etiqueta = item.group(0)
			href = re.search(r"href=\"([^\"]+)\"", etiqueta)
			tipo = re.search(r"media-type=\"([^\"]+)\"", etiqueta)
			if not href or not tipo:
				continue
			from urllib.parse import unquote
			n = posixpath.normpath(posixpath.join(carpeta, unquote(href.group(1))))
			if n not in nombres:
				continue
			if tipo.group(1) in ("application/xhtml+xml", "text/html"):
				partes.append((n, DocumentoMarcado(z.read(n).decode("utf-8", errors="replace"), REGLAS_HTML)))
			elif tipo.group(1) == "application/x-dtbncx+xml":
				partes.append((n, DocumentoMarcado(z.read(n).decode("utf-8", errors="replace"), REGLAS_NCX)))

	def escribirPartes(textos, ruta_salida, destino):
		cambios = {}
		for n, t in textos.items():
			if n == rutaOpf:
				t = _idiomaOpf(t, destino)
			elif n.lower().endswith((".xhtml", ".html", ".htm", ".xht")) or "<html" in t[:3000]:
				t = fijarIdiomaHtml(t, destino)
			cambios[n] = t.encode("utf-8")
		_reescribirZip(ruta, ruta_salida, cambios)

	return _documentoCompuesto("EPUB", partes, escribirPartes)


__all__ = ["CRUDOS_HTML", "abrirHtml"]
