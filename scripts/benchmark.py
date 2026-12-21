# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Banco de rendimiento de XeTranslate con reloj monotónico.

Mide, por separado: carga en frío del modelo, traducción con caché vacía (sin caché), caché llena,
coste de la llamada ctypes, espera en cola del modo asíncrono y RAM privada del proceso.
Publica p50, p95 y p99 con 1, 2 y 4 hilos cliente. Uso:

	python -X utf8 scripts/benchmark.py [carpeta_datos] [--json salida.json]
"""

import ctypes
import json
import os
import platform
import statistics
import sys
import threading
import time

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "python"))
from xetranslate import JOB_DONE, TF_DEFAULTS, TF_NO_CACHE, XeTranslate  # noqa: E402

CONTROLES = ["Settings", "Open", "Save as", "Close", "Cancel", "Help", "Edit", "View", "File", "Tools", "Options",
	"Print preview", "Select all", "Find next", "Replace", "Undo", "Redo", "Paste", "Copy", "Cut", "Delete",
	"Properties", "Refresh", "Back", "Forward", "Home page", "Bookmarks", "History", "Downloads", "Extensions"]
FRASES10 = ["The file you are trying to open is already in use.", "Please restart the computer to finish installing updates.",
	"Your password must contain at least eight characters now.", "Do not turn off the device while it is updating.",
	"The connection to the server was lost a moment ago.", "Click the button below to save all your changes.",
	"This message will be deleted automatically in ten days.", "You have three new notifications waiting for your review.",
	"The battery level is low, please connect the charger.", "Select the folder where the backup copy will be stored."]


def pct(v, p):
	v = sorted(v)
	if not v:
		return None
	k = min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))
	return round(v[k], 2)


def resumen(v):
	return {"n": len(v), "p50": pct(v, 50), "p95": pct(v, 95), "p99": pct(v, 99), "media": round(statistics.mean(v), 2)}


def medir(xt, textos, flags, rep=3):
	t = []
	for _ in range(rep):
		for s in textos:
			a = time.perf_counter()
			xt.translate(s, "en", "es", flags)
			t.append((time.perf_counter() - a) * 1000)
	return t


def main():
	args = [a for a in sys.argv[1:] if not a.startswith("--")]
	datos = args[0] if args else os.path.join(RAIZ, "adjuntos", "pruebas", "datos1")
	salida = None
	if "--json" in sys.argv:
		salida = sys.argv[sys.argv.index("--json") + 1]
	r = {"fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "python": platform.python_version(), "so": platform.platform()}
	modelos = {"opusmt": "opusmt:eng-spa/opus-2021-02-19", "firefox": "firefox:en-es@3.0-base-memory", "argos": "argos:en-es@1.0"}
	for familia, modelo in modelos.items():
		for hilos_modelo in ((1, 2) if familia == "opusmt" else (1,)):
			xt = XeTranslate(datos, config={"network_enabled": False, "inter_threads": hilos_modelo, "workers": 4},
				dll_path=os.path.join(RAIZ, "build", "XeTranslate.dll"))
			cap = xt.capabilities()
			r["cpu"] = cap["cpu"]
			r["memoria_total_mb"] = cap["memory_total_mb"]
			clave = f"{familia}_replicas_{hilos_modelo}"
			res = {}
			mem0 = xt.stats().get("process_private_mb")
			a = time.perf_counter()
			xt.set_preferred_model("en", "es", modelo)
			xt.load("en", "es")
			res["carga_fria_ms"] = round((time.perf_counter() - a) * 1000, 1)
			res["ram_privada_mb_antes"] = mem0
			res["ram_privada_mb_modelo_cargado"] = xt.stats().get("process_private_mb")
			xt.translate("Warm up.", "en", "es", TF_NO_CACHE)
			res["controles_sin_cache_ms"] = resumen(medir(xt, CONTROLES, TF_DEFAULTS | TF_NO_CACHE))
			res["frases10_sin_cache_ms"] = resumen(medir(xt, FRASES10, TF_DEFAULTS | TF_NO_CACHE))
			medir(xt, CONTROLES + FRASES10, TF_DEFAULTS, rep=1)
			res["cache_llena_ms"] = resumen(medir(xt, CONTROLES + FRASES10, TF_DEFAULTS, rep=5))
			# Coste ctypes: llamada trivial (xt_abi_version) repetida.
			dll = xt._dll
			a = time.perf_counter()
			for _ in range(20000):
				dll.xt_abi_version()
			res["coste_ctypes_us"] = round((time.perf_counter() - a) / 20000 * 1e6, 3)
			# Cola asíncrona.
			esperas = []
			for s in FRASES10 * 2:
				j = xt.translate_async([s], "en", "es", TF_DEFAULTS | TF_NO_CACHE)
				j.wait(30000)
				esperas.append(j.result().get("queue_ms", 0))
				j.release()
			res["espera_cola_ms"] = resumen(esperas)
			# Concurrencia de clientes.
			for n in (1, 2, 4):
				tiempos = []
				bloqueo = threading.Lock()

				def trabajo():
					t = medir(xt, FRASES10, TF_DEFAULTS | TF_NO_CACHE, rep=2)
					with bloqueo:
						tiempos.extend(t)
				hs = [threading.Thread(target=trabajo) for _ in range(n)]
				a = time.perf_counter()
				for h in hs:
					h.start()
				for h in hs:
					h.join()
				total = time.perf_counter() - a
				res[f"clientes_{n}"] = {"latencia_ms": resumen(tiempos), "frases_por_segundo": round(len(tiempos) / total, 1)}
			res["ram_privada_mb_final"] = xt.stats().get("process_private_mb")
			r[clave] = res
			xt.close()
	print(json.dumps(r, ensure_ascii=False, indent=1))
	if salida:
		with open(salida, "w", encoding="utf-8") as f:
			json.dump(r, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()
