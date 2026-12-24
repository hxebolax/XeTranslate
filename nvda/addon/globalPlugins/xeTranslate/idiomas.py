# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Nombres de idiomas en el idioma de la interfaz de NVDA y utilidades de formato."""

from __future__ import annotations

import languageHandler

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

# Motores que detectan el idioma: están en el catálogo y entre lo instalado, pero no traducen.
DETECTORES = ("fasttext", "eldc")


def nombreIdioma(codigo: str, nombreReserva: str = "") -> str:
	"""Nombre localizado por NVDA; si no lo conoce, el nombre que da la DLL o el código."""
	if not codigo:
		return ""
	if codigo == "auto":
		# Translators: Automatic source language detection.
		return _("Automático (detectar)")
	try:
		desc = languageHandler.getLanguageDescription(codigo.replace("-", "_"))
	except Exception:
		desc = None
	if desc:
		return desc
	return nombreReserva or codigo


def tamanoLegible(n: int) -> str:
	"""Tamaño en unidades comprensibles para la voz."""
	if not n:
		# Translators: Unknown size.
		return _("desconocido")
	for unidad, factor in ((_("GB"), 1 << 30), (_("MB"), 1 << 20), (_("KB"), 1 << 10)):
		if n >= factor:
			return f"{n / factor:.1f} {unidad}".replace(".", ",")
	return _("{n} bytes").format(n=n)


def tiempoLegible(segundos) -> str:
	"""Tiempo restante en minutos y segundos."""
	if segundos is None:
		return ""
	s = int(segundos)
	if s >= 60:
		# Translators: Remaining time in minutes and seconds.
		return _("{m} min {s} s").format(m=s // 60, s=s % 60)
	return _("{s} s").format(s=s)


_ISO3 = {"en": "eng", "es": "spa", "fr": "fra", "de": "deu", "it": "ita", "pt": "por", "ru": "rus", "nl": "nld",
	"pl": "pol", "ca": "cat", "eu": "eus", "gl": "glg", "ja": "jpn", "zh": "zho", "ar": "ara", "tr": "tur"}


def iso3(xt, codigo: str) -> str:
	"""Código ISO 639-3 (el que usa FreeDict: «eng», «spa») a partir del código del complemento."""
	if not codigo or codigo == "auto":
		return ""
	base = codigo.split("-")[0].lower()
	try:
		for i in xt.languages() if xt else []:
			if i["code"].split("-")[0].lower() == base and i.get("iso3"):
				return i["iso3"]
	except Exception:
		pass
	return _ISO3.get(base, base)
