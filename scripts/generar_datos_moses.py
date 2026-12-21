# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Genera src/moses_datos.inc a partir de los datos de sacremoses 0.1.1 (MIT).

Contiene las clases de caracteres (IsN, IsAlnum, IsAlpha, IsLower, IsSc, IsSo) como rangos de
puntos de código, los rangos CJK y las listas de prefijos que no cortan frase por idioma.
Así el tokenizador Moses de la DLL tiene paridad exacta con sacremoses sin depender de Python.
Solo desarrollo: python -I -X utf8 scripts/generar_datos_moses.py <ruta a site-packages/sacremoses>
"""

import os
import sys


def rangos(chars):
	cps = sorted(set(ord(c) for c in chars))
	res = []
	for c in cps:
		if res and c == res[-1][1] + 1:
			res[-1][1] = c
		else:
			res.append([c, c])
	return res


def leer(base, nombre):
	with open(os.path.join(base, "data", "perluniprops", nombre + ".txt"), encoding="utf-8") as f:
		return f.read()


def main():
	base = sys.argv[1]
	sys.path.insert(0, os.path.dirname(base))
	from sacremoses.indic import NUKTAS, VIRAMAS
	from sacremoses.util import CJKChars
	salida = ["// Generado por scripts/generar_datos_moses.py desde sacremoses 0.1.1 (MIT). No editar a mano.", ""]
	clases = {
		"IsN": leer(base, "IsN"),
		"IsAlnum": leer(base, "IsAlnum") + "".join(VIRAMAS) + "".join(NUKTAS),
		"IsAlpha": leer(base, "IsAlpha") + "".join(VIRAMAS) + "".join(NUKTAS),
		"IsLower": leer(base, "IsLower"),
		"IsSc": leer(base, "IsSc"),
		"IsSo": leer(base, "IsSo"),
		# Clases sin los añadidos índicos (las usa el destokenizador).
		"IsAlnumDetok": leer(base, "IsAlnum"),
		"IsAlphaDetok": leer(base, "IsAlpha"),
		"Hangul": leer(base, "Hangul"),
		"Han": leer(base, "Han"),
		"Hiragana": leer(base, "Hiragana"),
		"Katakana": leer(base, "Katakana"),
	}
	for nombre, chars in clases.items():
		r = rangos(chars)
		salida.append(f"static const RangoCp k{nombre}[] = {{")
		for i in range(0, len(r), 8):
			salida.append("\t" + " ".join(f"{{0x{a:X}, 0x{b:X}}}," for a, b in r[i:i + 8]))
		salida.append("};")
		salida.append("")
	salida.append("static const RangoCp kCJK[] = {")
	salida.append("\t" + " ".join(f"{{{a}, {b}}}," for a, b in CJKChars().ranges))
	salida.append("};")
	salida.append("")
	dirp = os.path.join(base, "data", "nonbreaking_prefixes")
	idiomas = []
	for nombre in sorted(os.listdir(dirp)):
		lang = nombre.split(".")[-1]
		with open(os.path.join(dirp, nombre), encoding="utf-8") as f:
			lineas = [l.strip() for l in f.read().splitlines()]
		lineas = [l for l in lineas if l and not l.startswith("#")]
		ident = "kPrefijos_" + lang
		salida.append(f"static const char* const {ident}[] = {{")
		for l in lineas:
			esc = l.replace("\\", "\\\\").replace('"', '\\"')
			salida.append(f'\t"{esc}",')
		salida.append("\tnullptr,")
		salida.append("};")
		idiomas.append((lang, ident))
	salida.append("")
	salida.append("static const struct { const char* idioma; const char* const* lista; } kPrefijos[] = {")
	for lang, ident in idiomas:
		salida.append(f'\t{{"{lang}", {ident}}},')
	salida.append("};")
	ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "moses_datos.inc")
	with open(ruta, "w", encoding="utf-8", newline="\n") as f:
		f.write("\n".join(salida) + "\n")
	print(f"Escrito {ruta}")


if __name__ == "__main__":
	main()
