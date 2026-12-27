# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Pruebas de la DLL de la versión 1.1.6: frases de un texto a la vez y resultado parcial."""

import threading
import time
import unittest

import comun
from xetranslate import (JOB_CANCELLED, JOB_DONE, PRIO_LOW, PRIO_NORMAL, TF_DEFAULTS, TF_NO_CACHE, TF_PARTIAL, XeTranslate,
	XeTranslateError)

FRASES = ["The file you are trying to open is already in use.", "Please restart the computer to finish installing updates.",
	"Do not turn off the device while it is updating.", "See https://example.org/a_b for more details about {name}.",
	"CLICK THE BUTTON BELOW TO SAVE.", "The connection to the server was lost a moment ago.",
	"This message will be deleted automatically in ten days.", "You have 3 new notifications waiting for your review.",
	"The battery level is low, please connect the charger.", "Select the folder where the backup copy will be stored."]
PARRAFO = " ".join(FRASES)
SIN_CACHE = TF_DEFAULTS | TF_NO_CACHE


def setUpModule():
	global xt
	xt = XeTranslate(comun.DATOS, {"network_enabled": False, "workers": 2, "family_preference": ["firefox", "opusmt", "argos"]},
		dll_path=comun.DLL)


def tearDownModule():
	xt.shutdown()
	xt.close()


def seguir(trabajo, limite=30):
	"""Lee los parciales hasta que el trabajo termina. Devuelve (lista de parciales, resultado, primer parcial en ms, total)."""
	inicio = time.perf_counter()
	vistos, primero = [], None
	while time.perf_counter() - inicio < limite:
		estado = trabajo.poll()
		n, textos = trabajo.partial()
		if textos and (not vistos or vistos[-1] != (n, textos)):
			vistos.append((n, textos))
			if primero is None and textos[0].strip():
				primero = (time.perf_counter() - inicio) * 1000
		if estado >= JOB_DONE:
			break
		time.sleep(0.002)
	total = (time.perf_counter() - inicio) * 1000
	r = trabajo.result()
	trabajo.release()
	return vistos, r, primero, total


class PruebasHilos(unittest.TestCase):
	def tearDown(self):
		xt.configure(sentence_threads=0, family_preference=["firefox", "opusmt", "argos"])

	def test_mismo_resultado_con_cualquier_numero_de_hilos(self):
		textos = [PARRAFO, "\n\n".join(FRASES), PARRAFO + " El archivo ya está guardado. " + PARRAFO, "Hello.", "", "  \n "]
		for familia in ("firefox", "opusmt"):
			xt.configure(sentence_threads=1, family_preference=[familia])
			uno = [xt.translate_info(t, "auto", "es", SIN_CACHE) for t in textos]
			xt.configure(sentence_threads=4)
			for t, (texto, info) in zip(textos, uno):
				texto4, info4 = xt.translate_info(t, "auto", "es", SIN_CACHE)
				self.assertEqual(texto4, texto)
				self.assertEqual(info4["items"][0]["segments"], info["items"][0]["segments"])  # incluye las puntuaciones

	def test_marcadores_y_mayusculas(self):
		texto = xt.translate(PARRAFO, "en", "es", SIN_CACHE)
		self.assertIn("https://example.org/a_b", texto)
		self.assertIn("{name}", texto)
		self.assertRegex(texto, r"[A-ZÁÉÍÓÚÑ]{4,} ")

	def test_mas_rapido(self):
		def medir():
			v = []
			for _ in range(5):
				a = time.perf_counter()
				xt.translate(PARRAFO, "en", "es", SIN_CACHE)
				v.append(time.perf_counter() - a)
			return min(v)
		xt.configure(sentence_threads=1)
		uno = medir()
		xt.configure(sentence_threads=4)
		cuatro = medir()
		print(f"\n  párrafo de {len(FRASES)} frases: 1 hilo {uno * 1000:.0f} ms, 4 hilos {cuatro * 1000:.0f} ms")
		self.assertLess(cuatro, uno * 0.75)

	def test_valores_no_validos(self):
		for malo in (-1, 9, "2"):
			with self.assertRaises(XeTranslateError):
				xt.configure(sentence_threads=malo)

	def test_a_la_vez_y_cancelando(self):
		xt.configure(sentence_threads=4)
		bien = xt.translate(PARRAFO, "en", "es", SIN_CACHE)
		errores = []

		def cliente(n):
			try:
				for i in range(6):
					t = xt.translate_async([PARRAFO], "en", "es", SIN_CACHE | TF_PARTIAL, PRIO_LOW if n % 2 else PRIO_NORMAL, 50 + n)
					if i % 3 == 2:
						time.sleep(0.02)
						t.cancel()
						if t.wait(5000) not in (JOB_CANCELLED, JOB_DONE):
							errores.append("no se canceló")
					elif t.wait(30000) != JOB_DONE or t.texts() != [bien]:
						errores.append("resultado distinto")
					t.release()
			except Exception as e:
				errores.append(repr(e))
		hilos = [threading.Thread(target=cliente, args=(n,)) for n in range(4)]
		for h in hilos:
			h.start()
		for h in hilos:
			h.join(60)
		self.assertEqual(errores, [])
		self.assertEqual(xt.translate(PARRAFO, "en", "es", SIN_CACHE), bien)


class PruebasParcial(unittest.TestCase):
	def tearDown(self):
		xt.configure(sentence_threads=0, family_preference=["firefox", "opusmt", "argos"])

	def _comprobar(self, textos, origen="en"):
		vistos, r, primero, total = seguir(xt.translate_async(textos, origen, "es", SIN_CACHE | TF_PARTIAL))
		finales = [it["text"] for it in r["items"]]
		for n, parciales in vistos:
			self.assertEqual(parciales[:n], finales[:n])
			if len(parciales) > n:
				self.assertTrue(finales[n].startswith(parciales[n]), (parciales[n], finales[n]))
		self.assertEqual(vistos[-1], (len(textos), finales))
		return vistos, primero, total

	def test_siempre_es_el_principio_del_final(self):
		for familia in ("firefox", "opusmt", "argos"):
			for hilos in (1, 4):
				xt.configure(family_preference=[familia], sentence_threads=hilos)
				vistos, primero, total = self._comprobar([PARRAFO])
				self.assertGreater(len(vistos), 1, familia)
				print(f"\n  {familia}, {hilos} hilos: primera frase {primero:.0f} ms, todo {total:.0f} ms", end="")
				self.assertLess(primero, total * 0.8)

	def test_varios_textos_y_mezcla(self):
		self._comprobar(["Settings", PARRAFO, "\n".join(FRASES)])
		self._comprobar(["El archivo ya está guardado en su equipo. " + PARRAFO], "auto")

	def test_con_pivote(self):
		xt.configure(family_preference=["firefox"])
		self._comprobar(["Le fichier est déjà ouvert. Veuillez redémarrer votre ordinateur maintenant. La batterie est faible."], "fr")

	def test_sin_la_bandera_no_hay_parcial(self):
		t = xt.translate_async([PARRAFO], "en", "es", SIN_CACHE)
		self.assertEqual(t.partial(), (0, []))
		t.wait(20000)
		self.assertEqual(t.partial(), (0, []))
		t.release()
		with self.assertRaises(XeTranslateError):
			t.partial()


if __name__ == "__main__":
	unittest.main()
