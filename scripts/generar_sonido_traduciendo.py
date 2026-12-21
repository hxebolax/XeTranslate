# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Genera sonidos/traduciendo.wav: dos notas suaves y cortas (sintetizadas, sin material de terceros).

Uso: python scripts/generar_sonido_traduciendo.py
"""

import math
import os
import struct
import wave

FREC = 44100
NOTAS = ((988.0, 0.07), (1319.0, 0.09))  # si5 y mi6
VOLUMEN = 0.22
SALIDA = os.path.join(os.path.dirname(__file__), "..", "nvda", "addon", "globalPlugins", "xeTranslate", "sonidos", "traduciendo.wav")


def nota(frecuencia, duracion):
	n = int(FREC * duracion)
	ataque = int(FREC * 0.006)
	for i in range(n):
		t = i / FREC
		env = min(1.0, i / ataque) * math.exp(-5.0 * t / duracion)
		# Fundamental con un armónico suave: timbre de campanilla discreta.
		v = math.sin(2 * math.pi * frecuencia * t) + 0.25 * math.sin(4 * math.pi * frecuencia * t)
		yield VOLUMEN * env * v / 1.25


def main():
	muestras = []
	for f, d in NOTAS:
		muestras.extend(nota(f, d))
		muestras.extend([0.0] * int(FREC * 0.015))
	with wave.open(os.path.abspath(SALIDA), "wb") as w:
		w.setnchannels(2)
		w.setsampwidth(2)
		w.setframerate(FREC)
		w.writeframes(b"".join(struct.pack("<hh", int(s * 32767), int(s * 32767)) for s in muestras))
	print("Generado", os.path.abspath(SALIDA), len(muestras) / FREC, "s")


if __name__ == "__main__":
	main()
