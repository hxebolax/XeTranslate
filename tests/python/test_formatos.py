# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Formatos de archivo con un traductor simulado (marca cada segmento con «⟦…⟧» en mayúsculas).

Comprueba, para cada formato, que se extrae el texto que hay que traducir y nada más, que el
archivo traducido conserva la estructura (tiempos, etiquetas, claves, entradas ZIP...) y que al
volver a abrirlo tiene los mismos segmentos, ya traducidos.
"""

import importlib
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

import comun

sys.path.insert(0, os.path.join(comun.RAIZ, "nvda", "addon", "globalPlugins", "xeTranslate"))
formatos = importlib.import_module("formatos")


def falso(s):
	return "⟦" + s.upper() + "⟧"


class PruebasFormatos(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.dir = tempfile.mkdtemp(prefix="xt_formatos_")

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.dir, ignore_errors=True)

	def _ida(self, nombre, contenido, esperado, modo="w", codificacion="utf-8", vuelta=True):
		"""Escribe el archivo, lo traduce con el traductor falso y devuelve (segmentos, texto de salida)."""
		ruta = os.path.join(self.dir, nombre)
		if modo == "w":
			with open(ruta, "w", encoding=codificacion, newline="") as f:
				f.write(contenido)
		else:
			with open(ruta, "wb") as f:
				f.write(contenido)
		doc = formatos.abrir(ruta)
		self.assertEqual(doc.segmentos, esperado)
		salida = formatos.nombreSalida(ruta, "en")
		doc.escribir([falso(s) for s in doc.segmentos], salida, "en")
		if vuelta:  # en PO, XLIFF y TS se vuelve a leer el original (msgid, source), no la traducción
			otra = formatos.abrir(salida)
			self.assertEqual(otra.segmentos, [falso(s) for s in esperado])
		return salida

	def _leer(self, ruta, codificacion="utf-8"):
		with open(ruta, encoding=codificacion, newline="") as f:
			return f.read()

	# ------------------------------------------------------------ texto
	def test_txt(self):
		contenido = ("Título del documento\r\n\r\nEsta es una línea larga que forma parte de un párrafo ajustado a setenta\r\n"
			"columnas, como en los libros de texto plano de toda la vida, y sigue aquí.\r\n\r\n"
			"- Primer elemento\r\n- Segundo elemento\r\n\r\n12345\r\n")
		s = self._ida("a.txt", contenido, ["Título del documento",
			"Esta es una línea larga que forma parte de un párrafo ajustado a setenta columnas, como en los libros de texto plano de toda la vida, y sigue aquí.",
			"Primer elemento", "Segundo elemento"], codificacion="cp1252")
		# «⟦» no cabe en Windows-1252: el archivo traducido se guarda en UTF-8 con BOM.
		texto = self._leer(s, "utf-8-sig")
		self.assertIn("\r\n- ⟦PRIMER ELEMENTO⟧\r\n", texto)
		self.assertIn("12345", texto)

	def test_markdown(self):
		contenido = ("---\ntitle: x\n---\n# Título *bonito*\n\nTexto con [un enlace](https://ejemplo.org/a) y `código`.\n\n"
			"```python\nprint('hola')\n```\n\n| Nombre | Edad |\n|---|---|\n| Ana | 30 |\n")
		ruta = os.path.join(self.dir, "a.md")
		with open(ruta, "w", encoding="utf-8") as f:
			f.write(contenido)
		doc = formatos.abrir(ruta)
		self.assertIn("un enlace", doc.segmentos)
		self.assertNotIn("print('hola')", " ".join(doc.segmentos))
		salida = formatos.nombreSalida(ruta, "en")
		doc.escribir([falso(x) for x in doc.segmentos], salida, "en")
		texto = self._leer(salida)
		self.assertIn("](https://ejemplo.org/a)", texto)
		self.assertIn("print('hola')", texto)
		self.assertIn("title: x", texto)
		self.assertTrue(texto.splitlines()[3].startswith("# ⟦"))

	# ------------------------------------------------------------ subtítulos
	def test_srt(self):
		contenido = "1\n00:00:01,000 --> 00:00:03,000\n<i>Hola, ¿qué tal</i>\n<i>estás hoy?</i>\n\n2\n00:00:04,000 --> 00:00:05,000\n♪ ♪\n"
		s = self._ida("a.srt", contenido, ["Hola, ¿qué tal estás hoy?"])
		texto = self._leer(s)
		self.assertIn("00:00:01,000 --> 00:00:03,000\n<i>⟦HOLA,", texto)
		self.assertIn("</i>\n\n2\n", texto)

	def test_vtt_sbv_ass_sub_lrc(self):
		self._ida("a.vtt", "WEBVTT\nKind: captions\n\nNOTE comentario\n\n00:01.000 --> 00:02.000 align:start\n<v Ana>Buenos días\n", ["Buenos días"])
		self._ida("a.sbv", "0:00:01.000,0:00:02.000\nBuenas noches\n\n", ["Buenas noches"])
		ass = ("[Script Info]\nTitle: Prueba\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
			"Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\\an8}Hola,\\Nmundo\n")
		s = self._ida("a.ass", ass, ["Hola, mundo"])
		self.assertIn(",,0,0,0,,{\\an8}⟦HOLA,\\NMUNDO⟧", self._leer(s))
		self._ida("a.sub", "{10}{50}Primera línea|segunda línea\n", ["Primera línea segunda línea"])
		self._ida("a.lrc", "[ti:Canción]\n[00:12.00]Te quiero mucho\n", ["Te quiero mucho"])

	# ------------------------------------------------------------ datos
	def test_csv_json_yaml(self):
		self._ida("a.csv", "nombre;precio;descripción\nmesa;12,50;Mesa de madera\n", ["nombre", "precio", "descripción", "mesa", "Mesa de madera"])
		s = self._ida("a.json", '{\n  "titulo": "Hola mundo",\n  "id": "boton_aceptar",\n  "url": "https://x.org",\n  "n": 3\n}\n', ["Hola mundo"])
		self.assertIn('"id": "boton_aceptar"', self._leer(s))
		s = self._ida("a.yaml", "titulo: Hola mundo  # comentario\nactivo: true\nlista:\n  - Primer paso\ntexto: |\n  Línea de bloque\n",
			["Hola mundo", "Primer paso", "Línea de bloque"])
		self.assertIn("activo: true", self._leer(s))

	def test_po_properties_strings(self):
		po = ('msgid ""\nmsgstr ""\n"Language: es\\n"\n\n#: a.py:1\nmsgid "Abrir archivo"\nmsgstr ""\n\n'
			'msgid "Un archivo"\nmsgid_plural "{n} archivos"\nmsgstr[0] ""\nmsgstr[1] ""\n')
		s = self._ida("a.po", po, ["Abrir archivo", "Un archivo", "{n} archivos"], vuelta=False)
		texto = self._leer(s)
		self.assertIn("Language: en", texto)
		self.assertIn('msgstr "⟦ABRIR ARCHIVO⟧"', texto)
		self.assertIn('msgstr[1] "⟦{N} ARCHIVOS⟧"', texto)
		self._ida("a.properties", "# c\nboton.abrir=Abrir el archivo\nsaludo = Hola \\u00e1rbol\n", ["Abrir el archivo", "Hola árbol"])
		self._ida("a.strings", '/* c */\n"OK_KEY" = "Aceptar cambios";\n', ["Aceptar cambios"])

	def test_po_programacion(self):
		"""Lo que viene de la programación se respeta: letra de acceso, atajo, saltos de los extremos,
		msgctxt, obsoletas, marcas y plurales del idioma de destino."""
		po = ('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=ISO-8859-1\\n"\n"Language: es\\n"\n'
			'"Plural-Forms: nplurals=2; plural=(n != 1);\\n"\n\n'
			'msgctxt "menú"\nmsgid "&Abrir...\\tCtrl+O"\nmsgstr ""\n\n'
			'#, python-brace-format\nmsgid "Decir el con&tenido"\nmsgstr ""\n\n'
			'#, c-format\nmsgid "\\n%d elementos\\n"\nmsgstr ""\n\n'
			'msgid "Un archivo"\nmsgid_plural "{n} archivos"\nmsgstr[0] ""\nmsgstr[1] ""\n\n'
			'msgid "%(n)s"\nmsgstr ""\n\n'
			'#~ msgid "Obsoleta"\n#~ msgstr "Vieja"\n')
		ruta = os.path.join(self.dir, "prog.po")
		with open(ruta, "w", encoding="latin-1", newline="") as f:
			f.write(po)
		doc = formatos.abrir(ruta)
		self.assertEqual(doc.segmentos, ["Abrir...", "Decir el contenido", "%d elementos", "Un archivo", "{n} archivos"])
		traducciones = {"Abrir...": "Open...", "Decir el contenido": "Say the content", "%d elementos": "%d items",
			"Un archivo": "One file", "{n} archivos": "{n} files"}
		salida = os.path.join(self.dir, "prog (ru).po")
		doc.escribir([traducciones[x] for x in doc.segmentos], salida, "ru")
		texto = self._leer(salida)
		self.assertIn('msgctxt "menú"', texto)
		self.assertIn('msgstr "&Open...\\tCtrl+O"', texto)
		self.assertIn('msgstr "Say &the content"', texto)  # misma letra, al principio de una palabra
		self.assertIn('msgstr ""\n"\\n"\n"%d items\\n"', texto)  # varias líneas, como Poedit
		self.assertIn('msgstr[0] "One file"\nmsgstr[1] "{n} files"\nmsgstr[2] "{n} files"', texto)  # ruso: 3 formas
		self.assertIn("Plural-Forms: nplurals=3;", texto)
		self.assertIn("charset=UTF-8", texto)
		self.assertIn("Language: ru", texto)
		self.assertIn('msgid "%(n)s"\nmsgstr "%(n)s"', texto)  # solo marcadores: se copia tal cual
		self.assertIn('#~ msgstr "Vieja"', texto)
		# Japonés: una sola forma.
		salida = os.path.join(self.dir, "prog (ja).po")
		doc.escribir([traducciones[x] for x in doc.segmentos], salida, "ja")
		texto = self._leer(salida)
		self.assertIn('msgstr[0] "{n} files"\n\n', texto)
		self.assertNotIn("msgstr[1]", texto)
		msgfmt = r"C:\Program Files\Poedit\GettextTools\bin\msgfmt.exe"
		if os.path.exists(msgfmt):
			import subprocess
			for nombre in ("prog (ru).po", "prog (ja).po"):
				r = subprocess.run([msgfmt, "--check", "-o", os.devnull, os.path.join(self.dir, nombre)], capture_output=True, text=True)
				self.assertEqual(r.returncode, 0, r.stderr)

	# ------------------------------------------------------------ marcado
	def test_html(self):
		contenido = ('<!DOCTYPE html><html lang="es"><head><title>Mi página</title><style>p{color:red}</style>'
			'<script>if (a < b) alert("x");</script></head><body><h1>Bienvenido</h1>'
			'<p>Esto es <b>muy</b> importante.<br>Segunda línea</p><img src="a.png" alt="Un gato negro">'
			'<pre>no traducir</pre><p>Visite <a href="https://x.org">nuestra web</a>.</p></body></html>')
		s = self._ida("a.html", contenido, ["Mi página", "Bienvenido", "Esto es muy importante.", "Segunda línea",
			"Visite nuestra web.", "Un gato negro"])
		texto = self._leer(s)
		self.assertIn('<html lang="en">', texto)
		self.assertIn('if (a < b) alert("x");', texto)
		self.assertIn("<pre>no traducir</pre>", texto)
		self.assertIn('alt="⟦UN GATO NEGRO⟧"', texto)
		self.assertIn("<p>⟦ESTO ES MUY IMPORTANTE.⟧<b></b><br>⟦SEGUNDA LÍNEA⟧</p>", texto)

	def test_xliff_ts_resx_xml_svg_fb2(self):
		xliff = ('<?xml version="1.0"?><xliff version="1.2"><file source-language="es" target-language="fr"><body>'
			'<trans-unit id="1"><source>Guardar cambios</source></trans-unit>'
			'<trans-unit id="2"><source>Salir</source><target>Sortir</target></trans-unit></body></file></xliff>')
		s = self._ida("a.xlf", xliff, ["Guardar cambios", "Salir"], vuelta=False)
		texto = self._leer(s)
		self.assertIn('target-language="en"', texto)
		self.assertIn("<target>⟦GUARDAR CAMBIOS⟧</target>", texto)
		ts = ('<?xml version="1.0"?><TS version="2.1" language="es"><context><message><source>Abrir</source>'
			'<translation type="unfinished"></translation></message></context></TS>')
		self.assertIn("⟦ABRIR⟧</translation>", self._leer(self._ida("a.ts", ts, ["Abrir"], vuelta=False)))
		resx = ('<root><data name="Titulo" xml:space="preserve"><value>Ventana principal</value></data>'
			'<data name="Icono" type="System.Drawing.Icon"><value>AAAB</value></data></root>')
		self._ida("a.resx", resx, ["Ventana principal"])
		xml = '<resources><string name="a">Hola amigo</string><string name="b" translatable="false">MiApp</string></resources>'
		self._ida("a.xml", xml, ["Hola amigo"])
		svg = '<svg xmlns="http://www.w3.org/2000/svg"><title>Gráfico</title><text x="1">Ventas <tspan>anuales</tspan></text></svg>'
		self._ida("a.svg", svg, ["Gráfico", "Ventas anuales"])
		fb2 = ('<?xml version="1.0" encoding="utf-8"?><FictionBook><description><title-info><author><first-name>Ana</first-name>'
			'</author><book-title>El viaje</book-title><lang>es</lang></title-info></description><body><section><title><p>Capítulo uno</p>'
			'</title><p>Era una <emphasis>noche</emphasis> oscura.</p></section></body><binary id="i">QUJD</binary></FictionBook>')
		s = self._ida("a.fb2", fb2, ["El viaje", "Capítulo uno", "Era una noche oscura."])
		self.assertIn("<lang>en</lang>", self._leer(s))
		self.assertIn("<first-name>Ana</first-name>", self._leer(s))

	# ------------------------------------------------------------ ZIP
	def _zip(self, nombre, entradas):
		ruta = os.path.join(self.dir, nombre)
		with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
			for n, d in entradas:
				z.writestr(zipfile.ZipInfo(n), d, zipfile.ZIP_STORED if n == "mimetype" else zipfile.ZIP_DEFLATED)
		return ruta

	def test_docx(self):
		doc = ('<w:document xmlns:w="w"><w:body><w:p><w:r><w:t>Hola </w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>mundo</w:t></w:r>'
			'<w:r><w:instrText>PAGE</w:instrText></w:r></w:p><w:p><w:r><w:t>Segundo párrafo</w:t></w:r></w:p></w:body></w:document>')
		ruta = self._zip("a.docx", [("[Content_Types].xml", "<Types/>"), ("word/document.xml", doc), ("word/footer1.xml",
			'<w:ftr xmlns:w="w"><w:p><w:r><w:t>Pie de página</w:t></w:r></w:p></w:ftr>')])
		d = formatos.abrir(ruta)
		self.assertEqual(d.segmentos, ["Hola mundo", "Segundo párrafo", "Pie de página"])
		salida = formatos.nombreSalida(ruta, "en")
		d.escribir([falso(x) for x in d.segmentos], salida, "en")
		with zipfile.ZipFile(salida) as z:
			self.assertEqual(z.namelist(), ["[Content_Types].xml", "word/document.xml", "word/footer1.xml"])
			x = z.read("word/document.xml").decode()
		self.assertIn('<w:t xml:space="preserve">⟦HOLA MUNDO⟧</w:t>', x)
		self.assertIn("<w:b/>", x)
		self.assertIn("<w:instrText>PAGE</w:instrText>", x)

	def test_epub_y_odt(self):
		opf = ('<package><metadata><dc:title>Mi libro</dc:title><dc:creator>Autora</dc:creator><dc:language>es</dc:language>'
			'</metadata><manifest><item id="c1" href="cap%201.xhtml" media-type="application/xhtml+xml"/>'
			'<item id="n" href="toc.ncx" media-type="application/x-dtbncx+xml"/></manifest></package>')
		xhtml = ('<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" lang="es" xml:lang="es">'
			'<head><title>Capítulo 1</title></head><body><p>Había una vez un <i>gato</i>.</p></body></html>')
		ncx = '<ncx><docTitle><text>Mi libro</text></docTitle><navMap><navPoint><navLabel><text>Capítulo 1</text></navLabel></navPoint></navMap></ncx>'
		ruta = self._zip("a.epub", [("mimetype", "application/epub+zip"), ("META-INF/container.xml",
			'<container><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>'),
			("OEBPS/content.opf", opf), ("OEBPS/cap 1.xhtml", xhtml), ("OEBPS/toc.ncx", ncx), ("OEBPS/img.png", b"\x89PNG")])
		d = formatos.abrir(ruta)
		self.assertEqual(d.segmentos, ["Mi libro", "Capítulo 1", "Había una vez un gato.", "Mi libro", "Capítulo 1"])
		salida = formatos.nombreSalida(ruta, "en")
		d.escribir([falso(x) for x in d.segmentos], salida, "en")
		with zipfile.ZipFile(salida) as z:
			primera = z.infolist()[0]
			self.assertEqual((primera.filename, primera.compress_type), ("mimetype", zipfile.ZIP_STORED))
			self.assertIn("<dc:language>en</dc:language>", z.read("OEBPS/content.opf").decode())
			self.assertIn("<dc:creator>Autora</dc:creator>", z.read("OEBPS/content.opf").decode())
			x = z.read("OEBPS/cap 1.xhtml").decode()
			self.assertIn('lang="en" xml:lang="en"', x)
			self.assertEqual(z.read("OEBPS/img.png"), b"\x89PNG")
		odt = ('<office:document-content><office:body><office:text><text:h>Título</text:h><text:p>Uno<text:s/>dos '
			'<text:span>tres</text:span><text:tab/>cuatro cinco</text:p><text:p><text:page-number>1</text:page-number></text:p>'
			'</office:text></office:body></office:document-content>')
		ruta = self._zip("a.odt", [("mimetype", "application/vnd.oasis.opendocument.text"), ("content.xml", odt)])
		d = formatos.abrir(ruta)
		self.assertEqual(d.segmentos, ["Título", "Uno dos tres", "cuatro cinco"])

	def test_rtf(self):
		rtf = (rb"{\rtf1\ansi\ansicpg1252\deff0{\fonttbl{\f0 Arial;}}{\colortbl;\red255\green0\blue0;}"
			rb"{\*\generator Prueba;}\pard\b Hola\b0  se\'f1or, \u8364? cien\par"
			rb"{\field{\*\fldinst HYPERLINK \"x\"}{\fldrslt Enlace web}}\par}")
		ruta = os.path.join(self.dir, "a.rtf")
		with open(ruta, "wb") as f:
			f.write(rtf)
		d = formatos.abrir(ruta)
		self.assertEqual(d.segmentos, ["Hola señor, € cien", "Enlace web"])
		salida = formatos.nombreSalida(ruta, "ru")
		d.escribir(["Привет", "Ссылка"], salida, "ru")
		with open(salida, "rb") as f:
			datos = f.read()
		self.assertIn(rb"\fonttbl{\f0 Arial;}", datos)
		self.assertIn(rb"HYPERLINK", datos)
		self.assertEqual(formatos.abrir(salida).segmentos, ["Привет", "Ссылка"])

	def test_formato_no_admitido(self):
		with self.assertRaises(formatos.ErrorFormato):
			formatos.abrir(os.path.join(self.dir, "a.doc"))

	def test_pdf_capa_de_texto(self):
		"""PDF reales generados por Edge (Skia: Td por trozos, ToUnicode) y por Word (flujos de objetos)."""
		datos = os.path.join(os.path.dirname(__file__), "datos")
		doc = formatos.abrir(os.path.join(datos, "edge.pdf"))
		self.assertEqual(doc.segmentos[:2], ["User Guide", "Welcome to the program. This guide explains how to install the "
			"application and configure its main options in a few minutes."])
		self.assertIn("Choose your language.", doc.segmentos)
		self.assertEqual(doc.segmentos[-1], "Second page: thank you for reading this short document about café, naïve and résumé.")
		salida = os.path.join(self.dir, "edge (es).html")
		doc.escribir([s.upper() for s in doc.segmentos], salida, "es")
		with open(salida, encoding="utf-8") as f:
			html = f.read()
		self.assertIn('lang="es"', html)
		self.assertIn("<h2>— 2 —</h2>", html)  # una sección por página
		self.assertIn("<p>WELCOME TO THE PROGRAM.", html)
		doc = formatos.abrir(os.path.join(datos, "word.pdf"))
		self.assertEqual(doc.segmentos, ["Instrucciones de instalación", "Abra el archivo de configuración y pulse Aceptar para "
			"continuar. Si aparece un mensaje de error, reinicie el equipo.", "Segundo párrafo con acentos: canción, pingüino, año y corazón."])
		self.assertTrue(formatos.nombreSalida(os.path.join(self.dir, "libro.pdf"), "en").endswith("libro (en).html"))

	def test_pdf_protegido_y_escaneado(self):
		cifrado = os.path.join(self.dir, "cifrado.pdf")
		with open(cifrado, "wb") as f:
			f.write(b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R /Encrypt 5 0 R >>\n%%EOF")
		with self.assertRaises(formatos.ErrorFormato):
			formatos.abrir(cifrado)
		escaneado = os.path.join(self.dir, "escaneado.pdf")
		with open(escaneado, "wb") as f:
			f.write(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] >>\nendobj\n"
				b"3 0 obj\n<< /Type /Page /Contents 4 0 R >>\nendobj\n4 0 obj\n<< /Length 8 >>\nstream\nq Q q Q \nendstream\nendobj\n%%EOF")
		pdf = formatos.pdf
		self.assertFalse(pdf.tieneTexto(escaneado))
		with self.assertRaises(formatos.ErrorFormato):
			formatos.abrir(escaneado)


if __name__ == "__main__":
	unittest.main()
