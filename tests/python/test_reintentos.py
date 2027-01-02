# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Los dos actualizadores no repiten enseguida una consulta fallida a GitHub. Red, reloj y temporizador simulados."""

import datetime
import email.message
import email.utils
import importlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
import urllib.error
from unittest import mock

import comun

PAQUETE = os.path.join(comun.RAIZ, "nvda", "addon", "globalPlugins", "xeTranslate")
HORA, DIA = 3600, 24 * 3600
INICIO = float(int(time.time()))


def http(codigo, **cabeceras):
	h = email.message.Message()
	for k, v in cabeceras.items():
		h[k.replace("_", "-")] = str(v)
	return urllib.error.HTTPError("https://x", codigo, "error", h, None)


class Hilo:
	"""threading.Thread que se ejecuta en el momento."""

	def __init__(self, target, args=(), **k):
		self._f = lambda: target(*args)

	def start(self):
		self._f()

	def is_alive(self):
		return False


class PruebasReintentos(unittest.TestCase):
	def setUp(self):
		self.carpeta = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, self.carpeta, True)
		self.ahora = INICIO
		self.conf = {"buscarActualizaciones": True, "red": True}
		self.avisos, self.pendiente = [], None
		mod = types.SimpleNamespace
		nada = lambda *a, **k: None  # noqa: E731
		paquete = types.ModuleType("xtReintentos")
		paquete.__path__ = [PAQUETE]
		guiHelper = types.ModuleType("gui.guiHelper")
		falsos = {
			"xtReintentos": paquete,
			"xtReintentos.idioma_ui": mod(iniciar=nada),
			"xtReintentos.controles": mod(instalarAyuda=nada, ponerAyuda=nada),
			"xtReintentos.configuracion": mod(conf=lambda: self.conf, carpetaDatos=lambda: self.carpeta, idiomaNVDA=lambda: "es"),
			"addonHandler": mod(getCodeAddon=lambda: mod(version="1.0.0", path=self.carpeta, manifest={"name": "xeTranslate", "version": "1.0.0"})),
			"globalVars": mod(appArgs=mod(secure=False)), "config": mod(isAppX=False), "ui": mod(message=nada),
			"languageHandler": mod(getLanguage=lambda: "es"),
			"logHandler": mod(log=mod(info=nada, debug=nada, warning=nada, error=nada, debugWarning=nada)),
			"gui": mod(guiHelper=guiHelper, messageBox=lambda t, *a, **k: self.avisos.append(t)), "gui.guiHelper": guiHelper,
			"wx": mod(Dialog=object, CallAfter=lambda f, *a: f(*a), OK=0, ICON_ERROR=0, ICON_INFORMATION=0),
			"core": mod(callLater=self._programar),
		}
		for p in (mock.patch.dict(sys.modules, falsos), mock.patch("time.time", lambda: self.ahora), mock.patch("threading.Thread", Hilo),
				mock.patch("builtins._", lambda s: s, create=True)):
			p.start()
			self.addCleanup(p.stop)
		self.U = importlib.import_module("xtReintentos.actualizador")
		self.R = importlib.import_module("xtReintentos.actualizadorRecursos")
		self.consultas = []
		self.respuesta = None
		for objeto, nombre, falso in ((self.U.urllib.request, "urlopen", self._red), (self.R, "urlopen", self._red),
				# Sin esto escribiría el estado en la carpeta del código fuente.
				(self.R.ActualizadorRecursos, "_obtenerRutaComplemento", lambda r: self.carpeta)):
			p = mock.patch.object(objeto, nombre, falso)
			p.start()
			self.addCleanup(p.stop)

	def _programar(self, ms, f):
		mio = self.pendiente = [self.ahora + ms / 1000, f]

		def parar():
			if self.pendiente is mio:
				self.pendiente = None
		return types.SimpleNamespace(Stop=parar)

	def _red(self, peticion, **k):
		self.consultas.append(self.ahora)
		if isinstance(self.respuesta, Exception):
			raise self.respuesta
		return io.BytesIO(self.respuesta)

	def _avanzar(self, segundos):
		fin = self.ahora + segundos
		while self.pendiente and self.pendiente[0] <= fin:
			(self.ahora, f), self.pendiente = self.pendiente, None
			f()
		self.ahora = fin

	def _version(self):
		a = self.U.Actualizador(types.SimpleNamespace(interceptor=types.SimpleNamespace(anunciar=lambda *x: None)))
		a.iniciar()
		return a

	def _recursos(self, modo="inicio"):
		return self.R.ActualizadorRecursos("hxebolax", "XeTranslate", modo_comprobacion=modo, intervalo_horas=24, notificar_usuario=False,
			tag_release="recursos_1.1")

	def _estado(self, nombre="actualizacion.json", **datos):
		ruta = os.path.join(self.carpeta, nombre)
		if datos:
			with open(ruta, "w", encoding="utf-8") as f:
				json.dump(datos, f)
		with open(ruta, encoding="utf-8") as f:
			return json.load(f)

	def _limite(self, segundos):
		return http(403, X_RateLimit_Remaining=0, X_RateLimit_Reset=int(self.ahora + segundos))

	SIN_NOVEDADES = b'{"tag_name": "v1.0.0", "assets": []}'

	def test_un_dia_de_errores(self):
		"""El fallo de verdad: antes eran unas 1400 consultas al día."""
		casos = ((OSError("sin red"), 5), (http(500), 5), (b"esto no es JSON", 1), (http(403, Retry_After=7200), 7), (self.SIN_NOVEDADES, 1))
		for respuesta, maximo in casos:
			with self.subTest(respuesta=repr(respuesta)):
				self._estado(ultimaComprobacion=self.ahora - 3 * DIA, omitida="9.9.9")  # como lo dejó la 1.1.7
				self.consultas.clear()
				self.respuesta = respuesta
				a = self._version()
				self._avanzar(DIA - 60)
				a.detener()
				self.assertLessEqual(len(self.consultas), maximo)
				self.assertGreaterEqual(len(self.consultas), 1)
				self.assertEqual(self._estado()["omitida"], "9.9.9")

	def test_firma_no_valida(self):
		base = "https://github.com/hxebolax/XeTranslate/releases/download/v9.0.0/"
		api = json.dumps({"tag_name": "v9.0.0", "assets": [{"name": self.U.ASSET_MANIFIESTO,
			"browser_download_url": base + self.U.ASSET_MANIFIESTO}]}).encode()
		with mock.patch.object(self.U, "_leer", lambda url, *a: self.consultas.append(url) or (api if url == self.U.URL_API else b'{"version": "9.0.0"}')):
			self._version()
			self._avanzar(DIA - 60)
			self.assertEqual(len(self.consultas), 2)  # la versión y su manifiesto, una sola vez
			self._avanzar(DIA)
			self.assertEqual(len(self.consultas), 4)

	def test_espera_segun_el_error(self):
		E = importlib.import_module("xtReintentos.reintentos")
		fecha = email.utils.formatdate(self.ahora + 2 * HORA, usegmt=True)
		red = OSError("x")
		for error, fallos, esperado in ((ValueError("x"), 1, DIA), (red, 1, HORA), (red, 2, 2 * HORA), (red, 99, DIA), (http(500), 1, HORA),
				(self._limite(3 * HORA), 1, 3 * HORA + 60), (self._limite(90 * DIA), 1, DIA), (self._limite(-HORA), 1, HORA),
				(http(429, Retry_After=7200), 1, 2 * HORA + 60), (http(403, Retry_After=fecha), 1, 2 * HORA + 60),
				(http(403, Retry_After=5), 1, HORA), (http(429, Retry_After="nada"), 1, HORA)):
			self.assertAlmostEqual(E.esperaTrasError(error, fallos), esperado, delta=2, msg=repr(error))
		self.assertIsNone(E.limiteDeGitHub(http(403, X_RateLimit_Remaining=12)))

	def test_reinicios_y_opcion(self):
		self.respuesta = self._limite(3 * HORA)
		a = self._version()
		self._avanzar(60)
		for _i in range(20):
			a.detener()  # se cierra NVDA
			a = self._version()
			self._avanzar(120)
			for valor in (False, True):
				self.conf["buscarActualizaciones"] = valor
				a.alCambiarConfiguracion()
				self.assertEqual(self.pendiente is not None, valor)
			self._avanzar(120)
		self.assertEqual(len(self.consultas), 1)
		self._avanzar(2 * HORA)
		self.assertEqual(len(self.consultas), 2)  # y pasado el límite, se vuelve a consultar

	def test_acierto_pone_a_cero(self):
		self.respuesta = OSError("x")
		self._version()
		self._avanzar(4 * HORA)
		self.assertEqual(self._estado()["fallos"], 3)
		self.respuesta = self.SIN_NOVEDADES
		self._avanzar(4 * HORA)
		self.assertEqual(self._estado()["fallos"], 0)
		self.assertAlmostEqual(self.pendiente[0] - self.consultas[-1], DIA, delta=2)

	def test_disco_y_estado_danado(self):
		for self.respuesta in (self.SIN_NOVEDADES, b"no es JSON"):
			self.consultas.clear()
			with mock.patch.object(self.U.Actualizador, "_guardarEstado", lambda *a, **k: None):
				a = self._version()
				self._avanzar(DIA - 60)
				a.detener()
			self.assertEqual(len(self.consultas), 1)
		self.respuesta = self.SIN_NOVEDADES
		for malo in ({"ultimaComprobacion": "x", "fallos": []}, {"proximaComprobacion": None, "ultimaComprobacion": None},
				{"ultimaComprobacion": self.ahora + 400 * DIA}, {"proximaComprobacion": self.ahora + 400 * DIA}):
			self.consultas.clear()
			self._estado(**malo)
			a = self._version()
			self._avanzar(HORA)
			a.detener()
			self.assertEqual(len(self.consultas), 1, malo)

	def test_a_mano(self):
		self.respuesta = self._limite(3 * HORA)
		a = self._version()
		self._avanzar(60)
		for n in (2, 3):
			a.comprobar(manual=True)
			self.assertEqual(len(self.consultas), n)
		self.assertEqual(len(self.avisos), 2)
		self.assertIn("GitHub ha limitado", self.avisos[0])
		self.respuesta = OSError("x")
		a.comprobar(manual=True)
		self.assertIn("No se pudo conectar", self.avisos[-1])

	def test_sin_permiso_de_red(self):
		self.conf["red"] = False
		a = self._version()
		self._avanzar(DIA)
		self.assertEqual(self.consultas, [])
		self.conf["red"] = True
		self.respuesta = self.SIN_NOVEDADES
		a.alCambiarConfiguracion()
		self._avanzar(120)
		self.assertEqual(len(self.consultas), 1)

	def test_recursos(self):
		"""Idiomas y manuales: se comprueban al arrancar y al cambiar opciones, pero no más de lo debido."""
		bueno = json.dumps({"assets": [{"name": "x_recursos.zip", "browser_download_url": "https://x"}], "body": f"**Hash:** `{'a' * 64}`"}).encode()
		for respuesta, espera in ((self._limite(3 * HORA), 3 * HORA + 60), (OSError("x"), HORA), (http(404), HORA), (b"{}", DIA), (bueno, DIA)):
			with self.subTest(respuesta=repr(respuesta)):
				self.ahora = INICIO
				# Una versión anterior, comprobada hace dos días y con los recursos al día.
				hace = datetime.datetime.fromtimestamp(INICIO - 2 * DIA, datetime.timezone.utc).isoformat()
				self._estado("recursos_estado.json", fecha_comprobacion=hace, hash_combinado="a" * 64)
				self.consultas.clear()
				self.respuesta = respuesta
				for _i in range(3):  # arranques de NVDA
					r = self._recursos()
					for _j in range(5):  # cambios de idioma u opciones
						r.comprobarActualizacion()
				self.assertEqual(len(self.consultas), 1)
				r.forzarActualizacion()  # a mano, siempre
				self.assertEqual(len(self.consultas), 2)
				r.comprobarActualizacion()
				self.assertEqual(len(self.consultas), 2)
				self.ahora += max(espera, 2 * HORA) + 60
				r.comprobarActualizacion()
				self.assertEqual(len(self.consultas), 3)
				self.assertEqual(self._estado("recursos_estado.json")["hash_combinado"], "a" * 64)
		# Sin poder escribir, lo recuerda en memoria; y una fecha futura o dañada no bloquea.
		self.respuesta = b"{}"
		for malo in ({"proxima_comprobacion": self.ahora + 400 * DIA}, {"fecha_comprobacion": "2099-01-01T00:00:00+00:00"},
				{"fecha_comprobacion": 5, "fallos": "x"}):
			self._estado("recursos_estado.json", **malo)
			self.consultas.clear()
			with mock.patch.object(self.R.ActualizadorRecursos, "_guardarEstado", lambda *a: None):
				r = self._recursos()
				r.comprobarActualizacion()
			self.assertEqual(len(self.consultas), 1, malo)


if __name__ == "__main__":
	unittest.main()
