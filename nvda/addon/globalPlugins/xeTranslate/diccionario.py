# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Diccionarios bilingües sin conexión de FreeDict (formato StarDict), sin bibliotecas externas.

- Catálogo: https://freedict.org/freedict-database.json (oficial), con tamaño y SHA-512 de cada archivo.
- Descarga por HTTPS con verificación de certificados, comprobación de tamaño y SHA-512, y extracción
  segura del .tar.xz (solo archivos normales, sin rutas absolutas ni «..»).
- Lector StarDict: .ifo, .idx (offsets de 32 o 64 bits) y .dict o .dict.dz (dictzip = gzip).
- Cada diccionario tiene su licencia (la mayoría GPL); se muestra al descargarlo.

Este módulo no depende de wx ni de NVDA salvo para el registro; se prueba con Python normal.
"""

from __future__ import annotations

import gzip
import hashlib
import hmac
import html
import json
import os
import re
import shutil
import ssl
import struct
import tarfile
import threading
import urllib.request

URL_CATALOGO = "https://freedict.org/freedict-database.json"
DOMINIOS = ("freedict.org", "download.freedict.org", "sourceforge.net", "downloads.sourceforge.net")
CABECERAS = {"User-Agent": "NVDA-addon-dictionary"}
MAX_CATALOGO = 4 * 1024 * 1024
MAX_PAQUETE = 200 * 1024 * 1024


class ErrorDiccionario(Exception):
	pass


def _contexto() -> ssl.SSLContext:
	return ssl.create_default_context()


def _abrir(url: str, timeout: int = 30):
	host = urllib.request.urlparse(url).hostname or ""
	if not url.startswith("https://") or not any(host == d or host.endswith("." + d) for d in DOMINIOS):
		raise ErrorDiccionario(f"Dirección no permitida: {url}")
	return urllib.request.urlopen(urllib.request.Request(url, headers=CABECERAS), timeout=timeout, context=_contexto())


# ---------------------------------------------------------------------- catálogo
def descargarCatalogo(carpeta: str) -> list:
	"""Descarga el índice de FreeDict y lo guarda. Devuelve los diccionarios con versión StarDict."""
	with _abrir(URL_CATALOGO) as r:
		datos = r.read(MAX_CATALOGO + 1)
	if len(datos) > MAX_CATALOGO:
		raise ErrorDiccionario("El catálogo de FreeDict es demasiado grande.")
	lista = json.loads(datos.decode("utf-8"))
	os.makedirs(carpeta, exist_ok=True)
	with open(os.path.join(carpeta, "catalogo.json"), "w", encoding="utf-8") as f:
		json.dump(lista, f)
	return entradas(lista)


def catalogoGuardado(carpeta: str) -> list:
	try:
		with open(os.path.join(carpeta, "catalogo.json"), encoding="utf-8") as f:
			return entradas(json.load(f))
	except (OSError, ValueError):
		return []


def entradas(lista) -> list:
	"""[{"nombre": "eng-spa", "origen": "eng", "destino": "spa", "url", "tamano", "sha512", "version", "palabras"}]."""
	r = []
	for d in lista if isinstance(lista, list) else []:
		if not isinstance(d, dict) or "-" not in d.get("name", ""):
			continue
		rel = next((x for x in d.get("releases", []) if x.get("platform") == "stardict"), None)
		if not rel or not re.fullmatch(r"[0-9a-f]{128}", rel.get("checksum", "")):
			continue
		o, _s, de = d["name"].partition("-")
		r.append({"nombre": d["name"], "origen": o, "destino": de, "url": rel.get("URL", ""),
			"tamano": int(rel.get("size") or 0), "sha512": rel["checksum"], "version": rel.get("version", ""),
			"palabras": int(d.get("headwords") or 0)})
	return r


# ---------------------------------------------------------------------- instalación
def instalar(entrada: dict, carpeta: str, alProgreso=None, cancelado: threading.Event | None = None) -> str:
	"""Descarga, verifica y extrae un diccionario. Devuelve su carpeta. alProgreso(porcentaje)."""
	destino = os.path.join(carpeta, entrada["nombre"])
	temporal = destino + ".descarga"
	h = hashlib.sha512()
	leidos = 0
	total = entrada.get("tamano") or 0
	if total > MAX_PAQUETE:
		raise ErrorDiccionario("El diccionario es demasiado grande.")
	os.makedirs(carpeta, exist_ok=True)
	with _abrir(entrada["url"], timeout=60) as r, open(temporal, "wb") as f:
		while True:
			if cancelado is not None and cancelado.is_set():
				f.close()
				os.remove(temporal)
				raise ErrorDiccionario("Descarga cancelada.")
			bloque = r.read(64 * 1024)
			if not bloque:
				break
			leidos += len(bloque)
			if leidos > MAX_PAQUETE:
				raise ErrorDiccionario("El diccionario supera el tamaño máximo.")
			h.update(bloque)
			f.write(bloque)
			if alProgreso and total:
				alProgreso(min(99, int(leidos * 100 / total)))
	try:
		if total and leidos != total:
			raise ErrorDiccionario("El tamaño descargado no coincide con el publicado por FreeDict.")
		if not hmac.compare_digest(h.hexdigest(), entrada["sha512"]):
			raise ErrorDiccionario("La suma SHA-512 no coincide con la publicada por FreeDict.")
		extraccion = destino + ".extrayendo"
		shutil.rmtree(extraccion, ignore_errors=True)
		os.makedirs(extraccion)
		with tarfile.open(temporal, "r:xz") as tar:
			vistos = set()
			for m in tar.getmembers():
				partes = m.name.replace("\\", "/").split("/")
				nombre = partes[-1]
				# Solo archivos normales con ruta relativa sin «..»: un miembro malicioso con ruta absoluta
				# o que intente subir de carpeta se ignora (no basta con quedarse con su nombre, porque
				# podría sustituir a un archivo bueno). Si un nombre se repite, vale el primero.
				if m.name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", m.name) or ".." in partes or nombre in vistos:
					continue
				if not m.isfile() or not nombre or nombre.startswith(".") or not re.search(r"\.(ifo|idx|idx\.gz|dict|dict\.dz|syn|syn\.dz|txt)$|^(COPYING|LICEN|README)", nombre):
					continue  # solo archivos normales del diccionario, sin rutas
				vistos.add(nombre)
				with tar.extractfile(m) as fuente, open(os.path.join(extraccion, nombre), "wb") as salida:
					shutil.copyfileobj(fuente, salida)
		if not any(n.endswith(".ifo") for n in os.listdir(extraccion)):
			raise ErrorDiccionario("El paquete no contiene un diccionario StarDict.")
		with open(os.path.join(extraccion, "xetranslate.json"), "w", encoding="utf-8") as f:
			json.dump(entrada, f)
		shutil.rmtree(destino, ignore_errors=True)
		os.replace(extraccion, destino)
	finally:
		if os.path.exists(temporal):
			os.remove(temporal)
	if alProgreso:
		alProgreso(100)
	return destino


def instalados(carpeta: str) -> list:
	r = []
	if not os.path.isdir(carpeta):
		return r
	for n in sorted(os.listdir(carpeta)):
		ruta = os.path.join(carpeta, n)
		if os.path.isdir(ruta) and not n.endswith((".extrayendo", ".descarga")) and any(x.endswith(".ifo") for x in os.listdir(ruta)):
			try:
				with open(os.path.join(ruta, "xetranslate.json"), encoding="utf-8") as f:
					info = json.load(f)
			except (OSError, ValueError):
				info = {"nombre": n}
			info["carpeta"] = ruta
			r.append(info)
	return r


def eliminar(carpeta: str, nombre: str) -> None:
	ruta = os.path.join(carpeta, nombre)
	if os.path.isdir(ruta) and os.path.dirname(os.path.abspath(ruta)) == os.path.abspath(carpeta):
		shutil.rmtree(ruta)


# ---------------------------------------------------------------------- lector StarDict
class StarDict:
	def __init__(self, carpeta: str):
		self.carpeta = carpeta
		ifo = next(n for n in os.listdir(carpeta) if n.endswith(".ifo"))
		base = os.path.join(carpeta, ifo[:-4])
		self.info = {}
		with open(base + ".ifo", encoding="utf-8", errors="replace") as f:
			for linea in f:
				k, _s, v = linea.strip().partition("=")
				if v:
					self.info[k] = v
		bits = int(self.info.get("idxoffsetbits", "32"))
		idx = base + ".idx"
		if not os.path.exists(idx) and os.path.exists(idx + ".gz"):
			with gzip.open(idx + ".gz") as f:
				datos_idx = f.read()
		else:
			with open(idx, "rb") as f:
				datos_idx = f.read()
		if os.path.exists(base + ".dict.dz"):
			with gzip.open(base + ".dict.dz") as f:
				self._dict = f.read()
		else:
			with open(base + ".dict", "rb") as f:
				self._dict = f.read()
		self.tipo = self.info.get("sametypesequence", "")
		self._indice: dict = {}
		fmt = ">Q" if bits == 64 else ">I"
		tam = 8 if bits == 64 else 4
		i = 0
		n = len(datos_idx)
		while i < n:
			fin = datos_idx.index(b"\0", i)
			palabra = datos_idx[i:fin].decode("utf-8", errors="replace")
			off = struct.unpack(fmt, datos_idx[fin + 1:fin + 1 + tam])[0]
			lon = struct.unpack(">I", datos_idx[fin + 1 + tam:fin + 5 + tam])[0]
			self._indice.setdefault(palabra.lower(), []).append((off, lon))
			i = fin + 5 + tam

	def _texto(self, off: int, lon: int) -> str:
		bloque = self._dict[off:off + lon]
		if self.tipo:
			# Un solo campo de tipo conocido (m = texto, h = HTML, x = XDXF, g = Pango...).
			t = bloque.decode("utf-8", errors="replace")
		else:
			t = bloque[1:].split(b"\0", 1)[0].decode("utf-8", errors="replace")
		t = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", t, flags=re.I)
		t = html.unescape(re.sub(r"<[^>]+>", "", t))
		lineas = [l.strip() for l in t.splitlines() if l.strip()]
		# Las líneas de pronunciación (/haʊs/, /[...]/) son muy largas de escuchar: se omiten.
		return "\n".join(l for l in lineas if not (l.startswith("/") and l.endswith("/"))) or "\n".join(lineas)

	def buscar(self, palabra: str) -> list:
		"""Definiciones de la palabra; prueba también formas sencillas (minúsculas, sin plural)."""
		p = palabra.strip().strip(".,;:!?¡¿\"'()[]«»").lower()
		if not p:
			return []
		candidatas = [p]
		for suf in ("es", "s", "ies"):
			if p.endswith(suf) and len(p) > len(suf) + 2:
				candidatas.append(p[: -len(suf)] + ("y" if suf == "ies" else ""))
		for c in candidatas:
			if c in self._indice:
				return [self._texto(off, lon) for off, lon in self._indice[c]]
		return []


_abiertos: dict = {}


def buscar(carpeta: str, palabra: str, origen3: str, destino3: str) -> tuple:
	"""(nombre del diccionario, definiciones) o ("", []) si no hay diccionario o la palabra no está."""
	for info in instalados(carpeta):
		if info.get("origen") == origen3 and info.get("destino") == destino3:
			ruta = info["carpeta"]
			if ruta not in _abiertos:
				_abiertos[ruta] = StarDict(ruta)
			return info.get("nombre", ""), _abiertos[ruta].buscar(palabra)
	return "", []


def cerrarTodos() -> None:
	_abiertos.clear()
