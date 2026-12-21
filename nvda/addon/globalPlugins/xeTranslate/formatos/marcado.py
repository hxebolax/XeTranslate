# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Motor de traducción para XML y HTML que conserva el documento (solo biblioteca estándar).

El texto se divide en piezas (etiquetas y texto) con expresiones regulares, sin reescribir el
documento: lo que no se traduce queda byte a byte igual. Cada «tramo» es el texto de un bloque
(un párrafo, un título, una celda...) aunque esté repartido entre varias etiquetas en línea
(negrita, enlaces, ejecuciones de Word). Se traduce el tramo entero, que da mejores frases que
traducir trozo a trozo, y el resultado va en la primera pieza de texto; las demás se vacían.

Las reglas de cada formato dicen qué etiquetas cortan un tramo, cuáles se saltan, cuáles son
saltos de línea, en qué etiquetas hay texto (Word solo tiene texto en <w:t>) y qué atributos se
traducen (alt y title en HTML).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

# Etiqueta con atributos entre comillas que pueden contener «>».
_ETIQUETA = r"<(?:\"[^\"]*\"|'[^']*'|[^'\">])*>"
_PIEZA = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<![^>]*>|" + _ETIQUETA + r"|[^<]+|<", re.S)
_NOMBRE = re.compile(r"</?\s*([^\s/>]+)")
_ATRIBUTO = r"""(\s{nombre}\s*=\s*)("[^"]*"|'[^']*')"""
_ESPACIOS = re.compile(r"\s+")

VACIOS_HTML = frozenset("area base br col embed hr img input link meta param source track wbr".split())
EN_LINEA_HTML = frozenset(
	"a abbr acronym b bdi bdo big cite code data del dfn em font i ins kbd label mark q rp rt ruby s samp small "
	"span strike strong sub sup time tt u var".split())
# El código en línea (code, kbd) se traduce con su párrafo; los bloques de código (pre) se respetan.
SALTAR_HTML = frozenset("script style noscript svg math template pre".split())
CRUDOS_HTML = frozenset(("script", "style"))


def hayLetras(texto: str) -> bool:
	return any(c.isalpha() for c in texto)


def escaparXml(texto: str, comillas: bool = False) -> str:
	texto = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
	return texto.replace('"', "&quot;") if comillas else texto


@dataclass
class Reglas:
	html: bool = False                       # nombres sin distinguir mayúsculas, etiquetas vacías y elementos crudos
	enLinea: frozenset | None = None         # si se da, solo estas etiquetas NO cortan el tramo
	bloques: frozenset | None = None         # si se da, solo estas etiquetas cortan el tramo
	textoEn: frozenset | None = None         # si se da, solo hay texto dentro de estas etiquetas
	saltar: frozenset = frozenset()          # su contenido no se traduce
	rupturas: frozenset = frozenset()        # etiquetas vacías que cortan el tramo (saltos de línea, tabuladores)
	espaciadores: frozenset = frozenset()    # etiquetas que valen un espacio y se quitan al traducir (text:s)
	atributos: frozenset = frozenset()       # atributos que se traducen
	saltarSi: dict = field(default_factory=dict)  # atributo -> valor que hace saltar el elemento

	def corta(self, nombre: str) -> bool:
		if self.bloques is not None:
			return nombre in self.bloques
		if self.enLinea is not None:
			return nombre not in self.enLinea
		return True


@dataclass
class _Tramo:
	piezas: list               # índices de piezas de texto (y espaciadores) del tramo
	texto: str = ""


