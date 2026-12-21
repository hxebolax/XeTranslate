# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Sonidos del complemento y aviso sonoro de «traduciendo».

- open.wav y close.wav: activar y desactivar la traducción, abrir y cerrar la capa de órdenes
  (los mismos sonidos que los traductores anteriores del autor).
- traduciendo.wav: se repite mientras una traducción pedida por el usuario (selección,
  portapapeles, escribir traducido) tarda más de RETRASO_MS; la voz simultánea nunca lo usa. Lo genera
  scripts/generar_sonido_traduciendo.py.

Todo se reproduce sin bloquear (nvwave.playWaveFile asíncrono) y nunca lanza excepciones.
"""

from __future__ import annotations

import os
import time

import nvwave
import wx
from logHandler import log

from . import configuracion

CARPETA = os.path.join(os.path.dirname(__file__), "sonidos")

ARCHIVOS = {
	"activar": "open.wav",
	"desactivar": "close.wav",
	"capa": "open.wav",
	"salirCapa": "close.wav",
	"traduciendo": "traduciendo.wav",
}


def reproducir(nombre: str, forzar: bool = False) -> None:
	"""Reproduce un sonido si la opción «sonidos» está activa (o si forzar es cierto)."""
	try:
		if not forzar and not configuracion.conf()["sonidos"]:
			return
		ruta = os.path.join(CARPETA, ARCHIVOS.get(nombre, nombre))
		if os.path.isfile(ruta):
			nvwave.playWaveFile(ruta, asynchronous=True)
	except Exception:
		log.debugWarning("XeTranslate: no se pudo reproducir el sonido %s", nombre, exc_info=True)


class AvisoTraduciendo:
	"""Repite el sonido «traduciendo» mientras haya alguna traducción que tarde.

	Cada traducción pedida por el usuario avisa con empezar(clave) y terminar(clave).
	El sonido empieza cuando la espera más antigua supera RETRASO_MS y se repite cada PERIODO_MS.
	El temporizador solo funciona mientras hay esperas.
	"""

	RETRASO_MS = 700
	PERIODO_MS = 1100
	TIC_MS = 100

	def __init__(self):
		self._esperas: dict = {}
		self._ultimo = 0.0
		self._temporizador = None

	def empezar(self, clave, desde: float | None = None) -> None:
		"""Registra una espera. Con desde (time.monotonic) se fija su inicio, aunque ya existiera."""
		if desde is not None:
			self._esperas[clave] = desde
		elif clave not in self._esperas:
			self._esperas[clave] = time.monotonic()
		if self._temporizador is None:
			self._temporizador = _Tic(self._tic)
		if not self._temporizador.IsRunning():
			self._temporizador.Start(self.TIC_MS)

	def terminar(self, clave) -> None:
		self._esperas.pop(clave, None)
		if not self._esperas:
			self.parar()

	def parar(self) -> None:
		self._esperas.clear()
		if self._temporizador and self._temporizador.IsRunning():
			self._temporizador.Stop()

	def _tic(self) -> None:
		if not self._esperas:
			self.parar()
			return
		try:
			if not configuracion.conf()["sonidoTraduciendo"]:
				return
		except Exception:
			return
		ahora = time.monotonic()
		if (ahora - min(self._esperas.values())) * 1000 < self.RETRASO_MS:
			return
		if (ahora - self._ultimo) * 1000 >= self.PERIODO_MS:
			self._ultimo = ahora
			reproducir("traduciendo", forzar=True)


class _Tic(wx.Timer):
	def __init__(self, funcion):
		super().__init__()
		self._funcion = funcion

	def Notify(self):
		try:
			self._funcion()
		except Exception:
			log.debugWarning("XeTranslate: error en el aviso de traducción", exc_info=True)
