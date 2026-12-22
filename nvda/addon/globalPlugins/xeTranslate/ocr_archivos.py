# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Reconocimiento de texto de imágenes y de PDF escaneados antes de traducirlos como archivo.

Las páginas se reconocen una tras otra con el OCR de Windows (ocr.reconocerImagen, que devuelve el
resultado en el hilo principal). Al terminar se obtiene una lista de páginas con párrafos, que se
traduce como cualquier otro documento (formatos.pdf.documentoPaginas).
"""

from __future__ import annotations

import os

import wx
from logHandler import log

from . import ocr
from .formatos import pdf
from .formatos.base import EXT_IMAGEN

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


def necesitaOcr(ruta: str) -> bool:
	ext = os.path.splitext(ruta)[1].lower()
	if ext in EXT_IMAGEN:
		return True
	if ext == ".pdf":
		return not pdf.tieneTexto(ruta)
	return False


class ReconocimientoArchivo:
	"""alProgreso(hechas, total) y alTerminar(paginas o None, error) se llaman en el hilo principal."""

	def __init__(self, ruta: str, origen: str, alProgreso, alTerminar):
		self.ruta = ruta
		self.origen = origen
		self.alProgreso = alProgreso
		self.alTerminar = alTerminar
		self._imagenes: list = []
		self._paginas: list = []
		self._cancelado = False
		self.activa = False

	def iniciar(self) -> None:
		if not ocr.disponible():
			wx.CallAfter(self.alTerminar, None, _("El reconocimiento de texto de Windows no está disponible en este equipo."))
			return
		if os.path.splitext(self.ruta)[1].lower() == ".pdf":
			try:
				self._imagenes = ocr.imagenesPdf(self.ruta)
			except OSError as e:
				wx.CallAfter(self.alTerminar, None, str(e))
				return
			if not self._imagenes:
				wx.CallAfter(self.alTerminar, None, _("El PDF no tiene texto ni imágenes JPEG que se puedan reconocer."))
				return
		else:
			self._imagenes = [self.ruta]
		self.activa = True
		self._siguiente()

	def cancelar(self) -> None:
		self._cancelado = True

	def _siguiente(self) -> None:
		if self._cancelado:
			self.activa = False
			self.alTerminar(None, "")
			return
		n = len(self._paginas)
		if n >= len(self._imagenes):
			self.activa = False
			if not any(p for p in self._paginas):
				self.alTerminar(None, _("No se ha reconocido ningún texto."))
			else:
				self.alTerminar(self._paginas, "")
			return
		self.alProgreso(n, len(self._imagenes))
		try:
			ocr.reconocerImagen(self._imagenes[n], self.origen, self._alReconocer)
		except ocr.ErrorOcr as e:
			log.debugWarning(f"XeTranslate: OCR de la página {n + 1}: {e}")
			self._paginas.append([])
			wx.CallAfter(self._siguiente)

	def _alReconocer(self, texto: str, error: str) -> None:
		lineas = [l.strip() for l in texto.splitlines() if l.strip()] if texto else []
		self._paginas.append(pdf.parrafos(lineas))
		wx.CallAfter(self._siguiente)
