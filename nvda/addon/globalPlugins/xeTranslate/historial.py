# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Historial de traducciones y caché de traducciones por aplicación guardada en disco.

- Historial: las últimas N traducciones (simultáneas y pedidas), solo en memoria. Se puede
  consultar, buscar y copiar desde su diálogo.
- Caché por aplicación: lo que ya se tradujo en cada aplicación se recuerda entre sesiones de
  NVDA (carpeta xeTranslate/cache dentro de la configuración del usuario). Así, los menús y
  botones de un programa se dicen traducidos al instante desde el primer momento.
  Las claves incluyen idioma de origen y de destino; al cambiar de modelo o de glosario se vacía.
"""

from __future__ import annotations

import collections
import json
import os
import re
import time
from dataclasses import dataclass

from logHandler import log

from . import configuracion

MAX_POR_APP = 2000
MAX_MEMORIA = 6000


@dataclass
class Entrada:
	hora: float
	app: str
	origen: str
	destino: str
	original: str
	traduccion: str
	dudosa: bool = False


class Historial:
	def __init__(self):
		self._datos: collections.deque = collections.deque(maxlen=max(1, int(configuracion.conf()["historial"]) or 1))

	def anadir(self, app: str, origen: str, destino: str, original: str, traduccion: str, dudosa: bool = False) -> None:
		limite = int(configuracion.conf()["historial"])
		if limite <= 0 or not original or not traduccion:
			return
		if self._datos.maxlen != limite:
			self._datos = collections.deque(self._datos, maxlen=limite)
		if self._datos and self._datos[-1].original == original and self._datos[-1].traduccion == traduccion:
			return  # la misma frase repetida (por ejemplo al volver a enfocar) no se duplica
		self._datos.append(Entrada(time.time(), app, origen, destino, original, traduccion, dudosa))

	def entradas(self) -> list:
		"""De la más reciente a la más antigua."""
		return list(reversed(self._datos))

	def vaciar(self) -> None:
		self._datos.clear()


def _nombreArchivo(app: str) -> str:
	return re.sub(r"[^a-z0-9_.-]", "_", (app or "general").lower())[:60] + ".json"


class CacheApps:
	"""Caché LRU en memoria con clave (app, origen, destino, texto) y copia en disco por aplicación."""

	def __init__(self):
		self._datos: collections.OrderedDict = collections.OrderedDict()
		self._cargadas: set = set()
		self._cambiadas: set = set()

	@staticmethod
	def carpeta() -> str:
		return os.path.join(configuracion.carpetaDatos(), "cache")

	def _cargar(self, app: str) -> None:
		self._cargadas.add(app)
		if not configuracion.conf()["cachePersistente"]:
			return
		ruta = os.path.join(self.carpeta(), _nombreArchivo(app))
		try:
			with open(ruta, "r", encoding="utf-8") as f:
				datos = json.load(f)
		except FileNotFoundError:
			return
		except (OSError, ValueError):
			log.debugWarning("XeTranslate: caché de %s dañada; se ignora", app, exc_info=True)
			return
		if not isinstance(datos, dict) or datos.get("schema") != 1:
			return
		for o, d, t, v in datos.get("entradas", [])[-MAX_POR_APP:]:
			if isinstance(t, str) and isinstance(v, str):
				self._datos[(app, o, d, t)] = v

	def obtener(self, clave):
		app = clave[0]
		if app not in self._cargadas:
			self._cargar(app)
		v = self._datos.get(clave)
		if v is not None:
			self._datos.move_to_end(clave)
		return v

	def poner(self, clave, valor: str) -> None:
		self._datos[clave] = valor
		self._datos.move_to_end(clave)
		self._cambiadas.add(clave[0])
		while len(self._datos) > MAX_MEMORIA:
			self._datos.popitem(last=False)

	def recordadas(self) -> list:
		"""Todas las traducciones recordadas, de todas las aplicaciones (también las guardadas en disco)."""
		try:
			for n in os.listdir(self.carpeta()):
				if n.endswith(".json") and n != "nucleo.json":
					with open(os.path.join(self.carpeta(), n), "r", encoding="utf-8") as f:
						app = json.load(f).get("app")
					if app and app not in self._cargadas:
						self._cargar(app)
		except FileNotFoundError:
			pass
		except (OSError, ValueError, AttributeError):
			log.debugWarning("XeTranslate: no se pudieron leer las traducciones recordadas", exc_info=True)
		return [{"app": a, "src": "*", "tgt": d, "from": t, "to": v} for (a, _o, d, t), v in reversed(self._datos.items())
			if t != v and "\x01" not in t]

	def vaciar(self, borrarDisco: bool = False) -> None:
		"""Al cambiar modelos, glosario o preferencias las traducciones guardadas dejan de valer."""
		self._datos.clear()
		self._cambiadas.clear()
		if borrarDisco:
			try:
				for n in os.listdir(self.carpeta()):
					if n.endswith(".json"):
						os.remove(os.path.join(self.carpeta(), n))
			except FileNotFoundError:
				pass
			except OSError:
				log.debugWarning("XeTranslate: no se pudo vaciar la caché en disco", exc_info=True)
			self._cargadas.clear()

	def guardar(self) -> None:
		"""Escribe en disco las aplicaciones con traducciones nuevas (escritura atómica)."""
		if not configuracion.conf()["cachePersistente"] or not self._cambiadas:
			return
		por_app: dict = {}
		for (app, o, d, t), v in self._datos.items():
			if app in self._cambiadas:
				por_app.setdefault(app, []).append([o, d, t, v])
		try:
			os.makedirs(self.carpeta(), exist_ok=True)
			for app, entradas in por_app.items():
				ruta = os.path.join(self.carpeta(), _nombreArchivo(app))
				with open(ruta + ".tmp", "w", encoding="utf-8") as f:
					json.dump({"schema": 1, "app": app, "entradas": entradas[-MAX_POR_APP:]}, f, ensure_ascii=False)
				os.replace(ruta + ".tmp", ruta)
			self._cambiadas.clear()
		except OSError:
			log.warning("XeTranslate: no se pudo guardar la caché de traducciones", exc_info=True)
