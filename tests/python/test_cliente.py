# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Pruebas de integración del cliente Python con XeTranslate.dll y modelos reales.

Ejecutar:  python -X utf8 -m unittest discover -s tests/python -v
Requiere los modelos de adjuntos/pruebas/datos1 (ver docs/Pruebas.md).
"""

import os
import shutil
import tempfile
import threading
import time
import unittest

import comun
from xetranslate import (
	E_INVALID_ARG, E_MODEL_MISSING, E_NETWORK_DISABLED, E_NO_PAIR, E_NOT_FOUND, E_UNKNOWN_LANG,
	JOB_CANCELLED, JOB_DONE, PRIO_HIGH, TF_DEFAULTS, TF_NO_CACHE, XeTranslate, XeTranslateError, offsets_a_indices,
)

OPUS_EN_ES = "opusmt:eng-spa/opus-2021-02-19"
OPUS_ES_EN = "opusmt:spa-eng/opus-2021-02-19"
ARGOS_EN_ES = "argos:en-es@1.0"
ARGOS_ES_EN_BPE = "argos:es-en@1.9"
FIREFOX_EN_ES = "firefox:en-es@3.0-base-memory"
FIREFOX_ES_EN = "firefox:es-en@3.0-base-memory"
FIREFOX_FR_EN = "firefox:fr-en@3.0-base-memory"


def setUpModule():
	global xt
	xt = XeTranslate(comun.DATOS, config={"network_enabled": False}, dll_path=comun.DLL)


def tearDownModule():
	xt.close()


class PruebasBasicas(unittest.TestCase):
	def test_version_y_capacidades(self):
		self.assertIn("XeTranslate", xt.version())
		cap = xt.capabilities()
		self.assertEqual(cap["arch"], "x64")
		self.assertEqual(cap["abi_version"], 1)
		self.assertIn("ctranslate2", cap["engines"])

	def test_modelos_instalados(self):
		ids = {m["id"] for m in xt.installed()["models"]}
		for i in (OPUS_EN_ES, OPUS_ES_EN, ARGOS_EN_ES, ARGOS_ES_EN_BPE, FIREFOX_EN_ES, FIREFOX_ES_EN, FIREFOX_FR_EN):
			self.assertIn(i, ids)

	def test_red_deshabilitada(self):
		with self.assertRaises(XeTranslateError) as c:
			xt.catalog_refresh()
		self.assertEqual(c.exception.code, E_NETWORK_DISABLED)
		with self.assertRaises(XeTranslateError) as c:
			xt.download([OPUS_EN_ES])
		self.assertEqual(c.exception.code, E_NETWORK_DISABLED)


class PruebasTraduccion(unittest.TestCase):
	def test_en_es_opus(self):
		t, info = xt.translate_with_model(OPUS_EN_ES, "The file was saved successfully.")
		self.assertIn("archivo", t.lower())
		self.assertEqual(info["items"][0]["status"], "ok")

	def test_es_en_opus(self):
		t = xt.translate("El archivo no se pudo abrir porque está dañado.", "es", "en")
		self.assertIn("file", t.lower())

	def test_en_es_argos(self):
		t, _info = xt.translate_with_model(ARGOS_EN_ES, "Open the settings window.")
		self.assertTrue(t and t != "Open the settings window.")

	def test_argos_bpe_es_en(self):
		# Paquete Argos con Moses + BPE (paridad verificada con sacremoses en comparar_moses.py).
		t, info = xt.translate_with_model(ARGOS_ES_EN_BPE, "Configuración avanzada")
		self.assertEqual(info["items"][0]["status"], "ok")
		self.assertIn("configuration", t.lower())

	def test_firefox_en_es(self):
		t, info = xt.translate_with_model(FIREFOX_EN_ES, "The file was saved successfully. Do not delete the backup.")
		self.assertIn("archivo", t.lower())
		self.assertIn("no ", t.lower())

	def test_firefox_es_en(self):
		t, _info = xt.translate_with_model(FIREFOX_ES_EN, "El archivo no se pudo abrir porque está dañado.")
		self.assertIn("file", t.lower())

	def test_preferido_con_codigos_sin_normalizar(self):
		# Regresión 1.0.1: el complemento guarda la clave con los códigos del modelo ("eng>spa"); al
		# reiniciar se enviaba así y el núcleo, que busca "en>es", ignoraba el preferido.
		original = xt.get_config().get("preferred_models", {})
		try:
			for modelo, clave in ((ARGOS_EN_ES, "en>es"), (OPUS_EN_ES, "eng>spa"), (FIREFOX_EN_ES, "en-US>es_ES")):
				xt.configure(preferred_models={clave: modelo})
				self.assertEqual(xt.active_model("en", "es")["stages"][0]["model"], modelo, clave)
		finally:
			xt.configure(preferred_models=original)

	def test_pivote_entre_modelos(self):
		r = xt.resolve_route("fr", "es")
		self.assertFalse(r["direct"])
		self.assertEqual(r["languages"][1], "en")
		t = xt.translate("Fermer la fenêtre.", "fr", "es")
		self.assertIn("ventana", t.lower())

	def test_mismo_texto_tres_familias(self):
		for m in (FIREFOX_EN_ES, OPUS_EN_ES, ARGOS_EN_ES):
			t, info = xt.translate_with_model(m, "Your password must contain at least eight characters.")
			self.assertIn("contraseña", t.lower(), m)

	def test_negacion_conservada(self):
		t = xt.translate("Do not delete the backup.", "en", "es")
		self.assertTrue("no " in t.lower() or t.lower().startswith("no"), t)

	def test_frase_nueva_fuera_de_diccionario(self):
		# El modelo genera frases nuevas: no es una consulta de diccionario.
		t = xt.translate("The purple elephant quietly repaired the broken bicycle near the river.", "en", "es")
		self.assertIn("elefante", t.lower())

	def test_mezcla_de_idiomas(self):
		t, info = xt.translate_info("Settings. Archivo guardado. Download complete. Fermer la fenêtre.", "auto", "es")
		self.assertIn("Archivo guardado.", t)
		self.assertNotIn("Download complete", t)
		self.assertIn("ventana", t.lower())  # francés por pivote fr->en->es (modelos de Firefox)

	def test_idioma_sin_modelo(self):
		t, info = xt.translate_info("Settings. Guten Morgen, wie geht es dir heute?", "auto", "es")
		self.assertIn("Guten Morgen", t)  # sin modelo de alemán: se conserva
		avisos = info["items"][0]["warnings"]
		self.assertTrue(any(a.get("lang") == "de" and a.get("code") == E_NO_PAIR for a in avisos))

	def test_conserva_destino(self):
		t, info = xt.translate_info("Archivo guardado correctamente.", "auto", "es")
		self.assertEqual(t, "Archivo guardado correctamente.")
		self.assertEqual(info["items"][0]["status"], "kept")

	def test_espacios_y_saltos(self):
		texto = "  Hello world.\n\nGood morning.  "
		t = xt.translate(texto, "en", "es")
		self.assertTrue(t.startswith("  "))
		self.assertTrue(t.endswith("  "))
		self.assertIn("\n\n", t)

	def test_url_protegida(self):
		t = xt.translate("Visit https://example.com/docs for more information.", "en", "es")
		self.assertIn("https://example.com/docs", t)

	def test_vacio_y_numeros(self):
		self.assertEqual(xt.translate("", "en", "es"), "")
		self.assertEqual(xt.translate("   ", "en", "es"), "   ")
		self.assertEqual(xt.translate("2026.1.0", "en", "es"), "2026.1.0")

	def test_unicode_y_emoji(self):
		t = xt.translate("I love you ❤️ 😀", "en", "es")
		self.assertTrue(t)

	def test_texto_largo(self):
		texto = " ".join(["This is sentence number %d of a long document." % i for i in range(60)])
		t, info = xt.translate_info(texto, "en", "es")
		self.assertGreater(len(info["items"][0]["segments"]), 50)
		self.assertIn("documento", t)

	def test_mayusculas(self):
		t = xt.translate("FILE SAVED", "en", "es")
		self.assertEqual(t, t.upper())

	def test_cache(self):
		xt.cache_clear()
		xt.translate("Close all windows.", "en", "es")
		t0 = time.perf_counter()
		xt.translate("Close all windows.", "en", "es")
		self.assertLess((time.perf_counter() - t0) * 1000, 20)

	def test_errores(self):
		with self.assertRaises(XeTranslateError) as c:
			xt.translate("hola", "xx-yy-zz", "es")
		self.assertEqual(c.exception.code, E_UNKNOWN_LANG)
		with self.assertRaises(XeTranslateError) as c:
			xt.resolve_route("ja", "ko")
		self.assertEqual(c.exception.code, E_NO_PAIR)
		with self.assertRaises(XeTranslateError) as c:
			xt.translate_with_model("opusmt:no-existe", "hola")
		self.assertEqual(c.exception.code, E_MODEL_MISSING)

	def test_ruta_pivote(self):
		# es->es no; pero si se pidiera es->(algo solo accesible vía en) se encadenaría. Aquí: ruta directa.
		r = xt.resolve_route("en", "es")
		self.assertTrue(r["direct"])

	def test_offsets(self):
		texto = "Ñandú. Hello."
		d = xt.detect_segments(texto)
		segs = d["segments"]
		ini = [s["start"] for s in segs]
		idx = offsets_a_indices(texto, ini)
		for s, i in zip(segs, idx):
			self.assertTrue(texto[i:].startswith(s["text"]))


class PruebasDeteccion(unittest.TestCase):
	def test_escrituras(self):
		self.assertEqual(xt.detect("안녕하세요")["lang"], "ko")
		self.assertEqual(xt.detect("こんにちは世界")["lang"], "ja")
		self.assertEqual(xt.detect("Γειά σου κόσμε")["lang"], "el")

	def test_frases(self):
		self.assertEqual(xt.detect("Ein Fehler ist aufgetreten")["lang"], "de")
		self.assertEqual(xt.detect("El archivo no se pudo abrir")["lang"], "es")
		self.assertEqual(xt.detect("The file could not be opened")["lang"], "en")

	def test_pista(self):
		d = xt.detect("OK", hint="es")
		self.assertIn(d["reason"], ("pista", "sin_letras", "fasttext", "palabras", "fasttext+palabras"))


class PruebasAsincronas(unittest.TestCase):
	def test_async_y_liberar(self):
		with xt.translate_async(["Good morning.", "Good night."], "en", "es") as job:
			self.assertEqual(job.wait(30000), JOB_DONE)
			self.assertEqual(len(job.texts()), 2)

	def test_cancelar(self):
		trabajos = [xt.translate_async(["Sentence %d to be cancelled quickly." % i], "en", "es", TF_DEFAULTS | TF_NO_CACHE)
			for i in range(30)]
		for j in trabajos[5:]:
			j.cancel()
		estados = [j.wait(30000) for j in trabajos]
		self.assertTrue(all(e >= JOB_DONE for e in estados))
		self.assertIn(JOB_CANCELLED, estados)
		for j in trabajos:
			j.release()
		with self.assertRaises(XeTranslateError) as c:
			trabajos[0].poll()
		self.assertEqual(c.exception.code, E_NOT_FOUND)

	def test_grupo(self):
		js = [xt.translate_async(["Group %d" % i], "en", "es", TF_DEFAULTS | TF_NO_CACHE, PRIO_HIGH, 777) for i in range(10)]
		xt.cancel_group(777)
		for j in js:
			self.assertGreaterEqual(j.wait(30000), JOB_DONE)
			j.release()

	def test_concurrencia(self):
		errores = []

		def hilo(k):
			try:
				for i in range(15):
					t = xt.translate("Thread %d message %d." % (k, i), "en", "es")
					if not t:
						errores.append("vacío")
			except Exception as e:
				errores.append(str(e))
		hilos = [threading.Thread(target=hilo, args=(k,)) for k in range(4)]
		for h in hilos:
			h.start()
		for h in hilos:
			h.join()
		self.assertEqual(errores, [])

	def test_argumentos_invalidos(self):
		with self.assertRaises(XeTranslateError) as c:
			xt.translate_async(["x"], "en", "es", priority=9)
		self.assertEqual(c.exception.code, E_INVALID_ARG)


class PruebasPaquetes(unittest.TestCase):
	def test_exportar_importar_otro_perfil(self):
		tmp = tempfile.mkdtemp(prefix="xt_pruebas_")
		try:
			paquete = os.path.join(tmp, "ruta con espacios y ñ", "modelo.xtmodel")
			os.makedirs(os.path.dirname(paquete))
			t = xt.export_package(ARGOS_EN_ES, paquete)
			while xt.task_status(t)["state"] in ("queued", "running"):
				time.sleep(0.2)
			self.assertEqual(xt.task_status(t)["state"], "done")
			otro = XeTranslate(os.path.join(tmp, "perfil 2 ñandú"), config={"network_enabled": False}, dll_path=comun.DLL)
			try:
				ti = otro.import_package(paquete)
				while otro.task_status(ti)["state"] in ("queued", "running"):
					time.sleep(0.2)
				self.assertEqual(otro.task_status(ti)["state"], "done", otro.task_status(ti))
				self.assertIn("traduc", otro.translate("Translation", "en", "es").lower())
				self.assertTrue(otro.verify(ARGOS_EN_ES)["ok"])
				res = otro.remove([ARGOS_EN_ES])
				self.assertTrue(res[0]["ok"])
				# Sin modelo, el texto se conserva y se informa con un aviso estructurado.
				t, info = otro.translate_info("Translation", "en", "es")
				self.assertEqual(t, "Translation")
				self.assertEqual(info["items"][0]["warnings"][0]["code"], E_NO_PAIR)
			finally:
				otro.close()
		finally:
			shutil.rmtree(tmp, ignore_errors=True)

	def test_paquete_danado(self):
		tmp = tempfile.mkdtemp(prefix="xt_pruebas_")
		try:
			malo = os.path.join(tmp, "malo.xtmodel")
			with open(malo, "wb") as f:
				f.write(b"PK\x03\x04esto no es un zip")
			t = xt.import_package(malo)
			while xt.task_status(t)["state"] in ("queued", "running"):
				time.sleep(0.1)
			self.assertEqual(xt.task_status(t)["state"], "failed")
		finally:
			shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
	unittest.main()
