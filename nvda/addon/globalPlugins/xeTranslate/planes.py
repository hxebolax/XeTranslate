# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Qué modelos hay que descargar para traducir de un idioma a otro.

Lo usan el asistente de idiomas y el ofrecimiento del idioma que falta. Nada se descarga aquí: solo se
elige, y siempre decide el usuario. Para cada par se toma el modelo directo más adecuado o, si no lo
hay, dos encadenados a través del inglés.
"""

from __future__ import annotations

LIGERO = "ligero"
CALIDAD = "calidad"

# Tamaño aproximado cuando el catálogo no lo dice (MB de la descarga).
_ESTIMADO = {"firefox": 25, "softcatala": 75, "argos": 90, "hplt": 310, "opusmt": 290}
MULTILINGUES = ("nllb", "m2m100", "small100")


def _base(c: str) -> str:
	return (c or "").split("-")[0].lower()


def tamano(e: dict) -> int:
	"""Tamaño de la descarga en bytes: el del catálogo o una estimación por familia."""
	n = int(e.get("size") or 0)
	if n:
		return n
	if e.get("variant") == "tiny":
		return 70 << 20
	return _ESTIMADO.get(e.get("provider"), 300) << 20


def _puntos(e: dict, preferencia: str) -> tuple:
	"""Clave de orden: la menor gana."""
	prov, variante = e.get("provider"), e.get("variant")
	if preferencia == CALIDAD:
		# La puntuación chrF solo existe en OPUS-MT: ordena dentro de esa familia.
		orden = 3 if variante == "tiny" else {"opusmt": 0, "hplt": 1, "softcatala": 2, "firefox": 2, "argos": 3}.get(prov, 4)
		return orden, -float(e.get("chrf") or 0), tamano(e)
	return tamano(e), {"firefox": 0, "opusmt": 1, "softcatala": 2}.get(prov, 3), -float(e.get("chrf") or 0)


def _sirve(e: dict) -> bool:
	"""Modelos bilingües que funcionan; ni de grupo, ni multilingües, ni los «big» (lentos para la voz)."""
	return (e.get("compatibility") == "compatible" and not e.get("group") and e.get("variant") != "big"
		and e.get("provider") not in MULTILINGUES)


def mejor(entradas: list, src: str, tgt: str, preferencia: str = LIGERO):
	"""Mejor modelo directo del catálogo para un par, o None."""
	validas = [e for e in entradas if _sirve(e) and _base(e.get("src")) == _base(src) and _base(e.get("tgt")) == _base(tgt)]
	return min(validas, key=lambda e: _puntos(e, preferencia)) if validas else None


def _instalado(entradas: list, src: str, tgt: str) -> bool:
	return any(e.get("installed") and _base(e.get("src")) == _base(src) and _base(e.get("tgt")) == _base(tgt) for e in entradas)


def plan(entradas: list, src: str, tgt: str, preferencia: str = LIGERO):
	"""Modelos que faltan para traducir de src a tgt: [] si ya hay lo necesario o None si no es posible."""
	if _base(src) == _base(tgt) or _instalado(entradas, src, tgt):
		return []
	directo = mejor(entradas, src, tgt, preferencia)
	if directo:
		return [directo]
	if "en" in (_base(src), _base(tgt)):
		return None
	etapas = []
	for o, d in ((src, "en"), ("en", tgt)):
		if _instalado(entradas, o, d):
			continue
		e = mejor(entradas, o, d, preferencia)
		if not e:
			return None
		etapas.append(e)
	return etapas


def planVarios(entradas: list, origenes: list, tgt: str, preferencia: str = LIGERO) -> tuple:
	"""(modelos sin repetir, idiomas para los que no hay modelo) para varios idiomas de origen."""
	elegidos: dict = {}
	sinModelo = []
	for o in origenes:
		p = plan(entradas, o, tgt, preferencia)
		if p is None:
			sinModelo.append(o)
			continue
		for e in p:
			elegidos[e["id"]] = e
	return list(elegidos.values()), sinModelo


def origenesPosibles(entradas: list, tgt: str) -> set:
	"""Idiomas desde los que se puede traducir a tgt con un modelo directo o a través del inglés."""
	pares = {(_base(e.get("src")), _base(e.get("tgt"))) for e in entradas if _sirve(e)}
	t = _base(tgt)
	posibles = {s for s, d in pares if d == t}
	if ("en", t) in pares:
		posibles |= {s for s, d in pares if d == "en"}
	return posibles - {t, "*", ""}
