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

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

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
	"familia": "option('firefox', 'opusmt', 'softcatala', 'argos', 'hplt', default='firefox')",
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
	# Novedades de la versión 1.1
	"modoBilingue": "boolean(default=False)",
	"soloMensajes": "boolean(default=False)",
	"filtroIdiomas": "option('ninguno', 'nunca', 'solo', default='ninguno')",
	"idiomasFiltro": "string(default='')",
	"avisoDudoso": "boolean(default=False)",
	"cachePersistente": "boolean(default=True)",
	"descargarInactivos": "integer(default=15, min=0, max=240)",
	"historial": "integer(default=100, min=0, max=1000)",
	"alternativas": "integer(default=4, min=2, max=8)",
	"idiomaOcr": "string(default='')",
	"intervaloJuego": "integer(default=1500, min=500, max=10000)",
	"carpetaOrigen": "string(default='')",
	"carpetaDestino": "string(default='')",
	"borrarAlDesinstalar": "boolean(default=False)",
	# Novedades de la versión 1.1.3
	"dosSentidos": "boolean(default=False)",
	"segundoIdioma": "string(default='')",
	"favoritos": "string(default='[]')",
	"guionesBajos": "boolean(default=True)",
	"patronesNumeros": "boolean(default=True)",
	"braillePersistente": "boolean(default=False)",
	"avisoInicio": "option('voz', 'sonido', 'ninguno', default='voz')",
	"idiomaFaltante": "option('no', 'voz', 'dialogo', default='voz')",
	"portapapelesAmbito": "option('aplicacion', 'todas', default='aplicacion')",
	"subtitulosFuente": "option('auto', 'web', 'directos', default='auto')",
	"subtitulosSalida": "option('todo', 'voz', 'braille', default='todo')",
	"subtitulosIntervalo": "integer(default=400, min=150, max=3000)",
	"subtitulosEspera": "integer(default=900, min=0, max=5000)",
	"subtitulosPropios": "boolean(default=False)",
	# Novedades de la versión 1.1.6
	"hablarPorFrases": "boolean(default=True)",
	"adelantar": "boolean(default=True)",
	"hilosFrases": "integer(default=0, min=0, max=8)",
}

# Puntuación (media del logaritmo de la probabilidad por token) por debajo de la cual una
# traducción se considera dudosa, por familia. Calibrado con frases correctas y con frases sin
# sentido: los modelos de Firefox dan puntuaciones muy altas incluso a la basura, por eso su
# umbral es más estricto y solo avisa en casos claros.
# Medido con 10 frases correctas y 10 sin sentido (inglés a español, diciembre de 2026): peor correcta /
# media de las sin sentido: Firefox -0.19/-0.25, OPUS-MT -0.44/-0.33, Argos -0.25/-0.32, NLLB -0.37/-1.16,
# M2M100 -0.51/-0.98. Los umbrales dejan margen bajo la peor frase correcta para no sonar sin motivo.
UMBRAL_DUDOSO = {"firefox": -0.3, "opusmt": -0.6, "argos": -0.45, "hplt": -0.6, "nllb": -0.65,
	"m2m100": -0.75, "small100": -0.75, "softcatala": -0.6}


def esDudosa(item: dict) -> bool:
	"""Cierto si la puntuación de un resultado de la DLL queda por debajo del umbral de su familia."""
	try:
		puntuacion = item.get("score")
		if puntuacion is None or item.get("status") != "ok":
			return False
		ruta = (item.get("segments") or [{}])[0].get("route", "")
		familia = ruta.split(":", 1)[0].split(">", 1)[0]
		return float(puntuacion) < UMBRAL_DUDOSO.get(familia, -0.6)
	except (TypeError, ValueError, AttributeError):
		return False


def idiomasFiltrados() -> set:
	"""Códigos base de la lista «nunca traducir» o «traducir solo»."""
	return {x.strip().lower().split("-")[0] for x in conf()["idiomasFiltro"].replace(";", ",").split(",") if x.strip()}


