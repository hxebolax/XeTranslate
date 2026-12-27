# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Cliente Python de XeTranslate.dll (solo biblioteca estándar: ctypes y json).

Uso básico::

	from xetranslate import XeTranslate
	with XeTranslate(r"C:\\datos\\XeTranslate") as xt:
		print(xt.translate("Hello world.", "en", "es"))

Reglas de memoria: todo búfer devuelto por la DLL se libera con xt_free_buffer en un
bloque finally dentro de este módulo; el código cliente solo recibe objetos Python.
El módulo nunca lanza procesos ni usa la red por sí mismo: todo pasa por la DLL.
"""

from __future__ import annotations

import ctypes
import json
import os
import struct
import sys
import threading
from ctypes import POINTER, byref, c_char_p, c_int32, c_int64, c_uint32, c_void_p
from typing import Any, Iterable, Optional

__all__ = [
	"XeTranslate", "XeTranslateError", "Trabajo", "cargar_dll", "offsets_a_indices",
	"JOB_QUEUED", "JOB_RUNNING", "JOB_DONE", "JOB_CANCELLED", "JOB_FAILED", "JOB_PAUSED",
	"TF_NO_CACHE", "TF_KEEP_TARGET", "TF_MIXED", "TF_NO_PIVOT", "TF_NO_SEGMENT", "TF_DEFAULTS",
	"PRIO_HIGH", "PRIO_NORMAL", "PRIO_LOW",
]

ABI_VERSION = 1

# Estados de error (deben coincidir con XeTranslate.h).
OK = 0
E_INVALID_ARG = 1
E_UNKNOWN_LANG = 2
E_NO_PAIR = 3
E_MODEL_MISSING = 4
E_CORRUPT = 5
E_CPU = 6
E_NOMEM = 7
E_CANCELLED = 8
E_NETWORK_DISABLED = 9
E_NETWORK = 10
E_IO = 11
E_BUSY = 12
E_NOT_FOUND = 13
E_TIMEOUT = 14
E_SHUTDOWN = 15
E_INCOMPATIBLE = 16
E_DISK_FULL = 17
E_ABI = 18
E_INTERNAL = 99

JOB_QUEUED = 0
JOB_RUNNING = 1
JOB_DONE = 2
JOB_CANCELLED = 3
JOB_FAILED = 4
JOB_PAUSED = 5

TF_NONE = 0
TF_NO_CACHE = 1
TF_KEEP_TARGET = 2
TF_MIXED = 4
TF_NO_PIVOT = 8
TF_NO_SEGMENT = 16
TF_PARTIAL = 32
TF_DEFAULTS = TF_KEEP_TARGET | TF_MIXED

PRIO_HIGH = 0
PRIO_NORMAL = 1
PRIO_LOW = 2


class XeTranslateError(Exception):
	"""Error devuelto por XeTranslate.dll, con código, operación y mensaje."""

	def __init__(self, code: int, message: str, op: str = ""):
		super().__init__(message)
		self.code = code
		self.op = op
		self.message = message

	def __str__(self) -> str:
		return f"[{self.code}] {self.message}"


class _CreateOptions(ctypes.Structure):
	_fields_ = [
		("struct_size", c_uint32),
		("abi_version", c_uint32),
		("data_dir", c_char_p),
		("config_json", c_char_p),
		("flags", c_uint32),
		("reserved", c_uint32),
	]


def _machine_pe(ruta: str) -> int:
	"""Devuelve el campo Machine de la cabecera PE de un archivo (0x8664 = AMD64)."""
	with open(ruta, "rb") as f:
		cab = f.read(4096)
	if cab[:2] != b"MZ":
		raise XeTranslateError(E_CORRUPT, "XeTranslate.dll no es un ejecutable PE válido.")
	pe = struct.unpack_from("<I", cab, 0x3C)[0]
	if cab[pe:pe + 4] != b"PE\0\0":
		raise XeTranslateError(E_CORRUPT, "Cabecera PE no válida en XeTranslate.dll.")
	return struct.unpack_from("<H", cab, pe + 4)[0]


_dll_lock = threading.Lock()
_dll_cache: dict = {}


def cargar_dll(ruta: Optional[str] = None) -> ctypes.CDLL:
	"""Carga XeTranslate.dll por ruta absoluta tras comprobar la arquitectura (x64)."""
	if sys.platform != "win32":
		raise XeTranslateError(E_CPU, "XeTranslate solo funciona en Windows.")
	if struct.calcsize("P") != 8:
		raise XeTranslateError(E_CPU, "XeTranslate requiere Python de 64 bits (x64).")
	if ruta is None:
		ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "XeTranslate.dll")
	ruta = os.path.abspath(ruta)
	with _dll_lock:
		if ruta in _dll_cache:
			return _dll_cache[ruta]
		if not os.path.isfile(ruta):
			raise XeTranslateError(E_NOT_FOUND, f"No se encuentra XeTranslate.dll en {ruta}")
		if _machine_pe(ruta) != 0x8664:
			raise XeTranslateError(E_CPU, "XeTranslate.dll no es una DLL AMD64.")
		dll = ctypes.CDLL(ruta)
		_declarar_prototipos(dll)
		if dll.xt_abi_version() != ABI_VERSION:
			raise XeTranslateError(E_ABI, "Versión de ABI de XeTranslate.dll no compatible.")
		_dll_cache[ruta] = dll
		return dll


def _declarar_prototipos(d: ctypes.CDLL) -> None:
	"""Declara todos los prototipos de la API C (cdecl)."""
	H = c_void_p
	S = c_int32
	PP = POINTER(c_void_p)
	protos = {
		"xt_abi_version": (c_uint32, []),
		"xt_version_string": (c_char_p, []),
		"xt_create": (S, [POINTER(_CreateOptions), POINTER(c_void_p)]),
		"xt_shutdown": (S, [H, POINTER(c_int32)]),
		"xt_destroy": (S, [H]),
		"xt_capabilities": (S, [H, PP]),
		"xt_configure": (S, [H, c_char_p]),
		"xt_get_config": (S, [H, PP]),
		"xt_last_error": (S, [PP]),
		"xt_free_buffer": (None, [c_void_p]),
		"xt_stats": (S, [H, PP]),
		"xt_catalog_refresh": (S, [H, c_char_p, POINTER(c_int64)]),
		"xt_catalog_list": (S, [H, c_char_p, PP]),
		"xt_language_list": (S, [H, PP]),
		"xt_pair_list": (S, [H, PP]),
		"xt_model_info": (S, [H, c_char_p, PP]),
		"xt_installed_list": (S, [H, PP]),
		"xt_list_engines": (S, [H, PP]),
		"xt_list_variants": (S, [H, c_char_p, c_char_p, PP]),
		"xt_download": (S, [H, c_char_p, POINTER(c_int64)]),
		"xt_install": (S, [H, c_char_p, c_char_p, POINTER(c_int64)]),
		"xt_import_package": (S, [H, c_char_p, POINTER(c_int64)]),
		"xt_export_package": (S, [H, c_char_p, c_char_p, POINTER(c_int64)]),
		"xt_remove": (S, [H, c_char_p, PP]),
		"xt_verify": (S, [H, c_char_p, PP]),
		"xt_task_list": (S, [H, PP]),
		"xt_task_status": (S, [H, c_int64, PP]),
		"xt_task_cancel": (S, [H, c_int64]),
		"xt_task_clear": (S, [H]),
		"xt_task_clear_filter": (S, [H, c_char_p]),
		"xt_task_pause": (S, [H, c_int64]),
		"xt_task_resume": (S, [H, c_int64, POINTER(c_int64)]),
		"xt_detect": (S, [H, c_char_p, c_int32, c_char_p, PP]),
		"xt_detect_segments": (S, [H, c_char_p, c_int32, c_char_p, PP]),
		"xt_resolve_route": (S, [H, c_char_p, c_char_p, PP]),
		"xt_load": (S, [H, c_char_p, c_char_p]),
		"xt_unload": (S, [H, c_char_p]),
		"xt_set_preferred_model": (S, [H, c_char_p, c_char_p, c_char_p]),
		"xt_get_active_model": (S, [H, c_char_p, c_char_p, PP]),
		"xt_translate": (S, [H, c_char_p, c_int32, c_char_p, c_char_p, c_uint32, PP, PP]),
		"xt_translate_with_model": (S, [H, c_char_p, c_char_p, c_int32, c_uint32, PP, PP]),
		"xt_translate_async": (S, [H, POINTER(c_char_p), POINTER(c_int32), c_int32, c_char_p, c_char_p,
			c_uint32, c_int32, c_int64, POINTER(c_int64)]),
		"xt_poll": (S, [H, c_int64, POINTER(c_int32)]),
		"xt_wait": (S, [H, c_int64, c_uint32, POINTER(c_int32)]),
		"xt_job_result": (S, [H, c_int64, PP]),
		"xt_job_partial": (S, [H, c_int64, PP]),
		"xt_cancel": (S, [H, c_int64]),
		"xt_cancel_group": (S, [H, c_int64]),
		"xt_release_job": (S, [H, c_int64]),
		"xt_glossary_set": (S, [H, c_char_p]),
		"xt_glossary_import": (S, [H, c_char_p, POINTER(c_int32)]),
		"xt_glossary_remove": (S, [H, c_char_p, c_char_p, c_char_p]),
		"xt_cache_clear": (S, [H]),
		"xt_cache_save": (S, [H, c_char_p, POINTER(c_int32)]),
		"xt_cache_load": (S, [H, c_char_p, POINTER(c_int32)]),
		"xt_unload_idle": (S, [H, c_uint32, POINTER(c_int32)]),
		"xt_translate_alternatives": (S, [H, c_char_p, c_int32, c_char_p, c_char_p, c_int32, PP]),
	}
	for nombre, (res, args) in protos.items():
		f = getattr(d, nombre)
		f.restype = res
		f.argtypes = args


def _b(s: Optional[str]) -> Optional[bytes]:
	return None if s is None else s.encode("utf-8")


def offsets_a_indices(texto: str, offsets_utf8: Iterable[int]) -> list:
	"""Convierte desplazamientos en bytes UTF-8 (como los de la DLL) a índices de cadena Python."""
	datos = texto.encode("utf-8")
	res = []
	for o in offsets_utf8:
		res.append(len(datos[:o].decode("utf-8", errors="ignore")))
	return res


class Trabajo:
	"""Trabajo de traducción asíncrono. Liberarlo con release() o usarlo como contexto."""

	def __init__(self, xt: "XeTranslate", job_id: int):
		self._xt = xt
		self.id = job_id
		self._liberado = False

	def poll(self) -> int:
		"""Estado actual sin bloquear (JOB_*)."""
		return self._xt._poll(self.id)

	def done(self) -> bool:
		return self.poll() >= JOB_DONE

	def wait(self, timeout_ms: int = 0) -> int:
		return self._xt._wait(self.id, timeout_ms)

	def result(self) -> dict:
		"""Resultado JSON (lanza XeTranslateError si el trabajo falló)."""
		r = self._xt._job_result(self.id)
		if "error_code" in r and r.get("error_code"):
			raise XeTranslateError(r["error_code"], r.get("error", ""), "xt_job_result")
		return r

	def partial(self) -> tuple:
		"""(textos completos, [textos...]) de un trabajo pedido con TF_PARTIAL, aunque no haya terminado.

		Si hay un texto más que los completos, es el principio exacto de su traducción final."""
		r = self._xt._json_out("xt_job_partial", self._xt._h, c_int64(self.id))
		return int(r.get("complete", 0)), r.get("texts", [])

	def texts(self) -> list:
		return [it.get("text", "") for it in self.result().get("items", [])]

	def cancel(self) -> None:
		try:
			self._xt._call("xt_cancel", self._xt._h, c_int64(self.id))
		except XeTranslateError as e:
			if e.code != E_NOT_FOUND:
				raise

	def release(self) -> None:
		if not self._liberado:
			self._liberado = True
			try:
				self._xt._call("xt_release_job", self._xt._h, c_int64(self.id))
			except XeTranslateError:
				pass

	def __enter__(self):
		return self

	def __exit__(self, *exc):
		self.release()
		return False


class XeTranslate:
	"""Instancia del núcleo XeTranslate. Segura para usar desde varios hilos."""

	def __init__(self, data_dir: str, config: Optional[dict] = None, dll_path: Optional[str] = None):
		self._dll = cargar_dll(dll_path)
		self._h = c_void_p()
		op = _CreateOptions()
		op.struct_size = ctypes.sizeof(_CreateOptions)
		op.abi_version = ABI_VERSION
		ruta = os.path.abspath(data_dir)
		op.data_dir = _b(ruta)
		op.config_json = _b(json.dumps(config)) if config else None
		self._call("xt_create", byref(op), byref(self._h))
		self.data_dir = ruta

	# ------------------------------------------------------------ infraestructura
	def _error(self, code: int) -> XeTranslateError:
		p = c_void_p()
		msg = ""
		op = ""
		if self._dll.xt_last_error(byref(p)) == OK and p.value:
			try:
				j = json.loads(ctypes.string_at(p.value).decode("utf-8", errors="replace"))
				msg = j.get("message", "")
				op = j.get("op", "")
			finally:
				self._dll.xt_free_buffer(p)
		return XeTranslateError(code, msg or f"Error {code}", op)

	def _call(self, nombre: str, *args) -> None:
		code = getattr(self._dll, nombre)(*args)
		if code != OK:
			raise self._error(code)

	def _str_out(self, nombre: str, *args) -> str:
		p = c_void_p()
		try:
			self._call(nombre, *args, byref(p))
			return ctypes.string_at(p.value).decode("utf-8", errors="replace") if p.value else ""
		finally:
			if p.value:
				self._dll.xt_free_buffer(p)

	def _json_out(self, nombre: str, *args) -> Any:
		return json.loads(self._str_out(nombre, *args) or "null")

	@property
	def handle(self) -> int:
		return self._h.value or 0

	# ------------------------------------------------------------ ciclo de vida
	def shutdown(self) -> bool:
		"""Primera fase del apagado (no bloquea). True si ya no hay hilos trabajando."""
		if not self._h.value:
			return True
		idle = c_int32(0)
		self._call("xt_shutdown", self._h, byref(idle))
		return bool(idle.value)

	def close(self) -> None:
		"""Segunda fase: espera a los hilos internos y destruye la instancia."""
		if self._h.value:
			h = self._h
			self._h = c_void_p()
			code = self._dll.xt_destroy(h)
			if code != OK:
				raise self._error(code)

	def __enter__(self):
		return self

	def __exit__(self, *exc):
		self.close()
		return False

	def __del__(self):
		try:
			self.close()
		except Exception:
			pass

	# ------------------------------------------------------------ general
	def version(self) -> str:
		return self._dll.xt_version_string().decode("utf-8")

	def capabilities(self) -> dict:
		return self._json_out("xt_capabilities", self._h)

	def configure(self, **opciones) -> None:
		"""Cambia la configuración (claves de docs/API.md). Si falla, se conserva la anterior."""
		self._call("xt_configure", self._h, _b(json.dumps(opciones)))

	def get_config(self) -> dict:
		return self._json_out("xt_get_config", self._h)

	def stats(self) -> dict:
		return self._json_out("xt_stats", self._h)

	# ------------------------------------------------------------ catálogo y modelos
	def catalog_refresh(self, probe: bool = True) -> int:
		t = c_int64(0)
		self._call("xt_catalog_refresh", self._h, _b(json.dumps({"probe": probe})), byref(t))
		return t.value

	def catalog_list(self, **filtro) -> dict:
		return self._json_out("xt_catalog_list", self._h, _b(json.dumps(filtro)) if filtro else None)

	def languages(self) -> list:
		return self._json_out("xt_language_list", self._h).get("languages", [])

	def pairs(self) -> list:
		return self._json_out("xt_pair_list", self._h).get("pairs", [])

	def model_info(self, model_id: str) -> dict:
		return self._json_out("xt_model_info", self._h, _b(model_id))

	def installed(self) -> dict:
		return self._json_out("xt_installed_list", self._h)

	def engines(self) -> dict:
		return self._json_out("xt_list_engines", self._h)

	def variants(self, src: str, tgt: str) -> dict:
		return self._json_out("xt_list_variants", self._h, _b(src), _b(tgt))

	def download(self, model_ids: Iterable[str]) -> int:
		"""Descarga e instala modelos (por lotes). Devuelve el identificador de grupo."""
		g = c_int64(0)
		self._call("xt_download", self._h, _b(json.dumps(list(model_ids))), byref(g))
		return g.value

	def install_file(self, model_id: str, path: str) -> int:
		t = c_int64(0)
		self._call("xt_install", self._h, _b(model_id), _b(os.path.abspath(path)), byref(t))
		return t.value

	def import_package(self, path: str) -> int:
		t = c_int64(0)
		self._call("xt_import_package", self._h, _b(os.path.abspath(path)), byref(t))
		return t.value

	def export_package(self, model_id: str, path: str) -> int:
		t = c_int64(0)
		self._call("xt_export_package", self._h, _b(model_id), _b(os.path.abspath(path)), byref(t))
		return t.value

	def remove(self, model_ids: Iterable[str]) -> list:
		return self._json_out("xt_remove", self._h, _b(json.dumps(list(model_ids)))).get("results", [])

	def verify(self, model_id: str) -> dict:
		return self._json_out("xt_verify", self._h, _b(model_id))

	# ------------------------------------------------------------ tareas
	def tasks(self) -> list:
		return self._json_out("xt_task_list", self._h).get("tasks", [])

	def task_status(self, task_id: int) -> dict:
		return self._json_out("xt_task_status", self._h, c_int64(task_id))

	def task_cancel(self, task_or_group: int) -> None:
		self._call("xt_task_cancel", self._h, c_int64(task_or_group))

	def tasks_clear(self, filtro: str = "") -> None:
		"""Olvida tareas terminadas. filtro: "" o "all" (todas), "done", "failed" (y canceladas) o "paused"."""
		if filtro:
			self._call("xt_task_clear_filter", self._h, _b(filtro))
		else:
			self._call("xt_task_clear", self._h)

	def task_pause(self, task_or_group: int) -> None:
		"""Pausa una descarga conservando lo descargado."""
		self._call("xt_task_pause", self._h, c_int64(task_or_group))

	def task_resume(self, task_id: int) -> int:
		"""Reanuda una descarga pausada, fallida o cancelada. Devuelve la nueva tarea."""
		t = c_int64(0)
		self._call("xt_task_resume", self._h, c_int64(task_id), byref(t))
		return t.value

	# ------------------------------------------------------------ detección
	def detect(self, text: str, hint: str = "", candidates: Optional[list] = None) -> dict:
		op = {}
		if hint:
			op["hint"] = hint
		if candidates:
			op["candidates"] = candidates
		datos = text.encode("utf-8")
		return self._json_out("xt_detect", self._h, datos, len(datos), _b(json.dumps(op)) if op else None)

	def detect_segments(self, text: str, hint: str = "") -> dict:
		datos = text.encode("utf-8")
		op = json.dumps({"hint": hint}) if hint else None
		return self._json_out("xt_detect_segments", self._h, datos, len(datos), _b(op))

	# ------------------------------------------------------------ traducción
	def resolve_route(self, src: str, tgt: str) -> dict:
		return self._json_out("xt_resolve_route", self._h, _b(src), _b(tgt))

	def load(self, src: str, tgt: str) -> None:
		self._call("xt_load", self._h, _b(src), _b(tgt))

	def unload(self, model_id: Optional[str] = None) -> None:
		self._call("xt_unload", self._h, _b(model_id))

	def set_preferred_model(self, src: str, tgt: str, model_id: Optional[str]) -> None:
		self._call("xt_set_preferred_model", self._h, _b(src), _b(tgt), _b(model_id or ""))

	def active_model(self, src: str, tgt: str) -> dict:
		return self._json_out("xt_get_active_model", self._h, _b(src), _b(tgt))

	def translate_info(self, text: str, src: str, tgt: str, flags: int = TF_DEFAULTS) -> tuple:
		"""Traducción síncrona. Devuelve (texto, info)."""
		datos = text.encode("utf-8")
		pt = c_void_p()
		pi = c_void_p()
		try:
			self._call("xt_translate", self._h, datos, len(datos), _b(src), _b(tgt), c_uint32(flags), byref(pt), byref(pi))
			salida = ctypes.string_at(pt.value).decode("utf-8", errors="replace") if pt.value else ""
			info = json.loads(ctypes.string_at(pi.value).decode("utf-8", errors="replace")) if pi.value else {}
			return salida, info
		finally:
			if pt.value:
				self._dll.xt_free_buffer(pt)
			if pi.value:
				self._dll.xt_free_buffer(pi)

	def translate(self, text: str, src: str = "auto", tgt: str = "es", flags: int = TF_DEFAULTS) -> str:
		return self.translate_info(text, src, tgt, flags)[0]

	def translate_with_model(self, model_id: str, text: str, flags: int = TF_DEFAULTS, src: str = "", tgt: str = "") -> tuple:
		"""Traduce con un modelo concreto. Los multilingües (NLLB, M2M-100, SMaLL-100) necesitan src y tgt."""
		if src or tgt:
			model_id = f"{model_id}|{src}>{tgt}"
		datos = text.encode("utf-8")
		pt = c_void_p()
		pi = c_void_p()
		try:
			self._call("xt_translate_with_model", self._h, _b(model_id), datos, len(datos), c_uint32(flags), byref(pt), byref(pi))
			salida = ctypes.string_at(pt.value).decode("utf-8", errors="replace") if pt.value else ""
			info = json.loads(ctypes.string_at(pi.value).decode("utf-8", errors="replace")) if pi.value else {}
			return salida, info
		finally:
			if pt.value:
				self._dll.xt_free_buffer(pt)
			if pi.value:
				self._dll.xt_free_buffer(pi)

	def translate_async(self, texts: list, src: str, tgt: str, flags: int = TF_DEFAULTS,
			priority: int = PRIO_NORMAL, group: int = 0) -> Trabajo:
		"""Encola una traducción. Las cadenas se copian dentro de la DLL antes de volver."""
		datos = [t.encode("utf-8") for t in texts]
		n = len(datos)
		arr = (c_char_p * max(n, 1))(*datos) if n else (c_char_p * 1)()
		lons = (c_int32 * max(n, 1))(*[len(d) for d in datos]) if n else (c_int32 * 1)()
		job = c_int64(0)
		self._call("xt_translate_async", self._h, arr, lons, c_int32(n), _b(src), _b(tgt), c_uint32(flags),
			c_int32(priority), c_int64(group), byref(job))
		return Trabajo(self, job.value)

	def _poll(self, job: int) -> int:
		st = c_int32(0)
		self._call("xt_poll", self._h, c_int64(job), byref(st))
		return st.value

	def _wait(self, job: int, timeout_ms: int) -> int:
		st = c_int32(0)
		code = self._dll.xt_wait(self._h, c_int64(job), c_uint32(max(0, int(timeout_ms))), byref(st))
		if code not in (OK, E_TIMEOUT):
			raise self._error(code)
		return st.value

	def _job_result(self, job: int) -> dict:
		return self._json_out("xt_job_result", self._h, c_int64(job))

	def cancel_group(self, group: int) -> None:
		self._call("xt_cancel_group", self._h, c_int64(group))

	# ------------------------------------------------------------ glosario y caché
	def glossary_set(self, entries: list) -> None:
		self._call("xt_glossary_set", self._h, _b(json.dumps(entries)))

	def glossary_import(self, path: str) -> int:
		n = c_int32(0)
		self._call("xt_glossary_import", self._h, _b(os.path.abspath(path)), byref(n))
		return n.value

	def glossary_remove(self, src: str, tgt: str, from_text: str) -> None:
		self._call("xt_glossary_remove", self._h, _b(src), _b(tgt), _b(from_text))

	def cache_clear(self) -> None:
		self._call("xt_cache_clear", self._h)

	def cache_save(self, path: str) -> int:
		"""Guarda la caché de traducciones en un archivo JSON. Devuelve las entradas guardadas."""
		n = c_int32(0)
		self._call("xt_cache_save", self._h, _b(os.path.abspath(path)), byref(n))
		return n.value

	def cache_load(self, path: str) -> int:
		"""Carga una caché guardada con cache_save. Devuelve las entradas cargadas."""
		n = c_int32(0)
		self._call("xt_cache_load", self._h, _b(os.path.abspath(path)), byref(n))
		return n.value

	def unload_idle(self, idle_seconds: int) -> int:
		"""Descarga de memoria los modelos sin usar desde hace más de idle_seconds. Devuelve cuántos."""
		n = c_int32(0)
		self._call("xt_unload_idle", self._h, c_uint32(max(0, int(idle_seconds))), byref(n))
		return n.value

	def translate_alternatives(self, text: str, src: str = "auto", tgt: str = "es", n: int = 4) -> dict:
		"""Hasta n traducciones alternativas: {"alternatives": [{"text", "score"}], "src", "tgt", "route"}."""
		datos = text.encode("utf-8")
		return self._json_out("xt_translate_alternatives", self._h, datos, len(datos), _b(src), _b(tgt), c_int32(n))
