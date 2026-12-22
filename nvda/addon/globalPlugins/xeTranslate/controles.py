# -*- coding: utf-8 -*-
"""Controles accesibles del complemento (mismo diseño que SocialRSS):

  - ListaAccesible: ListCtrl en modo informe. Espacio marca o desmarca la casilla (nunca activa),
    Intro activa, flechas izquierda/derecha y Ctrl+1..9 leen columnas según las preferencias
    (número de fila, nombre de la columna, contenido), Ctrl+A / Ctrl+Mayús+A marcan o desmarcan todo.
  - CheckListBoxAccesible: lista de casillas que anuncia su estado (técnica de NVDA).
  - Ayuda contextual con Ctrl+H en cualquier control: nombre y texto de ayuda (ayuda_texto).
  - DialogoListas: configura qué se anuncia al moverse por columnas y las columnas visibles.

Copyright (C) 2026 Héctor J. Benítez Corredera. GPL-2.0-or-later.
"""

from __future__ import annotations

import ctypes

import wx
from gui import guiHelper
from logHandler import log

from . import configuracion

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

EVENT_OBJECT_STATECHANGE = 0x800A
OBJID_CLIENT = -4

# Función que pronuncia sin traducir (la asigna el GlobalPlugin: interceptor.anunciar).
_anunciar = None


def configurarVoz(funcion) -> None:
	global _anunciar
	_anunciar = funcion


def decir(texto: str) -> None:
	if not texto:
		return
	if _anunciar:
		_anunciar(texto, True)
	else:
		import ui
		ui.message(texto)


# ------------------------------------------------------------------ ayuda Ctrl+H
def ponerAyuda(control, texto: str):
	"""Asocia una ayuda a un control (la lee Ctrl+H). Devuelve el control para encadenar."""
	control.ayuda_texto = texto
	try:
		control.SetHelpText(texto)
	except Exception:
		pass
	return control


# Nombres internos que wx o NVDA ponen por defecto y que no significan nada para el usuario
# (por ejemplo, SelectOnFocusSpinCtrl de NVDA se llama «labelStr»).
_NOMBRES_GENERICOS = {
	"check", "checkbox", "button", "text", "textctrl", "choice", "combobox", "listctrl", "listbox", "list", "panel",
	"statictext", "slider", "radiobutton", "wxspinctrl", "spinctrl", "labelstr", "frame", "dialog", "label", "",
}

# Controles que el lector nombra con la etiqueta (StaticText) creada justo antes.
_CON_ETIQUETA = (wx.TextCtrl, wx.Choice, wx.ComboBox, wx.SpinCtrl, wx.ListCtrl, wx.ListBox, wx.Slider)


def _generico(nombre: str) -> bool:
	return (nombre or "").strip().lower() in _NOMBRES_GENERICOS


def _etiquetaPrevia(win) -> str:
	"""Texto del StaticText anterior entre los hermanos (la misma heurística que el lector de pantalla)."""
	try:
		padre = win.GetParent()
		hermanos = list(padre.GetChildren()) if padre else []
		if win in hermanos:
			for previo in reversed(hermanos[:hermanos.index(win)]):
				if isinstance(previo, wx.StaticText):
					return (previo.GetLabel() or "").replace("&", "").strip().rstrip(":").strip()
				if previo.IsShown() and previo.AcceptsFocus():
					break  # otro control enfocable entre medias: ya no es su etiqueta
	except Exception:
		pass
	return ""


def _nombreDe(win) -> str:
	"""Nombre comprensible del control: su etiqueta visible, nunca un nombre interno de wx o NVDA."""
	if isinstance(win, _CON_ETIQUETA):
		etiqueta = _etiquetaPrevia(win)
		if etiqueta:
			return etiqueta
	else:
		try:
			etiqueta = (win.GetLabel() or "").replace("&", "").strip()
			if etiqueta and not _generico(etiqueta):
				return etiqueta
		except Exception:
			pass
	try:
		nombre = (win.GetName() or "").strip()
	except Exception:
		nombre = ""
	if not _generico(nombre):
		return nombre
	return _etiquetaPrevia(win)


