# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Órdenes de la versión 1.1.3.

- Traducir a petición lo último que dijo NVDA, el objeto del navegador y la palabra, línea o párrafo de revisión.
- Traducción en los dos sentidos: lo que ya está en su idioma se traduce al segundo idioma.
- Sustituir el texto seleccionado por su traducción en un campo de edición.
- Pares de idiomas favoritos y repaso de las últimas traducciones con las cifras.
"""

from __future__ import annotations

import time

import api
import controlTypes
import core
import textInfos
import winUser
from logHandler import log

from . import configuracion, sonidos
from .idioma_ui import iniciar as iniciarTraduccion
from .idiomas import nombreIdioma

iniciarTraduccion()

LARGO = 1500  # a partir de aquí la traducción cuenta como acción larga (una a la vez)


# ---------------------------------------------------------------------- utilidades
def avisarInicio(plugin, mensaje: str) -> None:
	"""«Traduciendo...» según la opción: con voz, con un sonido o en silencio."""
	modo = configuracion.conf()["avisoInicio"]
	if modo == "voz":
		plugin.interceptor.anunciar(mensaje)
	elif modo == "sonido":
		sonidos.reproducir("traduciendo", forzar=True)


def _base(codigo: str) -> str:
	return (codigo or "").split("-")[0].lower()


def idiomasPara(plugin, texto: str, forzar: bool = False) -> tuple:
	"""(origen, destino) para un texto pedido. En los dos sentidos (opción, o forzar), si el texto ya está en el
	idioma de destino se traduce al segundo idioma."""
	c = configuracion.conf()
	origen, destino = c["origen"] or "auto", configuracion.destino()
	if not (forzar or c["dosSentidos"]) or not plugin.nucleo.xt:
		return origen, destino
	segundo = configuracion.segundoIdioma()
	if not segundo:
		return origen, destino
	try:
		# Con el origen automático no se limita la detección: un texto en un tercer idioma parecería del destino.
		candidatos = None if origen == "auto" else sorted({_base(origen), _base(destino), _base(segundo)})
		d = plugin.nucleo.xt.detect(texto, candidates=candidatos)
	except Exception:
		log.debugWarning("XeTranslate: no se pudo detectar el idioma", exc_info=True)
		return origen, destino
	if d.get("lang") and _base(d["lang"]) == _base(destino):
		return destino, segundo
	return origen, destino


def avisoDosSentidos(plugin, destino: str, siempre: bool = False) -> str:
	"""Consejo de activar los dos sentidos si el último texto pedido ya estaba entero en el idioma de destino.

	Vacío si no procede. Al hablar se da una vez por sesión; siempre=True (texto de un diálogo) no la gasta."""
	item = plugin.interceptor.ultimoItem
	if configuracion.conf()["dosSentidos"] or not item or item.get("status") != "kept":
		return ""
	motivos = {s.get("reason") for s in item.get("segments", [])}
	if "ya_en_destino" not in motivos or motivos - {"ya_en_destino", "no_traducible"}:
		return ""
	segundo = configuracion.segundoIdioma()
	if not segundo or (plugin.consejoSentidos and not siempre):
		return ""
	if not siempre:
		plugin.consejoSentidos = True
	# Translators: Hint when a text the user asked to translate is already in the target language {a}; {b} is the second language.
	return _("El texto ya está en {a}. Para que estos textos se traduzcan a {b}, active la traducción en los dos sentidos: "
		"Mayús+I en la capa de órdenes, o en las opciones de XeTranslate, pestaña General.").format(
		a=nombreIdioma(destino), b=nombreIdioma(segundo))


def _hayNucleo(plugin) -> bool:
	if plugin.nucleo.xt:
		return True
	plugin.interceptor.anunciar(plugin.nucleo.error or _("El núcleo de traducción no está disponible."))
	return False


def traducirPedido(plugin, texto: str, nombre: str) -> None:
	"""Traduce un texto a petición y lo dice. Funciona aunque la traducción simultánea esté desactivada."""
	texto = texto.strip()
	if not texto or not _hayNucleo(plugin):
		return
	origen, destino = idiomasPara(plugin, texto)

	def terminado(resultado, error):
		if not resultado:
			plugin.interceptor.anunciar(error or _("No se pudo traducir."))
			return
		plugin.interceptor.ultimoOriginal = texto
		plugin.interceptor.ultimaTraduccion = resultado
		plugin.interceptor.decirTraduccion(resultado, destino)
		aviso = error or avisoDosSentidos(plugin, destino)
		if aviso:
			plugin.interceptor.anunciar(aviso)

	if len(texto) > LARGO:
		if plugin.traducirTextoProtegido(nombre, texto, origen, destino, terminado):
			# Translators: Announced while translating a text on demand.
			avisarInicio(plugin, _("Traduciendo..."))
	else:
		plugin.interceptor.traducirTextoAsync(texto, origen, destino, terminado)


# ---------------------------------------------------------------------- lo último que dijo NVDA
def ultimoHablado(plugin) -> None:
	texto = plugin.interceptor.ultimoDicho
	if not texto:
		# Translators: Announced when NVDA has not said anything that can be translated.
		plugin.interceptor.anunciar(_("NVDA todavía no ha dicho nada que se pueda traducir."))
		return
	traducirPedido(plugin, texto, _("traducción de lo último que dijo NVDA"))


# ---------------------------------------------------------------------- objeto y unidades de revisión
def textoDeObjeto(obj, limite: int = 4000) -> str:
	"""Texto de un objeto: nombre, valor y descripción o, si no tiene, su contenido."""
	if obj is None or controlTypes.State.PROTECTED in obj.states:
		return ""
	partes = []
	for campo in ("name", "value", "description"):
		try:
			v = getattr(obj, campo, None)
		except Exception:
			v = None
		if isinstance(v, str) and v.strip() and v.strip() not in partes:
			partes.append(v.strip())
	if partes:
		return "\n".join(partes)[:limite]
	return contenidoDeObjeto(obj, limite)


def contenidoDeObjeto(obj, limite: int = 4000) -> str:
	"""Texto que contiene un objeto: el de la página si está en modo exploración, el suyo o el de sus hijos."""
	arbol = getattr(obj, "treeInterceptor", None)
	if arbol:
		try:
			t = arbol.makeTextInfo(obj).text
			if t and t.strip():
				return t.strip()[-limite:]
		except Exception:
			pass  # el objeto no está en el documento
	try:
		t = obj.makeTextInfo(textInfos.POSITION_ALL).text
		if t and t.strip():
			return t.strip()[-limite:]
	except Exception:
		pass
	partes: list = []
	pendientes = [(obj, 0)]
	vistos = 0
	while pendientes and vistos < 200:
		o, nivel = pendientes.pop(0)
		vistos += 1
		try:
			nombre = o.name
			hijos = o.children if nivel < 4 else []
		except Exception:
			continue
		if nombre and nombre.strip() and nombre.strip() not in partes:
			partes.append(nombre.strip())
		pendientes[:0] = [(h, nivel + 1) for h in hijos]
	return "\n".join(partes)[-limite:]


def traducirObjeto(plugin) -> None:
	try:
		texto = textoDeObjeto(api.getNavigatorObject())
	except Exception:
		log.debugWarning("XeTranslate: no se pudo leer el objeto del navegador", exc_info=True)
		texto = ""
	if not texto:
		plugin.interceptor.anunciar(_("El objeto del navegador no tiene texto. Puede probar a reconocerlo con OCR."))
		return
	traducirPedido(plugin, texto, _("traducción del objeto del navegador"))


def traducirUnidad(plugin, unidad: str) -> None:
	"""Traduce la palabra, la línea o el párrafo donde está el cursor de revisión."""
	try:
		info = api.getReviewPosition().copy()
		if controlTypes.State.PROTECTED in getattr(info.obj, "states", ()):
			return
		info.expand(unidad)
		texto = info.text
	except Exception:
		log.debugWarning("XeTranslate: no se pudo leer el cursor de revisión", exc_info=True)
		texto = ""
	if not texto or not texto.strip():
		plugin.interceptor.anunciar(_("No hay texto en el cursor de revisión."))
		return
	nombres = {textInfos.UNIT_WORD: _("traducción de la palabra"), textInfos.UNIT_LINE: _("traducción de la línea")}
	traducirPedido(plugin, texto, nombres.get(unidad) or _("traducción del párrafo"))


# ---------------------------------------------------------------------- sustituir la selección
def _seleccion(obj) -> str:
	try:
		return obj.makeTextInfo(textInfos.POSITION_SELECTION).text or ""
	except Exception:
		return ""


def teclasSueltas() -> bool:
	"""Cierto si no hay modificadoras pulsadas: con Mayúsculas pulsada, Control+V sería Control+Mayús+V."""
	return not any(winUser.getAsyncKeyState(vk) & 0x8000 for vk in (winUser.VK_SHIFT, winUser.VK_CONTROL, winUser.VK_MENU,
		winUser.VK_LWIN, winUser.VK_RWIN))


def alSoltarTeclas(funcion, limite: float = 2.0) -> None:
	inicio = time.monotonic()

	def mirar():
		if teclasSueltas() or time.monotonic() - inicio > limite:
			funcion()
		else:
			core.callLater(40, mirar)
	mirar()


def sustituirSeleccion(plugin) -> None:
	"""Cambia el texto seleccionado de un campo de edición por su traducción."""
	from .gui_texto import _esEditable, _pegar
	if not _hayNucleo(plugin):
		return
	foco = api.getFocusObject()
	anunciar = plugin.interceptor.anunciar
	arbol = getattr(foco, "treeInterceptor", None)
	if not _esEditable(foco) or (arbol and not getattr(arbol, "passThrough", True)):
		# Translators: Announced when the "replace selection" command is used outside an edit field.
		anunciar(_("Esta orden sustituye texto en un campo de edición. En una página web, entre antes en el campo (modo foco)."))
		return
	texto = _seleccion(foco)
	if not texto.strip():
		anunciar(_("No hay texto seleccionado."))
		return
	# Quien escribe en su idioma quiere enviarlo en el otro: aquí siempre se traduce en los dos sentidos.
	origen, destino = idiomasPara(plugin, texto, forzar=True)

	def terminado(resultado, error):
		if not resultado:
			anunciar(error or _("No se pudo traducir."))
			return
		izq = texto[: len(texto) - len(texto.lstrip())]
		der = texto[len(texto.rstrip()):]
		final = izq + resultado.strip() + der

		def pegar():
			if api.getFocusObject() != foco or _seleccion(foco) != texto:
				api.copyToClip(final)
				anunciar(_("La selección ha cambiado: no se ha sustituido nada. La traducción está en el portapapeles."))
				return
			_pegar(plugin, final)
			# Translators: Announced after replacing the selected text; followed by the translation.
			anunciar(_("Sustituido"))
			plugin.interceptor.decirTraduccion(resultado, destino)
		plugin.interceptor.ultimoOriginal, plugin.interceptor.ultimaTraduccion = texto, resultado
		alSoltarTeclas(pegar)

	if plugin.traducirTextoProtegido(_("sustitución de la selección"), texto, origen, destino, terminado, conservar=False):
		if len(texto) > 200:
			avisarInicio(plugin, _("Traduciendo..."))


# ---------------------------------------------------------------------- favoritos
def nombrePar(origen: str, destino: str) -> str:
	return _("{o} a {d}").format(o=nombreIdioma(origen), d=nombreIdioma(destino))


def usarFavorito(plugin, numero: int) -> None:
	"""Pone el par de idiomas favorito número 1 a 9."""
	pares = configuracion.favoritos()
	if not 1 <= numero <= len(pares):
		if not pares:
			plugin.interceptor.anunciar(_("No tiene pares de idiomas favoritos. Añádalos en las opciones, pestaña Perfiles y copias."))
		else:
			plugin.interceptor.anunciar(_("No hay ningún favorito con el número {n}.").format(n=numero))
		return
	c = configuracion.conf()
	c["origen"], c["destino"] = pares[numero - 1]
	plugin.alCambiarConfiguracion()
	plugin.interceptor.anunciar(_("Favorito {n}: {par}").format(n=numero, par=nombrePar(*pares[numero - 1])))


def siguienteFavorito(plugin) -> None:
	pares = configuracion.favoritos()
	c = configuracion.conf()
	actual = (c["origen"] or "auto", configuracion.destino())
	usarFavorito(plugin, (pares.index(actual) + 1) % len(pares) + 1 if actual in pares else 1)


# ---------------------------------------------------------------------- repaso de las últimas traducciones
def decirReciente(plugin, numero: int, copiar: bool) -> None:
	"""Dice la traducción número 1 (la última) a 10 del historial; con copiar, la copia al portapapeles."""
	entradas = plugin.interceptor.historial.entradas()
	if not 1 <= numero <= len(entradas):
		plugin.interceptor.anunciar(_("No hay ninguna traducción con el número {n}.").format(n=numero))
		return
	e = entradas[numero - 1]
	if copiar:
		plugin.ignorarPortapapeles()
		if api.copyToClip(e.traduccion):
			plugin.interceptor.anunciar(_("Copiada al portapapeles"))
		return
	plugin.interceptor.anunciar(str(numero))
	plugin.interceptor.decirTraduccion(e.traduccion, e.destino)
