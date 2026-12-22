# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Diálogos de favoritos y de traducciones corregidas (versión 1.1.3).

Mismas normas que el resto del complemento: etiqueta creada antes de cada control, letras de acceso
únicas en cada diálogo, Ctrl+H con la ayuda del control enfocado y Escape para cerrar.
"""

from __future__ import annotations

import gui
import wx
from gui import guiHelper

from . import configuracion, memoria
from .controles import ListaAccesible, botonesAceptarCancelar, instalarAyuda, ponerAyuda
from .gui_ajustes import _seleccionar, listaIdiomas
from .gui_extras import _DialogoUnico
from .idioma_ui import iniciar as iniciarTraduccion
from .idiomas import nombreIdioma

iniciarTraduccion()


# ====================================================================== favoritos
class DialogoFavoritos(wx.Dialog):
	"""Hasta nueve pares de idiomas que se ponen con un número."""

	def __init__(self, parent, plugin):
		# Translators: Title of the favourite language pairs dialog.
		super().__init__(parent, title=_("XeTranslate: idiomas favoritos"))
		self.plugin = plugin
		self.pares = configuracion.favoritos()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of the list of favourite language pairs.
		self.lista = sh.addLabeledControl(_("&Favoritos (el número es su posición):"), wx.ListBox, choices=[], size=(420, 180))
		self._codO, nO = listaIdiomas(plugin, incluirAuto=True)
		self.origen = sh.addLabeledControl(_("Idioma de &origen:"), wx.Choice, choices=nO)
		self._codD, nD = listaIdiomas(plugin)
		self.destino = sh.addLabeledControl(_("Idioma de &destino:"), wx.Choice, choices=nD)
		_seleccionar(self.origen, self._codO, configuracion.conf()["origen"] or "auto")
		_seleccionar(self.destino, self._codD, configuracion.destino())
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the favourite language pairs dialog.
		self.bAnadir = botones.addButton(self, label=_("A&ñadir"))
		self.bQuitar = botones.addButton(self, label=_("&Quitar"))
		self.bSubir = botones.addButton(self, label=_("&Subir"))
		self.bBajar = botones.addButton(self, label=_("&Bajar"))
		sh.addItem(botones)
		sh.addDialogDismissButtons(botonesAceptarCancelar(self), separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.lista, _("Pares de idiomas favoritos. En la capa de órdenes pulse 0 y después el número del favorito para "
			"empezar a traducir con ese par."))
		A(self.origen, _("Idioma de origen del favorito que va a añadir. «Automático» detecta el idioma de cada frase."))
		A(self.destino, _("Idioma de destino del favorito que va a añadir."))
		A(self.bAnadir, _("Añade al final de la lista el par elegido. Puede tener hasta nueve."))
		A(self.bQuitar, _("Quita de la lista el favorito elegido."))
		A(self.bSubir, _("Sube el favorito elegido una posición; cambia su número."))
		A(self.bBajar, _("Baja el favorito elegido una posición; cambia su número."))
		self.bAnadir.Bind(wx.EVT_BUTTON, self._anadir)
		self.bQuitar.Bind(wx.EVT_BUTTON, self._quitar)
		self.bSubir.Bind(wx.EVT_BUTTON, lambda e: self._mover(-1))
		self.bBajar.Bind(wx.EVT_BUTTON, lambda e: self._mover(1))
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		instalarAyuda(self)
		self._rellenar()
		self.CentreOnScreen()
		self.lista.SetFocus()

	def _rellenar(self, sel: int = 0):
		from .ordenes import nombrePar
		self.lista.SetItems([f"{i}. {nombrePar(o, d)}" for i, (o, d) in enumerate(self.pares, 1)])
		if self.pares:
			self.lista.SetSelection(max(0, min(sel, len(self.pares) - 1)))
		for b in (self.bQuitar, self.bSubir, self.bBajar):
			b.Enable(bool(self.pares))
		self.bAnadir.Enable(len(self.pares) < configuracion.MAX_FAVORITOS)

	def _anadir(self, evt):
		par = (self._codO[max(0, self.origen.GetSelection())], self._codD[max(0, self.destino.GetSelection())])
		anunciar = self.plugin.interceptor.anunciar
		if par in self.pares:
			anunciar(_("Ese par ya está en la lista."))
			return
		if par[0] == par[1]:
			anunciar(_("Los dos idiomas son el mismo."))
			return
		self.pares.append(par)
		self._rellenar(len(self.pares) - 1)
		anunciar(_("Añadido con el número {n}").format(n=len(self.pares)))
		if not self.bAnadir.IsEnabled():
			self.lista.SetFocus()  # el botón enfocado se ha desactivado

	def _quitar(self, evt):
		i = self.lista.GetSelection()
		if i >= 0:
			del self.pares[i]
			self._rellenar(i)
			self.lista.SetFocus()

	def _mover(self, paso: int):
		i = self.lista.GetSelection()
		j = i + paso
		if i < 0 or not 0 <= j < len(self.pares):
			return
		self.pares[i], self.pares[j] = self.pares[j], self.pares[i]
		self._rellenar(j)
		self.plugin.interceptor.anunciar(_("Ahora es el número {n}").format(n=j + 1))

	def _aceptar(self, evt):
		configuracion.guardarFavoritos(self.pares)
		self.EndModal(wx.ID_OK)


# ====================================================================== traducciones corregidas
class DialogoCorrecciones(_DialogoUnico):
	"""Corrige traducciones, para todas las aplicaciones o para una, y las comparte en paquetes."""

	_instancia = None

	def __init__(self, parent, plugin, original: str = "", traduccion: str = "", app: str = "", destino: str = ""):
		# Translators: Title of the corrected translations dialog.
		super().__init__(parent, title=_("XeTranslate: traducciones corregidas"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.correcciones = plugin.interceptor.correcciones
		self._visibles: list = []
		self._rellenando = False
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the corrected translations dialog.
		self.ver = sh.addLabeledControl(_("&Mostrar:"), wx.Choice, choices=[
			_("Mis correcciones"), _("Traducciones recordadas de cada aplicación (para corregirlas)")])
		self.ver.SetSelection(0)
		self.buscar = sh.addLabeledControl(_("&Buscar:"), wx.TextCtrl)
		self.lista = sh.addLabeledControl(_("&Traducciones:"), ListaAccesible, size=(720, 200))
		for i, (t, a) in enumerate(((_("Original"), 260), (_("Traducción"), 260), (_("Aplicación"), 110), (_("Idioma"), 80))):
			self.lista.InsertColumn(i, t, width=a)
		self.original = sh.addLabeledControl(_("Texto &original:"), wx.TextCtrl, value=original, style=wx.TE_MULTILINE, size=(720, 50))
		self.traduccion = sh.addLabeledControl(_("Traducción &correcta:"), wx.TextCtrl, value=traduccion,
			style=wx.TE_MULTILINE, size=(720, 50))
		self._codD, nD = listaIdiomas(plugin)
		self.destino = sh.addLabeledControl(_("&Idioma de la traducción:"), wx.Choice, choices=nD)
		_seleccionar(self.destino, self._codD, destino or configuracion.destino())
		self.app = sh.addLabeledControl(_("Solo en la &aplicación (vacío: en todas):"), wx.TextCtrl, value=app)
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the corrected translations dialog.
		bGuardar = botones.addButton(self, label=_("&Guardar corrección"))
		self.bQuitar = botones.addButton(self, label=_("&Quitar"))
		bImportar = botones.addButton(self, label=_("Importar &paquete..."))
		bExportar = botones.addButton(self, label=_("&Exportar paquete..."))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(botones, separated=True)
		A = ponerAyuda
		A(self.ver, _("«Mis correcciones» son las que usted ha guardado. Las recordadas son las que hizo el traductor en cada "
			"aplicación: elija una, escriba la traducción correcta y guárdela."))
		A(self.buscar, _("Escriba una palabra para ver solo las traducciones que la contienen, o el nombre de una aplicación."))
		A(self.lista, _("Flechas izquierda y derecha leen cada columna. Al moverse, el original y la traducción pasan a los "
			"campos de abajo para corregirlos. Suprimir quita la corrección elegida."))
		A(self.original, _("El texto tal como lo dice NVDA sin traducir. Si tiene números, la corrección vale también con otros números."))
		A(self.traduccion, _("Cómo debe decirse. Tiene prioridad sobre cualquier modelo y no se borra al cambiar de modelo."))
		A(self.destino, _("Idioma de la traducción: la corrección solo se usa cuando se traduce a este idioma."))
		A(self.app, _("Nombre de la aplicación en NVDA, por ejemplo «firefox». Vacío: la corrección vale en todas."))
		A(bGuardar, _("Guarda la corrección con los datos escritos. Si ya había una para ese texto, la cambia."))
		A(self.bQuitar, _("Quita la corrección elegida en la lista; ese texto volverá a traducirse con el modelo."))
		A(bImportar, _("Añade las correcciones y los términos fijos de un paquete que le hayan pasado, por ejemplo el de un juego."))
		A(bExportar, _("Guarda en un archivo sus correcciones y términos fijos para compartirlos: los de la aplicación escrita "
			"arriba o, si está vacía, todos."))
		A(bCerrar, _("Cierra este diálogo. También con Escape."))
		self.ver.Bind(wx.EVT_CHOICE, lambda e: self._rellenar())
		self.buscar.Bind(wx.EVT_TEXT, lambda e: self._rellenar())
		self.lista.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (self._mostrar(e.GetIndex()), e.Skip()))
		self.lista.Bind(wx.EVT_LIST_KEY_DOWN, self._teclaLista)
		bGuardar.Bind(wx.EVT_BUTTON, self._guardar)
		self.bQuitar.Bind(wx.EVT_BUTTON, self._quitar)
		bImportar.Bind(wx.EVT_BUTTON, self._importar)
		bExportar.Bind(wx.EVT_BUTTON, self._exportar)
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self._rellenar(conservarCampos=bool(original))
		self._terminar(sh, self.traduccion if original else self.lista)

	def _filas(self) -> list:
		if self.ver.GetSelection() == 0:
			return list(self.correcciones.entradas)
		return self.plugin.interceptor.recordadas()

	def _rellenar(self, conservarCampos: bool = False, fila: int = 0):
		filtro = self.buscar.GetValue().strip().lower()
		self._visibles = [e for e in self._filas() if not filtro or filtro in " ".join((e["from"], e["to"], e["app"])).lower()][:2000]
		self._rellenando = True  # rellenar la lista no debe cambiar lo escrito en los campos
		self.lista.DeleteAllItems()
		for i, e in enumerate(self._visibles):
			self.lista.InsertItem(i, e["from"])
			self.lista.SetItem(i, 1, e["to"])
			self.lista.SetItem(i, 2, e["app"] or _("todas"))
			self.lista.SetItem(i, 3, nombreIdioma(e["tgt"]))
		if self._visibles:
			fila = max(0, min(fila, len(self._visibles) - 1))
			self.lista.Focus(fila)
			self.lista.Select(fila)
		self._rellenando = False
		self.bQuitar.Enable(self.ver.GetSelection() == 0 and bool(self._visibles))
		if not conservarCampos and self._visibles:
			self._mostrar(fila)

	def _mostrar(self, i: int):
		if self._rellenando or not 0 <= i < len(self._visibles):
			return
		e = self._visibles[i]
		self.original.SetValue(e["from"])
		self.traduccion.SetValue(e["to"])
		self.app.SetValue(e["app"])
		_seleccionar(self.destino, self._codD, e["tgt"])

	def _teclaLista(self, evt):
		if evt.GetKeyCode() == wx.WXK_DELETE:
			self._quitar(None)
			return
		evt.Skip()

	def _escribir(self) -> bool:
		try:
			self.correcciones.guardar()
			return True
		except OSError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return False

	def _guardar(self, evt):
		if not self.correcciones.anadir(self.original.GetValue(), self.traduccion.GetValue(),
				self._codD[max(0, self.destino.GetSelection())], self.app.GetValue()):
			gui.messageBox(_("Escriba el texto original y su traducción correcta."), _("Traducciones corregidas"),
				wx.OK | wx.ICON_WARNING, self)
			(self.traduccion if self.original.GetValue().strip() else self.original).SetFocus()
			return
		if self._escribir():
			self._rellenar(conservarCampos=True)
			# Translators: Announced after saving a corrected translation.
			self.plugin.interceptor.anunciar(_("Corrección guardada"))

	def _quitar(self, evt):
		i = self.lista.GetFocusedItem()
		if self.ver.GetSelection() != 0 or not 0 <= i < len(self._visibles):
			return
		self.correcciones.quitar(self._visibles[i])
		if self._escribir():
			self._rellenar(fila=i)
			self.plugin.interceptor.anunciar(_("Corrección quitada"))
			self.lista.SetFocus()

	def _importar(self, evt):
		with wx.FileDialog(self, _("Importar un paquete de traducciones"),
				wildcard=_("Paquetes de XeTranslate (*.json)|*.json"), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		try:
			_nombre, cor, glo = memoria.leerPaquete(ruta)
		except (OSError, ValueError) as e:
			gui.messageBox(_("No se pudo importar el paquete: {e}").format(e=e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.correcciones.incorporar(cor)
		if not self._escribir():
			return
		if glo:
			self.plugin.nucleo.guardarGlosario(memoria.unirGlosarios(self.plugin.nucleo.leerGlosario(), glo))
			self.plugin._borrarCaches()
		self._rellenar()
		self.plugin.interceptor.anunciar(_("Paquete importado: {c} correcciones y {g} términos fijos.").format(c=len(cor), g=len(glo)))

	def _exportar(self, evt):
		app = self.app.GetValue().strip().lower()
		with wx.FileDialog(self, _("Exportar un paquete de traducciones"), defaultFile=f"XeTranslate-{app or 'paquete'}.json",
				wildcard=_("Paquetes de XeTranslate (*.json)|*.json"), style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		try:
			n = memoria.exportarPaquete(ruta, app, app, self.correcciones.entradas, self.plugin.nucleo.leerGlosario())
		except OSError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin.interceptor.anunciar(_("Paquete exportado: {n} entradas.").format(n=n))