def describirControlEnfocado(win=None) -> None:
	"""Ctrl+H: dice para qué sirve el control enfocado, qué cambia y qué se aconseja."""
	win = win or wx.Window.FindFocus()
	if not win:
		decir(_("No hay ningún control enfocado."))
		return
	# Los controles internos (p. ej. el campo de un SpinCtrl) toman la ayuda de su padre.
	ayuda = ""
	actual = win
	for _i in range(3):
		ayuda = (getattr(actual, "ayuda_texto", "") or "").strip()
		if not ayuda:
			try:
				ayuda = (actual.GetHelpText() or "").strip()
			except Exception:
				ayuda = ""
		if ayuda or not actual.GetParent() or isinstance(actual, (wx.Dialog, wx.Frame)):
			break
		actual = actual.GetParent()
	nombre = _nombreDe(actual if ayuda else win) or _("este control")
	if ayuda:
		decir(_("Ayuda sobre {nombre}: {ayuda}").format(nombre=nombre, ayuda=ayuda))
	else:
		decir(_("{nombre}. No hay ayuda detallada para este control.").format(nombre=nombre))


def instalarAyuda(ventana) -> None:
	"""Activa Ctrl+H en todos los controles de una ventana (EVT_CHAR_HOOK se propaga a los padres)."""
	def alTecla(evt):
		if evt.GetKeyCode() == ord("H") and evt.GetModifiers() == wx.MOD_CONTROL:
			describirControlEnfocado()
			return
		evt.Skip()
	ventana.Bind(wx.EVT_CHAR_HOOK, alTecla)


def botonesAceptarCancelar(ventana):
	"""Botones «&Aceptar» y «&Cancelar» con letra de acceso (los de wx no la traen)."""
	b = guiHelper.ButtonHelper(wx.HORIZONTAL)
	aceptar = b.addButton(ventana, id=wx.ID_OK, label=_("&Aceptar"))
	cancelar = b.addButton(ventana, id=wx.ID_CANCEL, label=_("&Cancelar"))
	aceptar.SetDefault()
	ponerAyuda(aceptar, _("Guarda los cambios y cierra."))
	ponerAyuda(cancelar, _("Cierra sin guardar los cambios. También con Escape."))
	return b


# ------------------------------------------------------------------ lectura por columnas
def _preferenciasColumnas():
	c = configuracion.conf()
	fila = bool(c["listaFila"])
	cabecera = bool(c["listaCabecera"])
	contenido = bool(c["listaContenido"])
	if not (fila or cabecera or contenido):
		contenido = True  # si se desactiva todo, al menos se dice el contenido
	return fila, cabecera, contenido


