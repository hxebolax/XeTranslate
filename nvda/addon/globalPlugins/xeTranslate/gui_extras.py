# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Diálogos de la versión 1.1: historial, alternativas de traducción y diccionarios sin conexión.

Mismas normas que el resto del complemento: etiqueta creada antes de cada control, letras de
acceso únicas en cada diálogo, Ctrl+H con la ayuda del control enfocado, Escape para cerrar y
listas con lectura por columnas (flechas izquierda y derecha).
"""

from __future__ import annotations

import threading
import time

import api
import gui
import wx
from gui import guiHelper
from logHandler import log

from . import configuracion, sonidos
from .controles import ListaAccesible, instalarAyuda, ponerAyuda
from .idiomas import nombreIdioma, tamanoLegible

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


class _DialogoUnico(wx.Dialog):
	"""Diálogo no modal del que solo hay una copia abierta."""

	_instancia = None

	@classmethod
	def mostrar(cls, plugin, *args):
		if cls._instancia:
			try:
				cls._instancia.Destroy()
			except Exception:
				pass
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, plugin, *args)
		cls._instancia = d
		d.Show()
		d.Raise()
		gui.mainFrame.postPopup()

	def _terminar(self, sh, foco):
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, proportion=1, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(caja)
		caja.Fit(self)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)
		instalarAyuda(self)
		self.CentreOnScreen()
		foco.SetFocus()

	def _alCerrar(self, evt):
		type(self)._instancia = None
		self.Destroy()

	def _copiar(self, texto: str) -> None:
		self.plugin.ignorarPortapapeles()
		if texto and api.copyToClip(texto):
			self.plugin.interceptor.anunciar(_("Copiado al portapapeles"))


# ====================================================================== historial
class DialogoHistorial(_DialogoUnico):
	_instancia = None

	def __init__(self, parent, plugin):
		# Translators: Title of the translation history dialog.
		super().__init__(parent, title=_("XeTranslate: historial de traducciones"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self._todas = plugin.interceptor.historial.entradas()
		self._visibles: list = []
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the history dialog.
		self.buscar = sh.addLabeledControl(_("&Buscar en el historial:"), wx.TextCtrl)
		self.lista = sh.addLabeledControl(_("&Traducciones (la más reciente primero):"), ListaAccesible, size=(720, 260))
		for i, (t, a) in enumerate(((_("Traducción"), 260), (_("Original"), 260), (_("Aplicación"), 90), (_("Hora"), 70), (_("Confianza"), 80))):
			self.lista.InsertColumn(i, t, width=a)
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		bCopiar = botones.addButton(self, label=_("&Copiar traducción"))
		bCopiarO = botones.addButton(self, label=_("Copiar &original"))
		bTodo = botones.addButton(self, label=_("Copiar to&do"))
		bVaciar = botones.addButton(self, label=_("&Vaciar historial"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(botones, separated=True)
		A = ponerAyuda
		A(self.buscar, _("Escriba una palabra para ver solo las traducciones que la contienen, en el original o en la traducción."))
		A(self.lista, _("Últimas traducciones, simultáneas y pedidas. Flechas izquierda y derecha leen cada columna. "
			"Intro copia la traducción."))
		A(bCopiar, _("Copia la traducción elegida al portapapeles."))
		A(bCopiarO, _("Copia el texto original elegido al portapapeles."))
		A(bTodo, _("Copia todas las entradas que se ven en la lista, con original y traducción, al portapapeles."))
		A(bVaciar, _("Borra el historial. Solo se guarda en memoria: también se vacía al reiniciar NVDA."))
		A(bCerrar, _("Cierra este diálogo. También con Escape."))
		self.buscar.Bind(wx.EVT_TEXT, lambda e: self._rellenar())
		self.lista.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self._copiarActual(True))
		bCopiar.Bind(wx.EVT_BUTTON, lambda e: self._copiarActual(True))
		bCopiarO.Bind(wx.EVT_BUTTON, lambda e: self._copiarActual(False))
		bTodo.Bind(wx.EVT_BUTTON, self._copiarTodo)
		bVaciar.Bind(wx.EVT_BUTTON, self._vaciar)
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self._rellenar()
		self._terminar(sh, self.lista if self._visibles else self.buscar)

	def _rellenar(self):
		filtro = self.buscar.GetValue().strip().lower()
		self._visibles = [e for e in self._todas if not filtro or filtro in e.original.lower() or filtro in e.traduccion.lower()]
		self.lista.DeleteAllItems()
		for i, e in enumerate(self._visibles):
			self.lista.InsertItem(i, e.traduccion)
			self.lista.SetItem(i, 1, e.original)
			self.lista.SetItem(i, 2, e.app)
			self.lista.SetItem(i, 3, time.strftime("%H:%M:%S", time.localtime(e.hora)))
			self.lista.SetItem(i, 4, _("dudosa") if e.dudosa else _("normal"))
		if self._visibles:
			self.lista.Focus(0)
			self.lista.Select(0)

	def _actual(self):
		i = self.lista.GetFocusedItem()
		return self._visibles[i] if 0 <= i < len(self._visibles) else None

	def _copiarActual(self, traduccion: bool):
		e = self._actual()
		if e:
			self._copiar(e.traduccion if traduccion else e.original)

	def _copiarTodo(self, evt):
		self._copiar("\n\n".join(f"{e.original}\n{e.traduccion}" for e in reversed(self._visibles)))

	def _vaciar(self, evt):
		if gui.messageBox(_("¿Vaciar el historial de traducciones?"), _("Historial"), wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		self.plugin.interceptor.historial.vaciar()
		self._todas = []
		self._rellenar()
		self.buscar.SetFocus()


# ====================================================================== alternativas
class DialogoAlternativas(_DialogoUnico):
	_instancia = None

	def __init__(self, parent, plugin, original: str, alternativas: list):
		# Translators: Title of the alternative translations dialog.
		super().__init__(parent, title=_("XeTranslate: alternativas de traducción"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.alternativas = alternativas
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the alternatives dialog.
		self.original = sh.addLabeledControl(_("Texto &original:"), wx.TextCtrl, value=original,
			style=wx.TE_MULTILINE | wx.TE_READONLY, size=(620, 70))
		self.lista = sh.addLabeledControl(_("&Alternativas (de más a menos probable):"), ListaAccesible, size=(620, 200))
		self.lista.InsertColumn(0, _("Traducción"), width=500)
		self.lista.InsertColumn(1, _("Confianza"), width=100)
		mejor = alternativas[0].get("score", 0) if alternativas else 0
		for i, a in enumerate(alternativas):
			self.lista.InsertItem(i, a.get("text", ""))
			self.lista.SetItem(i, 1, _confianza(a.get("score"), mejor))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		bCopiar = botones.addButton(self, label=_("&Copiar la elegida"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(botones, separated=True)
		ponerAyuda(self.original, _("El texto que se ha vuelto a traducir."))
		ponerAyuda(self.lista, _("Otras traducciones posibles del mismo texto, la más probable primero. Intro copia la elegida."))
		ponerAyuda(bCopiar, _("Copia la alternativa elegida al portapapeles."))
		ponerAyuda(bCerrar, _("Cierra este diálogo. También con Escape."))
		self.lista.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self._copiarElegida())
		bCopiar.Bind(wx.EVT_BUTTON, lambda e: self._copiarElegida())
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		if alternativas:
			self.lista.Focus(0)
			self.lista.Select(0)
		self._terminar(sh, self.lista)

	def _copiarElegida(self):
		i = self.lista.GetFocusedItem()
		if 0 <= i < len(self.alternativas):
			texto = self.alternativas[i].get("text", "")
			self.plugin.interceptor.ultimaTraduccion = texto
			self._copiar(texto)


def _confianza(puntuacion, mejor) -> str:
	"""Confianza relativa a la mejor alternativa, en palabras (la puntuación cruda no dice nada)."""
	if puntuacion is None:
		return ""
	diferencia = float(mejor) - float(puntuacion)
	if diferencia < 0.05:
		return _("la mejor")
	if diferencia < 0.25:
		return _("alta")
	if diferencia < 0.6:
		return _("media")
	return _("baja")


# ====================================================================== diccionarios
class DialogoDiccionarios(_DialogoUnico):
	"""Descarga, lista y elimina diccionarios bilingües de FreeDict."""

	_instancia = None

	def __init__(self, parent, plugin):
		# Translators: Title of the offline dictionaries dialog.
		super().__init__(parent, title=_("XeTranslate: diccionarios sin conexión (FreeDict)"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		from . import diccionario
		self.plugin = plugin
		self.dic = diccionario
		self.carpeta = configuracion.carpetaDiccionarios()
		self._nombres = self._mapaNombres()
		self._catalogo = diccionario.catalogoGuardado(self.carpeta)
		self._visibles: list = []
		self._descargando = None
		self._cancelar = threading.Event()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the dictionaries dialog.
		self.mostrarCual = sh.addLabeledControl(_("&Mostrar:"), wx.Choice,
			choices=[_("Instalados"), _("De mis idiomas (origen o destino configurados)"), _("Todos")])
		self.mostrarCual.SetSelection(1 if self._catalogo else 0)
		self.buscar = sh.addLabeledControl(_("&Buscar idioma:"), wx.TextCtrl)
		self.lista = sh.addLabeledControl(_("&Diccionarios:"), ListaAccesible, size=(680, 240))
		for i, (t, a) in enumerate(((_("Diccionario"), 280), (_("Palabras"), 90), (_("Tamaño"), 90), (_("Estado"), 120))):
			self.lista.InsertColumn(i, t, width=a)
		self.estado = sh.addLabeledControl(_("&Estado:"), wx.TextCtrl, style=wx.TE_READONLY,
			value=_("Los diccionarios de FreeDict tienen licencias libres propias (normalmente GPL); la de cada uno queda en su carpeta."))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		self.bCatalogo = botones.addButton(self, label=_("Actualizar el &catálogo"))
		self.bDescargar = botones.addButton(self, label=_("Desca&rgar"))
		self.bEliminar = botones.addButton(self, label=_("E&liminar"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Cerr&ar"))
		sh.addDialogDismissButtons(botones, separated=True)
		A = ponerAyuda
		A(self.mostrarCual, _("Qué diccionarios ver: solo los instalados, los que traducen desde o hacia sus idiomas configurados, o todos."))
		A(self.buscar, _("Escriba el nombre o el código de un idioma para filtrar la lista."))
		A(self.lista, _("Diccionarios bilingües de FreeDict. Flechas izquierda y derecha leen cada columna. Intro descarga o elimina."))
		A(self.estado, _("Progreso de la descarga o resultado de la última acción."))
		A(self.bCatalogo, _("Descarga de freedict.org la lista actualizada de diccionarios. Necesita la conexión a Internet permitida en las opciones."))
		A(self.bDescargar, _("Descarga el diccionario elegido, comprueba su suma SHA-512 y lo instala. Funciona después sin conexión."))
		A(self.bEliminar, _("Elimina el diccionario elegido del equipo."))
		A(bCerrar, _("Cierra este diálogo. Una descarga en curso se cancela. También con Escape."))
		self.mostrarCual.Bind(wx.EVT_CHOICE, lambda e: self._rellenar())
		self.buscar.Bind(wx.EVT_TEXT, lambda e: self._rellenar())
		self.lista.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self._activar)
		self.lista.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (self._actualizarBotones(), e.Skip()))
		self.bCatalogo.Bind(wx.EVT_BUTTON, self._actualizarCatalogo)
		self.bDescargar.Bind(wx.EVT_BUTTON, self._descargar)
		self.bEliminar.Bind(wx.EVT_BUTTON, self._eliminar)
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self._rellenar()
		self._terminar(sh, self.lista if self._visibles else self.bCatalogo)

	def _alCerrar(self, evt):
		self._cancelar.set()
		super()._alCerrar(evt)

	def _mapaNombres(self) -> dict:
		mapa = {}
		try:
			for i in self.plugin.nucleo.xt.languages():
				if i.get("iso3"):
					mapa[i["iso3"]] = nombreIdioma(i["code"], i.get("name", ""))
		except Exception:
			pass
		return mapa

	def _nombre(self, iso3: str) -> str:
		return self._nombres.get(iso3, iso3)

	def _titulo(self, e: dict) -> str:
		return f"{self._nombre(e['origen'])} → {self._nombre(e['destino'])} ({e['nombre']})"

	def _rellenar(self):
		instalados = {i["nombre"]: i for i in self.dic.instalados(self.carpeta)}
		modo = self.mostrarCual.GetSelection()
		if modo == 0 or not self._catalogo:
			base = list(instalados.values())
		else:
			base = list(self._catalogo)
		if modo == 1:
			from .idiomas import iso3
			c = configuracion.conf()
			mios = {iso3(self.plugin.nucleo.xt, x) for x in (c["origen"], configuracion.destino(), c["origenReserva"], "en") if x and x != "auto"}
			base = [e for e in base if e.get("origen") in mios and e.get("destino") in mios]
		filtro = self.buscar.GetValue().strip().lower()
		if filtro:
			base = [e for e in base if filtro in self._titulo(e).lower()]
		base.sort(key=lambda e: self._titulo(e).lower())
		self._visibles = base
		self._instalados = instalados
		self.lista.DeleteAllItems()
		for i, e in enumerate(base):
			self.lista.InsertItem(i, self._titulo(e))
			self.lista.SetItem(i, 1, str(e.get("palabras") or ""))
			self.lista.SetItem(i, 2, tamanoLegible(int(e.get("tamano") or 0)))
			self.lista.SetItem(i, 3, _("instalado") if e["nombre"] in instalados else _("no instalado"))
		if base:
			self.lista.Focus(0)
			self.lista.Select(0)
		self._actualizarBotones()

	def _actual(self):
		i = self.lista.GetFocusedItem()
		return self._visibles[i] if 0 <= i < len(self._visibles) else None

	def _actualizarBotones(self):
		e = self._actual()
		ocupado = self._descargando is not None
		self.bDescargar.Enable(bool(e) and not ocupado and e["nombre"] not in self._instalados and bool(e.get("url")))
		self.bEliminar.Enable(bool(e) and not ocupado and e["nombre"] in self._instalados)
		self.bCatalogo.Enable(not ocupado)

	def _activar(self, evt):
		e = self._actual()
		if not e:
			return
		if e["nombre"] in self._instalados:
			self._eliminar(evt)
		else:
			self._descargar(evt)

	def _red(self) -> bool:
		if configuracion.conf()["red"]:
			return True
		gui.messageBox(_("La conexión a Internet está desactivada en las opciones de XeTranslate."), _("Diccionarios"), wx.OK | wx.ICON_INFORMATION, self)
		return False

	def _enHilo(self, trabajo, alTerminar):
		def ejecutar():
			try:
				r, error = trabajo(), ""
			except Exception as ex:
				log.debugWarning("XeTranslate: diccionarios", exc_info=True)
				r, error = None, str(ex)
			wx.CallAfter(lambda: self and alTerminar(r, error))
		threading.Thread(target=ejecutar, name="XeTranslate-diccionarios", daemon=True).start()

	def _actualizarCatalogo(self, evt):
		if not self._red():
			return
		self._descargando = "catalogo"
		self._actualizarBotones()
		self.estado.SetValue(_("Descargando el catálogo de FreeDict..."))

		def fin(r, error):
			self._descargando = None
			if r is None:
				self.estado.SetValue(_("No se pudo descargar el catálogo: {e}").format(e=error))
				sonidos.reproducir("error")
			else:
				self._catalogo = r
				self.estado.SetValue(_("Catálogo actualizado: {n} diccionarios.").format(n=len(r)))
				if self.mostrarCual.GetSelection() == 0:
					self.mostrarCual.SetSelection(1)
			self.plugin.interceptor.anunciar(self.estado.GetValue())
			self._rellenar()

		self._enHilo(lambda: self.dic.descargarCatalogo(self.carpeta), fin)

	def _descargar(self, evt):
		e = self._actual()
		if not e or not self._red() or self._descargando:
			return
		self._descargando = e["nombre"]
		self._cancelar.clear()
		self._actualizarBotones()
		titulo = self._titulo(e)
		self.estado.SetValue(_("Descargando {d}...").format(d=titulo))
		hitos = set()

		def progreso(p):
			def mostrar():
				if not self:
					return
				self.estado.SetValue(_("Descargando {d}: {p} %").format(d=titulo, p=p))
				hito = p // 25
				if configuracion.conf()["avisosDescarga"] == "hitos" and 0 < hito < 4 and hito not in hitos:
					hitos.add(hito)
					self.plugin.interceptor.anunciar(_("{p} %").format(p=hito * 25))
			wx.CallAfter(mostrar)

		def fin(r, error):
			self._descargando = None
			if r is None:
				self.estado.SetValue(_("No se pudo instalar {d}: {e}").format(d=titulo, e=error))
				sonidos.reproducir("error")
			else:
				self.estado.SetValue(_("Diccionario instalado: {d}").format(d=titulo))
				sonidos.reproducir("descarga")
			self.plugin.interceptor.anunciar(self.estado.GetValue())
			self._rellenar()

		self._enHilo(lambda: self.dic.instalar(e, self.carpeta, progreso, self._cancelar), fin)

	def _eliminar(self, evt):
		e = self._actual()
		if not e or e["nombre"] not in self._instalados:
			return
		if gui.messageBox(_("¿Eliminar el diccionario {d}?").format(d=self._titulo(e)), _("Diccionarios"),
				wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		self.dic.cerrarTodos()
		try:
			self.dic.eliminar(self.carpeta, e["nombre"])
			self.estado.SetValue(_("Diccionario eliminado: {d}").format(d=self._titulo(e)))
		except OSError as ex:
			self.estado.SetValue(str(ex))
		self._rellenar()
		self.lista.SetFocus()
