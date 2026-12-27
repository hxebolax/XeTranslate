# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""«¿Por qué no se ha traducido?» e informe para pedir ayuda.

El informe no lleva textos leídos ni traducidos, direcciones web, nombres de perfiles ni rutas personales: se muestra
entero antes de copiarlo y nunca se envía solo."""

from __future__ import annotations

import os
import platform
import re

import globalVars
import gui
import wx
from logHandler import log

from . import configuracion
from .idiomas import nombreIdioma
from .xetranslate import TF_KEEP_TARGET, TF_MIXED, TF_NO_CACHE, XeTranslateError

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


# ---------------------------------------------------------------------- por qué no se ha traducido
def _motivoPrevio(motivo: str) -> str:
	"""Explicación de lo que el complemento decide sin preguntar al motor de traducción."""
	c = configuracion.conf()
	return {
		# Translators: Reasons why the last text was not translated.
		"desactivada": _("La traducción simultánea está desactivada. Se activa con la letra T de la capa de órdenes."),
		"nunca": _("El perfil de esta aplicación dice que no se traduzca nunca."),
		"nuncaSitio": _("El perfil de este sitio web dice que no se traduzca nunca."),
		"nvda": _("Los menús y ventanas de NVDA no se traducen."),
		"protegido": _("Era un campo protegido, como una contraseña: nunca se lee ni se traduce."),
		"lectura": _("Era lectura continua, y la opción «Traducir la lectura continua» está desmarcada."),
		"bloqueada": _("La pantalla estaba bloqueada."),
		"nucleo": _("El núcleo de traducción no está disponible."),
		"sinVoz": _("La voz de NVDA está desactivada y no se ha pedido la traducción en braille."),
		"soloMensajes": _("La opción «Traducir solo los mensajes y notificaciones» está marcada, y ese texto no lo era."),
		"corto": _("Tiene menos letras que el mínimo elegido, que es {n}. Se cambia en las opciones, pestaña Detección y tiempos.").format(
			n=c["longitudMinima"]),
		"vocabulario": _("Es un nombre de control o de estado que NVDA ya dice en su idioma."),
	}.get(motivo, "")


def explicarItem(item: dict, destino: str) -> str:
	"""Explica el resultado de la DLL para un texto: qué se tradujo y qué no, y por qué."""
	detectado = (item.get("detected") or {}).get("lang", "")
	if configuracion.filtrarIdioma(detectado):
		return _("Está en {l}, un idioma que el filtro de idiomas no deja traducir.").format(l=nombreIdioma(detectado))
	partes, vistos = [], set()
	for s in item.get("segments", []):
		motivo, src = s.get("reason", ""), s.get("src", "")
		if s.get("status") == "ok":
			motivo = "ok"
		if (motivo, src) in vistos:
			continue
		vistos.add((motivo, src))
		idioma = nombreIdioma(src) if src else ""
		if motivo == "ok":
			modelos = ", ".join(s.get("route", "").split("|"))
			partes.append(_("Hay una parte en {l} que sí se traduce, con {m}.").format(l=idioma, m=modelos) if len(item["segments"]) > 1
				else _("Sí se traduce: de {o} a {d}, con {m}.").format(o=idioma, d=nombreIdioma(destino), m=modelos))
		elif motivo == "ya_en_destino":
			partes.append(_("Ya está en {l}, el idioma de destino.").format(l=nombreIdioma(destino)))
		elif motivo == "sin_modelo":
			partes.append(_("Está en {o}, y no hay ningún modelo instalado para traducirlo a {d}. Mayús+D en la capa de órdenes "
				"lo descarga, si existe.").format(o=idioma, d=nombreIdioma(destino)))
		elif motivo == "idioma_indeterminado":
			partes.append(_("No se ha podido saber con seguridad en qué idioma está. Puede elegir un idioma de origen fijo, o uno que "
				"suponer, en las opciones, pestaña General."))
		elif motivo == "no_traducible":
			partes.append(_("Solo tiene números, símbolos, direcciones o nombres que no se traducen."))
		elif motivo:
			partes.append(_("El modelo no ha dado una traducción válida ({m}).").format(m=motivo))
	return " ".join(partes) or _("No tiene nada que traducir.")


def explicarUltimo(plugin) -> None:
	"""Dice qué pasó con el último texto que dijo NVDA o que se pidió traducir."""
	decir = plugin.interceptor.anunciar
	voz = plugin.interceptor.ultimaVoz
	if voz is None:
		decir(_("NVDA todavía no ha dicho nada que se pueda traducir."))
		return
	previo = _motivoPrevio(voz.motivo)
	if previo or voz.contexto is None:
		decir(previo or _("Ese texto no se ha traducido."))
		return
	if not plugin.nucleo.xt:
		decir(plugin.nucleo.error or _motivoPrevio("nucleo"))
		return
	ctx = voz.contexto
	if plugin.interceptor.correcciones.buscar(ctx.app, ctx.origen, ctx.destino, voz.texto) is not None:
		decir(_("Tiene una traducción corregida por usted, y es la que se usa."))
		return
	c = configuracion.conf()
	banderas = TF_NO_CACHE | (TF_KEEP_TARGET if c["conservarDestino"] else 0) | (TF_MIXED if c["mezclaIdiomas"] else 0)
	try:
		# Un texto largo se explica con su principio: basta para el idioma y el modelo.
		plugin.nucleo.usarGlosarioDe(ctx.app)
		trabajo = plugin.nucleo.xt.translate_async([voz.texto[:1500]], ctx.origen, ctx.destino, banderas, 0, -1)
	except XeTranslateError as e:
		decir(str(e))
		return

	def comprobar(quedan: int) -> None:
		texto = ""
		try:
			estado = trabajo.poll()
			if estado < 2 and quedan:
				wx.CallLater(50, comprobar, quedan - 1)
				return
			if estado == 2:
				texto = explicarItem(trabajo.result()["items"][0], ctx.destino)
		except XeTranslateError as e:
			texto = str(e)
		except Exception:
			log.error("XeTranslate: error al explicar una traducción", exc_info=True)
		trabajo.cancel()
		trabajo.release()
		if voz.motivo == "plazo":
			plazo = _("La traducción falló o tardó más del tiempo máximo, y se dijo el original.")
			texto = f"{plazo} {texto}".strip()
		decir(texto or _("No se ha podido averiguar."))

	wx.CallLater(20, comprobar, 400)


# ---------------------------------------------------------------------- informe
# Opciones con carpetas, nombres o listas personales: solo se dice si están puestas.
RESERVADAS = {"archivoCarpeta", "carpetaOrigen", "carpetaDestino", "perfiles"}


def _sinDatosPersonales(texto: str) -> str:
	"""Quita la carpeta y el nombre del usuario, las direcciones web y los correos."""
	casa = os.path.expanduser("~")
	for ruta in (globalVars.appArgs.configPath, casa):
		if ruta and len(ruta) > 3:
			for forma in (ruta, ruta.replace("\\", "/"), ruta.replace("\\", "\\\\")):
				texto = re.sub(re.escape(forma), lambda m: "<carpeta>", texto, flags=re.IGNORECASE)
	texto = re.sub(r"(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\r\n\"']+", lambda m: m.group(1) + "<usuario>", texto)
	texto = re.sub(r"(?i)\b(?:https?|file)://\S+", "<dirección>", texto)
	# Los identificadores de modelo («firefox:en-es@3.0-tiny») también llevan arroba, pero les sigue una versión.
	return re.sub(r"(?<![\w.+:-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b", "<correo>", texto)


_CABECERA = re.compile(r"^(DEBUGWARNING|DEBUG|INFO|IO|WARNING|ERROR|CRITICAL) - (.*)$")


def erroresRegistro(lineas, maximo: int = 8) -> list:
	"""Últimos avisos y errores de XeTranslate en el registro de NVDA. Las entradas de voz y de teclas (IO) nunca se miran."""
	entradas, actual = [], None
	for linea in lineas:
		linea = linea.rstrip("\r\n")
		m = _CABECERA.match(linea)
		if m:
			actual = [linea] if m.group(1) in ("WARNING", "ERROR", "CRITICAL") else None
			if actual:
				entradas.append(actual)
		elif actual is not None and len(actual) < 30:
			actual.append(linea[:300])
	propias = [e for e in entradas if any("xetranslate" in x.lower() for x in e)]
	return ["\n".join(e).strip() for e in propias[-maximo:]]


def _seguro(funcion, porDefecto="?"):
	try:
		return funcion()
	except Exception:
		log.debugWarning("XeTranslate: dato no disponible para el informe", exc_info=True)
		return porDefecto


def _versionNVDA() -> str:
	import buildVersion
	return buildVersion.version


def _versionWindows() -> str:
	import winVersion
	return str(winVersion.getWinVer())


def _sintetizador() -> str:
	import synthDriverHandler
	return synthDriverHandler.getSynth().name


def _lineaBraille() -> str:
	import braille
	return braille.handler.display.name


def _versionComplemento() -> str:
	import addonHandler
	return addonHandler.getCodeAddon().manifest["version"]


def _registroNVDA() -> list:
	ruta = globalVars.appArgs.logFileName
	if not ruta or not os.path.isfile(ruta):
		return []
	with open(ruta, "r", encoding="utf-8", errors="replace") as f:
		return erroresRegistro(f)


def _opcionesCambiadas() -> list:
	c = configuracion.conf()
	lineas = []
	for clave, spec in configuracion.ESPECIFICACION.items():
		valor = c[clave]
		defecto = spec.rsplit("default=", 1)[1][:-1].split(", min=")[0].strip("'")
		if str(valor) == defecto:
			continue
		if clave == "perfiles":
			p = configuracion.perfiles()
			sitios = sum(1 for k in p if configuracion.esSitio(k))
			valor = _("{a} de aplicaciones, {s} de sitios web").format(a=len(p) - sitios, s=sitios)
		elif clave in RESERVADAS:
			valor = _("(elegida)")
		lineas.append(f"  {clave}: {valor}")
	return lineas


def informe(plugin) -> str:
	"""Informe de texto con versiones, equipo, modelos, opciones cambiadas y últimos errores."""
	xt = plugin.nucleo.xt
	cap = _seguro(xt.capabilities, {}) if xt else {}
	cpu = cap.get("cpu", {})
	extensiones = " ".join(k for k in ("sse4_1", "avx", "avx2", "avx_vnni", "avx512f", "avx512_vnni") if cpu.get(k))
	modelos = _seguro(lambda: xt.installed().get("models", []), []) if xt else []
	detector = cap.get("detector", {})
	aviso = plugin.interceptor.ultimoAviso
	lineas = [
		_("Informe de XeTranslate"), "",
		"XeTranslate: " + str(_seguro(_versionComplemento)),
		"XeTranslate.dll: " + (_seguro(xt.version) if xt else plugin.nucleo.error or "-"),
		"NVDA: " + _seguro(_versionNVDA) + ", Python " + platform.python_version(),
		"Windows: " + _seguro(_versionWindows),
		_("Procesador: {n}, {h} hilos ({e})").format(n=cpu.get("brand", "?"), h=cpu.get("logical_processors", "?"), e=extensiones),
		_("Memoria: {t} MB, libres {l} MB").format(t=cap.get("memory_total_mb", "?"), l=cap.get("memory_available_mb", "?")),
		_("Sintetizador: {s}. Línea braille: {b}").format(s=_seguro(_sintetizador), b=_seguro(_lineaBraille)),
		_("Idioma de NVDA: {l}").format(l=configuracion.idiomaNVDA()),
		_("Traducción simultánea: {e}").format(e=_("activada") if plugin.activo else _("desactivada")),
		_("Detector preciso: {e}").format(e=_("sí") if detector.get("eld_loaded") else _("no")), "",
		_("Modelos instalados: {n}").format(n=len(modelos)),
	]
	lineas += [f"  {m.get('id', '?')}" for m in modelos]
	opciones = _seguro(_opcionesCambiadas, [])
	lineas += ["", _("Opciones distintas de las de fábrica: {n}").format(n=len(opciones))] + opciones
	if aviso:
		lineas += ["", _("Último aviso: {a}").format(a=aviso)]
	errores = _seguro(_registroNVDA, [])
	lineas += ["", _("Avisos y errores en el registro de NVDA: {n}").format(n=len(errores))] + errores
	return _sinDatosPersonales("\n".join(lineas))


def mostrarInforme(plugin) -> None:
	from .gui_gestor import DialogoTexto
	texto = informe(plugin)
	plugin.ventanaAbierta += 1
	try:
		d = DialogoTexto(gui.mainFrame, _("XeTranslate: informe para pedir ayuda"), texto, copiar=True)
		d.ShowModal()
		d.Destroy()
	finally:
		plugin.ventanaAbierta -= 1
