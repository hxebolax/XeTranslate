# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Firma de las actualizaciones de XeTranslate (RSA PKCS#1 v1.5 con SHA-256, solo biblioteca estándar).

Uso:
  python scripts/firma.py generar
      Crea el par de claves en %USERPROFILE%\\.xetranslate\\clave_firma.json (privada: NUNCA al repositorio)
      y muestra la clave pública para pegarla en actualizador.py (CLAVE_PUBLICA).
  python scripts/firma.py manifiesto <paquete.nvda-addon> [salida.json]
      Crea el manifiesto firmado de una versión (xeTranslate-actualizacion.json) con versión, URL,
      tamaño, SHA-256, NVDA mínimo y novedades en español e inglés (de buildVars.py y del .po inglés).
  python scripts/firma.py verificar <manifiesto.json>
      Comprueba la firma con la clave pública del complemento.

Guarde una copia de seguridad de clave_firma.json: sin ella no se pueden publicar actualizaciones que
las versiones instaladas acepten.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import sys
import types
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_CLAVE = os.path.join(os.path.expanduser("~"), ".xetranslate")
RUTA_CLAVE = os.path.join(CARPETA_CLAVE, "clave_firma.json")
INFO_DIGEST_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")
REPO = "hxebolax/XeTranslate"


# ---------------------------------------------------------------------- RSA
def _esPrimo(n: int, rondas: int = 48) -> bool:
	if n < 2:
		return False
	for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
		if n % p == 0:
			return n == p
	d, s = n - 1, 0
	while d % 2 == 0:
		d //= 2
		s += 1
	for _ in range(rondas):
		a = secrets.randbelow(n - 3) + 2
		x = pow(a, d, n)
		if x in (1, n - 1):
			continue
		for _r in range(s - 1):
			x = pow(x, 2, n)
			if x == n - 1:
				break
		else:
			return False
	return True


def _primo(bits: int) -> int:
	while True:
		candidato = secrets.randbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
		if _esPrimo(candidato):
			return candidato