class DocumentoMarcado:
	"""Un documento XML o HTML ya dividido en piezas, con sus segmentos traducibles."""

	def __init__(self, contenido: str, reglas: Reglas):
		self.reglas = reglas
		self.piezas = self._dividir(contenido)
		self.tramos: list = []
		self.atributos: list = []  # (índice de pieza, inicio, fin, texto)
		self._analizar()

	# ------------------------------------------------------------ análisis
	def _dividir(self, contenido: str) -> list:
		if not self.reglas.html:
			return _PIEZA.findall(contenido)
		# En HTML el contenido de script y style puede contener «<»: se guarda entero.
		piezas = []
		pos = 0
		patron = re.compile(r"<(script|style)\b", re.I)
		while True:
			m = patron.search(contenido, pos)
			fin = m.start() if m else len(contenido)
			piezas.extend(_PIEZA.findall(contenido, pos, fin))
			if not m:
				return piezas
			cierre = re.compile(r"</%s\s*>" % m.group(1), re.I).search(contenido, m.end())
			apertura = re.compile(_ETIQUETA).match(contenido, m.start())
			if not apertura:
				piezas.append(contenido[m.start():m.end()])
				pos = m.end()
				continue
			piezas.append(apertura.group(0))
			finCrudo = cierre.start() if cierre else len(contenido)
			if finCrudo > apertura.end():
				piezas.append(("crudo", contenido[apertura.end():finCrudo]))
			pos = finCrudo

	def _nombre(self, pieza: str) -> str:
		m = _NOMBRE.match(pieza)
		if not m:
			return ""
		return m.group(1).lower() if self.reglas.html else m.group(1)

	def _saltaPorAtributo(self, pieza: str) -> bool:
		for atr, valor in self.reglas.saltarSi.items():
			if re.search(r"\s%s\s*=\s*[\"']%s[\"']" % (re.escape(atr), re.escape(valor)), pieza):
				return True
		return False

	def _analizar(self) -> None:
		r = self.reglas
		pila = []        # (nombre, saltaba, textoEn)
		saltando = 0
		dentroTexto = 0
		actual: list = []

		def cerrarTramo():
			nonlocal actual
			if actual:
				self._nuevoTramo(actual)
			actual = []

		for i, p in enumerate(self.piezas):
			if isinstance(p, tuple):
				continue  # contenido crudo de script o style
			if not p.startswith("<") or p == "<":
				if saltando == 0 and (r.textoEn is None or dentroTexto > 0):
					actual.append(i)
				continue
			if p.startswith("<!") or p.startswith("<?"):
				continue
			nombre = self._nombre(p)
			if not nombre:
				continue
			if p.startswith("</"):
				if not any(e[0] == nombre for e in pila):
					continue  # cierre sin apertura (HTML descuidado)
				while pila:
					n, salta, texto = pila.pop()
					saltando -= salta
					dentroTexto -= texto
					if r.corta(n) and saltando == 0:
						cerrarTramo()
					if n == nombre:
						break
				continue
			vacio = p.endswith("/>") or (r.html and nombre in VACIOS_HTML)
			if saltando == 0 and r.atributos:
				self._buscarAtributos(i, p)
			if vacio:
				if saltando:
					continue
				if nombre in r.espaciadores:
					actual.append(i)
				elif nombre in r.rupturas or r.corta(nombre):
					cerrarTramo()
				continue
			salta = 1 if (nombre in r.saltar or (r.saltarSi and self._saltaPorAtributo(p))) else 0
			texto = 1 if (r.textoEn is not None and nombre in r.textoEn) else 0
			if saltando == 0 and (salta or r.corta(nombre)):
				cerrarTramo()
			pila.append((nombre, salta, texto))
			saltando += salta
			dentroTexto += texto
		cerrarTramo()

	def _textoPieza(self, i: int) -> str:
		p = self.piezas[i]
		if p.startswith("<") and p != "<":
			return " "  # espaciador
		return html.unescape(p)

	def _nuevoTramo(self, indices: list) -> None:
		texto = _ESPACIOS.sub(" ", "".join(self._textoPieza(i) for i in indices)).strip()
		if hayLetras(texto):
			self.tramos.append(_Tramo(list(indices), texto))

	def _buscarAtributos(self, i: int, pieza: str) -> None:
		for atr in self.reglas.atributos:
			for m in re.finditer(_ATRIBUTO.format(nombre=re.escape(atr)), pieza, re.I if self.reglas.html else 0):
				valor = html.unescape(m.group(2)[1:-1]).strip()
				if hayLetras(valor):
					self.atributos.append((i, m.start(2) + 1, m.end(2) - 1, valor))

	# ------------------------------------------------------------ segmentos y reconstrucción
	def segmentos(self) -> list:
		return [t.texto for t in self.tramos] + [a[3] for a in self.atributos]

	def reconstruir(self, traducciones: list) -> str:
		piezas = list(self.piezas)
		n = len(self.tramos)
		for tramo, trad in zip(self.tramos, traducciones[:n]):
			self._ponerTramo(piezas, tramo, trad)
		# Atributos: de atrás hacia delante dentro de cada pieza para no mover las posiciones.
		cambios = sorted(zip(self.atributos, traducciones[n:]), key=lambda x: (x[0][0], -x[0][1]))
		for (i, ini, fin, _orig), trad in cambios:
			piezas[i] = piezas[i][:ini] + escaparXml(trad, comillas=True) + piezas[i][fin:]
		return "".join(p[1] if isinstance(p, tuple) else p for p in piezas)

	def _ponerTramo(self, piezas: list, tramo: _Tramo, trad: str) -> None:
		textos = [i for i in tramo.piezas if not (self.piezas[i].startswith("<") and self.piezas[i] != "<")]
		conTexto = [i for i in textos if self.piezas[i].strip()]
		if not conTexto:
			return
		primera, ultima = conTexto[0], conTexto[-1]
		orig1 = self.piezas[primera]
		delante = orig1[:len(orig1) - len(orig1.lstrip())]
		origN = self.piezas[ultima]
		detras = origN[len(origN.rstrip()):]
		for i in tramo.piezas:
			piezas[i] = ""  # las demás piezas y los espaciadores: la traducción ya trae sus espacios
		piezas[primera] = delante + escaparXml(trad) + (detras if primera == ultima else "")
		if primera != ultima:
			piezas[ultima] = detras


def fijarIdiomaHtml(contenido: str, idioma: str) -> str:
	"""Cambia lang y xml:lang de la etiqueta <html> al idioma de destino."""
	m = re.search(r"<html\b[^>]*>", contenido, re.I)
	if not m:
		return contenido
	etiqueta = m.group(0)
	nueva = etiqueta
	for atr in ("xml:lang", "lang"):
		patron = re.compile(r"(\s%s\s*=\s*)(\"[^\"]*\"|'[^']*')" % re.escape(atr), re.I)
		if patron.search(nueva):
			nueva = patron.sub(lambda x: x.group(1) + '"%s"' % idioma, nueva, count=1)
	return contenido[:m.start()] + nueva + contenido[m.end():]