class ListaAccesible(wx.ListCtrl):
	"""ListCtrl accesible con casillas nativas opcionales y lectura por columnas."""

	def __init__(self, parent, conCasillas: bool = False, nombre: str = "", **kwargs):
		estilo = kwargs.pop("style", wx.LC_REPORT | wx.LC_SINGLE_SEL)
		super().__init__(parent, style=estilo, **kwargs)
		if nombre:
			self.SetName(nombre)
		self.conCasillas = conCasillas
		if conCasillas:
			self.EnableCheckBoxes(True)
		self._columna = 0
		self.Bind(wx.EVT_KEY_DOWN, self._alTecla)
		self.Bind(wx.EVT_LIST_ITEM_FOCUSED, self._alEnfocar)

	def _filaActual(self) -> int:
		fila = self.GetFocusedItem()
		if fila == -1:
			fila = self.GetFirstSelected()
		return fila

	def _alEnfocar(self, evt):
		evt.Skip()

	def alternar(self, fila: int) -> None:
		"""Marca o desmarca la casilla y avisa a NVDA del cambio de estado (lo anuncia él)."""
		if not self.conCasillas or not (0 <= fila < self.GetItemCount()):
			return
		self.CheckItem(fila, not self.IsItemChecked(fila))
		self._notificar(fila)
		evento = wx.ListEvent(wx.wxEVT_LIST_ITEM_CHECKED if self.IsItemChecked(fila) else wx.wxEVT_LIST_ITEM_UNCHECKED, self.GetId())
		evento.SetIndex(fila)
		evento.SetEventObject(self)
		self.GetEventHandler().ProcessEvent(evento)

	def _notificar(self, fila: int) -> None:
		try:
			ctypes.windll.user32.NotifyWinEvent(EVENT_OBJECT_STATECHANGE, int(self.GetHandle()), OBJID_CLIENT, fila + 1)
		except Exception:
			log.debugWarning("XeTranslate: NotifyWinEvent falló", exc_info=True)

	def marcarTodo(self, marcar: bool) -> None:
		if not self.conCasillas:
			return
		for i in range(self.GetItemCount()):
			self.CheckItem(i, marcar)
		evento = wx.ListEvent(wx.wxEVT_LIST_ITEM_CHECKED if marcar else wx.wxEVT_LIST_ITEM_UNCHECKED, self.GetId())
		evento.SetIndex(-1)
		evento.SetEventObject(self)
		self.GetEventHandler().ProcessEvent(evento)
		decir(_("Todos marcados: {n}").format(n=self.GetItemCount()) if marcar else _("Todos desmarcados"))

	def leerCelda(self, fila: int, col: int) -> None:
		fila_si, cabecera_si, contenido_si = _preferenciasColumnas()
		partes = []
		if fila_si:
			partes.append(_("Fila {n}").format(n=fila + 1))
		if cabecera_si and col < self.GetColumnCount():
			partes.append(self.GetColumn(col).GetText())
		if contenido_si:
			valor = self.GetItemText(fila, col)
			partes.append(valor if valor else _("Sin datos"))
		decir(", ".join(p for p in partes if p))

	def _alTecla(self, evt):
		tecla = evt.GetKeyCode()
		mod = evt.GetModifiers()
		fila = self._filaActual()
		# Espacio: marca o desmarca; nunca activa el elemento (eso es Intro o doble clic).
		if mod == wx.MOD_NONE and tecla == wx.WXK_SPACE:
			self.alternar(fila)
			return
		if mod == wx.MOD_CONTROL and tecla == ord("A"):
			self.marcarTodo(True)
			return
		if mod == (wx.MOD_CONTROL | wx.MOD_SHIFT) and tecla == ord("A"):
			self.marcarTodo(False)
			return
		if mod == wx.MOD_NONE and tecla in (wx.WXK_LEFT, wx.WXK_RIGHT) and fila != -1:
			n = self.GetColumnCount()
			self._columna = max(0, self._columna - 1) if tecla == wx.WXK_LEFT else min(n - 1, self._columna + 1)
			self.leerCelda(fila, self._columna)
			return
		if mod == wx.MOD_CONTROL and ord("1") <= tecla <= ord("9") and fila != -1:
			col = tecla - ord("1")
			if col < self.GetColumnCount():
				self._columna = col
				self.leerCelda(fila, col)
			return
		if tecla in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and mod == wx.MOD_NONE and fila != -1:
			evento = wx.ListEvent(wx.wxEVT_LIST_ITEM_ACTIVATED, self.GetId())
			evento.SetIndex(fila)
			evento.SetEventObject(self)
			self.GetEventHandler().ProcessEvent(evento)
			return
		evt.Skip()


