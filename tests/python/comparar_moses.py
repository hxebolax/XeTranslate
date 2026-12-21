# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Compara el tokenizador Moses+BPE nativo (build/xt_prueba_moses.exe) con sacremoses + apply_bpe.

Solo desarrollo: requiere el entorno adjuntos/herramientas/venv (sacremoses 0.1.1) y apply_bpe.py
de argos-translate en adjuntos/herramientas/ref. Uso:
	adjuntos/herramientas/venv/Scripts/python.exe -X utf8 tests/python/comparar_moses.py
"""
import os
import subprocess
import sys
import tempfile

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "adjuntos", "herramientas", "ref"))
from apply_bpe import BPE  # noqa: E402
from sacremoses.normalize import MosesPunctNormalizer  # noqa: E402
from sacremoses.tokenize import MosesDetokenizer, MosesTokenizer  # noqa: E402

CORPUS = [
	"Hello, world! This is a test.", "Mr. Smith went to Washington D.C. on Jan. 5th.", "I can't believe it's not butter...",
	"He said \"hello\" and left.", "Prices rose 3,5% to $1,200.50 (approx.) yesterday!", "Visit https://example.com/path or mail me@example.org.",
	"El Sr. García llegó a las 10:30 h. ¿Vienes?", "¡Hola! «Esto» es una prueba — con guiones – y comillas “tipográficas”.",
	"L'homme qu'il a vu n'est pas là.", "C'era una volta un'isola.", "Dobrý den, jak se máte? Č. 5 je hotovo.",
	"Hyvää huomenta: tämä on testi, eikö?", "Zażółć gęślą jaźń.", "Bună ziua, ce mai faceți?", "Selamat pagi, apa kabar?",
	"Labas rytas, kaip sekasi?", "Jó reggelt! Hogy vagy?", "Доброго ранку, як справи?", "God morgen, hvordan har du det?",
	"Tom's car isn't here; it's John's.", "The '90s were great.", "a b  c   d\t e", "x--y and a...b and ..c", "Rock 'n' roll",
	"[brackets] {braces} <angles> & pipes | here", "Él dijo: \"No.\", y se fue.", "No. 5 and Nos. 6 and art. 12",
	"U.S.A. and e.g. etc.", "Hello.\" She said.", "It's 5 o'clock.' He left.", "100 000 personas", "Es 1 234,5 aprox.",
	"multi... dots.... here.....", "She said 'yes'.", "Gonna wanna gotta", "cannot do it", "ăâîșț ĂÂÎȘȚ", "Ελληνικά κείμενα.",
	"日本語のテキスト。", "中文文本，测试。", "Mixed 123abc def456 7,8,9", "end with comma,", "Joe's 1990s", "4's and 5's",
]


def main():
	pares = [("es", "en"), ("en", "es"), ("fr", "en"), ("it", "en"), ("cs", "en"), ("fi", "en"), ("en", "cs"), ("pl", "en"), ("en", "fr")]
	bpe_ruta = os.path.join(RAIZ, "adjuntos", "pruebas", "ref", "bpe_es_en.model")
	with open(bpe_ruta, encoding="utf-8") as f:
		bpe = BPE(f)
	exe = os.path.join(RAIZ, "build", "xt_prueba_moses.exe")
	fallos = 0
	total = 0
	for src, tgt in pares:
		norm = MosesPunctNormalizer(src)
		tok = MosesTokenizer(src)
		det = MosesDetokenizer(tgt)
		with tempfile.TemporaryDirectory() as d:
			ent = os.path.join(d, "e.txt")
			sal = os.path.join(d, "s.txt")
			with open(ent, "w", encoding="utf-8", newline="\n") as f:
				f.write("\n".join(CORPUS) + "\n")
			subprocess.run([exe, src, tgt, bpe_ruta, ent, sal], check=True)
			with open(sal, encoding="utf-8") as f:
				nativas = f.read().split("\n")
		for linea, nat in zip(CORPUS, nativas):
			tokens = tok.tokenize(norm.normalize(linea))
			piezas = bpe.segment_tokens(" ".join(tokens).strip("\r\n ").split(" "))
			des = det.detokenize(" ".join(piezas).replace("@@ ", "").split(" "))
			ref = "\t".join([" ".join(tokens), " ".join(piezas), des])
			total += 1
			if ref != nat:
				fallos += 1
				print(f"[{src}>{tgt}] {linea!r}\n  REF: {ref!r}\n  NAT: {nat!r}")
	print(f"{total - fallos}/{total} líneas idénticas")
	return 0 if fallos == 0 else 1


if __name__ == "__main__":
	sys.exit(main())
