# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Cuánto esperar antes de repetir una consulta automática a GitHub que ha fallado.

GitHub permite 60 consultas por hora sin autenticar a cada IP pública, compartidas por todos los equipos de la
casa: un error nunca puede hacer que se repita enseguida. Lo usan los dos actualizadores. No depende de NVDA.
"""

from __future__ import annotations

import email.utils
import time
import urllib.error

DIA_S = 24 * 3600
ESPERA_MINIMA_S = 3600  # se dobla con cada fallo seguido hasta un día


def limiteDeGitHub(error) -> float | None:
	"""Segundos que pide esperar GitHub si el error es por exceso de consultas (0 si no lo dice). None si no lo es."""
	if not isinstance(error, urllib.error.HTTPError) or error.code not in (403, 429):
		return None
	cabeceras = error.headers or {}
	espera = None
	valor = str(cabeceras.get("Retry-After") or "").strip()
	if valor:
		try:
			espera = float(valor) if valor.isdecimal() else email.utils.parsedate_to_datetime(valor).timestamp() - time.time()
		except (ValueError, OverflowError):
			pass
	if espera is None and str(cabeceras.get("X-RateLimit-Remaining") or "").strip() == "0":
		try:
			espera = float(cabeceras.get("X-RateLimit-Reset")) - time.time()
		except (TypeError, ValueError):
			espera = 0
	if espera is None:
		return 0 if error.code == 429 or valor else None
	return max(0, espera)


def esperaTrasError(error, fallos: int, definitivos: tuple = (ValueError,)) -> float:
	"""Segundos hasta el intento automático siguiente, entre una hora y un día. fallos: los seguidos, con este.
	definitivos: errores de datos o de firma, que seguirán igual hasta que se publique otra cosa."""
	if isinstance(error, definitivos):
		return DIA_S
	espera = ESPERA_MINIMA_S * 2 ** min(max(fallos, 1) - 1, 10)
	return min(DIA_S, max(espera, (limiteDeGitHub(error) or 0) + 60))


def numero(estado: dict, clave: str) -> float:
	"""Un número del estado guardado; 0 si falta o está dañado."""
	valor = estado.get(clave)
	return float(valor) if type(valor) in (int, float) else 0.0


def faltan(proxima: float, maximo: float = DIA_S) -> float:
	"""Segundos hasta esa hora; 0 si ya toca. Una hora imposible de lejana (se cambió el reloj) cuenta como vencida."""
	segundos = proxima - time.time()
	return segundos if 0 < segundos <= maximo + 60 else 0