class _AccesibleCasillas(wx.Accessible):
	"""Expone cada elemento como casilla con su estado (técnica de CustomCheckListBox de NVDA)."""

	def GetRole(self, childId):
		if childId == 0:
			return super().GetRole(childId)
		return (wx.ACC_OK, wx.ROLE_SYSTEM_CHECKBUTTON)

	def GetState(self, childId):
		if childId == 0:
			return super().GetState(childId)
		estados = wx.ACC_STATE_SYSTEM_SELECTABLE | wx.ACC_STATE_SYSTEM_FOCUSABLE
		win = self.GetWindow()
		try:
			if win.IsChecked(childId - 1):
				estados |= wx.ACC_STATE_SYSTEM_CHECKED
			if win.IsSelected(childId - 1):
				estados |= wx.ACC_STATE_SYSTEM_SELECTED
				if win.HasFocus():
					estados |= wx.ACC_STATE_SYSTEM_FOCUSED
		except Exception:
			pass
		return (wx.ACC_OK, estados)


class CheckListBoxAccesible(wx.CheckListBox):
	"""Lista de casillas que el lector anuncia como «marcado / no marcado»."""

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		try:
			self.SetAccessible(_AccesibleCasillas(self))
		except Exception:
			log.debugWarning("XeTranslate: no se pudo asignar el accesible de casillas", exc_info=True)
		self.Bind(wx.EVT_CHECKLISTBOX, self._alAlternar)

	def _alAlternar(self, evt):
		evt.Skip()
		try:
			ctypes.windll.user32.NotifyWinEvent(EVENT_OBJECT_STATECHANGE, int(self.GetHandle()), OBJID_CLIENT, evt.GetSelection() + 1)
		except Exception:
			pass


# ------------------------------------------------------------------ columnas del gestor
COLUMNAS_GESTOR = {
	# Translators: Column titles of the model list (also used in the list configuration dialog).
	"par": lambda: _("Par de idiomas"),
	"proveedor": lambda: _("Proveedor"),
	"version": lambda: _("Versión"),
	"tamano": lambda: _("Tamaño"),
	"estado": lambda: _("Estado"),
	"calidad": lambda: _("Calidad chrF"),
}
ORDEN_POR_DEFECTO = ["par", "proveedor", "version", "tamano", "estado", "calidad"]


def columnasGestor() -> list:
	"""Columnas visibles del gestor en el orden elegido (la de par de idiomas siempre está)."""
	valor = configuracion.conf()["columnasGestor"] or ",".join(ORDEN_POR_DEFECTO)
	cols = [c for c in valor.split(",") if c in COLUMNAS_GESTOR]
	if "par" not in cols:
		cols.insert(0, "par")
	return cols


