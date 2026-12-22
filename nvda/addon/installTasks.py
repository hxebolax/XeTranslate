# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Tareas de instalación y desinstalación de XeTranslate (las llama NVDA: addonHandler.runInstallTask).

onUninstall: si el usuario marcó «Borrar todo rastro de XeTranslate al desinstalarlo», se borra:
  1. La sección [xeTranslate] de la configuración base (nvda.ini) y de cada perfil de configuración.
  2. Los gestos asignados al complemento en gestures.ini (sección globalPlugins.xeTranslate.GlobalPlugin).
  3. La carpeta «xeTranslate» de la configuración del usuario: modelos, diccionarios, caché y glosario.

Cómo lo hace NVDA (source/addonHandler y source/core.py), que es lo que se sigue aquí:
  - Al quitar un complemento desde la tienda solo se marca (PENDING_REMOVE); onUninstall se ejecuta en el
    siguiente arranque, en addonHandler.initialize(), después de config.initialize() y antes de
    inputCore.initialize(). Por eso la configuración ya está cargada (se borra de config.conf.profiles[0]
    en memoria y se guarda, o NVDA la volvería a escribir al salir) y gestures.ini aún no se ha leído
    (se edita el archivo; si inputCore ya existiera, también su mapa de gestos del usuario).
  - Al ACTUALIZAR, NVDA también quita la versión vieja con onUninstall, mientras la nueva espera como
    PENDING_INSTALL (o en una carpeta «.pendingInstall»). En ese caso no se borra nada: los modelos y la
    configuración deben sobrevivir a las actualizaciones.
  - La carpeta de datos se puede borrar porque el complemento todavía no se ha cargado: la DLL no está
    en uso.
"""

import os
import shutil

import config
import globalVars
from logHandler import log

NOMBRE = "xeTranslate"
SECCION = "xeTranslate"
SECCION_GESTOS = "globalPlugins.xeTranslate.GlobalPlugin"
MARCA = "borrar_al_desinstalar"


def _carpetaDatos() -> str:
	return os.path.join(globalVars.appArgs.configPath, "xeTranslate")


def _esActualizacion() -> bool:
	"""Cierto si hay una versión nueva esperando a instalarse (actualización, no desinstalación)."""
	try:
		import addonHandler
		from addonStore.models.status import AddonStateCategory
		if NOMBRE in addonHandler.state[AddonStateCategory.PENDING_INSTALL]:
			return True
		sufijo = getattr(addonHandler, "ADDON_PENDINGINSTALL_SUFFIX", ".pendingInstall")
		from NVDAState import WritePaths
		if os.path.isdir(os.path.join(WritePaths.addonsDir, NOMBRE + sufijo)):
			return True
	except Exception:
		log.debugWarning("XeTranslate: no se pudo comprobar si es una actualización", exc_info=True)
		return True  # ante la duda, no se borra nada
	return False


def _borrarPedido() -> bool:
	"""La opción se guarda en la configuración y, por si estaba en un perfil, como marca en la carpeta de datos."""
	if os.path.isfile(os.path.join(_carpetaDatos(), MARCA)):
		return True
	try:
		valor = config.conf.profiles[0].get(SECCION, {}).get("borrarAlDesinstalar", False)
		return str(valor).strip().lower() in ("true", "1", "yes")
	except Exception:
		return False


def _borrarConfiguracion() -> None:
	conf = config.conf
	base = conf.profiles[0]
	if SECCION in base:
		del base[SECCION]
		conf.save()
		log.info("XeTranslate: sección quitada de la configuración base")
	for nombre in list(conf.listProfiles()):
		try:
			perfil = conf._getProfile(nombre)
			if SECCION in perfil:
				del perfil[SECCION]
				conf._writeProfileToFile(perfil.filename, perfil)
				log.info(f"XeTranslate: sección quitada del perfil {nombre}")
		except Exception:
			log.warning(f"XeTranslate: no se pudo limpiar el perfil {nombre}", exc_info=True)


def _borrarGestos() -> None:
	from NVDAState import WritePaths
	ruta = WritePaths.gesturesConfigFile
	if os.path.isfile(ruta):
		from configobj import ConfigObj
		gestos = ConfigObj(ruta, encoding="UTF-8")
		if SECCION_GESTOS in gestos:
			del gestos[SECCION_GESTOS]
			gestos.write()
			log.info("XeTranslate: gestos quitados de gestures.ini")
	try:
		import inputCore
		manager = getattr(inputCore, "manager", None)
		if manager is not None:
			mapa = manager.userGestureMap
			# _map: {gesto: [(módulo, clase, script)]}, igual que lo recorre GlobalGestureMap.export().
			quitados = 0
			for gesto, scripts in list(mapa._map.items()):
				for modulo, clase, script in list(scripts):
					if modulo == "globalPlugins.xeTranslate" and clase == "GlobalPlugin":
						mapa.remove(gesto, modulo, clase, script)
						quitados += 1
			if quitados:
				mapa.save()
	except Exception:
		log.debugWarning("XeTranslate: no se pudo limpiar el mapa de gestos en memoria", exc_info=True)


def onUninstall():
	if globalVars.appArgs.secure or _esActualizacion() or not _borrarPedido():
		return
	log.info("XeTranslate: desinstalación con borrado de todos los datos pedida por el usuario")
	for paso in (_borrarConfiguracion, _borrarGestos):
		try:
			paso()
		except Exception:
			log.error(f"XeTranslate: fallo en {paso.__name__}", exc_info=True)
	carpeta = _carpetaDatos()
	if os.path.isdir(carpeta):
		shutil.rmtree(carpeta, ignore_errors=True)
		if os.path.isdir(carpeta):
			log.error("XeTranslate: no se pudo borrar del todo la carpeta de datos %s", carpeta)
		else:
			log.info("XeTranslate: carpeta de datos borrada")
