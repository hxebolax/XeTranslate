# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Idioma de la interfaz del complemento.

addonHandler.initTranslation() deja los textos en el idioma del código fuente (español) cuando no hay
traducción para el idioma de NVDA. Una persona con NVDA en francés o en alemán entiende antes el inglés,
así que aquí se usa la traducción inglesa en ese caso. Con NVDA en español, o en un idioma cuyos hablantes
leen español (catalán, gallego, euskera, aragonés, asturiano), se conserva el texto original.
"""

from __future__ import annotations

import gettext
import os
import sys

import addonHandler
import languageHandler
from logHandler import log

# Idiomas de NVDA para los que es mejor el español que el inglés si no tienen traducción propia.
LEEN_ESPANOL = ("es", "ca", "gl", "eu", "an", "ast")

_traducciones = None


def elegir(carpetaLocale: str, idioma: str):
	"""Traducción gettext para un idioma: la suya, la inglesa o ninguna (el español del código)."""
	codigo = idioma or "en"
	try:
		return gettext.translation("nvda", localedir=carpetaLocale, languages=[codigo])
	except OSError:
		pass
	if codigo.replace("-", "_").split("_")[0].lower() in LEEN_ESPANOL:
		return gettext.NullTranslations()
	return gettext.translation("nvda", localedir=carpetaLocale, languages=["en"], fallback=True)


def iniciar() -> None:
	"""Sustituye a addonHandler.initTranslation(): instala _, ngettext, pgettext y npgettext en el módulo que llama."""
	global _traducciones
	if _traducciones is None:
		try:
			addon = addonHandler.getCodeAddon()
			_traducciones = elegir(os.path.join(addon.path, "locale"), languageHandler.getLanguage())
		except AttributeError:  # pruebas sin NVDA: se usa el _ que haya instalado la prueba
			return
		except Exception:
			log.error("XeTranslate: no se pudo cargar la traducción de la interfaz", exc_info=True)
			_traducciones = gettext.NullTranslations()
	g = sys._getframe(1).f_globals
	g["_"] = _traducciones.gettext
	g["ngettext"] = _traducciones.ngettext
	g["pgettext"] = _traducciones.pgettext
	g["npgettext"] = _traducciones.npgettext