def filtrarIdioma(idioma: str) -> bool:
	"""Cierto si un texto en este idioma NO debe traducirse según el filtro de idiomas."""
	modo = conf()["filtroIdiomas"]
	if modo == "ninguno" or not idioma or idioma == "auto":
		return False
	base = idioma.lower().split("-")[0]
	lista = idiomasFiltrados()
	if not lista:
		return False
	return base in lista if modo == "nunca" else base not in lista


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


def segundoIdioma() -> str:
	"""Idioma al que se traduce lo que ya está en el idioma de destino (dos sentidos y sustituir la
	selección): el elegido, el de «Escribir traducido» o el inglés. Vacío si coincide con el destino."""
	c = conf()
	base = destino().split("-")[0].lower()
	for d in (c["segundoIdioma"], c["escribirDestino"], "en", idiomaNVDA()):
		if d and d.split("-")[0].lower() != base:
			return d
	return ""


MAX_FAVORITOS = 9


def favoritos() -> list:
	"""Pares de idiomas favoritos: [(origen, destino)], como mucho nueve."""
	try:
		datos = json.loads(conf()["favoritos"] or "[]")
		return [(str(o), str(d)) for o, d in datos if o and d][:MAX_FAVORITOS]
	except (ValueError, TypeError):
		return []


def guardarFavoritos(pares: list) -> None:
	conf()["favoritos"] = json.dumps([list(p) for p in pares[:MAX_FAVORITOS]])


def carpetaDatos() -> str:
	"""Carpeta de datos fuera del complemento: los modelos sobreviven a las actualizaciones.

	Queda dentro de la configuración del usuario de NVDA (o de la copia portátil).
	"""
	return os.path.join(globalVars.appArgs.configPath, "xeTranslate")


MARCA_BORRADO = "borrar_al_desinstalar"


def sincronizarMarcaBorrado() -> None:
	"""Refleja «Borrar todo rastro al desinstalar» con un archivo en la carpeta de datos.

	installTasks.onUninstall lo consulta al desinstalar: entonces el complemento no está cargado y su
	opción podría estar solo en un perfil de configuración, que onUninstall no sabría cuál era."""
	ruta = os.path.join(carpetaDatos(), MARCA_BORRADO)
	try:
		if conf()["borrarAlDesinstalar"]:
			os.makedirs(carpetaDatos(), exist_ok=True)
			with open(ruta, "w", encoding="utf-8") as f:
				f.write("XeTranslate borrará esta carpeta, su configuración y sus gestos al desinstalarse.\n")
		elif os.path.exists(ruta):
			os.remove(ruta)
	except OSError:
		log.warning("XeTranslate: no se pudo actualizar la marca de borrado al desinstalar", exc_info=True)


def carpetaDiccionarios() -> str:
	"""Diccionarios de FreeDict, junto a los modelos (sobreviven a las actualizaciones del complemento)."""
	return os.path.join(carpetaDatos(), "diccionarios")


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


# Los perfiles de sitios web se guardan con los de las aplicaciones, con este prefijo: ningún módulo de NVDA se llama así.
PREFIJO_SITIO = "web:"


def esSitio(clave: str) -> bool:
	return clave.startswith(PREFIJO_SITIO)


def sitioDe(direccion) -> str:
	"""Dominio de una dirección web («https://www.bbc.com/news» → «bbc.com»), o vacío si no es de la web."""
	from urllib.parse import urlsplit
	try:
		partes = urlsplit(direccion.strip())
		if partes.scheme.lower() not in ("http", "https"):
			return ""
		return (partes.hostname or "").rstrip(".").removeprefix("www.")
	except (AttributeError, ValueError):
		return ""


