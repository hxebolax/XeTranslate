# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Diálogo «Traducir un texto largo»: escribir o pegar un texto (o abrirlo de un archivo), traducirlo
con progreso, aviso sonoro y cancelación, revisar la traducción y guardarla con formato (TXT, DOCX,
ODT, RTF, HTML, EPUB o Markdown).

Inspirado en el editor de traducción de Traductor Offline Gemma del mismo autor; aquí la traducción
va por fragmentos (una línea cada uno) con prioridad baja, como la de archivos, para no frenar la voz.
"""

from __future__ import annotations

import os

import api
import gui
import wx
from gui import guiHelper

from . import configuracion, formatos
from .controles import instalarAyuda, ponerAyuda
from .formatos.creacion import FORMATOS_GUARDAR, crear
from .formatos.texto import documentoDeTexto
from .gui_archivo import comodin, textoProgreso
from .gui_texto import idiomasInstalados
from .idiomas import nombreIdioma, tiempoLegible

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


class DialogoTextoLargo(wx.Dialog):
	_instancia = None

	@classmethod
	def mostrar(cls, plugin):
		if cls._instancia:
			cls._instancia.Raise()
			return
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, plugin)
		cls._instancia = d
		d.Show()
		d.Raise()
		gui.mainFrame.postPopup()

	def __init__(self, parent, plugin):
		# Translators: Title of the long text translation dialog.
		super().__init__(parent, title=_("XeTranslate: traducir un texto largo"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.trabajo = None
		self._titulo = ""
		self._carpeta = ""
		c = configuracion.conf()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the long text translation dialog.
		self.original = sh.addLabeledControl(_("Texto origina&l:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_RICH2, size=(640, 170))
		self.traduccion = sh.addLabeledControl(_("Te&xto traducido:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_RICH2, size=(640, 170))
		self._origenes = ["auto"] + idiomasInstalados(plugin, "installed_as_source")
		self.origen = sh.addLabeledControl(_("Idioma de &origen:"), wx.Choice,
			choices=[_("Automático (detectar)")] + [nombreIdioma(x) for x in self._origenes[1:]])
		self._sel(self.origen, self._origenes, c["textoOrigen"] or "auto")
		self._destinos = idiomasInstalados(plugin, "installed_as_target")
		self.destino = sh.addLabeledControl(_("Idioma de &destino:"), wx.Choice, choices=[nombreIdioma(x) for x in self._destinos])
		self._sel(self.destino, self._destinos, c["textoDestino"] or configuracion.destino())
		# guiHelper no admite barras de progreso: la etiqueta se crea justo antes para que NVDA la asocie.
		sh.addItem(wx.StaticText(self, label=_("Progreso:")))
		self.progreso = sh.addItem(wx.Gauge(self, range=100, size=(640, -1), name=_("Progreso")))
		self.estado = sh.addLabeledControl(_("&Estado:"), wx.TextCtrl, style=wx.TE_READONLY, size=(640, -1),
			value=_("Escriba o pegue el texto, o ábralo de un archivo, y pulse «Traducir»."))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the long text translation dialog.
		self.bTraducir = botones.addButton(self, label=_("&Traducir"))
		self.bCancelar = botones.addButton(self, label=_("&Cancelar la traducción"))
		self.bAbrir = botones.addButton(self, label=_("A&brir archivo..."))
		self.bGuardar = botones.addButton(self, label=_("&Guardar la traducción..."))
		self.bCopiar = botones.addButton(self, label=_("Copi&ar traducción"))
		self.bIntercambiar = botones.addButton(self, label=_("&Intercambiar idiomas"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(botones, separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, proportion=1, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.original, _("Escriba o pegue aquí el texto que quiere traducir, de cualquier longitud. Cada línea se traduce "
			"por separado y se conservan las líneas en blanco, los títulos que empiezan por # y las viñetas."))
		A(self.traduccion, _("La traducción aparece aquí. Puede revisarla y corregirla antes de copiarla o guardarla."))
		A(self.origen, _("Idioma del texto original. «Automático» lo detecta con una muestra de todo el texto."))
		A(self.destino, _("Idioma al que se traduce. Se recuerda para la próxima vez."))
		A(self.progreso, _("Porcentaje del texto ya traducido."))
		A(self.estado, _("Qué está haciendo la traducción, cuánto lleva y cuánto falta aproximadamente."))
		A(self.bTraducir, _("Traduce el texto original. Mientras dura, suena un aviso suave si está activado en las opciones."))
		A(self.bCancelar, _("Detiene la traducción en curso; el texto traducido no cambia."))
		A(self.bAbrir, _("Carga en «Texto original» el texto de un archivo de cualquier formato admitido: EPUB, Word, OpenDocument, RTF, "
			"texto, subtítulos y muchos más."))
		A(self.bGuardar, _("Guarda la traducción en un archivo nuevo con formato: texto, Word, OpenDocument, RTF, HTML, EPUB o "
			"Markdown. Elija el formato en el tipo de archivo del diálogo de guardar."))
		A(self.bCopiar, _("Copia toda la traducción al portapapeles."))
		A(self.bIntercambiar, _("Intercambia los idiomas de origen y destino y, si ya hay traducción, también los dos textos."))
		A(bCerrar, _("Cierra el diálogo. Si hay una traducción en curso, se cancela."))
		self.bTraducir.Bind(wx.EVT_BUTTON, self._traducir)
		self.bCancelar.Bind(wx.EVT_BUTTON, self._cancelar)
		self.bAbrir.Bind(wx.EVT_BUTTON, self._abrir)
		self.bGuardar.Bind(wx.EVT_BUTTON, self._guardar)
		self.bCopiar.Bind(wx.EVT_BUTTON, self._copiar)
		self.bIntercambiar.Bind(wx.EVT_BUTTON, self._intercambiar)
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)
		instalarAyuda(self)
		self._habilitar(False)
		self.CentreOnScreen()
		self.original.SetFocus()

	# ------------------------------------------------------------ utilidades
	@staticmethod
	def _sel(ctrl, codigos, valor):
		ctrl.SetSelection(codigos.index(valor) if valor in codigos else (0 if codigos else wx.NOT_FOUND))

	def _idiomas(self) -> tuple:
		o = self._origenes[self.origen.GetSelection()] if self.origen.GetSelection() >= 0 else "auto"
		d = self._destinos[self.destino.GetSelection()] if self.destino.GetSelection() >= 0 else ""
		return o, d

	def _habilitar(self, trabajando: bool) -> None:
		for ctrl in (self.bTraducir, self.bAbrir, self.bIntercambiar, self.origen, self.destino):
			ctrl.Enable(not trabajando)
		self.bCancelar.Enable(trabajando)

	def _anunciar(self, texto: str) -> None:
		self.plugin.interceptor.anunciar(texto)

	# ------------------------------------------------------------ traducir
	def _traducir(self, evt) -> None:
		texto = self.original.GetValue()
		origen, destino = self._idiomas()
		if not texto.strip():
			self._anunciar(_("Escriba primero el texto."))
			self.original.SetFocus()
			return
		if not destino:
			gui.messageBox(_("No hay ningún idioma de destino instalado. Descargue un modelo en el gestor de modelos."),
				_("Traducir un texto largo"), wx.OK | wx.ICON_WARNING, self)
			return
		if not self.plugin.empezarAccion(_("traducción de un texto largo")):
			return
		c = configuracion.conf()
		c["textoOrigen"], c["textoDestino"] = origen, destino
		from .traductor_archivos import TraduccionArchivo
		self.trabajo = TraduccionArchivo(self.plugin.nucleo.xt, None, None, origen, destino,
			lambda p: wx.CallAfter(self._alProgreso, p), lambda r: wx.CallAfter(self._alTerminar, r),
			documento=documentoDeTexto(texto))
		self._claveAviso = ("textoLargo", id(self.trabajo))
		self.plugin.aviso.empezar(self._claveAviso)
		self.progreso.SetValue(0)
		self.estado.SetValue(_("Preparando..."))
		self._habilitar(True)
		self.trabajo.start()
		self._anunciar(_("Traduciendo..."))

	def _alProgreso(self, p) -> None:
		if not self:
			return
		self.progreso.SetValue(p.porcentaje)
		self.estado.SetValue(textoProgreso(p))

	def _alTerminar(self, r) -> None:
		self.plugin.aviso.terminar(getattr(self, "_claveAviso", None), error=not (r.correcto or r.cancelado))
		self.plugin.terminarAccion()
		self.trabajo = None
		if not self:
			return
		self._habilitar(False)
		if r.cancelado:
			self.estado.SetValue(_("Traducción cancelada."))
		elif not r.correcto:
			self.estado.SetValue(_("No se pudo traducir: {e}").format(e=r.error))
		else:
			self.traduccion.SetValue(r.texto)
			self.progreso.SetValue(100)
			self.estado.SetValue(_("Traducción terminada: {n} caracteres en {t}.").format(n=len(r.texto), t=tiempoLegible(r.segundos)))
			self.traduccion.SetFocus()
			self.traduccion.SetInsertionPoint(0)
		self._anunciar(self.estado.GetValue())

	def _cancelar(self, evt) -> None:
		if self.trabajo:
			self.trabajo.cancelar()
			self.estado.SetValue(_("Cancelando..."))

	# ------------------------------------------------------------ archivos
	def _abrir(self, evt) -> None:
		with wx.FileDialog(self, _("Abrir un archivo de texto"), defaultDir=configuracion.conf()["archivoCarpeta"] or "",
				wildcard=comodin(), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			ruta = d.GetPath()
		try:
			with wx.BusyCursor():
				doc = formatos.abrir(ruta)
		except formatos.ErrorFormato as e:
			gui.messageBox(str(e), _("Abrir archivo"), wx.OK | wx.ICON_ERROR, self)
			return
		self.original.SetValue("\n\n".join(doc.segmentos))
		self.traduccion.SetValue("")
		self._titulo = os.path.splitext(os.path.basename(ruta))[0]
		self._carpeta = os.path.dirname(ruta)
		self.estado.SetValue(_("Cargado {f}: {n} fragmentos de texto.").format(f=os.path.basename(ruta), n=len(doc.segmentos)))
		self.original.SetFocus()

	def _guardar(self, evt) -> None:
		texto = self.traduccion.GetValue()
		if not texto.strip():
			self._anunciar(_("No hay traducción para guardar."))
			return
		_o, destino = self._idiomas()
		comodin = "|".join(f"{nombre} (*{ext})|*{ext}" for nombre, ext in FORMATOS_GUARDAR)
		base = f"{self._titulo or _('traducción')} ({destino})"
		with wx.FileDialog(self, _("Guardar la traducción"), defaultDir=self._carpeta or configuracion.conf()["archivoCarpeta"] or "",
				defaultFile=base, wildcard=comodin, style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			ruta = d.GetPath()
			ext = FORMATOS_GUARDAR[d.GetFilterIndex()][1]
		if not ruta.lower().endswith(tuple(e for _n, e in FORMATOS_GUARDAR)):
			ruta += ext
		primera = next((x.strip("# ").strip() for x in texto.splitlines() if x.strip()), "")
		try:
			crear(ruta, texto, self._titulo or primera[:80], destino)
		except OSError as e:
			gui.messageBox(_("No se pudo guardar: {e}").format(e=e.strerror or e), _("Guardar la traducción"), wx.OK | wx.ICON_ERROR, self)
			return
		self.estado.SetValue(_("Guardada en {r}.").format(r=ruta))
		self._anunciar(_("Traducción guardada."))

	def _copiar(self, evt) -> None:
		texto = self.traduccion.GetValue()
		if texto and api.copyToClip(texto):
			self._anunciar(_("Traducción copiada al portapapeles."))
		else:
			self._anunciar(_("No hay traducción para copiar."))

	def _intercambiar(self, evt) -> None:
		o, d = self._idiomas()
		if o == "auto":
			self._anunciar(_("Con el origen automático no se puede intercambiar; elija un idioma de origen."))
			return
		if d in self._origenes and o in self._destinos:
			self._sel(self.origen, self._origenes, d)
			self._sel(self.destino, self._destinos, o)
			if self.traduccion.GetValue():
				a, b = self.original.GetValue(), self.traduccion.GetValue()
				self.original.SetValue(b)
				self.traduccion.SetValue(a)
			self._anunciar(_("{o} a {d}").format(o=nombreIdioma(d), d=nombreIdioma(o)))
		else:
			self._anunciar(_("No hay modelos instalados para traducir en sentido contrario."))

	def _alCerrar(self, evt):
		if self.trabajo:
			self.trabajo.cancelar()
		DialogoTextoLargo._instancia = None
		self.Destroy()
