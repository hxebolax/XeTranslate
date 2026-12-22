# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Sonidos del complemento (nunca tonos sintetizados): cada momento tiene su sonido.

- activar / desactivar: open.wav y close.wav (los de los traductores anteriores del autor).
- capa / salirCapa / error_tecla: entrar en la capa de órdenes, salir de ella (también al ejecutar
  una orden) y pulsar una tecla que no es de la capa.
- traduciendo: se repite mientras tarda una traducción pedida por el usuario (selección, portapapeles,
  escribir traducido, texto largo); la voz simultánea nunca lo usa.
- terminado / error: una traducción pedida por el usuario (archivo, texto largo, OCR...) termina bien o falla.
- dudoso: la traducción tiene poca confianza según el propio modelo.
- descarga / novedad / captura: una descarga de modelo terminada, una versión nueva disponible y el
  OCR capturando la pantalla.

Los sonidos nuevos son CC0 de OpenGameArt (ver sonidos/CREDITOS.txt). Se reproducen sin bloquear y
nunca lanzan excepciones.
"""

from __future__ import annotations

import os
import time

import config
import nvwave
import wx
from logHandler import log

from . import configuracion

CARPETA = os.path.join(os.path.dirname(__file__), "sonidos")

ARCHIVOS = {
	"activar": "open.wav",
	"desactivar": "close.wav",
	"capa": "capa.wav",
	"salirCapa": "salirCapa.wav",
	"error_tecla": "error_tecla.wav",
	"traduciendo": "traduciendo.wav",
	"terminado": "terminado.wav",
	"error": "error.wav",
	"dudoso": "dudoso.wav",
	"descarga": "descarga.wav",
	"novedad": "novedad.wav",
	"captura": "captura.wav",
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


def _progresoAudible() -> bool:
	try:
		modo = config.conf["presentation"]["progressBarUpdates"]["progressBarOutputMode"]
	except Exception:
		return True
	return modo in ("beep", "both")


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
		self._sonaron: set = set()  # esperas que ya hicieron sonar «traduciendo»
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

	def terminar(self, clave, error: bool = False) -> None:
		"""Fin de una espera. Si llegó a sonar «traduciendo», suena «terminado» (o «error»), para que
		se sepa que la espera acabó; en las traducciones rápidas no suena nada."""
		self._esperas.pop(clave, None)
		if clave in self._sonaron:
			self._sonaron.discard(clave)
			reproducir("error" if error else "terminado")
		if not self._esperas:
			self.parar()

	def parar(self) -> None:
		self._esperas.clear()
		self._sonaron.clear()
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
		if not _progresoAudible():
			return
		ahora = time.monotonic()
		if (ahora - min(self._esperas.values())) * 1000 < self.RETRASO_MS:
			return
		if (ahora - self._ultimo) * 1000 >= self.PERIODO_MS:
			self._ultimo = ahora
			reproducir("traduciendo", forzar=True)
			self._sonaron.update(k for k, t in self._esperas.items() if (ahora - t) * 1000 >= self.RETRASO_MS)


class _Tic(wx.Timer):
	def __init__(self, funcion):
		super().__init__()
		self._funcion = funcion

	def Notify(self):
		try:
			self._funcion()
		except Exception:
			log.debugWarning("XeTranslate: error en el aviso de traducción", exc_info=True)
