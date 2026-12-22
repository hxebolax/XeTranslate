# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Traducciones corregidas por el usuario, patrones con números y paquetes para compartir.

- Correcciones: se guardan en correcciones.json, aparte de la caché, así que cambiar de modelo o de
  glosario no las borra. Una corrección puede valer para todas las aplicaciones o solo para una.
- Patrones: «Quedan 3 mensajes» y «Quedan 7 mensajes» se traducen igual salvo el número. Si la
  traducción conserva los mismos números, se guarda con huecos y se reutiliza al cambiar los números.
- Paquetes: archivo JSON con las correcciones y el glosario de una aplicación o un juego.
"""

from __future__ import annotations

import json
import os
import re

from logHandler import log

from . import configuracion
from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

_NUMERO = re.compile(r"\d+")
_HUECO = re.compile("\x01(\\d)\x02")
MAX_NUMEROS = 6
MAX_ENTRADAS = 20_000
MAX_TEXTO = 4000

# Idiomas cuyo plural cambia según la cifra (2, 5, 21...): allí la misma frase con otro número puede
# necesitar otra palabra, y no se reutiliza.
_PLURAL_COMPLEJO = {"ru", "uk", "be", "pl", "cs", "sk", "sl", "hr", "sr", "bs", "sh", "lt", "lv", "ro", "ar", "he",
	"ga", "gd", "cy", "br", "mt", "is", "mk"}


def _base(idioma: str) -> str:
	return (idioma or "").replace("_", "-").split("-")[0].lower()


def normalizar(texto: str) -> str:
	return " ".join((texto or "").split()).casefold()


def _numeros(texto: str):
	"""Números del texto si sirven para un patrón: distintos entre sí y ninguno 0 ni 1 (cambian el plural)."""
	n = _NUMERO.findall(texto)
	if not n or len(n) > MAX_NUMEROS or len(set(n)) != len(n) or any(x.lstrip("0") in ("", "1") for x in n):
		return None
	return n


def clavePatron(texto: str):
	"""(texto con huecos en lugar de los números, números) o None si no se puede generalizar."""
	n = _numeros(texto)
	if not n:
		return None
	it = iter(range(len(n)))
	return _NUMERO.sub(lambda m: f"\x01{next(it)}\x02", texto), n


def hacerPlantilla(original: str, traduccion: str, destino: str):
	"""(clave, plantilla de la traducción) si la traducción conserva los mismos números; si no, None."""
	if _base(destino) in _PLURAL_COMPLEJO:
		return None
	c = clavePatron(original)
	if not c:
		return None
	clave, n = c
	if sorted(_NUMERO.findall(traduccion)) != sorted(n):
		return None
	return clave, _NUMERO.sub(lambda m: f"\x01{n.index(m.group())}\x02", traduccion)


def rellenar(plantilla: str, numeros: list) -> str:
	return _HUECO.sub(lambda m: numeros[int(m.group(1))] if int(m.group(1)) < len(numeros) else "", plantilla)


# ---------------------------------------------------------------------- palabras con guiones bajos
_GUIONES = re.compile(r"(?<=[^\W_])_+(?=[^\W_])")


def limpiar(texto: str) -> str:
	"""«guardar_archivo_nuevo» → «guardar archivo nuevo». Las rutas, direcciones y correos no se tocan."""
	if "_" not in texto:
		return texto
	return re.sub(r"\S+", lambda m: m.group() if re.search(r"[/\\@]|\.\w", m.group()) else _GUIONES.sub(" ", m.group()), texto)


# ---------------------------------------------------------------------- correcciones
def _entradaValida(e):
	"""Entrada saneada o None (los archivos importados vienen de fuera: se comprueba cada campo)."""
	if not isinstance(e, dict):
		return None
	de, a = e.get("from"), e.get("to")
	if not isinstance(de, str) or not isinstance(a, str) or not de.strip() or not a.strip() or max(len(de), len(a)) > MAX_TEXTO:
		return None
	campos = {k: e.get(k) if isinstance(e.get(k), str) else "" for k in ("src", "tgt", "app")}
	if not campos["tgt"]:
		return None
	return {"src": campos["src"] or "*", "tgt": campos["tgt"], "app": campos["app"].strip().lower(), "from": de, "to": a}


class Correcciones:
	"""Traducciones que ha corregido el usuario; tienen prioridad sobre la caché y los modelos."""

	def __init__(self):
		self.entradas: list = []
		self._indice: dict = {}
		self._patrones: dict = {}
		self.cargar()

	@staticmethod
	def ruta() -> str:
		return os.path.join(configuracion.carpetaDatos(), "correcciones.json")

	def cargar(self) -> None:
		self.entradas = []
		try:
			with open(self.ruta(), "r", encoding="utf-8") as f:
				datos = json.load(f)
			self.entradas = [v for v in map(_entradaValida, datos.get("entradas", [])) if v][:MAX_ENTRADAS]
		except FileNotFoundError:
			pass
		except (OSError, ValueError, AttributeError):
			log.warning("XeTranslate: correcciones.json dañado; se aparta y se empieza de nuevo", exc_info=True)
			try:
				os.replace(self.ruta(), self.ruta() + ".dañado")
			except OSError:
				pass
		self._indexar()

	def _indexar(self) -> None:
		self._indice = {}
		self._patrones = {}
		for e in self.entradas:
			tgt = _base(e["tgt"])
			self._indice.setdefault((e["app"], tgt, normalizar(e["from"])), []).append(e)
			p = hacerPlantilla(normalizar(e["from"]), e["to"], tgt)
			if p:
				self._patrones.setdefault((e["app"], tgt, p[0]), []).append((e, p[1]))

	def guardar(self) -> None:
		ruta = self.ruta()
		os.makedirs(os.path.dirname(ruta), exist_ok=True)
		with open(ruta + ".tmp", "w", encoding="utf-8") as f:
			json.dump({"schema": 1, "entradas": self.entradas}, f, ensure_ascii=False, indent=1)
		os.replace(ruta + ".tmp", ruta)
		self._indexar()

	def buscar(self, app: str, origen: str, destino: str, texto: str):
		"""Traducción corregida o None. Primero la de la aplicación y después la general."""
		if not self.entradas:
			return None
		norma, tgt = normalizar(texto), _base(destino)

		def sirve(e):
			return e["src"] in ("", "*") or origen in ("", "auto") or _base(e["src"]) == _base(origen)

		patron = clavePatron(norma) if configuracion.conf()["patronesNumeros"] else None
		for a in ((app or "").lower(), "") if app else ("",):
			for e in self._indice.get((a, tgt, norma), ()):
				if sirve(e):
					return self._conEspacios(texto, e["to"])
			if patron:
				for e, plantilla in self._patrones.get((a, tgt, patron[0]), ()):
					if sirve(e):
						return self._conEspacios(texto, rellenar(plantilla, patron[1]))
		return None

	@staticmethod
	def _conEspacios(original: str, traduccion: str) -> str:
		"""Conserva los espacios y saltos de los extremos del original."""
		izq = original[: len(original) - len(original.lstrip())]
		der = original[len(original.rstrip()):]
		return izq + traduccion.strip() + der

	def anadir(self, de: str, a: str, destino: str, app: str = "", origen: str = "*") -> bool:
		"""Añade o sustituye una corrección (misma aplicación, idiomas y texto)."""
		e = _entradaValida({"src": origen if origen != "auto" else "*", "tgt": destino, "app": app, "from": de.strip(), "to": a.strip()})
		if e is None:
			return False
		self.quitar(e)
		self.entradas.append(e)
		return True

	def quitar(self, e: dict) -> None:
		clave = (e["app"], _base(e["tgt"]), e["src"], normalizar(e["from"]))
		self.entradas = [x for x in self.entradas if (x["app"], _base(x["tgt"]), x["src"], normalizar(x["from"])) != clave]

	def incorporar(self, nuevas: list) -> int:
		"""Añade muchas a la vez (paquetes y copias); las repetidas sustituyen a las que había."""
		todas = {}
		for e in list(self.entradas) + [v for v in map(_entradaValida, nuevas) if v]:
			todas[(e["app"], _base(e["tgt"]), e["src"], normalizar(e["from"]))] = e
		antes = len(self.entradas)
		self.entradas = list(todas.values())[-MAX_ENTRADAS:]
		return len(self.entradas) - antes


def unirGlosarios(actual: list, nuevo: list) -> list:
	"""Glosario actual más el nuevo; ante el mismo término manda el nuevo."""
	def clave(g):
		return (g.get("app") or "", g.get("src") or "*", g.get("tgt"), g.get("from"), g.get("mode") or "exact")
	nuevas = {clave(g) for g in nuevo}
	return [g for g in actual if clave(g) not in nuevas] + list(nuevo)


# ---------------------------------------------------------------------- paquetes
def exportarPaquete(ruta: str, nombre: str, app: str, correcciones: list, glosario: list) -> int:
	"""Guarda las correcciones y el glosario de una aplicación (app="" exporta todo)."""
	cor = [e for e in correcciones if not app or e["app"] == app]
	glo = [g for g in glosario if not app or (g.get("app") or "") == app]
	datos = {"schema": 1, "complemento": "xeTranslate", "tipo": "paquete", "nombre": nombre, "app": app,
		"correcciones": cor, "glosario": glo}
	with open(ruta + ".tmp", "w", encoding="utf-8") as f:
		json.dump(datos, f, ensure_ascii=False, indent=1)
	os.replace(ruta + ".tmp", ruta)
	return len(cor) + len(glo)


def leerPaquete(ruta: str) -> tuple:
	"""(nombre, correcciones, glosario) de un paquete; ValueError si el archivo no es un paquete."""
	if os.path.getsize(ruta) > 50 * 1024 * 1024:
		raise ValueError(_("El archivo es demasiado grande para ser un paquete de traducciones."))
	with open(ruta, "r", encoding="utf-8-sig") as f:
		datos = json.load(f)
	if not isinstance(datos, dict) or datos.get("complemento") != "xeTranslate" or datos.get("tipo") != "paquete":
		raise ValueError(_("El archivo no es un paquete de traducciones de XeTranslate."))
	cor = [v for v in map(_entradaValida, datos.get("correcciones") or []) if v][:MAX_ENTRADAS]
	glo = []
	for g in (datos.get("glosario") or [])[:MAX_ENTRADAS]:
		v = _entradaValida(g)
		if v and g.get("mode") in ("exact", "output", "term"):
			v.update(mode=g["mode"], case=g.get("case") is True, whole=g.get("whole") is not False)
			glo.append(v)
	return str(datos.get("nombre") or ""), cor, glo
