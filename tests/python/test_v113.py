# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Pruebas de la versión 1.1.3: idioma de la interfaz, correcciones, patrones con números, paquetes,
flujo de subtítulos, elección de modelos, glosario por aplicación y modelo multilingüe con idiomas fijos.
Las órdenes, la capa y el braille se prueban con el NVDA auténtico en tests/nvda_real."""

import importlib
import json
import os
import sys
import tempfile
import types
import unittest

import comun
import test_interceptor as ti


def setUpModule():
	global memoria, planes, vigilantes, idioma_ui, _previos
	_previos = dict(sys.modules)
	ti.setUpModule()
	sys.modules["comtypes"] = sys.modules.get("comtypes") or types.ModuleType("comtypes")
	memoria = importlib.import_module("xeTranslate.memoria")
	planes = importlib.import_module("xeTranslate.planes")
	vigilantes = importlib.import_module("xeTranslate.vigilantes")
	idioma_ui = importlib.import_module("xeTranslate.idioma_ui")


def tearDownModule():
	ti.tearDownModule()
	for n in list(sys.modules):
		if n not in _previos:
			del sys.modules[n]


class PruebasInterfaz(unittest.TestCase):
	def test_idioma_de_la_interfaz(self):
		carpeta = os.path.join(comun.RAIZ, "nvda", "addon", "locale")
		texto = "&Opciones..."
		en = idioma_ui.elegir(carpeta, "en").gettext(texto)
		self.assertNotEqual(en, texto)
		for idioma in ("fr", "de", "pt_BR", "ja", "zh_CN"):
			self.assertEqual(idioma_ui.elegir(carpeta, idioma).gettext(texto), en, idioma)
		for idioma in ("es", "es_CO", "ca", "gl"):
			self.assertEqual(idioma_ui.elegir(carpeta, idioma).gettext(texto), texto, idioma)
		tr = idioma_ui.elegir(carpeta, "tr").gettext(texto)
		self.assertNotIn(tr, (texto, en))


class PruebasMemoria(unittest.TestCase):
	def test_patrones(self):
		clave, plantilla = memoria.hacerPlantilla("3 new messages of 12", "3 mensajes nuevos de 12", "es")
		c2, numeros = memoria.clavePatron("8 new messages of 45")
		self.assertEqual(clave, c2)
		self.assertEqual(memoria.rellenar(plantilla, numeros), "8 mensajes nuevos de 45")
		# El orden de los números puede cambiar en la traducción.
		_c, p = memoria.hacerPlantilla("Page 2 of 9", "De 9, la 2", "es")
		self.assertEqual(memoria.rellenar(p, ["4", "7"]), "De 7, la 4")
		self.assertIsNone(memoria.clavePatron("1 new message"))  # singular
		self.assertIsNone(memoria.hacerPlantilla("3 files", "tres archivos", "es"))  # no conserva el número
		self.assertIsNone(memoria.hacerPlantilla("3 files", "3 файла", "ru"))  # plural según la cifra

	def test_guiones_bajos(self):
		self.assertEqual(memoria.limpiar("save_new_file"), "save new file")
		for igual in ("C:\\mi_carpeta\\a_b", "https://x.org/a_b", "a_b@x.org", "mi_archivo.txt", "_privado", "a b"):
			self.assertEqual(memoria.limpiar(igual), igual)

	def test_correcciones(self):
		c = memoria.Correcciones()
		c.entradas = []
		self.assertTrue(c.anadir("Close", "Cerrar ya", "es"))
		self.assertTrue(c.anadir("Close", "Cierra el juego", "es", app="Juego"))
		self.assertFalse(c.anadir(" ", "x", "es"))
		c.guardar()
		self.assertEqual(c.buscar("firefox", "en", "es", "close"), "Cerrar ya")
		self.assertEqual(c.buscar("juego", "en", "es", " Close\n"), " Cierra el juego\n")
		self.assertIsNone(c.buscar("juego", "en", "fr", "Close"))
		otra = memoria.Correcciones()
		self.assertEqual(len(otra.entradas), 2)  # guardadas en disco
		otra.anadir("CLOSE", "Cerrar", "es")
		self.assertEqual(len(otra.entradas), 2)  # sustituye, no duplica
		self.assertEqual(otra.incorporar([{"from": "Open", "to": "Abrir", "tgt": "es"}, {"from": 3}, None]), 1)
		with open(otra.ruta(), "w", encoding="utf-8") as f:
			f.write("{roto")
		self.assertEqual(memoria.Correcciones().entradas, [])  # dañado: se aparta sin fallar
		self.assertTrue(os.path.exists(otra.ruta() + ".dañado"))

	def test_paquetes(self):
		ruta = os.path.join(tempfile.mkdtemp(), "juego.json")
		cor = [{"from": "Mana", "to": "Maná", "tgt": "es", "src": "*", "app": "juego"},
			{"from": "Otro", "to": "x", "tgt": "es", "src": "*", "app": ""}]
		glo = [{"from": "Elf", "to": "Elfo", "tgt": "es", "src": "en", "app": "juego", "mode": "term", "case": True, "whole": True}]
		self.assertEqual(memoria.exportarPaquete(ruta, "Juego", "juego", cor, glo), 2)
		nombre, c, g = memoria.leerPaquete(ruta)
		self.assertEqual((nombre, len(c), len(g), g[0]["mode"]), ("Juego", 1, 1, "term"))
		self.assertEqual(len(memoria.unirGlosarios(glo, [dict(glo[0], to="Elfa")])), 1)
		for malo in ({}, {"complemento": "otro"}, []):
			with open(ruta, "w", encoding="utf-8") as f:
				json.dump(malo, f)
			with self.assertRaises(ValueError):
				memoria.leerPaquete(ruta)


class PruebasFlujo(unittest.TestCase):
	def _pasar(self, lecturas, espera=0.9, paso=0.4, porLineas=False):
		f = vigilantes.FlujoTexto(espera, porLineas)
		salida, t = [], 0.0
		for texto in lecturas:
			salida += f.leer(texto, t)
			t += paso
		return salida

	def test_crece_palabra_a_palabra(self):
		palabras = "Welcome back to the show. Today we talk about birds".split()
		lecturas = [" ".join(palabras[:i]) for i in range(1, len(palabras) + 1)] + [" ".join(palabras)] * 4
		self.assertEqual(self._pasar(lecturas), ["Welcome back to the show.", "Today we talk about birds"])

	def test_se_desplaza(self):
		a, b, c = "we went to the old market", "and bought some fresh fish", "before the rain started again"
		lecturas = [a] * 4 + [a + "\n" + b] * 4 + [b + "\n" + c] * 4
		self.assertEqual(self._pasar(lecturas), [a, b, c])

	def test_sustituido_y_repetido(self):
		self.assertEqual(self._pasar(["Hello there."] * 4 + ["Who are you?"] * 4), ["Hello there.", "Who are you?"])
		self.assertEqual(self._pasar(["No!"] * 4 + [""] * 3 + ["No!"] * 4), ["No!", "No!"])
		self.assertEqual(self._pasar(["No way at all."] * 4 + [""] + ["No way at all."] * 4), ["No way at all."])  # parpadeo

	def test_lineas_de_un_chat(self):
		self.assertEqual(self._pasar(["Ana: hi"] * 4 + ["Ana: hi\nLuis: hello"] * 4, porLineas=True), ["Ana: hi", "Luis: hello"])


class PruebasPlanes(unittest.TestCase):
	def _e(self, src, tgt, prov="firefox", mb=25, **k):
		return dict({"id": f"{prov}:{src}-{tgt}", "provider": prov, "variant": "", "size": mb << 20, "chrf": 0, "src": src, "tgt": tgt,
			"compatibility": "compatible", "installed": False}, **k)

	def test_plan(self):
		cat = [self._e("en", "es"), self._e("en", "es", "opusmt", 290, chrf=70), self._e("de", "en"), self._e("ca", "es", "softcatala", 72),
			self._e("*", "*", "nllb", 600), self._e("ru", "en", compatibility="incompatible"), self._e("fr", "en", installed=True)]
		ids = lambda p: [e["id"] for e in p]
		self.assertEqual(ids(planes.plan(cat, "en", "es")), ["firefox:en-es"])
		self.assertEqual(ids(planes.plan(cat, "en", "es", planes.CALIDAD)), ["opusmt:en-es"])
		self.assertEqual(ids(planes.plan(cat, "de", "es")), ["firefox:de-en", "firefox:en-es"])
		self.assertEqual(ids(planes.plan(cat, "fr", "es")), ["firefox:en-es"])  # una etapa ya está
		self.assertEqual(planes.plan(cat, "fr", "en"), [])
		self.assertIsNone(planes.plan(cat, "ru", "es"))
		modelos, sin = planes.planVarios(cat, ["en", "de", "ru"], "es")
		self.assertEqual((len(modelos), sin), (2, ["ru"]))
		self.assertEqual(planes.origenesPosibles(cat, "es"), {"en", "ca", "de", "fr"})


class PruebasNucleo(unittest.TestCase):
	def test_modelo_multilingue_con_idiomas(self):
		"""translate_with_model acepta «id|origen>destino»; con un bilingüe, el par tiene que ser el suyo."""
		xt = ti.nucleo.xt
		ids = [m["id"] for m in xt.installed()["models"]]
		id_ = next((i for i in ids if i.startswith("firefox:en-es")), "")
		self.assertTrue(id_, ids)
		r = xt.translate_with_model(id_, "Open the file", 0, src="en", tgt="es")
		self.assertIn("archivo", str(r).lower())
		with self.assertRaises(Exception):
			xt.translate_with_model("noexiste:x", "Open", 0, src="en", tgt="es")

	def test_glosario_por_aplicacion(self):
		n = ti.nucleo
		glo = [{"from": "Open the door", "to": "ABRE LA PUERTA", "src": "*", "tgt": "es", "mode": "exact", "case": False, "whole": True, "app": "juego"}]
		n.guardarGlosario(glo)
		try:
			n.usarGlosarioDe("juego")
			self.assertIn("ABRE LA PUERTA", str(n.xt.translate("Open the door", "en", "es")))
			n.usarGlosarioDe("notepad")
			self.assertNotIn("ABRE LA PUERTA", str(n.xt.translate("Open the door", "en", "es")))
		finally:
			n.guardarGlosario([])


if __name__ == "__main__":
	unittest.main()
