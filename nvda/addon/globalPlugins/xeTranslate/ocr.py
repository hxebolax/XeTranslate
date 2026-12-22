# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Reconocimiento de texto (OCR de Windows) para traducir lo que no llega a NVDA como texto.

Sigue el mismo método que NVDA en contentRecog.recogUi.recognizeNavigatorObject:
RecogImageInfo.createFromRecognizer calcula la zona, recogUi._captureImage la captura (también con la
cortina de pantalla, mediante Windows Graphics Capture) y UwpOcr.recognize devuelve el resultado en otro
hilo. Para imágenes de archivo (PNG, JPG, BMP, GIF, TIFF) y páginas JPEG de PDF escaneados, los píxeles
se pasan al mismo reconocedor.

Nada de esto sale del equipo: el OCR de Windows funciona sin conexión.
"""

from __future__ import annotations

import re
import zlib

import api
import config
import wx
from logHandler import log

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


class ErrorOcr(Exception):
	pass


def disponible() -> bool:
	try:
		from contentRecog import uwpOcr
		return bool(uwpOcr.getLanguages())
	except Exception:
		return False


def idiomasOcr() -> list:
	"""Idiomas del OCR de Windows instalados (códigos como «es-ES», «en-US»)."""
	try:
		from contentRecog import uwpOcr
		return uwpOcr.getLanguages()
	except Exception:
		return []


def idiomaPara(origen: str) -> str | None:
	"""Idioma del OCR adecuado para el idioma de origen; None = el configurado en NVDA."""
	if not origen or origen == "auto":
		return None
	base = origen.split("-")[0].lower()
	for idioma in idiomasOcr():
		if idioma.split("-")[0].lower() == base:
			return idioma
	return None


def _reconocedor(origen: str):
	"""Reconocedor con el idioma elegido en las opciones del complemento; si no hay ninguno, el del
	idioma de origen y, si tampoco está instalado, el configurado en NVDA para el OCR de Windows."""
	from contentRecog import uwpOcr
	from . import configuracion
	elegido = configuracion.conf()["idiomaOcr"]
	if elegido and elegido not in idiomasOcr():
		elegido = ""
	return uwpOcr.UwpOcr(language=elegido or idiomaPara(origen))


def _texto(resultado) -> str:
	texto = getattr(resultado, "text", "") or ""
	return "\n".join(l.rstrip() for l in texto.splitlines() if l.strip())


def reconocerZona(left: int, top: int, width: int, height: int, origen: str, alTerminar) -> None:
	"""Reconoce una zona de la pantalla. alTerminar(texto, error) se llama en el hilo principal."""
	from contentRecog import RecogImageInfo, recogUi
	if width <= 0 or height <= 0:
		raise ErrorOcr(_("La zona no es visible."))
	rec = _reconocedor(origen)
	if not rec.validateCaptureBounds((left, top, width, height)):
		raise ErrorOcr(_("La zona es demasiado grande para el OCR."))
	try:
		info = RecogImageInfo.createFromRecognizer(left, top, width, height, rec)
		pixeles = recogUi._captureImage(info)
	except Exception as e:
		raise ErrorOcr(_("No se pudo capturar la pantalla: {e}").format(e=e)) from e

	def resultado(r):
		if isinstance(r, Exception):
			wx.CallAfter(alTerminar, "", _("El reconocimiento de texto falló."))
		else:
			wx.CallAfter(alTerminar, _texto(r), "")

	rec.recognize(pixeles, info, resultado)


def zonaNavegador() -> tuple:
	obj = api.getNavigatorObject()
	loc = obj.location if obj else None
	if not loc:
		raise ErrorOcr(_("El objeto del navegador no es visible."))
	return tuple(loc)


def zonaVentana() -> tuple:
	obj = api.getForegroundObject()
	loc = obj.location if obj else None
	if not loc:
		raise ErrorOcr(_("La ventana no es visible."))
	return tuple(loc)


def zonaPantalla() -> tuple:
	escritorio = api.getDesktopObject()
	loc = escritorio.location
	if not loc:
		raise ErrorOcr(_("No se pudo obtener el tamaño de la pantalla."))
	return tuple(loc)


# ---------------------------------------------------------------------- imágenes de archivo
def reconocerImagen(datos_o_ruta, origen: str, alTerminar) -> None:
	"""Reconoce una imagen (ruta o bytes). alTerminar(texto, error) en el hilo principal."""
	from contentRecog import RecogImageInfo
	from screenBitmap import RGBQUAD
	if isinstance(datos_o_ruta, (bytes, bytearray)):
		import io
		imagen = wx.Image(io.BytesIO(bytes(datos_o_ruta)))
	else:
		imagen = wx.Image(datos_o_ruta)
	if not imagen.IsOk():
		raise ErrorOcr(_("No se pudo abrir la imagen."))
	w, h = imagen.GetWidth(), imagen.GetHeight()
	# El OCR de Windows admite hasta 10 000 píxeles por lado y rinde mal con imágenes muy pequeñas.
	escala = 1.0
	if max(w, h) > 9000:
		escala = 9000 / max(w, h)
	elif min(w, h) < 120:
		escala = 3.0
	if escala != 1.0:
		imagen = imagen.Scale(max(1, int(w * escala)), max(1, int(h * escala)), wx.IMAGE_QUALITY_HIGH)
		w, h = imagen.GetWidth(), imagen.GetHeight()
	rgb = bytes(imagen.GetData())
	n = w * h
	# RGB -> BGRA (RGBQUAD: azul, verde, rojo, reservado) por bloques, sin recorrer píxel a píxel.
	bgra = bytearray(n * 4)
	bgra[0::4] = rgb[2::3]
	bgra[1::4] = rgb[1::3]
	bgra[2::4] = rgb[0::3]
	pixeles = (RGBQUAD * n).from_buffer(bgra)
	info = RecogImageInfo(0, 0, w, h, 1)
	rec = _reconocedor(origen)

	def resultado(r):
		if isinstance(r, Exception):
			wx.CallAfter(alTerminar, "", _("El reconocimiento de texto falló."))
		else:
			wx.CallAfter(alTerminar, _texto(r), "")

	resultado._bufer = bgra  # conserva los píxeles vivos hasta que termine el reconocimiento
	rec.recognize(pixeles, info, resultado)


def imagenesPdf(ruta: str) -> list:
	"""Imágenes JPEG de un PDF escaneado (una o varias por página), en orden. Sin bibliotecas.

	Los PDF escaneados suelen guardar cada página como una imagen JPEG (filtro DCTDecode). Las
	imágenes con otros filtros (CCITT, JBIG2) no se pueden decodificar sin bibliotecas y se omiten."""
	with open(ruta, "rb") as f:
		datos = f.read()
	imagenes = []
	for m in re.finditer(rb"<<(.{0,2000}?)>>\s*stream\r?\n", datos, re.S):
		dic = m.group(1)
		if b"/Subtype/Image" not in dic.replace(b" ", b"") or b"DCTDecode" not in dic:
			continue
		inicio = m.end()
		# \b evita que, con una longitud indirecta («/Length 99 0 R»), se tome «9» como longitud directa.
		longitud = re.search(rb"/Length\s+(\d+)\b(?!\s+\d+\s+R)", dic)
		if longitud:
			fin = inicio + int(longitud.group(1))
		else:
			fin = datos.find(b"endstream", inicio)
		bloque = datos[inicio:fin]
		if b"FlateDecode" in dic:
			try:
				bloque = zlib.decompress(bloque)
			except zlib.error:
				continue
		if bloque[:2] == b"\xff\xd8":
			imagenes.append(bloque)
	return imagenes


# ---------------------------------------------------------------------- modo juego
class ModoJuego:
	"""Repite el OCR de una zona cada pocos segundos y avisa solo de las líneas nuevas."""

	def __init__(self, zona: tuple, origen: str, alTextoNuevo, intervaloMs: int = 1500):
		self.zona = zona
		self.origen = origen
		self.alTextoNuevo = alTextoNuevo
		self.intervaloMs = intervaloMs
		self._vistas: set = set()
		self._activo = False
		self._ocupado = False

	@property
	def activo(self) -> bool:
		return self._activo

	def iniciar(self) -> None:
		self._activo = True
		self._ciclo()

	def detener(self) -> None:
		self._activo = False

	def _ciclo(self) -> None:
		if not self._activo:
			return
		if not self._ocupado:
			self._ocupado = True
			try:
				reconocerZona(*self.zona, self.origen, self._alReconocer)
			except ErrorOcr as e:
				log.debugWarning(f"XeTranslate: modo juego: {e}")
				self._ocupado = False
		wx.CallLater(self.intervaloMs, self._ciclo)

	def _alReconocer(self, texto: str, error: str) -> None:
		self._ocupado = False
		if not self._activo or error:
			return
		nuevas = [l for l in texto.splitlines() if l.strip() and l.strip() not in self._vistas]
		for l in nuevas:
			self._vistas.add(l.strip())
		if len(self._vistas) > 2000:
			self._vistas = set(l.strip() for l in texto.splitlines())
		if nuevas:
			self.alTextoNuevo("\n".join(nuevas))


def configOcr() -> dict:
	return config.conf.get("uwpOcr", {})
