# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Verificación de la firma de las actualizaciones de XeTranslate (sin bibliotecas externas).

Cada versión publica un manifiesto (xeTranslate-actualizacion.json) con la versión, la URL, el tamaño
y el SHA-256 del paquete, firmado con RSA-3072 (PKCS#1 v1.5, SHA-256) con una clave privada que solo
tiene el autor (scripts/firma.py). Aquí está únicamente la clave pública: un manifiesto alterado, o un
paquete sustituido en GitHub, no pasa la verificación y no se instala.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json

CLAVE_PUBLICA = (
	"zoYYPYkcftUR+GUtKy2x4Ea3npc3OXZdldL03V2TDZ2xpbyH4kd1FVtfDttAa3DRuObKgvME9Rsx0Za81JXRPLsv6JPY1KaC"
	"g9mhICnwqAfLAiV1WfWAn7S2CroM19Mz7i3Siv6StDXeaiqpev+KaKOSuLmntqx7n8R3qUD2Ak2+BMufoYk1c7oMoEqMWnWO"
	"gNR0146qiLmnK/NDQCEYQ6l/jxuhsys/mmxTO9wSIA8fvNQyS2q94zgPUCk3E+3lWSjmBLjam5ku3VvkZJF0kjgHL06p9z5S"
	"EGiyvRAbgFpL2s1hxL/VH76TWKvD2NAUL2RjRmt6vSdo6VSz/6+eEEITGC0KWLlTe+iy4Eo65haHU7iqk0Hd+OgUD3Jc5uxO"
	"lDKgrzrhNn3IAE6JCuFW3ldzbZhfguHaOJtZ2WGhfGW7tkLROeaQMG++j2CfYWpikjbaEuxpA1StX1SMe+gGfa/tc0mXOQLO"
	"s9X7/2WjhiPbY/uz4/8YUDa/GuMcbTkL"
)
EXPONENTE = 65537
_INFO_DIGEST_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


def carga(info: dict) -> bytes:
	"""Bytes firmados: el JSON sin «firma», con claves ordenadas, sin espacios y en ASCII."""
	sinFirma = {k: v for k, v in info.items() if k != "firma"}
	return json.dumps(sinFirma, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def firmaValida(info: dict, clavePublica: str = CLAVE_PUBLICA) -> bool:
	try:
		firma = base64.b64decode(info["firma"], validate=True)
		n = int.from_bytes(base64.b64decode(clavePublica), "big")
	except (KeyError, ValueError, TypeError):
		return False
	longitud = (n.bit_length() + 7) // 8
	valor = int.from_bytes(firma, "big")
	if len(firma) != longitud or valor >= n:
		return False
	digest = _INFO_DIGEST_SHA256 + hashlib.sha256(carga(info)).digest()
	esperado = b"\x00\x01" + b"\xff" * (longitud - len(digest) - 3) + b"\x00" + digest
	return hmac.compare_digest(pow(valor, EXPONENTE, n).to_bytes(longitud, "big"), esperado)
