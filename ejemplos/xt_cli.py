# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Ejemplo de uso de XeTranslate desde Python (solo desarrollo, fuera del complemento).

Órdenes:
  capacidades                      información del núcleo y de la CPU
  actualizar                       actualiza el catálogo desde los proveedores (red)
  listar [--origen en] [--destino es] [--proveedor opusmt] [--instalados]
  idiomas                          idiomas del catálogo
  descargar ID [ID...]             descarga e instala por lotes mostrando el progreso
  quitar ID [ID...]                elimina modelos instalados
  detectar TEXTO                   detecta el idioma
  traducir TEXTO [--origen auto] [--destino es] [--modelo ID]
  asincrono TEXTO [TEXTO...]       traducción asíncrona con cancelación del último trabajo
  exportar ID ARCHIVO              crea un paquete .xtmodel para equipos sin Internet
  importar ARCHIVO                 instala un paquete .xtmodel
  verificar ID                     comprueba la integridad de un modelo
  estadisticas                     latencias, caché y memoria

Opciones comunes: --datos CARPETA (por defecto ./datos_xt), --dll RUTA, --json, --sin-red.
Códigos de salida: 0 correcto, 1 uso incorrecto, 2 error de XeTranslate, 3 cancelado.
Salida sin colores ni animaciones, apta para lectores de pantalla y para scripts.
"""

import argparse
import json
import os
import sys
import time

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "python"))

from xetranslate import E_CANCELLED, JOB_DONE, XeTranslate, XeTranslateError  # noqa: E402

SALIDA_OK, SALIDA_USO, SALIDA_ERROR, SALIDA_CANCELADO = 0, 1, 2, 3


def imprimir(args, datos, humano):
	if args.json:
		print(json.dumps(datos, ensure_ascii=False, indent=1))
	else:
		print(humano)


def tam(n):
	n = int(n or 0)
	if not n:
		return "desconocido"
	for u, f in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
		if n >= f:
			return f"{n / f:.1f} {u}"
	return f"{n} bytes"


def esperar_tareas(xt, args, ids=None, grupo=None):
	"""Muestra el progreso de las tareas hasta que terminen. Ctrl+C las cancela."""
	ultimo = {}
	try:
		while True:
			tareas = [t for t in xt.tasks() if (ids and t["id"] in ids) or (grupo and t["group"] == grupo)]
			for t in tareas:
				linea = f"{t['target']}: {t['stage']}"
				if t.get("total"):
					linea += f" {t['fraction'] * 100:.0f} % ({tam(t['bytes'])} de {tam(t['total'])}, {tam(t['speed'])}/s"
					linea += f", quedan {t['eta_s']:.0f} s)" if t.get("eta_s") else ")"
				if t["state"] == "failed":
					linea += f" ERROR: {t['error']}"
				# Solo se imprime cuando cambia algo (sin animaciones).
				if not args.json and ultimo.get(t["id"]) != linea:
					print(linea, flush=True)
					ultimo[t["id"]] = linea
			if tareas and all(t["state"] in ("done", "failed", "cancelled") for t in tareas):
				return tareas
			time.sleep(0.5)
	except KeyboardInterrupt:
		if grupo:
			xt.task_cancel(grupo)
		for i in ids or []:
			try:
				xt.task_cancel(i)
			except XeTranslateError:
				pass
		print("Cancelando...", flush=True)
		raise


def main(argv=None):
	p = argparse.ArgumentParser(description="Ejemplo de cliente de XeTranslate.")
	p.add_argument("--datos", default=os.path.join(os.getcwd(), "datos_xt"))
	p.add_argument("--dll", default=os.environ.get("XT_DLL", os.path.join(RAIZ, "build", "XeTranslate.dll")))
	p.add_argument("--json", action="store_true", help="salida JSON")
	p.add_argument("--sin-red", action="store_true", help="prohíbe cualquier uso de la red")
	sub = p.add_subparsers(dest="orden", required=True)
	sub.add_parser("capacidades")
	sub.add_parser("actualizar")
	s = sub.add_parser("listar")
	s.add_argument("--origen")
	s.add_argument("--destino")
	s.add_argument("--proveedor")
	s.add_argument("--instalados", action="store_true")
	sub.add_parser("idiomas")
	s = sub.add_parser("descargar")
	s.add_argument("ids", nargs="+")
	s = sub.add_parser("quitar")
	s.add_argument("ids", nargs="+")
	s = sub.add_parser("detectar")
	s.add_argument("texto")
	s = sub.add_parser("traducir")
	s.add_argument("texto")
	s.add_argument("--origen", default="auto")
	s.add_argument("--destino", default="es")
	s.add_argument("--modelo")
	s = sub.add_parser("asincrono")
	s.add_argument("textos", nargs="+")
	s.add_argument("--origen", default="auto")
	s.add_argument("--destino", default="es")
	s = sub.add_parser("exportar")
	s.add_argument("id")
	s.add_argument("archivo")
	s = sub.add_parser("importar")
	s.add_argument("archivo")
	s = sub.add_parser("verificar")
	s.add_argument("id")
	sub.add_parser("estadisticas")
	args = p.parse_args(argv)

	try:
		with XeTranslate(args.datos, config={"network_enabled": not args.sin_red}, dll_path=args.dll) as xt:
			o = args.orden
			if o == "capacidades":
				c = xt.capabilities()
				imprimir(args, c, f"{xt.version()}\nCPU: {c['cpu']['brand']} (AVX2: {c['cpu']['avx2']}, AVX-512: {c['cpu']['avx512f']})\nDatos: {c['data_dir']}")
			elif o == "actualizar":
				t = xt.catalog_refresh()
				tareas = esperar_tareas(xt, args, ids=[t])
				imprimir(args, tareas, f"Catálogo: {tareas[0]['state']} {tareas[0]['message']}")
				return SALIDA_OK if tareas[0]["state"] == "done" else SALIDA_ERROR
			elif o == "listar":
				f = {}
				if args.origen:
					f["src"] = args.origen
				if args.destino:
					f["tgt"] = args.destino
				if args.proveedor:
					f["provider"] = args.proveedor
				if args.instalados:
					f["installed"] = True
				ent = xt.catalog_list(**f)["entries"]
				lineas = [f"{e['id']}\t{e.get('src_name', '')} -> {e.get('tgt_name', '')}\t{tam(e.get('size'))}\t"
					f"{'instalado' if e.get('installed') else e.get('compatibility', '')}" for e in ent]
				imprimir(args, ent, "\n".join(lineas) + f"\n{len(ent)} modelos.")
			elif o == "idiomas":
				lng = xt.languages()
				imprimir(args, lng, "\n".join(f"{i['code']}\t{i['name']}" for i in lng))
			elif o == "descargar":
				g = xt.download(args.ids)
				tareas = esperar_tareas(xt, args, grupo=g)
				fallos = [t for t in tareas if t["state"] != "done"]
				imprimir(args, tareas, "Todas las descargas terminaron." if not fallos else f"{len(fallos)} descargas fallaron o se cancelaron.")
				return SALIDA_OK if not fallos else SALIDA_ERROR
			elif o == "quitar":
				r = xt.remove(args.ids)
				imprimir(args, r, "\n".join(f"{x['id']}: {'quitado' if x.get('ok') else x.get('error')}" for x in r))
			elif o == "detectar":
				d = xt.detect(args.texto)
				imprimir(args, d, f"{d['lang'] or 'indeterminado'} (confianza {d['confidence']:.2f}, motivo {d['reason']})")
			elif o == "traducir":
				if args.modelo:
					t, info = xt.translate_with_model(args.modelo, args.texto)
				else:
					t, info = xt.translate_info(args.texto, args.origen, args.destino)
				avisos = info["items"][0].get("warnings", [])
				imprimir(args, {"text": t, "info": info}, t + "".join(f"\nAviso: {a['message']}" for a in avisos))
			elif o == "asincrono":
				trabajos = [xt.translate_async([t], args.origen, args.destino) for t in args.textos]
				trabajos[-1].cancel()  # ejemplo de cancelación
				res = []
				for j in trabajos:
					estado = j.wait(60000)
					try:
						res.append({"job": j.id, "state": estado, "text": j.texts()[0] if estado == JOB_DONE else None})
					except XeTranslateError as e:
						res.append({"job": j.id, "state": estado, "error": str(e)})
					j.release()
				imprimir(args, res, "\n".join(f"trabajo {r['job']}: {r.get('text') or 'cancelado'}" for r in res))
			elif o == "exportar":
				t = xt.export_package(args.id, args.archivo)
				tareas = esperar_tareas(xt, args, ids=[t])
				imprimir(args, tareas, f"Exportación: {tareas[0]['state']}")
				return SALIDA_OK if tareas[0]["state"] == "done" else SALIDA_ERROR
			elif o == "importar":
				t = xt.import_package(args.archivo)
				tareas = esperar_tareas(xt, args, ids=[t])
				imprimir(args, tareas, f"Importación: {tareas[0]['state']} {tareas[0].get('error', '')}")
				return SALIDA_OK if tareas[0]["state"] == "done" else SALIDA_ERROR
			elif o == "verificar":
				r = xt.verify(args.id)
				imprimir(args, r, r["message"])
				return SALIDA_OK if r["ok"] else SALIDA_ERROR
			elif o == "estadisticas":
				s = xt.stats()
				imprimir(args, s, json.dumps(s, ensure_ascii=False, indent=1))
			return SALIDA_OK
	except KeyboardInterrupt:
		return SALIDA_CANCELADO
	except XeTranslateError as e:
		if args.json:
			print(json.dumps({"error_code": e.code, "error": e.message, "op": e.op}, ensure_ascii=False))
		else:
			print(f"Error {e.code}: {e.message}", file=sys.stderr)
		return SALIDA_CANCELADO if e.code == E_CANCELLED else SALIDA_ERROR


if __name__ == "__main__":
	sys.exit(main())
