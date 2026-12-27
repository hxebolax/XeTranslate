# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Funciones de la versión 1.1 que usan las órdenes del complemento.

- Modo bilingüe, copiar la última traducción, historial.
- Alternativas de traducción y «volver a traducir con más calidad».
- OCR + traducción del objeto del navegador, la ventana o la pantalla, y modo juego.
- Diccionario sin conexión (FreeDict) para la palabra seleccionada o bajo el cursor de revisión.
- Traducción de la página completa en modo exploración, conservando encabezados y listas.

Todas las traducciones largas pasan por las acciones protegidas del complemento (una a la vez),
para que la traducción simultánea de la voz siempre tenga un hilo libre.
"""

from __future__ import annotations

import html
import threading

import api
import controlTypes
import textInfos
import ui
import wx
from logHandler import log

from . import configuracion, ordenes, sonidos
from .idiomas import iso3, nombreIdioma

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


# ---------------------------------------------------------------------- utilidades
def idiomasActuales(plugin) -> tuple:
	c = configuracion.conf()
	return c["origen"] or "auto", configuracion.destino()


def ultimaEntrada(plugin) -> tuple:
	"""(original, origen, destino) de la última traducción, simultánea o pedida."""
	entradas = plugin.interceptor.historial.entradas()
	if entradas:
		e = entradas[0]
		return e.original, e.origen, e.destino
	origen, destino = idiomasActuales(plugin)
	return plugin.interceptor.ultimoOriginal, origen, destino


def _recordar(plugin, original: str, traduccion: str) -> None:
	"""Deja el último texto disponible para repetir, copiar, alternativas, etc."""
	plugin.interceptor.ultimoOriginal = original
	if traduccion:
		plugin.interceptor.ultimaTraduccion = traduccion


# ---------------------------------------------------------------------- pequeñas órdenes
def alternarBilingue(plugin) -> None:
	c = configuracion.conf()
	c["modoBilingue"] = not c["modoBilingue"]
	plugin.interceptor.limpiarCache()
	# Translators: Announced when the bilingual mode is turned on or off.
	plugin.interceptor.anunciar(_("Modo bilingüe activado: original y traducción") if c["modoBilingue"] else _("Modo bilingüe desactivado"))


def copiarUltima(plugin) -> None:
	texto = plugin.interceptor.ultimaTraduccion
	if not texto:
		plugin.interceptor.anunciar(_("Todavía no hay ninguna traducción."))
		return
	plugin.ignorarPortapapeles()
	if api.copyToClip(texto):
		# Translators: Announced after copying the last translation.
		plugin.interceptor.anunciar(_("Última traducción copiada al portapapeles"))
	else:
		plugin.interceptor.anunciar(_("No se pudo copiar al portapapeles."))


# ---------------------------------------------------------------------- alternativas y calidad
def alternativas(plugin, soloLaMejor: bool) -> None:
	"""Pide varias traducciones del último texto. soloLaMejor: «volver a traducir con más calidad»."""
	xt = plugin.nucleo.xt
	original, origen, destino = ultimaEntrada(plugin)
	if not xt or not original:
		plugin.interceptor.anunciar(_("Todavía no hay ningún texto traducido."))
		return
	if len(original) > 1800:
		plugin.interceptor.anunciar(_("El último texto es demasiado largo para buscar alternativas."))
		return
	nombre = _("traducción con más calidad") if soloLaMejor else _("alternativas de traducción")
	if not plugin.empezarAccion(nombre):
		return
	n = int(configuracion.conf()["alternativas"])
	clave = ("alternativas", id(original))
	plugin.aviso.empezar(clave)

	def trabajo():
		try:
			r = xt.translate_alternatives(original, origen, destino, n)
			lista, error = r.get("alternatives", []), ""
		except Exception as e:
			lista, error = [], str(e)
		wx.CallAfter(terminado, lista, error)

	def terminado(lista, error):
		plugin.terminarAccion()
		plugin.aviso.terminar(clave, error=not lista)
		if not lista:
			plugin.interceptor.anunciar(error or _("No se encontraron alternativas."))
			return
		if soloLaMejor:
			mejor = lista[0]["text"]
			_recordar(plugin, original, mejor)
			plugin.interceptor.historial.anadir(_("más calidad"), origen, destino, original, mejor)
			plugin.interceptor.decirTraduccion(mejor, destino)
			return
		from .gui_extras import DialogoAlternativas
		DialogoAlternativas.mostrar(plugin, original, lista)

	threading.Thread(target=trabajo, name="XeTranslate-alternativas", daemon=True).start()
	ordenes.avisarInicio(plugin, _("Buscando alternativas...") if not soloLaMejor else _("Traduciendo con más calidad..."))


# ---------------------------------------------------------------------- OCR
def ocr(plugin, zona: str) -> None:
	"""Reconoce el texto de una zona («navegador», «ventana», «pantalla») y lo traduce."""
	from . import ocr as modOcr
	if not modOcr.disponible():
		plugin.interceptor.anunciar(_("El reconocimiento de texto de Windows no está disponible en este equipo."))
		return
	origen, destino = idiomasActuales(plugin)
	funciones = {"navegador": modOcr.zonaNavegador, "ventana": modOcr.zonaVentana, "pantalla": modOcr.zonaPantalla}
	if plugin.accionLarga or plugin.archivoEnCurso():
		plugin.empezarAccion("")  # dice qué acción está en curso
		return
	try:
		zonaPx = funciones[zona]()
		sonidos.reproducir("captura")
		modOcr.reconocerZona(*zonaPx, origen, lambda texto, error: _traducirOcr(plugin, texto, error, origen, destino))
	except modOcr.ErrorOcr as e:
		plugin.interceptor.anunciar(str(e))


def _traducirOcr(plugin, texto: str, error: str, origen: str, destino: str) -> None:
	if error or not texto.strip():
		plugin.interceptor.anunciar(error or _("No se ha encontrado texto."))
		return
	if configuracion.conf()["dosSentidos"]:
		# El idioma solo se sabe ahora que hay texto: si ya está en el de destino, se traduce al segundo.
		o2, d2 = ordenes.idiomasPara(plugin, texto)
		if d2 != configuracion.destino():
			origen, destino = o2, d2

	def terminado(resultado, err):
		if not resultado:
			plugin.interceptor.anunciar(err or _("No se pudo traducir."))
			return
		_recordar(plugin, texto, resultado)
		if configuracion.conf()["dialogoSeleccion"]:
			from .gui_texto import DialogoResultado
			DialogoResultado.mostrar(plugin, texto, resultado, origen, destino, _("XeTranslate: traducción del texto reconocido"), err)
			return
		plugin.interceptor.decirTraduccion(resultado, destino)
		aviso = ordenes.avisoDosSentidos(plugin, destino)
		if aviso:
			plugin.interceptor.anunciar(aviso)

	if plugin.traducirTextoProtegido(_("traducción del texto reconocido"), texto, origen, destino, terminado):
		ordenes.avisarInicio(plugin, _("Traduciendo el texto reconocido..."))


def alternarModoJuego(plugin) -> None:
	from . import ocr as modOcr
	juego = getattr(plugin, "modoJuego", None)
	if juego and juego.activo:
		juego.detener()
		plugin.modoJuego = None
		# Translators: Announced when the game mode (repeated OCR) is turned off.
		plugin.interceptor.anunciar(_("Modo juego desactivado"))
		return
	if not modOcr.disponible():
		plugin.interceptor.anunciar(_("El reconocimiento de texto de Windows no está disponible en este equipo."))
		return
	try:
		zona = modOcr.zonaVentana()
	except modOcr.ErrorOcr as e:
		plugin.interceptor.anunciar(str(e))
		return
	origen, destino = idiomasActuales(plugin)

	def alTextoNuevo(texto):
		def terminado(resultado, err):
			if resultado and plugin.modoJuego is juego:
				_recordar(plugin, texto, resultado)
				plugin.interceptor.decirTraduccion(resultado, destino)
		plugin.interceptor.traducirTextoAsync(texto, origen, destino, terminado, conservar=True, aviso=False)

	juego = modOcr.ModoJuego(zona, origen, alTextoNuevo, int(configuracion.conf()["intervaloJuego"]))
	plugin.modoJuego = juego
	# Translators: Announced when the game mode is turned on.
	plugin.interceptor.anunciar(_("Modo juego activado: se traducirá el texto nuevo que aparezca en esta ventana"))
	juego.iniciar()


# ---------------------------------------------------------------------- diccionario
def palabraActual() -> str:
	"""La selección si la hay; si no, la palabra bajo el cursor de revisión."""
	try:
		obj = api.getFocusObject()
		tree = getattr(obj, "treeInterceptor", None)
		if tree and not getattr(tree, "passThrough", True):
			obj = tree
		texto = obj.makeTextInfo(textInfos.POSITION_SELECTION).text
		if texto and texto.strip():
			return texto.strip()
	except Exception:
		pass
	try:
		info = api.getReviewPosition().copy()
		info.expand(textInfos.UNIT_WORD)
		return info.text.strip()
	except Exception:
		return ""


def buscarPalabra(plugin) -> None:
	from . import diccionario
	palabra = palabraActual()
	if not palabra:
		plugin.interceptor.anunciar(_("No hay ninguna palabra seleccionada ni bajo el cursor de revisión."))
		return
	if len(palabra.split()) > 4:
		plugin.interceptor.anunciar(_("Seleccione una sola palabra o expresión corta."))
		return
	origen, destino = idiomasActuales(plugin)
	if origen == "auto":
		origen = configuracion.conf()["origenReserva"] or ""
		if plugin.nucleo.xt:
			try:
				d = plugin.nucleo.xt.detect(palabra)
				if d.get("lang") and d.get("confidence", 0) >= 0.5:
					origen = d["lang"]
			except Exception:
				pass
		origen = origen or "en"
	carpeta = configuracion.carpetaDiccionarios()
	o3, d3 = iso3(plugin.nucleo.xt, origen), iso3(plugin.nucleo.xt, destino)
	instalados = diccionario.instalados(carpeta)
	if not any(i.get("origen") == o3 and i.get("destino") == d3 for i in instalados):
		plugin.interceptor.anunciar(_("No hay ningún diccionario de {o} a {d}. Instálelo en Herramientas, XeTranslate, Diccionarios.").format(
			o=nombreIdioma(origen), d=nombreIdioma(destino)))
		return
	try:
		nombre, definiciones = diccionario.buscar(carpeta, palabra, o3, d3)
	except Exception:
		log.error("XeTranslate: error al consultar el diccionario", exc_info=True)
		plugin.interceptor.anunciar(_("No se pudo leer el diccionario."))
		return
	if not definiciones:
		plugin.interceptor.anunciar(_("«{p}» no está en el diccionario.").format(p=palabra))
		return
	cuerpo = "".join("<pre>{}</pre>".format(html.escape(d)) for d in definiciones)
	titulo = _("{p} ({o} a {d})").format(p=palabra, o=nombreIdioma(origen), d=nombreIdioma(destino))
	ui.browseableMessage(f"<h1>{html.escape(palabra)}</h1>{cuerpo}<p>{html.escape(_('Diccionario FreeDict: {n}').format(n=nombre))}</p>",
		titulo, isHtml=True, closeButton=True)


# ---------------------------------------------------------------------- página completa
_ETIQUETAS = {
	controlTypes.Role.HEADING: "h",
	controlTypes.Role.LIST: "ul",
	controlTypes.Role.LISTITEM: "li",
	controlTypes.Role.PARAGRAPH: "p",
	controlTypes.Role.BLOCKQUOTE: "blockquote",
	controlTypes.Role.TABLECELL: "p",
	controlTypes.Role.TABLECOLUMNHEADER: "p",
	controlTypes.Role.TABLEROWHEADER: "p",
}
_MAX_PAGINA = 400_000


def bloquesPagina(info) -> list:
	"""Convierte el texto con campos de NVDA en bloques (etiqueta, texto): h1-h6, li, p, blockquote.

	Los saltos de línea del documento separan párrafos; los encabezados y elementos de lista se
	reconocen por el rol de sus campos de control (igual que la navegación rápida de NVDA)."""
	bloques: list = []
	pila: list = []
	actual: list = []

	def etiqueta() -> str:
		for campo in reversed(pila):
			if campo is None:
				continue
			rol = campo.get("role")
			e = _ETIQUETAS.get(rol)
			if e == "h":
				try:
					nivel = int(campo.get("level") or 2)
				except (TypeError, ValueError):
					nivel = 2
				return f"h{min(6, max(1, nivel))}"
			if e in ("li", "blockquote"):
				return e
		return "p"

	def cerrar():
		texto = " ".join("".join(actual).split())
		if texto:
			bloques.append((etiqueta(), texto))
		actual.clear()

	for x in info.getTextWithFields():
		if isinstance(x, str):
			partes = x.replace("\r", "\n").split("\n")
			for k, parte in enumerate(partes):
				if k:
					cerrar()
				actual.append(parte)
		elif isinstance(x, textInfos.FieldCommand):
			if x.command == "controlStart":
				cerrar()
				pila.append(x.field)
			elif x.command == "controlEnd":
				cerrar()
				if pila:
					pila.pop()
	cerrar()
	return bloques


def htmlPagina(titulo: str, bloques: list, traducciones: list) -> str:
	partes = [f"<h1>{html.escape(titulo)}</h1>"]
	enLista = False
	for (etq, _orig), trad in zip(bloques, traducciones):
		if etq == "li" and not enLista:
			partes.append("<ul>")
			enLista = True
		elif etq != "li" and enLista:
			partes.append("</ul>")
			enLista = False
		partes.append(f"<{etq}>{html.escape(trad)}</{etq}>")
	if enLista:
		partes.append("</ul>")
	return "".join(partes)


def traducirPagina(plugin) -> None:
	try:
		obj = api.getFocusObject()
		tree = getattr(obj, "treeInterceptor", None)
		if not tree:
			plugin.interceptor.anunciar(_("Esta orden traduce páginas en modo exploración (navegadores web, documentos)."))
			return
		info = tree.makeTextInfo(textInfos.POSITION_ALL)
		bloques = bloquesPagina(info)
		titulo = getattr(tree.rootNVDAObject, "name", "") or _("Página")
	except Exception:
		log.error("XeTranslate: no se pudo leer la página", exc_info=True)
		plugin.interceptor.anunciar(_("No se pudo leer la página."))
		return
	if not bloques:
		plugin.interceptor.anunciar(_("La página no tiene texto."))
		return
	total = sum(len(t) for _e, t in bloques)
	if total > _MAX_PAGINA:
		plugin.interceptor.anunciar(_("La página es demasiado grande para traducirla de una vez. Guárdela y use Traducir un archivo."))
		return
	origen, destino = idiomasActuales(plugin)
	if not plugin.empezarAccion(_("traducción de la página")):
		return

	def terminado(traducciones, error):
		plugin.terminarAccion()
		if traducciones is None:
			plugin.interceptor.anunciar(error or _("No se pudo traducir la página."))
			return
		tituloTrad = _("{t} (traducida al {d})").format(t=titulo, d=nombreIdioma(destino))
		ui.browseableMessage(htmlPagina(titulo, bloques, traducciones), tituloTrad, isHtml=True, closeButton=True)

	try:
		plugin.interceptor.traducirListaAsync([t for _e, t in bloques], origen, destino, terminado)
	except Exception:
		plugin.terminarAccion()
		raise
	ordenes.avisarInicio(plugin, _("Traduciendo la página ({n} bloques)...").format(n=len(bloques)))
