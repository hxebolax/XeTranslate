# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Genera docs/Idiomas.txt, docs/Idiomas.csv y adjuntos/catalogos/catalogo_normalizado.json
a partir del catálogo de la DLL (el que haya en la carpeta de datos indicada).

Uso: python -X utf8 scripts/generar_idiomas.py [carpeta_datos]
"""

import csv
import json
import os
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "python"))
from xetranslate import XeTranslate  # noqa: E402

ESTADOS = {
	"installed": "traducido con éxito (instalado y probado)",
	"compatible": "descubierto, compatible",
	"incompatible": "incompatible",
	"desconocida": "descubierto, sin comprobar",
}


def estado(e):
	if e.get("installed"):
		return ESTADOS["installed"]
	return ESTADOS.get(e.get("compatibility"), e.get("compatibility", ""))


def main():
	datos = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "adjuntos", "pruebas", "datos1")
	with XeTranslate(datos, config={"network_enabled": False}, dll_path=os.path.join(RAIZ, "build", "XeTranslate.dll")) as xt:
		cat = xt.catalog_list()
	ent = cat["entries"]
	os.makedirs(os.path.join(RAIZ, "adjuntos", "catalogos"), exist_ok=True)
	with open(os.path.join(RAIZ, "adjuntos", "catalogos", "catalogo_normalizado.json"), "w", encoding="utf-8") as f:
		json.dump(cat, f, ensure_ascii=False, indent=1)
	campos = ["nombre_es", "origen", "destino", "direccion", "proveedor", "version", "variante", "motor", "url", "tamano",
		"sha256", "licencia", "chrf", "bleu", "fecha_utc", "estado", "motivo", "id_estable"]
	filas = []
	for e in ent:
		filas.append({
			"nombre_es": f"{e.get('src_name', '')} -> {e.get('tgt_name', '')}",
			"origen": e.get("src", ""), "destino": e.get("tgt", ""), "direccion": f"{e.get('src')}-{e.get('tgt')}",
			"proveedor": e.get("provider", ""), "version": e.get("version", ""), "variante": e.get("variant", ""),
			"motor": e.get("engine", ""), "url": e.get("url", ""), "tamano": e.get("size") or "",
			"sha256": e.get("sha256", "") or "(no publicado por el proveedor)", "licencia": e.get("license", ""),
			"chrf": e.get("chrf") or "", "bleu": e.get("bleu") or "", "fecha_utc": e.get("date", ""),
			"estado": estado(e), "motivo": e.get("reason", ""), "id_estable": e.get("id", ""),
		})
	with open(os.path.join(RAIZ, "docs", "Idiomas.csv"), "w", encoding="utf-8", newline="") as f:
		w = csv.DictWriter(f, fieldnames=campos)
		w.writeheader()
		w.writerows(filas)
	lineas = [
		"XeTranslate: índice de modelos de traducción",
		f"Catálogo actualizado: {cat.get('updated') or 'sin actualizar'}. Total de recursos: {len(ent)}.",
		"",
		"1. Inglés <-> español: enlaces para instalar a mano",
		"",
		"Descargue el archivo e instálelo sin red con: python ejemplos/xt_cli.py ... o con xt_install (DLL).",
		"Los paquetes OPUS-MT se convierten automáticamente a CTranslate2 int8 al instalar.",
		"",
	]
	for e in ent:
		if {e.get("src"), e.get("tgt")} == {"en", "es"}:
			lineas.append(f"- {e['id']} ({e.get('provider')}, {e.get('variant')}) {e.get('src_name')} -> {e.get('tgt_name')}")
			lineas.append(f"  URL: {e.get('url')}")
			lineas.append(f"  Tamaño: {e.get('size') or 'desconocido hasta descargar'}; licencia: {e.get('license')}; estado: {estado(e)}")
			if e.get("reason"):
				lineas.append(f"  Motivo: {e['reason']}")
	lineas += ["", "2. Todos los pares descubiertos", "",
		"Formato: id | par | proveedor | variante | tamaño | estado | URL", ""]
	for e in sorted(ent, key=lambda x: (x.get("src", ""), x.get("tgt", ""), x.get("id", ""))):
		lineas.append(" | ".join(str(x) for x in (e.get("id"), f"{e.get('src_name')} -> {e.get('tgt_name')}", e.get("provider"),
			e.get("variant"), e.get("size") or "?", estado(e), e.get("url"))))
	lineas += ["", "Si un enlace caduca: el id estable identifica el modelo; actualice el catálogo (Actualizar catálogo)",
		"para obtener la URL vigente del índice oficial del proveedor (OPUS-MT: Tatoeba-Challenge released-models.txt;",
		"Argos: argospm-index/index.json)."]
	with open(os.path.join(RAIZ, "docs", "Idiomas.txt"), "w", encoding="utf-8") as f:
		f.write("\n".join(lineas) + "\n")
	print(f"{len(ent)} recursos escritos en docs/Idiomas.txt y docs/Idiomas.csv")


if __name__ == "__main__":
	main()
