# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Motor de traducción de archivos con la DLL y modelos reales: traducción, texto en memoria,
cancelación (sin archivos a medias), errores y documentos nuevos con formato."""

import importlib
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
import zipfile

import comun

pkg = types.ModuleType("xeTranslate")
pkg.__path__ = [os.path.join(comun.RAIZ, "nvda", "addon", "globalPlugins", "xeTranslate")]
sys.modules.setdefault("xeTranslate", pkg)
ta = importlib.import_module("xeTranslate.traductor_archivos")
xtmod = importlib.import_module("xeTranslate.xetranslate")
formatos = importlib.import_module("xeTranslate.formatos")
texto_mod = importlib.import_module("xeTranslate.formatos.texto")
creacion = importlib.import_module("xeTranslate.formatos.creacion")


def setUpModule():
	global xt, TMP
	xt = xtmod.XeTranslate(comun.DATOS, config={"network_enabled": False, "workers": 2}, dll_path=comun.DLL)
	TMP = tempfile.mkdtemp(prefix="xt_archivos_")


def tearDownModule():
	xt.close()
	shutil.rmtree(TMP, ignore_errors=True)


def traducir(entrada, salida, origen="auto", destino="en", documento=None, cancelarEn=0.0, comparar=None):
	fin, progresos = [], []
	t = ta.TraduccionArchivo(xt, entrada, salida, origen, destino, progresos.append, fin.append, documento=documento,
		comparar=comparar)
	t.start()
	if cancelarEn:
		time.sleep(cancelarEn)
		t.cancelar()
	t.esperar(600)
	return fin[0], progresos


class PruebasTraductorArchivos(unittest.TestCase):
	def test_pdf_con_comparacion(self):
		ruta = os.path.join(TMP, "guia.pdf")
		shutil.copy(os.path.join(os.path.dirname(__file__), "datos", "edge.pdf"), ruta)
		salida = formatos.nombreSalida(ruta, "es")
		self.assertTrue(salida.endswith("guia (es).html"))
		r, _p = traducir(ruta, salida, "auto", "es", comparar=("Comparación: guia.pdf", "Original", "Traducción"))
		self.assertTrue(r.correcto, r.error)
		self.assertEqual(r.origen, "en")
		with open(salida, encoding="utf-8") as f:
			html = f.read()
		self.assertIn("<h2>— 2 —</h2>", html)
		self.assertIn("programa", html.lower())
		comparacion = ta.rutaComparacion(salida)
		with open(comparacion, encoding="utf-8") as f:
			tabla = f.read()
		self.assertIn('<th scope="col">Original</th><th scope="col">Traducción</th>', tabla)
		self.assertIn('<td lang="en">User Guide</td>', tabla)
		self.assertEqual(tabla.count("<tr><td"), 6)

	def test_html_es_en(self):
		ruta = os.path.join(TMP, "pagina.html")
		with open(ruta, "w", encoding="utf-8") as f:
			f.write('<html lang="es"><body><h1>Bienvenidos a la tienda</h1><p>Hoy tenemos <b>descuentos</b> en todos los libros.</p>'
				'<p>Hoy tenemos <b>descuentos</b> en todos los libros.</p></body></html>')
		salida = formatos.nombreSalida(ruta, "en")
		r, progresos = traducir(ruta, salida)
		self.assertTrue(r.correcto, r.error)
		self.assertEqual(r.origen, "es")
		self.assertEqual(r.segmentos, 3)
		with open(salida, encoding="utf-8") as f:
			texto = f.read()
		self.assertIn('lang="en"', texto)
		self.assertIn("store", texto.lower())
		self.assertEqual([p.fase for p in progresos][:2], ["leyendo", "detectando"])
		self.assertEqual(progresos[-1].fase, "guardando")
		self.assertEqual(progresos[-2].porcentaje, 100)
		# Los repetidos se traducen una vez: 2 segmentos únicos de 3.
		self.assertEqual(progresos[-1].totalSegmentos, 2)

	def test_texto_en_memoria(self):
		doc = texto_mod.documentoDeTexto("# Informe anual\n\n- El equipo creció mucho.\n  Gracias a todos por el esfuerzo.\n")
		r, _p = traducir(None, None, "es", "en", documento=doc)
		self.assertTrue(r.correcto, r.error)
		lineas = r.texto.split("\n")
		self.assertTrue(lineas[0].startswith("# "))
		self.assertEqual(lineas[1], "")
		self.assertTrue(lineas[2].startswith("- "))
		self.assertTrue(lineas[3].startswith("  "))
		self.assertIn("report", r.texto.lower())

	def test_cancelar_no_deja_nada(self):
		ruta = os.path.join(TMP, "largo.txt")
		with open(ruta, "w", encoding="utf-8") as f:
			f.write("\n\n".join(f"Este es el párrafo número {i} de un documento muy largo que hay que traducir." for i in range(3000)))
		salida = formatos.nombreSalida(ruta, "en")
		r, progresos = traducir(ruta, salida, "es", "en", cancelarEn=1.5)
		self.assertTrue(r.cancelado)
		self.assertFalse(r.correcto)
		self.assertFalse(os.path.exists(salida))
		self.assertFalse(os.path.exists(salida + ".xtparcial"))
		self.assertLess(r.segundos, 5, "la cancelación debe ser casi inmediata")
		self.assertLess(progresos[-1].porcentaje, 100)

	def test_errores_claros(self):
		ruta = os.path.join(TMP, "ingles.txt")
		with open(ruta, "w", encoding="utf-8") as f:
			f.write("This text is already written in English, so there is nothing to translate here.")
		r, _p = traducir(ruta, os.path.join(TMP, "x.txt"), "auto", "en")
		self.assertFalse(r.correcto)
		self.assertIn("idioma de destino", r.error)
		r, _p = traducir(ruta, os.path.join(TMP, "y.txt"), "en", "az")  # no hay modelo inglés -> azerí
		self.assertFalse(r.correcto)
		self.assertTrue(r.error)
		danado = os.path.join(TMP, "roto.docx")
		with open(danado, "wb") as f:
			f.write(b"esto no es un zip")
		r, _p = traducir(danado, os.path.join(TMP, "z.docx"), "es", "en")
		self.assertFalse(r.correcto)
		self.assertIn("dañado", r.error)
		self.assertFalse(os.path.exists(os.path.join(TMP, "z.docx")))

	def test_crear_documentos_con_formato(self):
		texto = "# Título del informe\n\nPrimer párrafo con acentos: áéíóú ñ €.\n- Uno\n- Dos\n## Conclusión\nFin."
		for _nombre, ext in creacion.FORMATOS_GUARDAR:
			ruta = os.path.join(TMP, "creado" + ext)
			creacion.crear(ruta, texto, "Informe", "es")
			doc = formatos.abrir(ruta)
			unido = " | ".join(doc.segmentos)
			self.assertIn("Título del informe", unido, ext)
			self.assertIn("áéíóú ñ €", unido, ext)
			self.assertIn("Conclusión", unido, ext)
			if ext in (".docx", ".odt", ".epub"):
				with zipfile.ZipFile(ruta) as z:
					self.assertIsNone(z.testzip())
					if ext != ".docx":
						self.assertEqual(z.infolist()[0].filename, "mimetype")


if __name__ == "__main__":
	unittest.main()
