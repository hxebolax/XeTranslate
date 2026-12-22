# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Carga los módulos auténticos del NVDA instalado (library.zip) sin arrancar NVDA.

Sirve para probar el complemento contra el código real de la versión instalada: braille, capa de
órdenes, gestos, configuración, voz y diálogos. No toca el NVDA que esté en marcha ni su configuración:
usa una carpeta de configuración temporal. Sigue el arranque de las pruebas de NVDA (tests/unit).
Necesita Python 3.13 de 64 bits, el mismo que usa NVDA 2026.
"""
import logging
import os
import sys
import tempfile

NVDA = os.environ.get("NVDA_DIR", r"C:\Program Files\NVDA")
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CONFIG = tempfile.mkdtemp(prefix="xt_nvda_")
DICHO: list = []  # lo que llega al sintetizador, después de los filtros


def disponible() -> bool:
	return os.path.isfile(os.path.join(NVDA, "library.zip")) and sys.version_info[:2] == (3, 13)


def arrancar(idioma: str = "es"):
	sys.path[:0] = [os.path.join(NVDA, "library.zip"), NVDA]
	sys.frozen = "windows_exe"  # como en NVDA instalado: así encuentra sus carpetas
	sys.executable = os.path.join(NVDA, "nvda.exe")  # winrt busca sus tablas junto al ejecutable
	os.add_dll_directory(NVDA)
	os.chdir(NVDA)
	sys.argv = [os.path.join(NVDA, "nvda.exe")]
	import types
	certificados = os.path.join(NVDA, "cacert.pem")  # el ejecutable de NVDA redirige certifi a este archivo
	sys.modules["certifi"] = types.SimpleNamespace(where=lambda: certificados, contents=lambda: "")
	import monkeyPatches.comtypesMonkeyPatches as m
	m.replace_check_version()
	m.appendComInterfacesToGenSearchPath()
	import globalVars
	globalVars.appDir = NVDA
	import argparse
	if not isinstance(globalVars.appArgs, argparse.Namespace):
		globalVars.appArgs = globalVars.DefaultAppArgs()
	globalVars.appArgs.configPath = CONFIG
	globalVars.appArgs.secure = False
	import logHandler
	from logHandler import log
	registro = logging.FileHandler(os.path.join(CONFIG, "prueba.log"), encoding="utf-8")
	registro.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
	log.addHandler(registro)
	log.setLevel(logging.INFO)
	import config
	config.initialize()
	import languageHandler
	languageHandler.setLanguage(idioma)
	return logHandler


def iniciarSubsistemas():
	"""Los mismos subsistemas que inicializa NVDA en core.main, menos los que tocan el sistema (ganchos de teclado,
	eventos, sintetizador real). Devuelve la aplicación wx."""
	import types
	import addonHandler
	from addonStore import dataManager
	# Sin tienda de complementos: consultaría Internet.
	vacio = types.SimpleNamespace(installedAddons={})
	dataManager.addonDataManager = types.SimpleNamespace(_installedAddonsCache=vacio, storeDownloads=None)
	addonHandler.initialize()
	import wx
	app = wx.App(False)
	import appModuleHandler
	appModuleHandler.initialize()
	import vision
	vision.initialize()
	import characterProcessing
	characterProcessing.initialize()
	import config
	config.conf["speech"]["synth"] = "silence"
	config.conf["speech"]["autoLanguageSwitching"] = True
	import synthDriverHandler
	synthDriverHandler.initialize()
	import speech
	speech.initialize()
	import tones, nvwave  # noqa: F401, E401
	import braille
	config.conf["braille"]["display"] = "noBraille"
	config.conf["braille"]["cursorBlink"] = False
	braille.initialize()
	import braille.input
	braille.input.initialize()
	import ctypes
	import NVDAHelper
	import NVDAState
	NVDAHelper.localLib = ctypes.cdll.LoadLibrary(NVDAState.ReadPaths.nvdaHelperLocalDll)
	import inputCore
	inputCore.initialize()
	import speech.extensions
	speech.extensions.pre_speech.register(_oir)
	return app


def _oir(speechSequence, **kwargs):
	DICHO.append([x for x in speechSequence])


if __name__ == "__main__":
	arrancar()
	import buildVersion
	app = iniciarSubsistemas()
	import braille
	print(buildVersion.version, braille.handler.display.name, braille.handler.displaySize)
