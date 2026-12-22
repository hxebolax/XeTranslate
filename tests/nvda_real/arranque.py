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

SONIDOS: list = []  # archivos de sonido que habría reproducido NVDA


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


def prepararComplementos(datosModelos: str, braille: str = "") -> None:
	"""Copia el complemento (y, si se indica, el de la línea braille virtual) a la configuración temporal."""
	import shutil
	addons = os.path.join(CONFIG, "addons")
	os.makedirs(addons)
	destino = os.path.join(addons, "xeTranslate")
	shutil.copytree(os.path.join(RAIZ, "nvda", "addon"), destino, ignore=shutil.ignore_patterns("__pycache__"))
	shutil.copy(os.path.join(RAIZ, "build", "XeTranslate.dll"), os.path.join(destino, "globalPlugins", "xeTranslate"))
	if braille:
		shutil.copytree(braille, os.path.join(addons, os.path.basename(braille)), ignore=shutil.ignore_patterns("__pycache__"))
	if datosModelos:
		shutil.copytree(datosModelos, os.path.join(CONFIG, "xeTranslate"), ignore=shutil.ignore_patterns("tmp"))
	with open(os.path.join(CONFIG, "nvda.ini"), "w", encoding="utf-8") as f:
		f.write("[xeTranslate]\n\tred = False\n[update]\n\tautoCheck = False\n[speech]\n\tsynth = silence\n")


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
	import speechDictHandler
	speechDictHandler.initialize()
	import synthDriverHandler
	synthDriverHandler.initialize()
	synthDriverHandler.setSynth("silence")
	import speech
	speech.initialize()
	import nvwave
	nvwave.playWaveFile = lambda archivo, *a, **k: SONIDOS.append(os.path.basename(archivo))  # sin salida de audio
	import braille
	config.conf["braille"]["display"] = "noBraille"
	config.conf["braille"]["cursorBlink"] = False
	braille.initialize()
	import braille.input
	braille.input.initialize()
	import inputCore
	inputCore.initialize()
	import ctypes
	import watchdog
	# El original pasa por nvdaHelperLocal, que no se inicializa aquí porque inyecta código en otros programas.
	enviar = ctypes.WinDLL("user32").SendMessageW
	enviar.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p)
	enviar.restype = ctypes.c_ssize_t
	watchdog.cancellableSendMessage = lambda h, m, w, l, flags=0, timeout=0: enviar(h, m, w, l)
	import keyboardHandler  # noqa: F401  registra el origen de gestos «kb»
	import api
	import IAccessibleHandler  # noqa: F401  antes que NVDAObjects.IAccessible (importación circular)
	import NVDAObjects.IAccessible
	import gui
	gui.initialize()  # ventana y menú de NVDA, sin mostrarse
	escritorio = NVDAObjects.IAccessible.getNVDAObjectFromEvent(__import__("winUser").getDesktopWindow(), -4, 0)
	api.setDesktopObject(escritorio)
	api.setForegroundObject(escritorio)
	api.setFocusObject(escritorio)
	api.setNavigatorObject(escritorio)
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