def claveSitio(datos: dict, sitio: str) -> str:
	"""Clave del perfil que vale para un sitio: el suyo o el del dominio al que pertenece («news.bbc.com» usa el de
	«bbc.com»). Vacía si no hay ninguno."""
	partes = sitio.split(".") if sitio else []
	for i in range(len(partes)):
		if i and i == len(partes) - 1:
			break  # «com» no es un sitio
		clave = PREFIJO_SITIO + ".".join(partes[i:])
		if clave in datos:
			return clave
	return ""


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
	# Los multilingües (NLLB, SMaLL-100, M2M-100, OPUS-MT de grupo) van siempre después de los bilingües.
	orden = ["firefox", "softcatala", "opusmt", "argos", "hplt", "nllb", "small100", "m2m100"]
	familias = [c["familia"]] + [f for f in orden if f != c["familia"]]
	return {
		"network_enabled": bool(c["red"]),
		"workers": int(c["trabajadores"]),
		"inter_threads": int(c["hilosModelo"]),
		"sentence_threads": int(c["hilosFrases"]),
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


# ---------------------------------------------------------------------- copia de la configuración
def _validar(clave: str, valor):
	"""Valor convertido y comprobado según la especificación, o None si no es válido."""
	import re
	spec = ESPECIFICACION[clave]
	tipo = spec.split("(", 1)[0]
	try:
		if tipo == "boolean":
			return valor if isinstance(valor, bool) else None
		if tipo == "integer":
			if isinstance(valor, bool) or not isinstance(valor, int):
				return None
			minimo = re.search(r"min=(-?\d+)", spec)
			maximo = re.search(r"max=(-?\d+)", spec)
			if (minimo and valor < int(minimo.group(1))) or (maximo and valor > int(maximo.group(1))):
				return None
			return valor
		if tipo == "option":
			opciones = re.findall(r"'([^']*)'", spec.split("default=")[0])
			return valor if valor in opciones else None
		if tipo == "string":
			return valor if isinstance(valor, str) and len(valor) < 200_000 else None
	except (TypeError, ValueError):
		return None
	return None


def exportar(ruta: str, glosario: list, correcciones: list = ()) -> int:
	"""Guarda todas las opciones, el glosario y las traducciones corregidas en un archivo JSON.
	Devuelve cuántas opciones."""
	c = conf()
	opciones = {}
	for clave in ESPECIFICACION:
		v = c[clave]
		opciones[clave] = v if isinstance(v, (bool, int, str)) else str(v)
	datos = {"schema": 1, "complemento": "xeTranslate", "opciones": opciones, "glosario": glosario,
		"correcciones": list(correcciones)}
	tmp = ruta + ".tmp"
	with open(tmp, "w", encoding="utf-8") as f:
		json.dump(datos, f, ensure_ascii=False, indent=1)
	os.replace(tmp, ruta)
	return len(opciones)


def importar(ruta: str) -> tuple:
	"""Carga las opciones válidas de un archivo exportado. Devuelve (opciones aplicadas, glosario o None, correcciones)."""
	with open(ruta, "r", encoding="utf-8-sig") as f:
		datos = json.load(f)
	if not isinstance(datos, dict) or datos.get("complemento") != "xeTranslate" or not isinstance(datos.get("opciones"), dict):
		raise ValueError(_("El archivo no es una configuración exportada por XeTranslate."))
	c = conf()
	aplicadas = 0
	for clave, valor in datos["opciones"].items():
		if clave not in ESPECIFICACION:
			continue
		v = _validar(clave, valor)
		if v is None:
			log.warning("XeTranslate: opción importada no válida, se ignora: %s", clave)
			continue
		if clave in ("perfiles", "preferidos", "favoritos"):
			try:
				vacio, tipo = ("[]", list) if clave == "favoritos" else ("{}", dict)
				if not isinstance(json.loads(v or vacio), tipo):
					continue
			except ValueError:
				continue
		c[clave] = v
		aplicadas += 1
	glosario = datos.get("glosario")
	if not isinstance(glosario, list) or not all(isinstance(e, dict) for e in glosario):
		glosario = None
	correcciones = datos.get("correcciones")
	return aplicadas, glosario, correcciones if isinstance(correcciones, list) else []
