# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Puente entre el complemento y XeTranslate.dll.

La DLL hace todo el trabajo (catálogo, descargas, detección, traducción) en sus propios
hilos y nunca llama a Python: el complemento consulta resultados desde el hilo principal.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Optional

from logHandler import log

from . import configuracion
from .idiomas import DETECTORES
from .xetranslate import XeTranslate, XeTranslateError

_CARPETA = os.path.dirname(os.path.abspath(__file__))
RUTA_DLL = os.path.join(_CARPETA, "XeTranslate.dll")


class Nucleo:
	"""Envoltorio con ciclo de vida seguro de la instancia de la DLL."""

	def __init__(self):
		self.xt: Optional[XeTranslate] = None
		self.error: str = ""
		self._lock = threading.RLock()
		self._glosario: list = []
		self.glosarioApp = ""  # aplicación cuyo glosario propio está activo en la DLL

	def iniciar(self) -> bool:
		"""Crea la instancia (rápido: no carga modelos ni usa la red)."""
		with self._lock:
			if self.xt:
				return True
			try:
				os.makedirs(configuracion.carpetaDatos(), exist_ok=True)
				self.xt = XeTranslate(configuracion.carpetaDatos(), config=configuracion.configNucleo(), dll_path=RUTA_DLL)
				self.error = ""
				self.cargarGlosario()
				return True
			except XeTranslateError as e:
				self.error = str(e)
				log.error("XeTranslate: no se pudo iniciar el núcleo: %s", e)
			except OSError as e:
				self.error = str(e)
				log.error("XeTranslate: no se pudo cargar XeTranslate.dll", exc_info=True)
			self.xt = None
			return False

	def disponible(self) -> bool:
		return self.xt is not None

	def origenesConRuta(self, origen: str, reserva: str, destino: str) -> list:
		"""Idiomas de origen desde los que hay ruta instalada hasta destino (directa o por pivote).

		Con origen fijo es solo ese idioma. Con origen automático son el idioma de reserva y los
		orígenes de todos los modelos de traducción instalados, de cualquier motor: CTranslate2
		(OPUS-MT, Argos) y Marian (Firefox). La DLL decide en cada caso si existe ruta.
		Antes solo se contaban los modelos CTranslate2 y, con solo un modelo de Firefox, se avisaba
		de que no había modelos aunque la traducción funcionaba."""
		if not self.xt:
			return []
		if origen and origen != "auto":
			candidatos = [origen]
		else:
			candidatos = [reserva] if reserva else []
			try:
				for m in self.xt.installed().get("models", []):
					if m.get("engine") in (None, *DETECTORES) or not m.get("src") or m.get("src") == "*":
						continue
					if m["src"] not in candidatos:
						candidatos.append(m["src"])
			except Exception:
				log.debugWarning("XeTranslate: no se pudieron listar los modelos instalados", exc_info=True)
		con = []
		for o in candidatos:
			if o.split("-")[0].lower() == destino.split("-")[0].lower():
				continue  # mismo idioma que el destino: no hace falta modelo
			try:
				self.xt.resolve_route(o, destino)
				con.append(o)
			except Exception:
				pass
		return con

	def aplicarConfiguracion(self) -> None:
		"""Envía la configuración vigente a la DLL (si falla, la DLL conserva la anterior)."""
		if not self.xt:
			return
		try:
			self.xt.configure(**configuracion.configNucleo())
		except XeTranslateError:
			log.error("XeTranslate: configuración rechazada por el núcleo", exc_info=True)

	# ------------------------------------------------------------ glosario
	def rutaGlosario(self) -> str:
		return os.path.join(configuracion.carpetaDatos(), "glosario.json")

	def leerGlosario(self) -> list:
		try:
			with open(self.rutaGlosario(), "r", encoding="utf-8") as f:
				datos = json.load(f)
			return datos if isinstance(datos, list) else []
		except FileNotFoundError:
			return []
		except (OSError, ValueError):
			log.warning("XeTranslate: glosario dañado; se ignora.", exc_info=True)
			return []

	def guardarGlosario(self, entradas: list) -> None:
		tmp = self.rutaGlosario() + ".tmp"
		with open(tmp, "w", encoding="utf-8") as f:
			json.dump(entradas, f, ensure_ascii=False, indent=1)
		os.replace(tmp, self.rutaGlosario())
		self.cargarGlosario()

	def cargarGlosario(self) -> None:
		self._glosario = self.leerGlosario()
		app, self.glosarioApp = self.glosarioApp, None
		self.usarGlosarioDe(app or "")

	def usarGlosarioDe(self, app: str) -> None:
		"""Activa en la DLL el glosario general más el de la aplicación. La DLL no sabe de aplicaciones: solo se
		le envía el glosario cuando cambia, porque cambiarlo vacía su caché."""
		app = (app or "").lower()
		if not any((g.get("app") or "") == app for g in self._glosario):
			app = ""  # sin términos propios: basta el general
		if not self.xt or app == self.glosarioApp:
			return
		self.glosarioApp = app
		# Los de la aplicación van delante: la DLL usa la primera coincidencia.
		propias = [dict(g, app="") for g in self._glosario if app and (g.get("app") or "") == app]
		try:
			self.xt.glossary_set(propias + [g for g in self._glosario if not g.get("app")])
		except XeTranslateError:
			log.error("XeTranslate: el glosario no es válido", exc_info=True)

	# ------------------------------------------------------------ cierre
	def cerrar(self) -> None:
		"""Apagado en dos fases: cancela todo y espera a que terminen los hilos de la DLL."""
		with self._lock:
			xt = self.xt
			self.xt = None
		if not xt:
			return
		try:
			xt.shutdown()
		except Exception:
			log.debugWarning("XeTranslate: fallo en la primera fase del apagado", exc_info=True)
		try:
			xt.close()
		except Exception:
			log.error("XeTranslate: fallo al cerrar el núcleo", exc_info=True)
