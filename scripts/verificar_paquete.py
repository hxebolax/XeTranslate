# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Verifica un .nvda-addon o un paquete .xtmodel.

Reglas (códigos de salida estables: 0 correcto, 1 fallo de verificación, 2 uso incorrecto):
  - El único binario nativo permitido es globalPlugins/xeTranslate/XeTranslate.dll, PE AMD64.
  - Se examinan TODOS los archivos, incluidos ZIP anidados y binarios renombrados (por contenido,
    no por extensión): cualquier otro PE (EXE, DLL, PYD) hace fallar la verificación.
  - No se admiten scripts lanzadores (.bat, .cmd, .ps1, .vbs) ni ejecutables.
  - Las importaciones de la DLL solo pueden ser de bibliotecas de Windows presentes de serie.
"""

import io
import json
import struct
import sys
import zipfile

PERMITIDA = "globalPlugins/xeTranslate/XeTranslate.dll"
PROHIBIDAS = (".exe", ".bat", ".cmd", ".ps1", ".vbs", ".pyd", ".msi", ".scr", ".com")
IMPORTS_SISTEMA = {"kernel32.dll", "winhttp.dll", "bcrypt.dll", "advapi32.dll", "user32.dll", "ntdll.dll", "shlwapi.dll"}


def maquina_pe(datos: bytes):
	if len(datos) < 0x40 or datos[:2] != b"MZ":
		return None
	pe = struct.unpack_from("<I", datos, 0x3C)[0]
	if pe + 6 > len(datos) or datos[pe:pe + 4] != b"PE\0\0":
		return None
	return struct.unpack_from("<H", datos, pe + 4)[0]


def importaciones_pe(datos: bytes) -> list:
	"""Nombres de las DLL importadas (tabla de importación normal y diferida)."""
	pe = struct.unpack_from("<I", datos, 0x3C)[0]
	nsec = struct.unpack_from("<H", datos, pe + 6)[0]
	opt_size = struct.unpack_from("<H", datos, pe + 20)[0]
	opt = pe + 24
	magic = struct.unpack_from("<H", datos, opt)[0]
	dd = opt + (112 if magic == 0x20B else 96)
	secciones = []
	s0 = opt + opt_size
	for i in range(nsec):
		vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", datos, s0 + i * 40 + 8)
		secciones.append((va, max(vsize, raw_size), raw_ptr))

	def rva(r):
		for va, tam, ptr in secciones:
			if va <= r < va + tam:
				return r - va + ptr
		return None

	def cadena(off):
		fin = datos.index(b"\0", off)
		return datos[off:fin].decode("ascii", "replace")

	nombres = []
	for indice, tam_entrada, campo in ((1, 20, 12), (13, 32, 4)):
		r, _tam = struct.unpack_from("<II", datos, dd + indice * 8)
		off = rva(r) if r else None
		while off is not None:
			nombre_rva = struct.unpack_from("<I", datos, off + campo)[0]
			if nombre_rva == 0:
				break
			o = rva(nombre_rva)
			if o is None:
				break
			nombres.append(cadena(o).lower())
			off += tam_entrada
	return nombres


def revisar_zip(z: zipfile.ZipFile, prefijo: str, errores: list, informe: dict) -> None:
	for info in z.infolist():
		nombre = prefijo + info.filename
		if info.is_dir():
			continue
		datos = z.read(info)
		bajo = info.filename.lower()
		if bajo.endswith(PROHIBIDAS):
			errores.append(f"Archivo prohibido: {nombre}")
		if datos[:2] == b"PK":
			try:
				revisar_zip(zipfile.ZipFile(io.BytesIO(datos)), nombre + "!/", errores, informe)
			except zipfile.BadZipFile:
				pass
		maq = maquina_pe(datos)
		if maq is not None:
			if nombre != PERMITIDA:
				errores.append(f"Binario nativo no permitido: {nombre} (Machine 0x{maq:04x})")
				continue
			if maq != 0x8664:
				errores.append(f"XeTranslate.dll no es AMD64 (Machine 0x{maq:04x})")
			imports = importaciones_pe(datos)
			informe["dll_imports"] = imports
			informe["dll_size"] = len(datos)
			ajenas = [i for i in imports if i not in IMPORTS_SISTEMA and not i.startswith("api-ms-win-")]
			if ajenas:
				errores.append(f"XeTranslate.dll importa bibliotecas no incluidas en Windows: {ajenas}")
		informe["archivos"].append({"nombre": nombre, "tamano": len(datos)})


def main() -> int:
	if len(sys.argv) != 2:
		print("Uso: verificar_paquete.py <paquete.nvda-addon|.xtmodel>")
		return 2
	errores: list = []
	informe = {"paquete": sys.argv[1], "archivos": []}
	with zipfile.ZipFile(sys.argv[1]) as z:
		revisar_zip(z, "", errores, informe)
		if sys.argv[1].endswith(".nvda-addon"):
			if "manifest.ini" not in z.namelist():
				errores.append("Falta manifest.ini")
			if PERMITIDA not in z.namelist():
				errores.append("Falta XeTranslate.dll")
	informe["errores"] = errores
	informe["correcto"] = not errores
	print(json.dumps(informe, ensure_ascii=False, indent=1))
	return 0 if not errores else 1


if __name__ == "__main__":
	sys.exit(main())
