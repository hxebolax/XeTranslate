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
	"vpAhOC8804oBa8TlekLiTWrAiL9n2VrkkhlpMMIqdvbtFjGFVa6FqKf9j2YTsHhEDsG6W9QGPGn8kTFe1+B4FX1c0LdhHBq8"
	"F7dKGGZabANzlSjU2UIh7UrulEg2VJyLcZu6EQZ92dxNTuTkxCnkw7NT1wvsaiSm7h3R8NYVSzC9DZsY1076QCRdHp3VlriX"
	"snunY5VTDHcsFpLuAE3uANT3nOT78XPW07+Ak62R28DYak08wQbpVDpDAIVQXb9/fLbTJnOO7BAeV94ki3V/SGX/cmnfrYo+"
	"Ls5qT9Y8Z8BRfxmToZjjCFdSVdoIRiXsoBkMhzUtnCiska5PCzxU1gTBMK+mX1LwIYwI1mlQXuNpLyhpFHM3DqIEYxWqj9rA"
	"kIh9cgxjHKsEl8WFeFeeMzm0tG+1ilvm7EXM4iuKkEV3F1NveqgSyfA/h0u7KTSWBFkggdBGMPVlNa5a7amt3WxyIH3PvgVk"
	"ByRTo2ZP7TiVmnlImVAPPEJLYbLZZymZ"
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
