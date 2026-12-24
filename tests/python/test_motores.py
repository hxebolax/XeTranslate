# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Familias añadidas en la 1.1.3: OPUS-MT tiny, tiny con SSRU, Softcatalà y SMaLL-100.

Usa una carpeta de datos aparte (XT_DATOS_MOTORES) con esos modelos instalados; si no existe, se omite.
"""

import concurrent.futures
import os
import shutil
import tempfile
import time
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
				if m["family"] == "detector":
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


DATOS_ELD = os.environ.get("XT_DATOS_ELD", os.path.join(comun.RAIZ, "adjuntos", "pruebas", "datos_eld"))


@unittest.skipUnless(os.path.isdir(os.path.join(DATOS_ELD, "modelos")), "sin el detector preciso")
class TestDetectorPreciso(unittest.TestCase):
	"""Detector ELD combinado con fastText, sobre una copia de los datos para poder dañarla y eliminarla."""

	def setUp(self):
		self.carpeta = tempfile.mkdtemp(prefix="xt_eld_")
		shutil.copytree(os.path.join(DATOS_ELD, "modelos"), os.path.join(self.carpeta, "modelos"))
		self.xt = self._abrir()

	def tearDown(self):
		self.xt.close()
		shutil.rmtree(self.carpeta, ignore_errors=True)

	def _abrir(self):
		return XeTranslate(self.carpeta, config={"network_enabled": False}, dll_path=comun.DLL)

	def _idioma(self, texto, **op):
		return self.xt.detect(texto, **op)["lang"]

	def test_textos_cortos(self):
		self.assertTrue(self.xt.capabilities()["detector"]["eld_loaded"])
		for texto, idioma in (("Papelera", "es"), ("Correo", "es"), ("Submit", "en"), ("Close button", "en"), ("Einstellungen", "de"),
			("Instellingen", "nl"), ("Rechercher", "fr"), ("Настройки", "ru"), ("设置", "zh"), ("ファイル", "ja"), ("Ayarlar", "tr")):
			with self.subTest(texto=texto):
				d = self.xt.detect(texto)
				self.assertEqual(d["lang"], idioma, d)

	def test_idiomas_que_eld_no_conoce(self):
		self.assertEqual(self._idioma("Non se puido gardar o documento porque o cartafol xa non existe e a unidade está chea; escolla outro lugar e volva tentalo."), "gl")
		self.assertEqual(self._idioma("Датотеката не може да се отвори затоа што веќе не постои."), "mk")
		self.assertEqual(self._idioma("Ní féidir an comhad a oscailt mar níl sé ann a thuilleadh."), "ga")

	def test_candidatos(self):
		self.assertEqual(self._idioma("Guardar", candidates=["en", "es"]), "es")
		self.assertEqual(self._idioma("Filen kunne ikke åpnes", candidates=["nb", "en"]), "nb")

	def test_textos_raros(self):
		for texto in ("", " ", "123", "...", "a", "\n\n", "\u200b", "😀😀", "x" * 5000, "ñ" * 1001, "漢" * 700, "l'", "d'’'", "a\nb " * 900,
			"palabra " * 2000, "".join(chr(c) for c in range(0x80, 0x3000) if not 0xD800 <= c < 0xE000)):
			self.assertIn("lang", self.xt.detect(texto))

	def test_eliminar_y_danado(self):
		m = self.xt.installed()["models"][0]
		self.assertTrue(self.xt.verify(m["id"]).get("ok"))
		self.xt.close()
		base = os.path.join(self.carpeta, "modelos", os.listdir(os.path.join(self.carpeta, "modelos"))[0], "eld.bin")
		with open(base, "rb") as f:
			datos = f.read()
		for mala in (b"", datos[:1000], b"?" + datos[1:], datos[:-10000], datos[:-4] + b"\xff\xff\xff\xff"):
			with open(base, "wb") as f:
				f.write(mala)
			self.xt = self._abrir()
			self.assertFalse(self.xt.capabilities()["detector"]["eld_loaded"])
			self.assertEqual(self._idioma("El archivo no se pudo abrir"), "es")
			self.xt.close()
		with open(base, "wb") as f:
			f.write(datos)
		self.xt = self._abrir()
		self.assertTrue(self.xt.capabilities()["detector"]["eld_loaded"])
		self.assertTrue(self.xt.remove([m["id"]])[0]["ok"])
		self.assertFalse(self.xt.capabilities()["detector"]["eld_loaded"])
		self.assertEqual(self.xt.detect("El archivo no se pudo abrir")["reason"], "palabras")

	def test_eliminar_mezclados(self):
		"""Instalados, sin instalar y repetidos en la misma lista: cada uno tiene su resultado y no falla la llamada."""
		instalado = self.xt.installed()["models"][0]["id"]
		res = self.xt.remove(["fasttext:lid.176", instalado, "no:existe", instalado])
		self.assertEqual([(r["id"], r["ok"], r.get("error_code")) for r in res],
			[("fasttext:lid.176", False, 4), (instalado, True, None), ("no:existe", False, 4)])
		self.assertEqual(self.xt.installed()["models"], [])
		self.assertEqual(self.xt.remove([]), [])

	def test_eliminar_con_un_archivo_en_uso(self):
		"""Si no se puede borrar, deja de usarse, no reaparece al reiniciar y se termina de borrar."""
		instalado = self.xt.installed()["models"][0]["id"]
		base = os.path.join(self.carpeta, "modelos", os.listdir(os.path.join(self.carpeta, "modelos"))[0])
		with open(os.path.join(base, "eld.bin"), "rb"):
			r = self.xt.remove([instalado])[0]
			self.assertEqual((r["ok"], r["error_code"], r["pending"]), (False, 11, True), r)
			self.assertEqual(self.xt.installed()["models"], [])
			self.xt.close()
			self.xt = self._abrir()
			self.assertEqual(self.xt.installed()["models"], [])
			self.assertFalse(self.xt.capabilities()["detector"]["eld_loaded"])
		self.xt.close()
		self.xt = self._abrir()
		self.assertFalse(os.path.exists(base))

	def test_varios_hilos(self):
		textos = ["Papelera de reciclaje", "The file was saved", "Datei speichern", "Fichier introuvable"] * 50
		esperado = [self._idioma(t) for t in textos]
		with concurrent.futures.ThreadPoolExecutor(8) as ex:
			self.assertEqual(list(ex.map(self._idioma, textos)), esperado)


@unittest.skipUnless(os.environ.get("XT_RED"), "necesita Internet (XT_RED=1)")
class TestDescargas(unittest.TestCase):
	"""Descargas reales y pequeñas: lotes con errores, repetidos, canceladas, reanudadas y vueltas a pedir."""

	FT, ELD = "fasttext:lid.176", "eldc:0.4.0+lid.176"

	def setUp(self):
		self.carpeta = tempfile.mkdtemp(prefix="xt_desc_")
		self.xt = XeTranslate(self.carpeta, config={"parallel_downloads": 1}, dll_path=comun.DLL)

	def tearDown(self):
		self.xt.close()
		shutil.rmtree(self.carpeta, ignore_errors=True)

	def _esperar(self):
		fin = time.time() + 90
		while time.time() < fin and any(t["state"] in ("queued", "running") for t in self.xt.tasks()):
			time.sleep(0.05)
		return {t["id"]: t["state"] for t in self.xt.tasks()}

	def test_lote_con_uno_malo(self):
		with self.assertRaises(XeTranslateError) as c:
			self.xt.download([self.FT, "no:existe"])
		self.assertEqual(c.exception.code, 13)
		self.assertEqual(self.xt.tasks(), [])

	def test_repetidos_y_en_curso(self):
		self.xt.download([self.ELD, self.FT, self.FT])
		self.xt.download([self.FT, self.ELD])
		self.assertEqual(sorted(t["target"] for t in self.xt.tasks()), [self.ELD, self.FT])
		self.assertEqual(set(self._esperar().values()), {"done"})
		self.assertEqual({m["id"] for m in self.xt.installed()["models"]}, {self.ELD, self.FT})

	def test_volver_a_pedir_una_pausada(self):
		self.xt.download([self.ELD])
		vieja = self.xt.tasks()[0]["id"]
		self.xt.task_pause(vieja)
		self.assertEqual(self._esperar(), {vieja: "paused"})
		self.xt.download([self.ELD])
		self.assertEqual(len(self.xt.tasks()), 1)  # la nueva sustituye a la pausada
		with self.assertRaises(XeTranslateError):
			self.xt.task_resume(vieja)
		self.assertEqual(list(self._esperar().values()), ["done"])

	def test_pausar_y_cancelar_en_cola(self):
		"""Una descarga detenida antes de empezar se puede reanudar en el momento, aunque otra siga en marcha."""
		self.xt.download([self.ELD, self.FT])
		cola = next(t for t in self.xt.tasks() if t["target"] == self.FT)["id"]
		for parar in (self.xt.task_pause, self.xt.task_cancel):
			parar(cola)
			cola = self.xt.task_resume(cola)
		self.xt.task_pause(cola)
		self.xt.download([self.FT])
		self.assertEqual(len(self.xt.tasks()), 2)
		self.assertEqual(set(self._esperar().values()), {"done"})

	def test_reanudar(self):
		self.xt.download([self.ELD])
		vieja = self.xt.tasks()[0]["id"]
		self.xt.task_cancel(vieja)
		self.assertEqual(self._esperar(), {vieja: "cancelled"})
		nueva = self.xt.task_resume(vieja)
		self.assertEqual(self._esperar(), {nueva: "done"})
		with self.assertRaises(XeTranslateError):
			self.xt.task_resume(nueva)
		self.assertEqual(self._esperar(), {nueva: "done"})


if __name__ == "__main__":
	unittest.main()