def generarClaves(bits: int = 3072) -> dict:
	e = 65537
	while True:
		p, q = _primo(bits // 2), _primo(bits // 2)
		if p == q:
			continue
		n, fi = p * q, (p - 1) * (q - 1)
		if n.bit_length() == bits and fi % e:
			return {"n": n, "e": e, "d": pow(e, -1, fi)}


def carga(info: dict) -> bytes:
	"""Bytes que se firman: el JSON sin «firma», con claves ordenadas y sin espacios."""
	sinFirma = {k: v for k, v in info.items() if k != "firma"}
	return json.dumps(sinFirma, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _rellenoPkcs1(datos: bytes, longitud: int) -> bytes:
	digest = INFO_DIGEST_SHA256 + hashlib.sha256(datos).digest()
	return b"\x00\x01" + b"\xff" * (longitud - len(digest) - 3) + b"\x00" + digest


def firmar(info: dict, clave: dict) -> str:
	n, d = clave["n"], clave["d"]
	longitud = (n.bit_length() + 7) // 8
	em = int.from_bytes(_rellenoPkcs1(carga(info), longitud), "big")
	return base64.b64encode(pow(em, d, n).to_bytes(longitud, "big")).decode("ascii")


def verificar(info: dict, n: int, e: int = 65537) -> bool:
	try:
		firma = base64.b64decode(info["firma"], validate=True)
	except (KeyError, ValueError, TypeError):
		return False
	longitud = (n.bit_length() + 7) // 8
	valor = int.from_bytes(firma, "big")
	if len(firma) != longitud or valor >= n:
		return False
	return pow(valor, e, n).to_bytes(longitud, "big") == _rellenoPkcs1(carga(info), longitud)


def cargarClave() -> dict:
	with open(RUTA_CLAVE, encoding="utf-8") as f:
		datos = json.load(f)
	return {k: int(v) for k, v in datos.items() if k in ("n", "e", "d")}


def clavePublicaB64(n: int) -> str:
	return base64.b64encode(n.to_bytes((n.bit_length() + 7) // 8, "big")).decode("ascii")


# ---------------------------------------------------------------------- manifiesto
def _buildVars():
	for mod in ("SCons", "SCons.Script", "SCons.Node", "SCons.Node.FS"):
		sys.modules.setdefault(mod, types.ModuleType(mod))
	m = sys.modules["SCons.Script"]
	for atr in ("EnsurePythonVersion", "Variables", "BoolVariable", "Environment", "Copy", "Builder"):
		if not hasattr(m, atr):
			setattr(m, atr, lambda *a, **k: None)
	sys.path.insert(0, os.path.join(RAIZ, "nvda"))
	import buildVars
	return buildVars.addon_info


def _traducciones(texto: str) -> dict:
	"""{idioma: traducción} de un texto en todos los nvda.po del complemento que lo tengan traducido."""
	carpeta = os.path.join(RAIZ, "nvda", "addon", "locale")
	res = {}
	for idioma in sorted(os.listdir(carpeta)):
		ruta = os.path.join(carpeta, idioma, "LC_MESSAGES", "nvda.po")
		if os.path.isfile(ruta):
			t = _traduccionIngles(texto, ruta)
			if t:
				res[idioma.replace("-", "_")] = t
	return res


def _traduccionIngles(texto: str, ruta: str = "") -> str:
	ruta = ruta or os.path.join(RAIZ, "nvda", "addon", "locale", "en", "LC_MESSAGES", "nvda.po")
	try:
		sys.path.insert(0, os.path.join(RAIZ, "adjuntos", "herramientas", "venv", "Lib", "site-packages"))
		import polib
		for e in polib.pofile(ruta):
			if e.msgid == texto and e.msgstr:
				return e.msgstr
	except Exception:
		pass
	return ""


def crearManifiesto(paquete: str) -> dict:
	with zipfile.ZipFile(paquete) as z:
		manifiesto = z.read("manifest.ini").decode("utf-8")
	nombre = re.search(r"^name\s*=\s*(\S+)", manifiesto, re.M).group(1)
	version = re.search(r"^version\s*=\s*(\S+)", manifiesto, re.M).group(1)
	minimo = re.search(r"^minimumNVDAVersion\s*=\s*(\S+)", manifiesto, re.M).group(1)
	with open(paquete, "rb") as f:
		datos = f.read()
	info = _buildVars()
	novedadesEs = info["addon_changelog"].strip()
	# Las novedades van en todos los idiomas traducidos: el actualizador muestra las del idioma de NVDA
	# (con «en» y «es» de reserva), y la firma las cubre todas.
	novedades = {"es": novedadesEs}
	novedades.update(_traducciones(info["addon_changelog"]))
	novedades.setdefault("en", novedadesEs)
	return {
		"addon": nombre,
		"version": version,
		"url": f"https://github.com/{REPO}/releases/download/v{version}/{nombre}-{version}.nvda-addon",
		"tamano": len(datos),
		"sha256": hashlib.sha256(datos).hexdigest(),
		"nvdaMinimo": minimo,
		"novedades": novedades,
	}


def main(argv: list) -> int:
	if len(argv) < 2:
		print(__doc__)
		return 1
	orden = argv[1]
	if orden == "generar":
		if os.path.exists(RUTA_CLAVE) and "--forzar" not in argv:
			print(f"Ya existe {RUTA_CLAVE}. No se sobrescribe (use --forzar si de verdad quiere otra clave).")
			return 1
		os.makedirs(CARPETA_CLAVE, exist_ok=True)
		clave = generarClaves()
		with open(RUTA_CLAVE, "w", encoding="utf-8") as f:
			json.dump({k: str(v) for k, v in clave.items()}, f)
		print("Clave privada guardada en", RUTA_CLAVE, "(haga una copia de seguridad y no la suba nunca).")
		print("CLAVE_PUBLICA =", clavePublicaB64(clave["n"]))
		return 0
	if orden == "manifiesto":
		paquete = argv[2]
		salida = argv[3] if len(argv) > 3 else os.path.join(os.path.dirname(paquete), "xeTranslate-actualizacion.json")
		info = crearManifiesto(paquete)
		info["firma"] = firmar(info, cargarClave())
		with open(salida, "w", encoding="utf-8") as f:
			json.dump(info, f, ensure_ascii=False, indent="\t")
		print("Manifiesto firmado:", salida, "versión", info["version"], info["sha256"])
		return 0
	if orden == "verificar":
		with open(argv[2], encoding="utf-8") as f:
			info = json.load(f)
		sys.path.insert(0, os.path.join(RAIZ, "nvda", "addon", "globalPlugins", "xeTranslate"))
		import actualizador_firma
		ok = verificar(info, int.from_bytes(base64.b64decode(actualizador_firma.CLAVE_PUBLICA), "big"))
		print("Firma válida" if ok else "FIRMA NO VÁLIDA")
		return 0 if ok else 2
	print(__doc__)
	return 1


if __name__ == "__main__":
	sys.exit(main(sys.argv))
