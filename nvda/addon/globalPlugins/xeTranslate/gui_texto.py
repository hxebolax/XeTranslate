# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Diálogos de texto: resultado de una traducción (selección o portapapeles) y «Escribir traducido».

Pegar en el foco (técnica de NVDA y de los traductores anteriores del autor, sin esperas que
bloqueen el hilo principal):
  1. Antes de abrir el diálogo se guarda el objeto enfocado y la ventana en primer plano.
  2. Al aceptar, se traduce en segundo plano y se cierra el diálogo.
  3. Se espera (con core.callLater, sin dormir) a que el foco vuelva a esa ventana; si no vuelve
     solo, se trae al frente.
  4. Se copia la traducción al portapapeles, se envía Control+V y, pasado un momento, se
     restaura lo que había en el portapapeles si sigue conteniendo nuestra traducción.
"""

from __future__ import annotations

import time

import api
import controlTypes
import core
import gui
import winUser
import wx
from gui import guiHelper
from logHandler import log

from . import configuracion
from .controles import instalarAyuda, ponerAyuda
from .idiomas import nombreIdioma

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


def idiomasInstalados(plugin, campo: str) -> list:
	"""Códigos de idioma con algún modelo instalado como origen o destino, ordenados por nombre."""
	try:
		idiomas = plugin.nucleo.xt.languages() if plugin.nucleo.xt else []
	except Exception:
		idiomas = []
	codigos = {i["code"] for i in idiomas if i.get(campo)}
	return sorted(codigos, key=lambda c: nombreIdioma(c).lower())


def _seleccionar(ctrl: wx.Choice, codigos: list, valor: str) -> None:
	ctrl.SetSelection(codigos.index(valor) if valor in codigos else (0 if codigos else wx.NOT_FOUND))


def _texto(ctrl) -> str:
	return ctrl.GetValue().replace("\r\n", "\n")


# ====================================================================== resultado
class DialogoResultado(wx.Dialog):
	"""Original y traducción en campos de solo lectura, con copia y nueva traducción a otro idioma."""

	_instancia = None

	@classmethod
	def mostrar(cls, plugin, original: str, traduccion: str, origen: str, destino: str, titulo: str, aviso: str = ""):
		if cls._instancia:
			try:
				cls._instancia.Destroy()
			except Exception:
				pass
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, plugin, original, traduccion, origen, destino, titulo, aviso)
		cls._instancia = d
		d.Show()
		d.Raise()
		gui.mainFrame.postPopup()

	def __init__(self, parent, plugin, original, traduccion, origen, destino, titulo, aviso):
		super().__init__(parent, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.origen = origen
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		estilo = wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2
		# Translators: Labels of the translation result dialog.
		self.txtOriginal = sh.addLabeledControl(_("&Texto original:"), wx.TextCtrl, value=original, style=estilo, size=(620, 150))
		self.txtTraduccion = sh.addLabeledControl(_("Tra&ducción:"), wx.TextCtrl, value=traduccion, style=estilo, size=(620, 150))
		self._destinos = idiomasInstalados(plugin, "installed_as_target")
		if destino not in self._destinos:
			self._destinos.insert(0, destino)
		self.destino = sh.addLabeledControl(_("&Idioma de destino:"), wx.Choice,
			choices=[nombreIdioma(c) for c in self._destinos])
		_seleccionar(self.destino, self._destinos, destino)
		self.estado = sh.addLabeledControl(_("&Estado:"), wx.TextCtrl, value=aviso or _("Traducción terminada."),
			style=wx.TE_READONLY)
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the translation result dialog.
		bCopiar = botones.addButton(self, label=_("&Copiar traducción"))
		bCopiarO = botones.addButton(self, label=_("Copiar &original"))
		self.bTraducir = botones.addButton(self, label=_("&Volver a traducir"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(botones, separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, proportion=1, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.txtOriginal, _("El texto tal como estaba antes de traducirlo. Puede recorrerlo con las flechas y seleccionarlo."))
		A(self.txtTraduccion, _("La traducción. Puede recorrerla con las flechas, seleccionarla y copiarla."))
		A(self.destino, _("Idioma de la traducción. Elija otro y pulse «Volver a traducir» para traducir el original a ese idioma."))
		A(self.estado, _("Resultado de la última traducción o avisos, por ejemplo si el texto ya estaba en el idioma de destino."))
		A(bCopiar, _("Copia la traducción al portapapeles."))
		A(bCopiarO, _("Copia el texto original al portapapeles."))
		A(self.bTraducir, _("Traduce de nuevo el texto original al idioma elegido en «Idioma de destino»."))
		A(bCerrar, _("Cierra este diálogo. También con Escape."))
		bCopiar.Bind(wx.EVT_BUTTON, lambda e: self._copiar(_texto(self.txtTraduccion)))
		bCopiarO.Bind(wx.EVT_BUTTON, lambda e: self._copiar(_texto(self.txtOriginal)))
		self.bTraducir.Bind(wx.EVT_BUTTON, self._retraducir)
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)
		instalarAyuda(self)
		self.CentreOnScreen()
		self.txtTraduccion.SetFocus()

	def _copiar(self, texto: str) -> None:
		self.plugin.ignorarPortapapeles()
		if texto and api.copyToClip(texto):
			# Translators: Announced after copying text to the clipboard.
			self.plugin.interceptor.anunciar(_("Copiado al portapapeles"))

	def _retraducir(self, evt) -> None:
		sel = self.destino.GetSelection()
		if sel < 0:
			return
		destino = self._destinos[sel]
		self.bTraducir.Disable()
		self.estado.SetValue(_("Traduciendo..."))

		def terminado(resultado, error):
			if not self:
				return
			self.bTraducir.Enable()
			if resultado:
				self.txtTraduccion.SetValue(resultado)
			self.estado.SetValue(error or (_("Traducción terminada.") if resultado else _("No se pudo traducir.")))
			self.plugin.interceptor.anunciar(self.estado.GetValue() if not resultado or error else resultado)

		if not self.plugin.traducirTextoProtegido(_("nueva traducción del resultado"), _texto(self.txtOriginal), self.origen,
				destino, terminado, conservar=False):
			self.bTraducir.Enable()
			self.estado.SetValue(_("Hay otra traducción en curso."))

	def _alCerrar(self, evt):
		DialogoResultado._instancia = None
		self.Destroy()


# ====================================================================== escribir traducido
def _esEditable(obj) -> bool:
	try:
		estados = obj.states
		if controlTypes.State.EDITABLE in estados:
			return True
		if obj.role in (controlTypes.Role.EDITABLETEXT, controlTypes.Role.TERMINAL):
			return controlTypes.State.READONLY not in estados
	except Exception:
		pass
	return False


class DialogoEscribir(wx.Dialog):
	"""Escribe un texto, elige el idioma y lo pega traducido en el campo que tenía el foco."""

	_instancia = None

	@classmethod
	def mostrar(cls, plugin):
		if cls._instancia:
			cls._instancia.Raise()
			return
		objetivo = api.getFocusObject()
		try:
			primerPlano = api.getForegroundObject().windowHandle
		except Exception:
			primerPlano = 0
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, plugin, objetivo, primerPlano)
		cls._instancia = d
		d.Show()
		d.Raise()
		gui.mainFrame.postPopup()

	def __init__(self, parent, plugin, objetivo, primerPlano):
		# Translators: Title of the "write translated" dialog.
		super().__init__(parent, title=_("XeTranslate: escribir traducido"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.objetivo = objetivo
		self.primerPlano = primerPlano
		self._ocupado = False
		self._previa = ("", "", "", "")  # (texto, origen, destino, traducción)
		c = configuracion.conf()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the "write translated" dialog.
		self.texto = sh.addLabeledControl(_("&Texto que quiere escribir:"), wx.TextCtrl, style=wx.TE_MULTILINE, size=(620, 140))
		self._origenes = ["auto"] + idiomasInstalados(plugin, "installed_as_source")
		self.origen = sh.addLabeledControl(_("Idioma de &origen:"), wx.Choice,
			choices=[_("Automático (detectar)")] + [nombreIdioma(x) for x in self._origenes[1:]])
		_seleccionar(self.origen, self._origenes, c["escribirOrigen"] or "auto")
		self._destinos = idiomasInstalados(plugin, "installed_as_target")
		self.destino = sh.addLabeledControl(_("Idioma de &destino:"), wx.Choice, choices=[nombreIdioma(x) for x in self._destinos])
		preferido = c["escribirDestino"] or ("en" if "en" in self._destinos else "")
		_seleccionar(self.destino, self._destinos, preferido)
		self.previa = sh.addLabeledControl(_("Vista &previa de la traducción:"), wx.TextCtrl,
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(620, 110))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the "write translated" dialog.
		self.bAceptar = botones.addButton(self, id=wx.ID_OK, label=_("&Aceptar (traducir y pegar)"))
		self.bVer = botones.addButton(self, label=_("&Ver traducción"))
		bCancelar = botones.addButton(self, id=wx.ID_CANCEL, label=_("&Cancelar"))
		self.bAceptar.SetDefault()
		sh.addDialogDismissButtons(botones, separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, proportion=1, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.texto, _("Escriba aquí en su idioma lo que quiere enviar. Intro añade una línea nueva; Control+Intro "
			"acepta: traduce y pega el texto en el campo donde estaba."))
		A(self.origen, _("Idioma en el que escribe. «Automático» lo detecta; con textos muy cortos es más fiable elegirlo."))
		A(self.destino, _("Idioma al que se traducirá lo que escriba antes de pegarlo. Se recuerda para la próxima vez."))
		A(self.previa, _("Muestra la traducción cuando pulsa «Ver traducción», para revisarla antes de pegarla."))
		A(self.bAceptar, _("Traduce el texto, cierra el diálogo y pega la traducción en el campo que tenía el foco. "
			"También con Control+Intro."))
		A(self.bVer, _("Traduce el texto y lo muestra en la vista previa sin pegarlo."))
		A(bCancelar, _("Cierra sin pegar nada. También con Escape."))
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		self.bVer.Bind(wx.EVT_BUTTON, self._ver)
		bCancelar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.SetEscapeId(wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)
		self.texto.Bind(wx.EVT_CHAR_HOOK, self._teclaTexto)
		instalarAyuda(self)
		self.CentreOnScreen()
		self.texto.SetFocus()

	# ------------------------------------------------------------ utilidades
	def _teclaTexto(self, evt):
		if evt.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and evt.ControlDown():
			self._aceptar(None)
			return
		evt.Skip()

	def _idiomas(self) -> tuple:
		o = self._origenes[self.origen.GetSelection()] if self.origen.GetSelection() >= 0 else "auto"
		d = self._destinos[self.destino.GetSelection()] if self.destino.GetSelection() >= 0 else ""
		return o, d

	def _validar(self):
		texto = _texto(self.texto).strip()
		origen, destino = self._idiomas()
		if not texto:
			self.plugin.interceptor.anunciar(_("Escriba primero el texto."))
			self.texto.SetFocus()
			return None
		if not destino:
			gui.messageBox(_("No hay ningún idioma de destino instalado. Descargue un modelo en el gestor de modelos."),
				_("Escribir traducido"), wx.OK | wx.ICON_WARNING, self)
			return None
		return texto, origen, destino

	def _traducir(self, alTerminar) -> None:
		datos = self._validar()
		if not datos or self._ocupado:
			return
		texto, origen, destino = datos
		if self._previa[:3] == (texto, origen, destino) and self._previa[3]:
			alTerminar(self._previa[3], "")
			return
		self._ocupado = True
		self.bAceptar.Disable()
		self.bVer.Disable()

		def terminado(resultado, error):
			if not self:
				return
			self._ocupado = False
			self.bAceptar.Enable()
			self.bVer.Enable()
			if resultado:
				self._previa = (texto, origen, destino, resultado)
				self.previa.SetValue(resultado)
			alTerminar(resultado, error)

		if not self.plugin.traducirTextoProtegido(_("escribir traducido"), texto, origen, destino, terminado, conservar=False):
			self._ocupado = False
			self.bAceptar.Enable()
			self.bVer.Enable()

	def _guardarIdiomas(self) -> None:
		c = configuracion.conf()
		c["escribirOrigen"], c["escribirDestino"] = self._idiomas()

	# ------------------------------------------------------------ acciones
	def _ver(self, evt) -> None:
		# La vista previa se vacía antes de traducir: nunca queda a la vista una traducción anterior.
		if _texto(self.texto).strip():
			self.previa.SetValue("")

		def listo(resultado, error):
			if resultado:
				self.previa.SetValue(resultado)
			if resultado:
				self.plugin.interceptor.anunciar(resultado)
				if error:
					self.plugin.interceptor.anunciar(error)
				self.previa.SetFocus()
			else:
				self.plugin.interceptor.anunciar(error or _("No se pudo traducir."))
		self._traducir(listo)

	def _aceptar(self, evt) -> None:
		def listo(resultado, error):
			if not resultado:
				self.plugin.interceptor.anunciar(error or _("No se pudo traducir."))
				return
			self._guardarIdiomas()
			self.Close()
			pegarEnFoco(self.plugin, resultado, self.objetivo, self.primerPlano)
		self._traducir(listo)

	def _alCerrar(self, evt):
		DialogoEscribir._instancia = None
		self.Destroy()


def pegarEnFoco(plugin, texto: str, objetivo, primerPlano: int) -> None:
	"""Pega texto en el objeto que tenía el foco, esperando sin bloquear a que vuelva a él."""
	anunciar = plugin.interceptor.anunciar
	if not objetivo or not _esEditable(objetivo):
		api.copyToClip(texto)
		# Translators: Announced when the focused control is not a text field.
		anunciar(_("El foco no estaba en un campo de texto. La traducción se ha copiado al portapapeles."))
		return
	ventana = getattr(objetivo, "windowHandle", 0)
	inicio = time.monotonic()
	intentoFrente = [False]

	def focoDeVuelta() -> bool:
		try:
			foco = api.getFocusObject()
			if foco.appModule.appName == "nvda":
				return False
			return not ventana or foco.windowHandle == ventana or foco == objetivo
		except Exception:
			return False

	def esperar():
		if focoDeVuelta():
			_pegar(plugin, texto)
			return
		transcurrido = time.monotonic() - inicio
		if transcurrido > 0.4 and primerPlano and not intentoFrente[0]:
			intentoFrente[0] = True
			try:
				winUser.setForegroundWindow(primerPlano)
			except Exception:
				log.debugWarning("XeTranslate: no se pudo traer la ventana al frente", exc_info=True)
		if transcurrido > 3:
			api.copyToClip(texto)
			anunciar(_("No se pudo volver al campo de texto. La traducción se ha copiado al portapapeles."))
			return
		core.callLater(50, esperar)

	core.callLater(80, esperar)


def _pegar(plugin, texto: str) -> None:
	from keyboardHandler import KeyboardInputGesture
	try:
		anterior = api.getClipData()
	except Exception:
		anterior = ""
	plugin.ignorarPortapapeles()
	if not api.copyToClip(texto):
		plugin.interceptor.anunciar(_("No se pudo usar el portapapeles para pegar."))
		return
	try:
		KeyboardInputGesture.fromName("control+v").send()
	except Exception:
		log.error("XeTranslate: no se pudo enviar Control+V", exc_info=True)
		plugin.interceptor.anunciar(_("No se pudo pegar. La traducción está en el portapapeles."))
		return
	if configuracion.conf()["restaurarPortapapeles"] and anterior:

		def restaurar():
			try:
				# Solo si nadie ha copiado otra cosa mientras tanto.
				if api.getClipData() == texto:
					api.copyToClip(anterior)
			except Exception:
				log.debugWarning("XeTranslate: no se pudo restaurar el portapapeles", exc_info=True)

		core.callLater(800, restaurar)
