# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Adelanto de la línea o el párrafo siguiente en modo exploración.

Al bajar por una página línea a línea, mientras NVDA dice una se traduce la que viene después, con prioridad baja. Al
llegar a ella ya está en la caché y se dice sin espera. La lectura continua no lo necesita: NVDA pide cada línea en
cuanto empieza a decir la anterior.

El texto de la línea siguiente se compone con la misma función que usa NVDA al moverse (speech.getTextInfoSpeech) y con
una copia de su estado, como hace la lectura continua: así sale igual, con sus enlaces y encabezados, y no cambia lo que
NVDA dirá después.
"""

from __future__ import annotations

import controlTypes
import core
import speech
import textInfos
from logHandler import log

# Pausa antes de mirar la línea siguiente: la orden de moverse coloca el cursor después de hablar.
PAUSA_MS = 40

MOVIMIENTOS = {
	"script_moveByLine_forward": ("UNIT_LINE", 1), "script_moveByLine_back": ("UNIT_LINE", -1),
	"script_moveByParagraph_forward": ("UNIT_PARAGRAPH", 1), "script_moveByParagraph_back": ("UNIT_PARAGRAPH", -1),
}


def movimiento():
	"""(unidad, dirección) de la orden de NVDA en curso, o None si no se está moviendo por líneas o párrafos."""
	from scriptHandler import getCurrentScript
	m = MOVIMIENTOS.get(getattr(getCurrentScript(), "__name__", ""))
	return (getattr(textInfos, m[0]), m[1]) if m else None


def textosSiguientes(documento, unidad, direccion: int) -> list:
	"""Secuencias de voz que NVDA dirá si se repite el movimiento, o [] si no hay más texto."""
	info = documento.makeTextInfo(textInfos.POSITION_CARET)
	info.expand(unidad)
	info.collapse()
	if info.move(unidad, direccion) == 0:
		return []
	info.expand(unidad)
	modulo = getattr(speech, "speech", speech)
	estado = modulo.SpeakTextInfoState(documento)
	return [list(s) for s in modulo.getTextInfoSpeech(info, useCache=estado, unit=unidad, reason=controlTypes.OutputReason.CARET)]


class Adelantador:
	"""Programa como mucho un adelanto a la vez; cada movimiento nuevo sustituye al anterior."""

	def __init__(self, entregar):
		self._entregar = entregar  # recibe las secuencias de la línea siguiente
		self._turno = 0

	def programar(self, documento) -> None:
		m = movimiento()
		if m is None or documento is None or getattr(documento, "passThrough", False):
			return
		self._turno += 1
		core.callLater(PAUSA_MS, self._mirar, self._turno, documento, *m)

	def anular(self) -> None:
		self._turno += 1

	def _mirar(self, turno: int, documento, unidad, direccion: int) -> None:
		from scriptHandler import isScriptWaiting
		if turno != self._turno or isScriptWaiting() or not getattr(documento, "isAlive", True):
			return
		try:
			secuencias = textosSiguientes(documento, unidad, direccion)
		except Exception:
			# El documento puede cambiar o cerrarse entre medias: solo se pierde el adelanto.
			log.debug("XeTranslate: no se pudo adelantar la línea siguiente", exc_info=True)
			return
		if secuencias:
			self._entregar(secuencias)
