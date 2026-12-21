# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Diálogo «Traducir un archivo»: elegir archivo e idiomas, ver el progreso y cancelar.

El trabajo pertenece al complemento, no al diálogo: se puede cerrar el diálogo y seguir trabajando;
NVDA avisa al terminar y, al volver a abrirlo, se ve el progreso de la traducción en curso.
"""

from __future__ import annotations

import os

import addonHandler
import gui
import wx
from gui import guiHelper

from . import configuracion, formatos
from .controles import instalarAyuda, ponerAyuda
from .gui_texto import idiomasInstalados
from .idiomas import nombreIdioma, tiempoLegible

addonHandler.initTranslation()


def nombreFormato(desc: str) -> str:
	"""Nombre de formato en el idioma de la interfaz (formatos/ no depende de NVDA ni de sus traducciones)."""
	nombres = {
		# Translators: Names of file formats in the file translation dialog.
		"OpenDocument texto": _("OpenDocument texto"),
		"OpenDocument plano": _("OpenDocument plano"),
		"OpenDocument hoja y presentación": _("OpenDocument hoja y presentación"),
		"Texto": _("Texto"),
		"Letras LRC": _("Letras LRC"),
	}
	return nombres.get(desc, desc)


def comodin() -> str:
	partes = [_("Todos los formatos admitidos") + "|" + ";".join("*" + e for e in formatos.extensiones())]
	for _g, desc, exts, _f in formatos.FORMATOS:
		partes.append(f"{nombreFormato(desc)} ({', '.join(exts)})|" + ";".join("*" + e for e in exts))
	return "|".join(partes)


def textoProgreso(p) -> str:
	"""Frase de estado para el campo Estado y para la orden de estado."""
	if p is None:
		return ""
	if p.fase == "leyendo":
		return _("Leyendo el archivo...")
	if p.fase == "detectando":
		return _("Detectando el idioma del documento...")
	if p.fase == "guardando":
		return _("Guardando el archivo traducido...")
	texto = _("Traduciendo: {p} % ({s} de {t} fragmentos).").format(p=p.porcentaje, s=p.segmentos, t=p.totalSegmentos)
	if p.restante:
		texto += " " + _("Quedan unos {t}.").format(t=tiempoLegible(p.restante))
	return texto


class DialogoArchivo(wx.Dialog):
	_instancia = None

	@classmethod
	def mostrar(cls, plugin):
		if cls._instancia:
			cls._instancia.Raise()
			cls._instancia.SetFocus()
			return
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, plugin)
		cls._instancia = d
		d.Show()
		d.Raise()
		gui.mainFrame.postPopup()

	def __init__(self, parent, plugin):
		# Translators: Title of the file translation dialog.
		super().__init__(parent, title=_("XeTranslate: traducir un archivo"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self._salidaEditada = False
		c = configuracion.conf()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the file translation dialog.
		self.archivo = sh.addLabeledControl(_("&Archivo que quiere traducir:"), wx.TextCtrl, size=(520, -1))
		self._origenes = ["auto"] + idiomasInstalados(plugin, "installed_as_source")
		self.origen = sh.addLabeledControl(_("Idioma de &origen:"), wx.Choice,
			choices=[_("Automático (detectar)")] + [nombreIdioma(x) for x in self._origenes[1:]])
		self._seleccionar(self.origen, self._origenes, c["archivoOrigen"] or "auto")
		self._destinos = idiomasInstalados(plugin, "installed_as_target")
		self.destino = sh.addLabeledControl(_("Idioma de &destino:"), wx.Choice, choices=[nombreIdioma(x) for x in self._destinos])
		self._seleccionar(self.destino, self._destinos, c["archivoDestino"] or configuracion.destino())
		self.salida = sh.addLabeledControl(_("&Guardar la traducción como:"), wx.TextCtrl, size=(520, -1))
		# guiHelper no admite barras de progreso: la etiqueta se crea justo antes para que NVDA la asocie.
		sh.addItem(wx.StaticText(self, label=_("Progreso:")))
		self.progreso = sh.addItem(wx.Gauge(self, range=100, size=(520, -1), name=_("Progreso")))
		self.estado = sh.addLabeledControl(_("&Estado:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(520, 70))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the file translation dialog.
		self.bExaminar = botones.addButton(self, label=_("E&xaminar..."))
		self.bCambiar = botones.addButton(self, label=_("Ca&mbiar destino..."))
		self.bFormatos = botones.addButton(self, label=_("&Formatos admitidos..."))
		sh.addItem(botones)
		acciones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		self.bTraducir = acciones.addButton(self, label=_("&Traducir"))
		self.bCancelar = acciones.addButton(self, label=_("&Cancelar la traducción"))
		self.bAbrir = acciones.addButton(self, label=_("A&brir el archivo traducido"))
		self.bCarpeta = acciones.addButton(self, label=_("Abrir &la carpeta"))
		bCerrar = acciones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(acciones, separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, proportion=1, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.archivo, _("Ruta del archivo que quiere traducir. Escríbala o pulse «Examinar». Admite libros (EPUB, FB2), "
			"documentos (Word, OpenDocument, RTF, texto, Markdown), hojas y presentaciones, páginas web, subtítulos y archivos "
			"de localización; «Formatos admitidos» los enumera todos."))
		A(self.origen, _("Idioma del archivo. «Automático» lo detecta una vez con una muestra de todo el documento."))
		A(self.destino, _("Idioma al que se traducirá el archivo. Se recuerda para la próxima vez."))
		A(self.salida, _("Dónde se guardará el archivo traducido. Por defecto, junto al original, con el código del idioma "
			"entre paréntesis, por ejemplo «libro (en).epub». Nunca se sobrescribe el original."))
		A(self.progreso, _("Porcentaje del texto ya traducido."))
		A(self.estado, _("Qué está haciendo la traducción, cuánto lleva y cuánto falta aproximadamente; al terminar, el "
			"resultado o el error."))
		A(self.bExaminar, _("Elige el archivo que quiere traducir."))
		A(self.bCambiar, _("Elige otra carpeta o nombre para el archivo traducido."))
		A(self.bFormatos, _("Muestra todos los formatos que se pueden traducir."))
		A(self.bTraducir, _("Empieza a traducir. Puede cerrar este diálogo y seguir trabajando: NVDA le avisará al terminar."))
		A(self.bCancelar, _("Detiene la traducción en curso. No se guarda ningún archivo a medias."))
		A(self.bAbrir, _("Abre el archivo traducido con el programa que tenga asociado."))
		A(self.bCarpeta, _("Abre la carpeta donde se guardó el archivo traducido."))
		A(bCerrar, _("Cierra el diálogo. Si hay una traducción en curso, continúa y NVDA avisará al terminar."))
		self.bExaminar.Bind(wx.EVT_BUTTON, self._examinar)
		self.bCambiar.Bind(wx.EVT_BUTTON, self._cambiarSalida)
		self.bFormatos.Bind(wx.EVT_BUTTON, self._verFormatos)
		self.bTraducir.Bind(wx.EVT_BUTTON, self._traducir)
		self.bCancelar.Bind(wx.EVT_BUTTON, lambda e: self.plugin.cancelarArchivo())
		self.bAbrir.Bind(wx.EVT_BUTTON, lambda e: self._abrir(self.plugin.ultimoArchivo))
		self.bCarpeta.Bind(wx.EVT_BUTTON, lambda e: self._abrir(os.path.dirname(self.plugin.ultimoArchivo or "")))
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.archivo.Bind(wx.EVT_TEXT, lambda e: self._proponerSalida())
		self.destino.Bind(wx.EVT_CHOICE, lambda e: self._proponerSalida())
		self.salida.Bind(wx.EVT_TEXT, self._alEditarSalida)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)
		instalarAyuda(self)
		self.CentreOnScreen()
		self.plugin.suscribirArchivo(self)
		self.actualizar()
		self.archivo.SetFocus()

	# ------------------------------------------------------------ utilidades
	@staticmethod
	def _seleccionar(ctrl, codigos, valor):
		ctrl.SetSelection(codigos.index(valor) if valor in codigos else (0 if codigos else wx.NOT_FOUND))

	def _idiomas(self) -> tuple:
		o = self._origenes[self.origen.GetSelection()] if self.origen.GetSelection() >= 0 else "auto"
		d = self._destinos[self.destino.GetSelection()] if self.destino.GetSelection() >= 0 else ""
		return o, d

	def _proponerSalida(self) -> None:
		ruta = self.archivo.GetValue().strip().strip('"')
		_o, d = self._idiomas()
		if ruta and d and not self._salidaEditada:
			self._cambiandoSalida = True
			self.salida.SetValue(formatos.nombreSalida(ruta, d))
			self._cambiandoSalida = False

	def _alEditarSalida(self, evt) -> None:
		if not getattr(self, "_cambiandoSalida", False):
			self._salidaEditada = bool(self.salida.GetValue().strip())

	def _abrir(self, ruta) -> None:
		if ruta and os.path.exists(ruta):
			os.startfile(ruta)

	# ------------------------------------------------------------ acciones
	def _examinar(self, evt) -> None:
		carpeta = configuracion.conf()["archivoCarpeta"] or ""
		with wx.FileDialog(self, _("Elija el archivo que quiere traducir"), defaultDir=carpeta,
				wildcard=comodin(), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as d:
			if d.ShowModal() == wx.ID_OK:
				self._salidaEditada = False
				self.archivo.SetValue(d.GetPath())
				configuracion.conf()["archivoCarpeta"] = os.path.dirname(d.GetPath())
				self.archivo.SetFocus()

	def _cambiarSalida(self, evt) -> None:
		actual = self.salida.GetValue().strip()
		ext = os.path.splitext(actual or self.archivo.GetValue())[1]
		with wx.FileDialog(self, _("Guardar la traducción como"), defaultDir=os.path.dirname(actual), defaultFile=os.path.basename(actual),
				wildcard=f"*{ext}|*{ext}" if ext else "*.*|*.*", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as d:
			if d.ShowModal() == wx.ID_OK:
				self.salida.SetValue(d.GetPath())
				self._salidaEditada = True

	def _verFormatos(self, evt) -> None:
		from .gui_gestor import DialogoTexto
		lineas = [f"{nombreFormato(desc)}: {', '.join(exts)}" for _g, desc, exts, _f in formatos.FORMATOS]
		texto = _("XeTranslate traduce estos formatos sin programas externos, conservando su estructura y su formato:") + \
			"\n\n" + "\n".join(lineas) + "\n\n" + _("No se admiten PDF ni documentos antiguos de Word (.doc): conviértalos antes "
			"a DOCX, ODT, RTF o texto con su procesador de textos.")
		d = DialogoTexto(self, _("Formatos admitidos"), texto)
		d.ShowModal()
		d.Destroy()

	def _traducir(self, evt) -> None:
		ruta = self.archivo.GetValue().strip().strip('"')
		salida = self.salida.GetValue().strip().strip('"')
		origen, destino = self._idiomas()
		error = ""
		if not ruta or not os.path.isfile(ruta):
			error = _("Elija un archivo que exista.")
		elif not formatos.admitido(ruta):
			error = _("Ese formato no está admitido. Pulse «Formatos admitidos» para ver la lista.")
		elif not destino:
			error = _("No hay ningún idioma de destino instalado. Descargue un modelo en el gestor de modelos.")
		elif not salida:
			error = _("Indique dónde guardar la traducción.")
		elif os.path.normcase(os.path.abspath(salida)) == os.path.normcase(os.path.abspath(ruta)):
			error = _("El archivo traducido no puede sustituir al original. Elija otro nombre.")
		if error:
			gui.messageBox(error, _("Traducir un archivo"), wx.OK | wx.ICON_WARNING, self)
			return
		c = configuracion.conf()
		c["archivoOrigen"], c["archivoDestino"] = origen, destino
		if self.plugin.traducirArchivo(ruta, salida, origen, destino):
			self.estado.SetFocus()

	# ------------------------------------------------------------ estado
	def actualizar(self) -> None:
		"""Refleja el trabajo del complemento: en curso, terminado o ninguno."""
		if not self:
			return
		activo = self.plugin.archivoEnCurso()
		p = self.plugin.progresoArchivo
		self.progreso.SetValue(p.porcentaje if (activo and p) else (100 if self.plugin.ultimoResultado and
			self.plugin.ultimoResultado.correcto else 0))
		if activo:
			self.estado.SetValue(textoProgreso(p) or _("Preparando..."))
		elif self.plugin.ultimoResultado:
			self.estado.SetValue(self.plugin.textoResultado())
		else:
			self.estado.SetValue(_("Elija un archivo y pulse «Traducir»."))
		for ctrl in (self.archivo, self.origen, self.destino, self.salida, self.bExaminar, self.bCambiar, self.bTraducir):
			ctrl.Enable(not activo)
		self.bCancelar.Enable(activo)
		hecho = bool(not activo and self.plugin.ultimoArchivo and os.path.exists(self.plugin.ultimoArchivo))
		self.bAbrir.Enable(hecho)
		self.bCarpeta.Enable(hecho)

	def _alCerrar(self, evt):
		self.plugin.suscribirArchivo(None)
		DialogoArchivo._instancia = None
		self.Destroy()
