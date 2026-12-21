# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Configuración del complemento en la configuración de NVDA (sección «xeTranslate»).

Cada opción tiene su valor por defecto aquí; el panel de ajustes la edita, NVDA la guarda
con su perfil y el complemento la lee en el momento de usarla, de modo que los cambios se
aplican sin reiniciar.
"""

from __future__ import annotations

import json
import os

import config
import globalVars
import languageHandler
from logHandler import log

SECCION = "xeTranslate"

ESPECIFICACION = {
	"activarAlIniciar": "boolean(default=False)",
	"origen": "string(default=auto)",
	"destino": "string(default='')",
	"origenReserva": "string(default='')",
	"mezclaIdiomas": "boolean(default=True)",
	"conservarDestino": "boolean(default=True)",
	"omitirVocabularioNVDA": "boolean(default=True)",
	"cambiarIdiomaVoz": "boolean(default=True)",
	"traducirLecturaContinua": "boolean(default=True)",
	"brailleTraducido": "boolean(default=False)",
	"sonidos": "boolean(default=True)",
	"sonidoTraduciendo": "boolean(default=True)",
	"dialogoSeleccion": "boolean(default=False)",
	"dialogoPortapapeles": "boolean(default=False)",
	"copiarTraduccion": "boolean(default=False)",
	"restaurarPortapapeles": "boolean(default=True)",
	"escribirOrigen": "string(default=auto)",
	"escribirDestino": "string(default='')",
	"archivoOrigen": "string(default=auto)",
	"archivoDestino": "string(default='')",
	"archivoCarpeta": "string(default='')",
	"textoOrigen": "string(default=auto)",
	"textoDestino": "string(default='')",
	"longitudMinima": "integer(default=2, min=1, max=50)",
	"tiempoMaximo": "integer(default=2500, min=200, max=15000)",
	"esperaSincrona": "integer(default=0, min=0, max=300)",
	"umbralDeteccion": "integer(default=45, min=5, max=95)",
	"haz": "integer(default=1, min=1, max=4)",
	"hilosModelo": "integer(default=1, min=1, max=4)",
	"trabajadores": "integer(default=2, min=1, max=4)",
	"maxModelos": "integer(default=2, min=1, max=4)",
	"cache": "integer(default=4000, min=0, max=50000)",
	"pivote": "boolean(default=True)",
	"familia": "option('firefox', 'opusmt', 'argos', default='firefox')",
	"red": "boolean(default=True)",
	"buscarActualizaciones": "boolean(default=True)",
	"actualizarRecursos": "boolean(default=True)",
	"descargasParalelas": "integer(default=2, min=1, max=4)",
	"avisosDescarga": "option('ninguno', 'fases', 'hitos', default='fases')",
	"perfiles": "string(default='{}')",
	"preferidos": "string(default='{}')",
	"listaFila": "boolean(default=True)",
	"listaCabecera": "boolean(default=True)",
	"listaContenido": "boolean(default=True)",
	"columnasGestor": "string(default='par,proveedor,version,tamano,estado,calidad')",
}


def registrar() -> None:
	"""Registra la especificación en la configuración de NVDA."""
	config.conf.spec[SECCION] = ESPECIFICACION


def conf():
	"""Sección de configuración vigente (perfil activo de NVDA)."""
	return config.conf[SECCION]


def idiomaNVDA() -> str:
	"""Idioma de la interfaz de NVDA como código base ("es", "pt", "zh"...)."""
	try:
		lang = languageHandler.getLanguage() or "en"
	except Exception:
		lang = "en"
	return lang.replace("_", "-").split("-")[0].lower()


def destino() -> str:
	"""Idioma destino configurado o, si está vacío, el de la interfaz de NVDA."""
	d = conf()["destino"]
	return d or idiomaNVDA()


def carpetaDatos() -> str:
	"""Carpeta de datos fuera del complemento: los modelos sobreviven a las actualizaciones.

	Queda dentro de la configuración del usuario de NVDA (o de la copia portátil).
	"""
	return os.path.join(globalVars.appArgs.configPath, "xeTranslate")


def perfiles() -> dict:
	"""Perfiles por aplicación: {nombreApp: {"activo": bool|None, "origen": str, "destino": str}}."""
	try:
		datos = json.loads(conf()["perfiles"] or "{}")
		return datos if isinstance(datos, dict) else {}
	except ValueError:
		log.warning("XeTranslate: perfiles por aplicación dañados; se ignoran.", exc_info=True)
		return {}


def guardarPerfiles(datos: dict) -> None:
	conf()["perfiles"] = json.dumps(datos, ensure_ascii=False)


def preferidos() -> dict:
	"""Modelo preferido por par: {"en>es": "opusmt:eng-spa/..."}."""
	try:
		datos = json.loads(conf()["preferidos"] or "{}")
		return datos if isinstance(datos, dict) else {}
	except ValueError:
		return {}


def guardarPreferido(src: str, tgt: str, modelo: str) -> None:
	datos = preferidos()
	if modelo:
		datos[f"{src}>{tgt}"] = modelo
	else:
		datos.pop(f"{src}>{tgt}", None)
	conf()["preferidos"] = json.dumps(datos)


def configNucleo() -> dict:
	"""Traduce la configuración del complemento a la configuración JSON de la DLL."""
	c = conf()
	orden = ["firefox", "opusmt", "argos"]
	familias = [c["familia"]] + [f for f in orden if f != c["familia"]]
	return {
		"network_enabled": bool(c["red"]),
		"workers": int(c["trabajadores"]),
		"inter_threads": int(c["hilosModelo"]),
		"max_loaded_models": int(c["maxModelos"]),
		"beam_size": int(c["haz"]),
		"cache_entries": int(c["cache"]),
		"pivot_enabled": bool(c["pivote"]),
		"family_preference": familias,
		"detect_threshold": int(c["umbralDeteccion"]) / 100.0,
		"fallback_source": c["origenReserva"] or "",
		"parallel_downloads": int(c["descargasParalelas"]),
		"preferred_models": preferidos(),
	}
