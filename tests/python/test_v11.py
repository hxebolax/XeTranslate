# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Pruebas de las piezas de la versión 1.1 que no necesitan NVDA en marcha.

- diccionario.py: lector StarDict (.idx.gz, .dict.dz, offsets de 32 y 64 bits), verificación de
  tamaño y SHA-512, extracción segura del .tar.xz (rechaza rutas absolutas, «..» y enlaces).
- funciones.bloquesPagina / htmlPagina: página de modo exploración a HTML con encabezados y listas.
- ocr.imagenesPdf: JPEG de un PDF escaneado, sin bibliotecas.
"""

import gzip
import hashlib
import importlib
import io
import os
import shutil
import struct
import sys
import tarfile
import tempfile
import types
import unittest

import comun
import test_interceptor as ti


def _stardict(carpeta, nombre, entradas, bits=32, comprimir=True):
	"""Crea un diccionario StarDict mínimo. entradas: {palabra: definición}."""
	os.makedirs(carpeta, exist_ok=True)
	datos = b""
	idx = b""
	for palabra in sorted(entradas, key=lambda p: p.encode("utf-8")):
		d = entradas[palabra].encode("utf-8")
		idx += palabra.encode("utf-8") + b"\0" + struct.pack(">Q" if bits == 64 else ">I", len(datos)) + struct.pack(">I", len(d))
		datos += d
	ifo = f"StarDict's dict ifo file\nversion=3.0.0\nwordcount={len(entradas)}\nbookname={nombre}\nsametypesequence=m\n"
	if bits == 64:
		ifo += "idxoffsetbits=64\n"
	with open(os.path.join(carpeta, nombre + ".ifo"), "w", encoding="utf-8") as f:
		f.write(ifo)
	if comprimir:
		with gzip.open(os.path.join(carpeta, nombre + ".idx.gz"), "wb") as f:
			f.write(idx)
		with gzip.open(os.path.join(carpeta, nombre + ".dict.dz"), "wb") as f:
			f.write(datos)
	else:
		with open(os.path.join(carpeta, nombre + ".idx"), "wb") as f:
			f.write(idx)
		with open(os.path.join(carpeta, nombre + ".dict"), "wb") as f:
			f.write(datos)


def _leer(ruta):
	with open(ruta, "rb") as f:
		return f.read()


def setUpModule():
	ti.setUpModule()
	m = sys.modules
	# Lo que funciones.py necesita además de la simulación del interceptor.

	class FieldCommand:
		def __init__(self, command, field):
			self.command = command
			self.field = field
	m["textInfos"] = types.SimpleNamespace(FieldCommand=FieldCommand, POSITION_ALL="all", POSITION_SELECTION="sel", UNIT_WORD="word")
	m["ui"] = types.SimpleNamespace(message=lambda t: None, browseableMessage=lambda *a, **k: None)
	import enum

	class Role(enum.Enum):
		HEADING = 1
		LIST = 2
		LISTITEM = 3
		PARAGRAPH = 4
		BLOCKQUOTE = 5
		TABLECELL = 6
		TABLECOLUMNHEADER = 7
		TABLEROWHEADER = 8
		LINK = 9
	m["controlTypes"] = types.SimpleNamespace(Role=Role, State=m["controlTypes"].State)
	m.setdefault("contentRecog", types.ModuleType("contentRecog"))


def tearDownModule():
	ti.tearDownModule()


class PruebasDiccionario(unittest.TestCase):
	def setUp(self):
		self.tmp = tempfile.mkdtemp(prefix="xt_dic_")
		self.d = importlib.import_module("xeTranslate.diccionario")
		self.d.cerrarTodos()

	def tearDown(self):
		self.d.cerrarTodos()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_lector_comprimido_y_plurales(self):
		_stardict(os.path.join(self.tmp, "eng-spa"), "eng-spa", {
			"house": "/haʊs/\nnoun\ncasa\nhogar", "city": "ciudad", "run": "<b>correr</b><br>carrera &amp; marcha"})
		dic = self.d.StarDict(os.path.join(self.tmp, "eng-spa"))
		self.assertEqual(dic.buscar("House"), ["noun\ncasa\nhogar"])  # sin la línea de pronunciación
		self.assertEqual(dic.buscar("houses"), ["noun\ncasa\nhogar"])
		self.assertEqual(dic.buscar("cities"), ["ciudad"])
		self.assertEqual(dic.buscar("run."), ["correr\ncarrera & marcha"])  # HTML limpio
		self.assertEqual(dic.buscar("xyzzy"), [])

	def test_offsets_64_bits_sin_comprimir(self):
		_stardict(os.path.join(self.tmp, "fra-eng"), "fra-eng", {"maison": "house", "chat": "cat"}, bits=64, comprimir=False)
		self.assertEqual(self.d.StarDict(os.path.join(self.tmp, "fra-eng")).buscar("chat"), ["cat"])

	def _paquete(self, miembros):
		"""tar.xz en memoria con (nombre, bytes, tipo)."""
		bufer = io.BytesIO()
		with tarfile.open(fileobj=bufer, mode="w:xz") as tar:
			for nombre, datos, tipo in miembros:
				info = tarfile.TarInfo(nombre)
				info.type = tipo
				if tipo == tarfile.SYMTYPE:
					info.linkname = "/etc/passwd"
				else:
					info.size = len(datos)
				tar.addfile(info, io.BytesIO(datos) if tipo == tarfile.REGTYPE else None)
		return bufer.getvalue()

	def _instalarCon(self, paquete, sha=None, tamano=None):
		class Respuesta(io.BytesIO):
			def __enter__(self):
				return self

			def __exit__(self, *a):
				return False
		anterior = self.d._abrir
		self.d._abrir = lambda url, timeout=30: Respuesta(paquete)
		try:
			entrada = {"nombre": "eng-spa", "origen": "eng", "destino": "spa", "url": "https://download.freedict.org/x.tar.xz",
				"tamano": len(paquete) if tamano is None else tamano, "sha512": sha or hashlib.sha512(paquete).hexdigest()}
			return self.d.instalar(entrada, self.tmp)
		finally:
			self.d._abrir = anterior

	def test_instalacion_segura(self):
		fuente = tempfile.mkdtemp(prefix="xt_fuente_")
		self.addCleanup(shutil.rmtree, fuente, True)
		_stardict(fuente, "eng-spa", {"house": "casa"})
		miembros = [("eng-spa/" + n, _leer(os.path.join(fuente, n)), tarfile.REGTYPE) for n in os.listdir(fuente)]
		miembros += [("../../fuera.txt", b"malo", tarfile.REGTYPE), ("/abs/eng-spa.ifo", b"malo", tarfile.REGTYPE),
			("eng-spa/enlace.dict", b"", tarfile.SYMTYPE), ("eng-spa/COPYING", b"GPL", tarfile.REGTYPE)]
		ruta = self._instalarCon(self._paquete(miembros))
		self.assertFalse(os.path.exists(os.path.join(self.tmp, "..", "fuera.txt")))
		self.assertNotIn("enlace.dict", os.listdir(ruta))
		self.assertIn("COPYING", os.listdir(ruta))
		self.assertEqual([i["nombre"] for i in self.d.instalados(self.tmp)], ["eng-spa"])
		self.assertEqual(self.d.buscar(self.tmp, "house", "eng", "spa")[1], ["casa"])
		self.assertEqual(self.d.buscar(self.tmp, "house", "eng", "fra"), ("", []))

	def test_suma_y_tamano_incorrectos(self):
		fuente = tempfile.mkdtemp(prefix="xt_fuente_")
		self.addCleanup(shutil.rmtree, fuente, True)
		_stardict(fuente, "eng-spa", {"house": "casa"})
		paquete = self._paquete([("eng-spa/" + n, _leer(os.path.join(fuente, n)), tarfile.REGTYPE) for n in os.listdir(fuente)])
		with self.assertRaises(self.d.ErrorDiccionario):
			self._instalarCon(paquete, sha="0" * 128)
		with self.assertRaises(self.d.ErrorDiccionario):
			self._instalarCon(paquete, tamano=len(paquete) + 5)
		self.assertEqual(self.d.instalados(self.tmp), [])
		self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith((".descarga", ".extrayendo")) and n.startswith("eng")])

	def test_dominios_permitidos(self):
		with self.assertRaises(self.d.ErrorDiccionario):
			self.d._abrir("https://evil.example.com/freedict.org.tar.xz")
		with self.assertRaises(self.d.ErrorDiccionario):
			self.d._abrir("http://download.freedict.org/x")  # sin HTTPS

	def test_catalogo(self):
		lista = [{"name": "eng-spa", "headwords": "5000", "releases": [
			{"platform": "stardict", "URL": "https://download.freedict.org/a.tar.xz", "checksum": "a" * 128, "size": "100", "version": "1"},
			{"platform": "src", "URL": "x", "checksum": "b" * 128}]},
			{"name": "sin-stardict", "releases": [{"platform": "dictd", "checksum": "c" * 128}]},
			{"software": "metadatos sin nombre"}]
		e = self.d.entradas(lista)
		self.assertEqual(len(e), 1)
		self.assertEqual((e[0]["origen"], e[0]["destino"], e[0]["tamano"], e[0]["palabras"]), ("eng", "spa", 100, 5000))


class PruebasPagina(unittest.TestCase):
	def test_bloques_y_html(self):
		f = importlib.import_module("xeTranslate.funciones")
		FC = sys.modules["textInfos"].FieldCommand
		Role = sys.modules["controlTypes"].Role

		class Info:
			def getTextWithFields(self):
				return [
					FC("controlStart", {"role": Role.HEADING, "level": "1"}), "Welcome", FC("controlEnd", None),
					"First paragraph.\nSecond paragraph.",
					FC("controlStart", {"role": Role.LIST}),
					FC("controlStart", {"role": Role.LISTITEM}), "One", FC("controlEnd", None),
					FC("controlStart", {"role": Role.LISTITEM}), FC("controlStart", {"role": Role.LINK}), "Two", FC("controlEnd", None),
					FC("controlEnd", None),
					FC("controlEnd", None),
					FC("controlStart", {"role": Role.HEADING, "level": 9}), "Deep <tag>", FC("controlEnd", None),
				]
		bloques = f.bloquesPagina(Info())
		self.assertEqual(bloques, [("h1", "Welcome"), ("p", "First paragraph."), ("p", "Second paragraph."),
			("li", "One"), ("li", "Two"), ("h6", "Deep <tag>")])
		html = f.htmlPagina("Title", bloques, ["Bienvenida", "Primer párrafo.", "Segundo párrafo.", "Uno", "Dos", "Hondo <etiqueta>"])
		self.assertEqual(html, "<h1>Title</h1><h1>Bienvenida</h1><p>Primer párrafo.</p><p>Segundo párrafo.</p>"
			"<ul><li>Uno</li><li>Dos</li></ul><h6>Hondo &lt;etiqueta&gt;</h6>")


class PruebasPdf(unittest.TestCase):
	def test_jpeg_de_pdf_escaneado(self):
		ocr = importlib.import_module("xeTranslate.ocr")
		jpeg1 = b"\xff\xd8\xff\xe0" + b"pagina1" + b"\xff\xd9"
		jpeg2 = b"\xff\xd8\xff\xe0" + b"pagina2" + b"\xff\xd9"
		pdf = (b"%PDF-1.4\n1 0 obj\n<< /Type /XObject /Subtype /Image /Filter /DCTDecode /Length " + str(len(jpeg1)).encode()
			+ b" >>\nstream\n" + jpeg1 + b"\nendstream\nendobj\n2 0 obj\n<< /Subtype /Image /Filter /CCITTFaxDecode /Length 3 >>\n"
			b"stream\nabc\nendstream\nendobj\n3 0 obj\n<</Subtype/Image/Filter/DCTDecode/Length 99 0 R>>\nstream\n" + jpeg2
			+ b"\nendstream\nendobj\n%%EOF")
		tmp = tempfile.mkdtemp(prefix="xt_pdf_")
		try:
			ruta = os.path.join(tmp, "escaneado.pdf")
			with open(ruta, "wb") as fh:
				fh.write(pdf)
			imagenes = ocr.imagenesPdf(ruta)
		finally:
			shutil.rmtree(tmp, ignore_errors=True)
		self.assertEqual(len(imagenes), 2)  # el CCITT se omite
		self.assertEqual(imagenes[0], jpeg1)
		self.assertTrue(imagenes[1].startswith(jpeg2))


if __name__ == "__main__":
	unittest.main()
