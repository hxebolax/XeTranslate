# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Familias añadidas en la 1.1.3: OPUS-MT tiny, tiny con SSRU, Softcatalà y SMaLL-100.

Usa una carpeta de datos aparte (XT_DATOS_MOTORES) con esos modelos instalados; si no existe, se omite.
"""

import os
import unittest

import comun
from xetranslate import XeTranslate, XeTranslateError

DATOS = os.environ.get("XT_DATOS_MOTORES", os.path.join(comun.RAIZ, "adjuntos", "pruebas", "datos_113"))


@unittest.skipUnless(os.path.isdir(os.path.join(DATOS, "modelos")), "sin modelos de las familias nuevas")
class TestMotoresNuevos(unittest.TestCase):

	@classmethod
	def setUpClass(cls):
		cls.xt = XeTranslate(DATOS, config={"network_enabled": False, "cache_entries": 0}, dll_path=comun.DLL)

	@classmethod
	def tearDownClass(cls):
		cls.xt.close()

	def modelo(self, trozo):
		for m in self.xt.installed()["models"]:
			if trozo in m["id"]:
				return m
		self.skipTest("no está instalado: " + trozo)

	def test_familias_anunciadas(self):
		c = self.xt.capabilities()
		for f in ("softcatala", "small100", "m2m100"):
			self.assertIn(f, c["families"])
			self.assertIn(f, c["providers"])
		self.assertEqual({f["id"] for f in self.xt.engines()["families"]}, set(c["families"]))

	def test_catalogo_sin_repetidos_ni_ssru_incompatibles(self):
		e = self.xt.catalog_list()["entries"]
		ids = [x["id"] for x in e]
		self.assertEqual(len(ids), len(set(ids)))
		self.assertFalse([x["id"] for x in e if x["variant"] == "tiny" and x["compatibility"] == "incompatible"])
		self.assertNotIn("opusmt:hf/opus-mt_tiny_kor-eng", ids)  # sin licencia publicada

	def test_tiny_huggingface(self):
		m = self.modelo("opus-mt_tiny_eng-spa")
		self.assertEqual((m["family"], m["engine"], m["variant"]), ("opusmt", "ctranslate2", "tiny"))
		t = self.xt.translate_with_model(m["id"], "The file could not be opened.")[0]
		self.assertIn("archivo", t.lower())

	def test_tiny_ssru_vocabularios_separados(self):
		m = self.modelo("ukr-spa")
		self.assertEqual(m["engine"], "marian")
		t = self.xt.translate_with_model(m["id"], "Не вдалося відкрити файл.")[0]
		self.assertIn("archivo", t.lower())

	def test_tiny_ssru_vocabulario_comun(self):
		m = self.modelo("eng-fin")
		t = self.xt.translate_with_model(m["id"], "Settings")[0]
		self.assertEqual(t.strip(".").lower(), "asetukset")

	def test_esperanto_varios_idiomas(self):
		self.modelo("eo-caenes")
		self.assertIn("archivo", self.xt.translate("La dosiero ne povis esti malfermita.", "eo", "es").lower())
		self.assertIn("file", self.xt.translate("La dosiero ne povis esti malfermita.", "eo", "en").lower())

	def test_softcatala(self):
		m = self.modelo("softcatala:spa-cat")
		self.assertIn("fitxer", self.xt.translate_with_model(m["id"], "No se pudo abrir el archivo.")[0].lower())

	def test_small100_directo_y_escrituras(self):
		m = self.modelo("small100")
		self.assertGreater(len(m["src_langs"]), 90)
		r = self.xt.resolve_route("de", "ja")
		self.assertEqual(r["stages"][0]["model"], m["id"])
		self.assertRegex(self.xt.translate("Der Computer muss neu gestartet werden.", "de", "ja"), "[\u3040-\u30ff\u4e00-\u9fff]")
		self.assertIn("ordenador", self.xt.translate("Der Computer muss neu gestartet werden.", "de", "es").lower())
		self.assertTrue(os.path.exists(os.path.join(m["path"], "vmap.txt")))

	def test_small100_con_idiomas_fijos(self):
		"""«id|origen>destino» fija el par de un modelo multilingüe (medida de velocidad y comparaciones)."""
		m = self.modelo("small100")["id"]
		t = str(self.xt.translate_with_model(m, "The house is big.", 0, src="en", tgt="es"))
		self.assertIn("casa", t.lower())
		with self.assertRaises(Exception):
			self.xt.translate_with_model(m, "The house is big.", 0, src="en", tgt="xx")

	def test_preferido_multilingue(self):
		"""Regresión: «Usar como preferido» en un multilingüe (par *>*) daba «[2] Idioma desconocido»."""
		m = self.modelo("small100")["id"]
		tiny = self.modelo("opus-mt_tiny_eng-spa")["id"]

		def usado(o, d):
			return self.xt.resolve_route(o, d)["stages"][0]["model"]
		self.assertEqual(usado("zh", "es"), m)  # directo sin preferirlo
		self.assertEqual(usado("en", "es"), tiny)
		try:
			for o, d in (("*", "*"), ("*", "es"), ("en", "*")):
				self.xt.set_preferred_model(o, d, m)
				self.assertEqual(usado("en", "es"), m, (o, d))
				self.xt.set_preferred_model("en", "es", tiny)  # el par exacto manda
				self.assertEqual(usado("en", "es"), tiny)
				self.xt.set_preferred_model("en", "es", "")
				self.xt.set_preferred_model(o, d, "")
				self.assertEqual(usado("en", "es"), tiny)
			self.xt.configure(preferred_models={"*>es": m})  # así llega al reiniciar NVDA
			self.assertEqual(usado("en", "es"), m)
			with self.assertRaises(XeTranslateError):
				self.xt.set_preferred_model("*", "es", tiny)
		finally:
			self.xt.configure(preferred_models={})

	def test_verificar(self):
		for m in self.xt.installed()["models"]:
			self.assertTrue(self.xt.verify(m["id"]).get("ok"), m["id"])


DATOS_MULTI = os.environ.get("XT_DATOS_MULTI", os.path.join(comun.RAIZ, "adjuntos", "pruebas", "datos_multi"))


@unittest.skipUnless(os.path.isdir(os.path.join(DATOS_MULTI, "modelos")), "sin modelos multilingües ni de grupo")
class TestPreferidos(unittest.TestCase):
	"""«Usar como preferido» vale para cualquier modelo instalado: de un par, de grupo o multilingüe."""

	def test_todos_los_instalados(self):
		de_grupo = 0
		xt = XeTranslate(DATOS_MULTI, config={"network_enabled": False, "cache_entries": 0}, dll_path=comun.DLL)
		try:
			for m in xt.installed()["models"]:
				if m["provider"] == "fasttext":
					continue
				de_grupo += (m["src"] == "*") != (m["tgt"] == "*")
				o = m["src"] if m["src"] != "*" else next(x for x in ("ru", "pl", "zh") if x in m["src_langs"])
				d = m["tgt"] if m["tgt"] != "*" else "es"
				for clave in {(m["src"], m["tgt"]), (o, d)}:
					with self.subTest(modelo=m["id"], clave=clave):
						xt.set_preferred_model(*clave, m["id"])
						self.assertEqual([e["model"] for e in xt.resolve_route(o, d)["stages"]], [m["id"]])
						xt.set_preferred_model(*clave, "")
			self.assertGreaterEqual(de_grupo, 2)
		finally:
			xt.close()


if __name__ == "__main__":
	unittest.main()
