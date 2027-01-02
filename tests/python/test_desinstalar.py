# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""installTasks.onUninstall con una simulación de NVDA sobre archivos reales (ConfigObj, como NVDA):
nvda.ini, un perfil de configuración, gestures.ini y la carpeta de datos del complemento.

Casos: desinstalar con «Borrar todo rastro» marcado, desinstalar sin marcarlo, y actualizar (la versión
nueva espera como PENDING_INSTALL), en el que nunca se borra nada."""

import enum
import importlib.util
import os
import shutil
import sys
import tempfile
import types
import unittest

try:
	import configobj
except ImportError:  # el que trae NVDA
	sys.path.append(os.path.join(os.environ.get("NVDA_DIR", r"C:\Program Files\NVDA"), "library.zip"))
	import configobj

import comun

RUTA = os.path.join(comun.RAIZ, "nvda", "addon", "installTasks.py")


class _Conf:
	"""Lo que installTasks usa de config.conf, con el mismo comportamiento que NVDA."""

	def __init__(self, carpeta):
		self.carpeta = carpeta
		self.profiles = [configobj.ConfigObj(os.path.join(carpeta, "nvda.ini"), encoding="UTF-8")]
		self._cache = {}

	def save(self):
		self.profiles[0].write()

	def listProfiles(self):
		for n in os.listdir(os.path.join(self.carpeta, "profiles")):
			if n.endswith(".ini"):
				yield n[:-4]

	def _getProfile(self, nombre):
		if nombre not in self._cache:
			self._cache[nombre] = configobj.ConfigObj(os.path.join(self.carpeta, "profiles", nombre + ".ini"), encoding="UTF-8")
		return self._cache[nombre]

	def _writeProfileToFile(self, ruta, perfil):
		with open(ruta, "wb") as f:
			perfil.write(f)


class PruebasDesinstalar(unittest.TestCase):
	def setUp(self):
		self.tmp = tempfile.mkdtemp(prefix="xt_desinstalar_")
		os.makedirs(os.path.join(self.tmp, "profiles"))
		os.makedirs(os.path.join(self.tmp, "addons"))
		os.makedirs(os.path.join(self.tmp, "xeTranslate", "modelos"))
		with open(os.path.join(self.tmp, "xeTranslate", "modelos", "model.bin"), "wb") as f:
			f.write(b"x" * 100)
		with open(os.path.join(self.tmp, "nvda.ini"), "w", encoding="utf-8") as f:
			f.write("schemaVersion = 19\n[speech]\n\tsynth = oneCore\n[xeTranslate]\n\tdestino = en\n\tborrarAlDesinstalar = True\n")
		with open(os.path.join(self.tmp, "profiles", "juegos.ini"), "w", encoding="utf-8") as f:
			f.write("[xeTranslate]\n\tactivarAlIniciar = True\n[speech]\n\trate = 50\n")
		with open(os.path.join(self.tmp, "gestures.ini"), "w", encoding="utf-8") as f:
			f.write("[globalPlugins.consoleLog.GlobalPlugin]\n\tabrir = kb:nvda+shift+v\n"
				"[globalPlugins.xeTranslate.GlobalPlugin]\n\talternar = kb:nvda+control+shift+t\n\tcapa = kb:nvda+control+shift+x\n")
		self.estado = {"pendingInstallsSet": set()}
		self._modulos = dict(sys.modules)

		class Cat(str, enum.Enum):
			PENDING_INSTALL = "pendingInstallsSet"
		m = sys.modules
		m["config"] = types.SimpleNamespace(conf=_Conf(self.tmp))
		m["globalVars"] = types.SimpleNamespace(appArgs=types.SimpleNamespace(configPath=self.tmp, secure=False))

		class _Log:
			def __getattr__(self, n):
				return lambda *a, **k: None
		m["logHandler"] = types.SimpleNamespace(log=_Log())
		m["addonHandler"] = types.SimpleNamespace(state=self.estado, ADDON_PENDINGINSTALL_SUFFIX=".pendingInstall")
		m["addonStore"] = types.ModuleType("addonStore")
		m["addonStore.models"] = types.ModuleType("addonStore.models")
		m["addonStore.models.status"] = types.SimpleNamespace(AddonStateCategory=Cat)
		m["NVDAState"] = types.SimpleNamespace(WritePaths=types.SimpleNamespace(
			addonsDir=os.path.join(self.tmp, "addons"), gesturesConfigFile=os.path.join(self.tmp, "gestures.ini")))
		m.pop("inputCore", None)
		spec = importlib.util.spec_from_file_location("installTasks_prueba", RUTA)
		self.tareas = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(self.tareas)

	def tearDown(self):
		for n in list(sys.modules):
			if n not in self._modulos:
				del sys.modules[n]
		sys.modules.update(self._modulos)
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _leer(self, *partes):
		with open(os.path.join(self.tmp, *partes), encoding="utf-8") as f:
			return f.read()

	def test_borra_todo_rastro(self):
		self.tareas.onUninstall()
		self.assertNotIn("xeTranslate", self._leer("nvda.ini"))
		self.assertIn("synth = oneCore", self._leer("nvda.ini"))  # lo demás de NVDA queda igual
		perfil = self._leer("profiles", "juegos.ini")
		self.assertNotIn("xeTranslate", perfil)
		self.assertIn("rate = 50", perfil)
		gestos = self._leer("gestures.ini")
		self.assertNotIn("xeTranslate", gestos)
		self.assertIn("consoleLog", gestos)  # los gestos de otros complementos no se tocan
		self.assertFalse(os.path.exists(os.path.join(self.tmp, "xeTranslate")))

	def test_marca_en_la_carpeta_de_datos(self):
		# La opción estaba solo en un perfil: la marca de la carpeta de datos basta.
		conf = sys.modules["config"].conf
		conf.profiles[0]["xeTranslate"]["borrarAlDesinstalar"] = "False"
		with open(os.path.join(self.tmp, "xeTranslate", "borrar_al_desinstalar"), "w") as f:
			f.write("x")
		self.tareas.onUninstall()
		self.assertFalse(os.path.exists(os.path.join(self.tmp, "xeTranslate")))

	def test_sin_la_opcion_no_borra(self):
		sys.modules["config"].conf.profiles[0]["xeTranslate"]["borrarAlDesinstalar"] = "False"
		self.tareas.onUninstall()
		self.assertIn("xeTranslate", self._leer("nvda.ini"))
		self.assertIn("xeTranslate", self._leer("gestures.ini"))
		self.assertTrue(os.path.isfile(os.path.join(self.tmp, "xeTranslate", "modelos", "model.bin")))

	def test_actualizar_nunca_borra(self):
		self.estado["pendingInstallsSet"].add("xeTranslate")
		self.tareas.onUninstall()
		self.assertTrue(os.path.isfile(os.path.join(self.tmp, "xeTranslate", "modelos", "model.bin")))
		self.assertIn("xeTranslate", self._leer("gestures.ini"))
		self.estado["pendingInstallsSet"].clear()
		os.makedirs(os.path.join(self.tmp, "addons", "xeTranslate.pendingInstall"))
		self.tareas.onUninstall()
		self.assertTrue(os.path.isfile(os.path.join(self.tmp, "xeTranslate", "modelos", "model.bin")))

	def test_mapa_de_gestos_en_memoria(self):
		"""Si inputCore ya estuviera cargado, también se limpia su mapa de gestos del usuario."""
		guardado = []

		class Mapa:
			def __init__(self):
				self._map = {"kb:nvda+control+shift+t": [("globalPlugins.xeTranslate", "GlobalPlugin", "alternar")],
					"kb:nvda+shift+v": [("globalPlugins.consoleLog", "GlobalPlugin", "abrir")]}

			def remove(self, gesto, modulo, clase, script):
				self._map[gesto].remove((modulo, clase, script))

			def save(self):
				guardado.append(True)
		mapa = Mapa()
		sys.modules["inputCore"] = types.SimpleNamespace(manager=types.SimpleNamespace(userGestureMap=mapa))
		self.tareas.onUninstall()
		self.assertEqual(mapa._map["kb:nvda+control+shift+t"], [])
		self.assertEqual(len(mapa._map["kb:nvda+shift+v"]), 1)
		self.assertEqual(guardado, [True])


if __name__ == "__main__":
	unittest.main()