class DialogoListas(wx.Dialog):
	"""Configura la lectura por columnas de todas las listas y las columnas del gestor de modelos."""

	def __init__(self, parent):
		# Translators: Title of the list configuration dialog.
		super().__init__(parent, title=_("XeTranslate: configurar las listas"))
		c = configuracion.conf()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		sh.addItem(wx.StaticText(self, label=_(
			"Al moverse por las columnas de una lista (flechas izquierda y derecha, o Control+1 a 9),\n"
			"elija qué quiere oír de cada celda:")))
		self.fila = sh.addItem(wx.CheckBox(self, label=_("Decir el número de &fila («Fila 3»)")))
		self.cabecera = sh.addItem(wx.CheckBox(self, label=_("Decir el &nombre de la columna («Estado»)")))
		self.contenido = sh.addItem(wx.CheckBox(self, label=_("Decir el con&tenido de la celda")))
		self.fila.SetValue(bool(c["listaFila"]))
		self.cabecera.SetValue(bool(c["listaCabecera"]))
		self.contenido.SetValue(bool(c["listaContenido"]))
		ponerAyuda(self.fila, _("Antepone «Fila» y su número al leer una celda. Útil para saber en qué posición está; "
			"desactívelo si prefiere oír menos."))
		ponerAyuda(self.cabecera, _("Dice el título de la columna antes del contenido. Aconsejado mientras aprende qué "
			"columna es cada una."))
		ponerAyuda(self.contenido, _("Dice el texto de la celda. Si desactiva las tres opciones, se dirá igualmente el contenido."))
		sh.addItem(wx.StaticText(self, label=_("Si desactiva las tres, se dirá igualmente el contenido.")))
		# Columnas del gestor: casillas para mostrarlas y botones para ordenarlas.
		self._orden = columnasGestor() + [k for k in ORDEN_POR_DEFECTO if k not in columnasGestor()]
		visibles = set(columnasGestor())
		self.columnas = sh.addLabeledControl(_("Columnas del &gestor de modelos (Espacio las muestra u oculta):"),
			CheckListBoxAccesible, choices=[COLUMNAS_GESTOR[k]() for k in self._orden])
		for i, k in enumerate(self._orden):
			self.columnas.Check(i, k in visibles)
		ponerAyuda(self.columnas, _("Marque las columnas que quiere ver en la lista de modelos y ordénelas con los botones "
			"Subir y Bajar. La columna «Par de idiomas» siempre se muestra. Menos columnas significa lecturas más cortas."))
		if self._orden:
			self.columnas.SetSelection(0)
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		bSubir = botones.addButton(self, label=_("S&ubir"))
		bBajar = botones.addButton(self, label=_("&Bajar"))
		bDefecto = botones.addButton(self, label=_("&Restablecer"))
		ponerAyuda(bSubir, _("Mueve la columna seleccionada una posición hacia la izquierda."))
		ponerAyuda(bBajar, _("Mueve la columna seleccionada una posición hacia la derecha."))
		ponerAyuda(bDefecto, _("Vuelve a las columnas y lecturas de fábrica."))
		sh.addItem(botones)
		sh.addDialogDismissButtons(botonesAceptarCancelar(self), separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizer(caja)
		caja.Fit(self)
		bSubir.Bind(wx.EVT_BUTTON, lambda e: self._mover(-1))
		bBajar.Bind(wx.EVT_BUTTON, lambda e: self._mover(1))
		bDefecto.Bind(wx.EVT_BUTTON, self._restablecer)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		instalarAyuda(self)
		self.CentreOnScreen()
		self.fila.SetFocus()

	def _mover(self, delta: int) -> None:
		i = self.columnas.GetSelection()
		j = i + delta
		if i < 0 or not (0 <= j < len(self._orden)):
			return
		marcadas = [self.columnas.IsChecked(k) for k in range(len(self._orden))]
		self._orden[i], self._orden[j] = self._orden[j], self._orden[i]
		marcadas[i], marcadas[j] = marcadas[j], marcadas[i]
		self.columnas.Set([COLUMNAS_GESTOR[k]() for k in self._orden])
		for k, m in enumerate(marcadas):
			self.columnas.Check(k, m)
		self.columnas.SetSelection(j)
		self.columnas.SetFocus()
		decir(_("{col}, posición {n}").format(col=COLUMNAS_GESTOR[self._orden[j]](), n=j + 1))

	def _restablecer(self, evt) -> None:
		self._orden = list(ORDEN_POR_DEFECTO)
		self.columnas.Set([COLUMNAS_GESTOR[k]() for k in self._orden])
		for k in range(len(self._orden)):
			self.columnas.Check(k, True)
		self.fila.SetValue(True)
		self.cabecera.SetValue(True)
		self.contenido.SetValue(True)
		decir(_("Valores de fábrica restablecidos"))

	def _aceptar(self, evt) -> None:
		c = configuracion.conf()
		c["listaFila"] = self.fila.GetValue()
		c["listaCabecera"] = self.cabecera.GetValue()
		c["listaContenido"] = self.contenido.GetValue()
		visibles = [k for i, k in enumerate(self._orden) if self.columnas.IsChecked(i) or k == "par"]
		c["columnasGestor"] = ",".join(visibles)
		self.EndModal(wx.ID_OK)


def abrirDialogoListas(parent) -> None:
	d = DialogoListas(parent)
	try:
		d.ShowModal()
	finally:
		d.Destroy()


__all__ = ["ListaAccesible", "CheckListBoxAccesible", "DialogoListas", "abrirDialogoListas", "ponerAyuda", "instalarAyuda",
	"describirControlEnfocado", "configurarVoz", "columnasGestor", "COLUMNAS_GESTOR"]
