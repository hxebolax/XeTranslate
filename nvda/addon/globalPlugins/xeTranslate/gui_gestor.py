# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Gestor de modelos: catálogo filtrable, descargas y eliminaciones por lotes, progreso y cancelación.

Accesibilidad:
  - Cada campo se crea DESPUÉS de su etiqueta (el lector toma el nombre de la etiqueta previa).
  - La lista es una ListaAccesible: casillas nativas que NVDA anuncia («marcado», «no marcado»);
    Espacio las alterna y nunca abre nada, Intro abre la información, flechas izquierda y derecha y
    Control+1..9 leen columnas, y las columnas visibles se configuran en las opciones.
  - Control+H dice para qué sirve el control enfocado.
  - Las actualizaciones de progreso cambian solo el texto de las celdas: no mueven el foco ni
    la selección. La voz se limita a fases (terminado, error) o hitos, según las opciones.
  - Letras de acceso únicas en el diálogo y Escape para cerrar.
"""

from __future__ import annotations

import gui
import wx
from gui import guiHelper
from . import configuracion
from .controles import COLUMNAS_GESTOR, ListaAccesible, columnasGestor, decir, instalarAyuda, ponerAyuda
from .idiomas import DETECTORES, nombreIdioma, tamanoLegible, tiempoLegible
from .xetranslate import XeTranslateError

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()

FILTRO_TODOS = "*"


def _etiquetaProveedor(p: str) -> str:
	return {
		"firefox": "Firefox",
		"opusmt": "OPUS-MT",
		"argos": "Argos",
		"hplt": "HPLT",
		"nllb": "NLLB-200",
		"m2m100": "M2M-100",
		"small100": "SMaLL-100",
		"softcatala": "Softcatalà",
		# Translators: Provider name for the language detector.
		"fasttext": _("Detector fastText"),
		# Translators: Provider name for the precise language detector (ELD combined with fastText).
		"eldc": _("Detector ELD"),
	}.get(p, p)


class GestorModelos(wx.Dialog):
	"""Diálogo no modal: las descargas siguen aunque se cierre y se ven al volver a abrirlo."""

	_instancia = None

	@classmethod
	def mostrar(cls, plugin):
		if cls._instancia:
			try:
				cls._instancia.Raise()
				cls._instancia.lista.SetFocus()
				return
			except RuntimeError:
				cls._instancia = None
		gui.mainFrame.prePopup()
		d = cls(gui.mainFrame, plugin)
		cls._instancia = d
		d.Show()
		gui.mainFrame.postPopup()

	def __init__(self, parent, plugin):
		# Translators: Title of the model manager dialog.
		super().__init__(parent, title=_("XeTranslate: gestor de modelos"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.xt = plugin.nucleo.xt
		self.entradas: list = []
		self.visibles: list = []
		self._estadoTareas: dict = {}
		self._hitos: dict = {}
		self.plugin.ventanaAbierta += 1

		principal = wx.BoxSizer(wx.VERTICAL)
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)

		# --- Filtros (etiqueta antes que control: addLabeledControl lo garantiza)
		filtros = guiHelper.BoxSizerHelper(self, orientation=wx.HORIZONTAL)
		# Translators: Label of the source language filter.
		self.filtroOrigen = filtros.addLabeledControl(_("&Origen:"), wx.Choice, choices=[])
		# Translators: Label of the target language filter.
		self.filtroDestino = filtros.addLabeledControl(_("D&estino:"), wx.Choice, choices=[])
		self.opcionesProveedor = [FILTRO_TODOS, "firefox", "opusmt", "softcatala", "argos", "hplt", "nllb", "small100", "m2m100", "detector"]
		self.filtroProveedor = filtros.addLabeledControl(
			# Translators: Label of the provider filter.
			_("&Proveedor:"), wx.Choice,
			choices=[_("Todos"), "Firefox", "OPUS-MT", "Softcatalà", "Argos", "HPLT", "NLLB-200", "SMaLL-100", "M2M-100",
				_("Detector de idioma")],
		)
		self.opcionesMostrar = ["recomendados", "instalados", "disponibles", "todos"]
		self.filtroMostrar = filtros.addLabeledControl(
			# Translators: Label of the view filter of the model manager.
			_("&Mostrar:"), wx.Choice,
			choices=[_("Recomendados e instalados"), _("Solo instalados"), _("Solo disponibles"), _("Todos los compatibles")],
		)
		sh.addItem(filtros)
		# Translators: Label of the text search field.
		self.busqueda = sh.addLabeledControl(_("&Buscar:"), wx.TextCtrl)

		# --- Lista principal con casillas nativas
		# Translators: Label of the model list.
		etiquetaLista = wx.StaticText(self, label=_("Mode&los (Espacio marca; Ctrl+A marca todos, Ctrl+Mayús+A los desmarca):"))
		sh.addItem(etiquetaLista)
		self._cols = columnasGestor()
		self.lista = ListaAccesible(self, conCasillas=True, size=(860, 300))
		anchos = {"par": 230, "proveedor": 110, "version": 200, "tamano": 90, "estado": 220, "calidad": 90}
		for i, clave in enumerate(self._cols):
			self.lista.InsertColumn(i, COLUMNAS_GESTOR[clave](), width=anchos.get(clave, 120))
		sh.addItem(self.lista, flag=wx.EXPAND, proportion=1)
		# Translators: Label of the read-only summary field.
		sh.addItem(wx.StaticText(self, label=_("&Zona de resumen:")))
		self.resumen = wx.TextCtrl(self, style=wx.TE_READONLY | wx.TE_MULTILINE | wx.TE_NO_VSCROLL, size=(860, 46))
		sh.addItem(self.resumen, flag=wx.EXPAND)

		# --- Acciones sobre los marcados
		botones1 = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button that downloads the checked models.
		self.bDescargar = botones1.addButton(self, label=_("Descar&gar marcados"))
		# Translators: Button that removes the checked models.
		self.bEliminar = botones1.addButton(self, label=_("&Quitar marcados"))
		# Translators: Button that cancels all active downloads.
		self.bCancelar = botones1.addButton(self, label=_("&Cancelar descargas"))
		# Translators: Button that refreshes the catalog from the providers.
		self.bCatalogo = botones1.addButton(self, label=_("Act&ualizar catálogo"))
		sh.addItem(botones1)
		botones2 = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button that shows details and license of the focused model.
		self.bInfo = botones2.addButton(self, label=_("&Información"))
		# Translators: Button that makes the focused model the preferred one for its pair.
		self.bPreferido = botones2.addButton(self, label=_("Usar como pre&ferido"))
		# Translators: Button that verifies the integrity of the focused model.
		self.bVerificar = botones2.addButton(self, label=_("&Verificar"))
		# Translators: Button that exports the focused model to an offline package.
		self.bExportar = botones2.addButton(self, label=_("E&xportar..."))
		# Translators: Button that imports an offline model package.
		self.bImportar = botones2.addButton(self, label=_("Impor&tar..."))
		sh.addItem(botones2)

		# --- Descargas y tareas (activas, en pausa, terminadas y con error)
		# Translators: Label of the list of downloads and tasks.
		sh.addItem(wx.StaticText(self, label=_("Descargas &y tareas:")))
		self.tareas = ListaAccesible(self, size=(860, 130))
		for i, (titulo, ancho) in enumerate((
			# Translators: Column titles of the download list.
			(_("Modelo"), 260), (_("Estado"), 170), (_("Progreso"), 170), (_("Velocidad"), 100), (_("Restante"), 90),
		)):
			self.tareas.InsertColumn(i, titulo, width=ancho)
		sh.addItem(self.tareas, flag=wx.EXPAND)
		botones3 = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons acting on the focused download.
		self.bPausar = botones3.addButton(self, label=_("Pau&sar"))
		self.bReanudar = botones3.addButton(self, label=_("Rea&nudar"))
		self.bError = botones3.addButton(self, label=_("&Detalle del error"))
		self.bLimpiar = botones3.addButton(self, label=_("Limpiar &historial..."))
		sh.addItem(botones3)
		self._filasTareas: list = []
		self.espacio = wx.StaticText(self, label="")
		sh.addItem(self.espacio)

		cierre = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Close button.
		self.bCerrar = cierre.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(cierre, separated=True)
		principal.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND, proportion=1)
		self.SetSizer(principal)
		principal.Fit(self)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()

		# --- Eventos
		for ctrl in (self.filtroOrigen, self.filtroDestino, self.filtroProveedor, self.filtroMostrar):
			ctrl.Bind(wx.EVT_CHOICE, lambda e: self.rellenar())
		self.busqueda.Bind(wx.EVT_TEXT, lambda e: self.rellenar())
		self.lista.Bind(wx.EVT_LIST_ITEM_FOCUSED, self._alEnfocar)
		self.lista.Bind(wx.EVT_LIST_ITEM_CHECKED, self._alMarcar)
		self.lista.Bind(wx.EVT_LIST_ITEM_UNCHECKED, self._alMarcar)
		self.lista.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.info(None))
		self.bDescargar.Bind(wx.EVT_BUTTON, self.descargar)
		self.bEliminar.Bind(wx.EVT_BUTTON, self.eliminar)
		self.bCancelar.Bind(wx.EVT_BUTTON, self.cancelarDescargas)
		self.bCatalogo.Bind(wx.EVT_BUTTON, self.actualizarCatalogo)
		self.bInfo.Bind(wx.EVT_BUTTON, self.info)
		self.bPreferido.Bind(wx.EVT_BUTTON, self.preferido)
		self.bVerificar.Bind(wx.EVT_BUTTON, self.verificar)
		self.bExportar.Bind(wx.EVT_BUTTON, self.exportar)
		self.bImportar.Bind(wx.EVT_BUTTON, self.importar)
		self.bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.bPausar.Bind(wx.EVT_BUTTON, lambda e: self.pausarTarea())
		self.bReanudar.Bind(wx.EVT_BUTTON, lambda e: self.reanudarTarea())
		self.bError.Bind(wx.EVT_BUTTON, lambda e: self.detalleError())
		self.bLimpiar.Bind(wx.EVT_BUTTON, lambda e: self.menuLimpiar(self.bLimpiar))
		self.tareas.Bind(wx.EVT_LIST_ITEM_FOCUSED, lambda e: (e.Skip(), self._actualizarBotonesTareas()))
		self.tareas.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.detalleError())
		self.tareas.Bind(wx.EVT_CONTEXT_MENU, self._menuTareas)
		self.Bind(wx.EVT_CLOSE, self._alCerrar)

		self._ponerAyudas()
		instalarAyuda(self)
		self.temporizador = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._tick, self.temporizador)
		self.cargarDatos(inicial=True)
		self.temporizador.Start(500)
		self.lista.SetFocus()

	def _ponerAyudas(self) -> None:
		"""Textos de Control+H: para qué sirve cada control, qué pasa al usarlo y qué se aconseja."""
		ponerAyuda(self.filtroOrigen, _("Muestra solo los modelos que traducen desde este idioma. «Todos» quita el filtro. "
			"No cambia nada de lo instalado; solo lo que ve en la lista."))
		ponerAyuda(self.filtroDestino, _("Muestra solo los modelos que traducen hacia este idioma. Al abrir se elige el "
			"idioma de destino configurado, que suele ser lo que necesita."))
		ponerAyuda(self.filtroProveedor, _("Filtra por la procedencia de los modelos. Firefox: los más rápidos y ligeros, "
			"aconsejados para la traducción simultánea. OPUS-MT: la mayor variedad de idiomas. Argos: alternativa con buena "
			"calidad. Detector: mejora la detección automática del idioma; aconsejado, el preciso."))
		ponerAyuda(self.filtroMostrar, _("«Recomendados e instalados» enseña, por cada par y proveedor, la mejor opción para "
			"empezar. «Todos los compatibles» añade variantes grandes, más lentas. Aconsejado: Recomendados."))
		ponerAyuda(self.busqueda, _("Escriba parte del nombre de un idioma o del identificador para filtrar la lista mientras escribe."))
		ponerAyuda(self.lista, _("Lista de modelos. Espacio marca o desmarca; Control+A marca todos y Control+Mayúsculas+A "
			"los desmarca; Intro abre la información; flechas izquierda y derecha o Control+1 a 9 leen cada columna. "
			"Después use Descargar marcados o Quitar marcados."))
		ponerAyuda(self.resumen, _("Resumen de la lista: cuántos modelos hay, cuántos ha marcado, si el par elegido necesita "
			"dos modelos encadenados y la fecha del catálogo."))
		ponerAyuda(self.bDescargar, _("Descarga e instala los modelos marcados (o el enfocado si no hay marcas); los que ya "
			"están instalados o descargándose se omiten. Necesita "
			"Internet solo durante la descarga; después funcionan sin conexión. Puede seguir trabajando mientras descarga."))
		ponerAyuda(self.bEliminar, _("Borra del disco los modelos instalados que haya marcado (o el enfocado si no hay marcas); los "
			"que no estén instalados se omiten. Pide confirmación. Podrá volver "
			"a descargarlos cuando quiera."))
		ponerAyuda(self.bCancelar, _("Detiene todas las descargas en curso. Podrá reanudarlas después desde la lista de descargas."))
		ponerAyuda(self.bCatalogo, _("Consulta en Internet los modelos que ofrecen Firefox, OPUS-MT y Argos. Aconsejado de vez "
			"en cuando para ver idiomas nuevos. No envía ningún texto suyo."))
		ponerAyuda(self.bInfo, _("Muestra los detalles del modelo enfocado: origen, tamaño, licencia y atribución. También con Intro en la lista."))
		ponerAyuda(self.bPreferido, _("Si tiene varios modelos para el mismo par, este será el que se use. Sin preferido, "
			"XeTranslate elige el más rápido según la familia preferida de las opciones. En los multilingües pregunta para qué "
			"idiomas; no hace falta para los pares sin otro modelo directo."))
		ponerAyuda(self.bVerificar, _("Comprueba que los archivos del modelo enfocado no están dañados. Si falla, quítelo y vuelva a descargarlo."))
		ponerAyuda(self.bExportar, _("Guarda el modelo enfocado en un archivo .xtmodel para instalarlo en otro equipo sin Internet."))
		ponerAyuda(self.bImportar, _("Instala un modelo desde un archivo .xtmodel creado con Exportar. No necesita Internet."))
		ponerAyuda(self.tareas, _("Todas las descargas y tareas: en curso, en pausa, con error y completadas, con su progreso, "
			"velocidad y tiempo restante. Se actualiza sola sin mover el cursor. Intro muestra el detalle de un error; la tecla "
			"Aplicaciones abre un menú con las acciones posibles para la descarga enfocada."))
		ponerAyuda(self.bPausar, _("Detiene la descarga enfocada conservando lo ya descargado. Solo disponible mientras está en "
			"cola o en curso. Útil si necesita la conexión para otra cosa."))
		ponerAyuda(self.bReanudar, _("Continúa la descarga enfocada desde donde se quedó (en pausa, cancelada o con error). "
			"Si el servidor ya no permite continuar, empieza de nuevo automáticamente."))
		ponerAyuda(self.bError, _("Explica en lenguaje llano qué ha fallado en la descarga enfocada y qué puede hacer."))
		ponerAyuda(self.bLimpiar, _("Quita entradas terminadas de la lista: completadas, con error o canceladas, en pausa, o "
			"todas. No borra ningún modelo instalado."))
		ponerAyuda(self.bCerrar, _("Cierra el gestor. Las descargas continúan y NVDA avisará al terminar."))

	# ------------------------------------------------------------ datos
	def cargarDatos(self, inicial: bool = False) -> None:
		try:
			catalogo = self.xt.catalog_list()
			self.entradas = catalogo.get("entries", [])
			self.fechaCatalogo = catalogo.get("updated", "")
			idiomas = self.xt.languages()
		except XeTranslateError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			self.entradas = []
			idiomas = []
		previoO = self._valor(self.filtroOrigen, getattr(self, "_codigosOrigen", None))
		previoD = self._valor(self.filtroDestino, getattr(self, "_codigosDestino", None))
		lista = sorted(((nombreIdioma(i["code"], i["name"]), i["code"]) for i in idiomas), key=lambda x: x[0].lower())
		self._codigosOrigen = [FILTRO_TODOS] + [c for _n, c in lista]
		self._codigosDestino = list(self._codigosOrigen)
		nombres = [_("Todos")] + [n for n, _c in lista]
		self.filtroOrigen.SetItems(nombres)
		self.filtroDestino.SetItems(nombres)
		if inicial:
			previoO = FILTRO_TODOS
			previoD = configuracion.destino()
			self.filtroProveedor.SetSelection(0)
			self.filtroMostrar.SetSelection(0)
		self._seleccionar(self.filtroOrigen, self._codigosOrigen, previoO)
		self._seleccionar(self.filtroDestino, self._codigosDestino, previoD)
		self.rellenar()

	@staticmethod
	def _valor(ctrl, codigos):
		if not codigos:
			return FILTRO_TODOS
		i = ctrl.GetSelection()
		return codigos[i] if 0 <= i < len(codigos) else FILTRO_TODOS

	@staticmethod
	def _seleccionar(ctrl, codigos, codigo):
		ctrl.SetSelection(codigos.index(codigo) if codigo in codigos else 0)

	def _filtradas(self) -> list:
		o = self._valor(self.filtroOrigen, self._codigosOrigen)
		d = self._valor(self.filtroDestino, self._codigosDestino)
		prov = self.opcionesProveedor[max(0, self.filtroProveedor.GetSelection())]
		modo = self.opcionesMostrar[max(0, self.filtroMostrar.GetSelection())]
		texto = self.busqueda.GetValue().strip().lower()
		res = []
		for e in self.entradas:
			detector = e.get("provider") in DETECTORES
			if prov != FILTRO_TODOS and ("detector" if detector else e.get("provider")) != prov:
				continue
			if not detector:
				if o != FILTRO_TODOS and not self._admite(e, "src", o):
					continue
				if d != FILTRO_TODOS and not self._admite(e, "tgt", d):
					continue
			if modo == "instalados" and not e.get("installed"):
				continue
			if modo == "disponibles" and e.get("installed"):
				continue
			if modo in ("recomendados", "todos") and e.get("compatibility") == "incompatible" and not e.get("installed"):
				continue
			if texto and texto not in (self._textoPar(e) + " " + e.get("id", "")).lower():
				continue
			res.append(e)
		if modo == "recomendados":
			res = self._recomendados(res)
		return sorted(res, key=lambda e: (not e.get("installed"), self._textoPar(e).lower(), e.get("provider", ""), -float(e.get("chrf") or 0)))

	@staticmethod
	def _admite(e, lado: str, codigo: str) -> bool:
		"""Cierto si la entrada traduce desde (src) o hacia (tgt) el idioma: los multilingües («*») instalados
		lo saben por su lista de idiomas; los del catálogo, que aún no la tienen, se muestran siempre."""
		valor = e.get(lado)
		if valor != "*":
			return valor == codigo
		lista = e.get(lado + "_langs")
		return codigo in lista if lista else True

	@staticmethod
	def _recomendados(entradas: list) -> list:
		"""Por par y proveedor: lo instalado y la mejor variante compatible (rápida y de calidad)."""
		# OPUS-MT tiny: casi la misma calidad que los normales y varias veces más rápido, lo mejor para la voz.
		rango_variante = {"base-memory": 0, "tiny": 1, "base": 2, "big": 3}
		mejores: dict = {}
		res = [e for e in entradas if e.get("installed") or e.get("provider") in DETECTORES or e.get("builtin")]
		for e in entradas:
			if e.get("installed") or e.get("provider") in DETECTORES or e.get("compatibility") == "incompatible":
				continue
			# Los modelos de grupo de OPUS-MT (cientos) solo se ven en «Todos los compatibles».
			if e.get("variant") == "big" or e.get("group"):
				continue
			k = (e.get("src"), e.get("tgt"), e.get("provider"))
			clave = (rango_variante.get(e.get("variant"), 2), -float(e.get("chrf") or 0))
			if k not in mejores or clave < mejores[k][0]:
				mejores[k] = (clave, e)
		for _c, e in mejores.values():
			if e not in res:
				res.append(e)
		return res

	@staticmethod
	def _textoPar(e) -> str:
		if e.get("provider") == "fasttext":
			# Translators: Description of the language detector entry.
			return _("Detección de idioma (176 idiomas)")
		if e.get("provider") == "eldc":
			# Translators: Description of the precise language detector entry.
			return _("Detección de idioma precisa (176 idiomas, recomendada)")
		if e.get("provider") == "nllb":
			# Translators: Name of the NLLB-200 multilingual model in the model manager.
			return _("NLLB-200: 200 idiomas, traducción directa entre ellos")
		if e.get("provider") == "m2m100":
			# Translators: Name of the M2M-100 multilingual model in the model manager.
			return _("M2M-100: 100 idiomas, traducción directa entre ellos")
		if e.get("provider") == "small100":
			# Translators: Name of the SMaLL-100 multilingual model in the model manager.
			return _("SMaLL-100: 100 idiomas, más ligero y rápido que M2M-100")
		if e.get("group"):
			# Translators: Name of an OPUS-MT group model; {o} and {d} are a language or a language group.
			grupo = e.get("name", "").split(" → ")
			if len(grupo) == 2:
				return _("{o} → {d} (modelo de grupo)").format(o=grupo[0], d=grupo[1])
		return "{} → {}".format(nombreIdioma(e.get("src", ""), e.get("src_name", "")), nombreIdioma(e.get("tgt", ""), e.get("tgt_name", "")))

	def _textoEstado(self, e) -> str:
		t = self._estadoTareas.get(e.get("id"))
		if t:
			if t["state"] in ("queued",):
				# Translators: Model state: waiting in the download queue.
				return _("En cola")
			if t["state"] == "running":
				if t.get("total"):
					# Translators: Model state with progress percentage.
					return _("{etapa} {p} %").format(etapa=self._etapa(t["stage"]), p=int(t["fraction"] * 100))
				return self._etapa(t["stage"])
		if e.get("installed"):
			# Translators: Model state.
			return _("Instalado")
		if e.get("compatibility") == "incompatible":
			# Translators: Model state with reason.
			return _("No compatible: {motivo}").format(motivo=e.get("reason") or "")
		# Translators: Model state.
		return _("Disponible")

	@staticmethod
	def _etapa(codigo: str) -> str:
		return {
			"en_cola": _("En cola"), "descargando": _("Descargando"), "verificando": _("Verificando"),
			"extrayendo": _("Extrayendo"), "convirtiendo": _("Convirtiendo"), "probando": _("Probando"),
			"activando": _("Activando"), "terminado": _("Terminado"), "error": _("Error"), "cancelado": _("Cancelado"),
			"exportando": _("Exportando"),
		}.get(codigo, codigo)

	def _filaTextos(self, e) -> list:
		"""Textos de la fila en el orden de las columnas configuradas."""
		d = self._filaDatos(e)
		return [d[k] for k in self._cols]

	def _filaDatos(self, e) -> dict:
		version = e.get("version", "")
		if e.get("variant") and e.get("variant") not in ("base", "lid176"):
			version = f"{version} ({e.get('variant')})"
		chrf = e.get("chrf") or 0
		return {
			"par": self._textoPar(e), "proveedor": _etiquetaProveedor(e.get("provider", "")), "version": version,
			"tamano": tamanoLegible(int(e.get("size") or e.get("size_on_disk") or 0)), "estado": self._textoEstado(e),
			"calidad": f"{float(chrf):.3f}".replace(".", ",") if chrf else "",
		}

	def rellenar(self) -> None:
		"""Rellena la lista conservando el elemento enfocado y las marcas."""
		idEnfocado = None
		marcados = set()
		foco = self.lista.GetFocusedItem()
		if 0 <= foco < len(self.visibles):
			idEnfocado = self.visibles[foco].get("id")
		for i, e in enumerate(self.visibles):
			if self.lista.IsItemChecked(i):
				marcados.add(e.get("id"))
		self.visibles = self._filtradas()
		self.lista.Freeze()
		try:
			self.lista.DeleteAllItems()
			nuevoFoco = 0
			for i, e in enumerate(self.visibles):
				textos = self._filaTextos(e)
				self.lista.InsertItem(i, textos[0])
				for c in range(1, len(textos)):
					self.lista.SetItem(i, c, textos[c])
				if e.get("id") in marcados:
					self.lista.CheckItem(i, True)
				if e.get("id") == idEnfocado:
					nuevoFoco = i
			if self.visibles:
				self.lista.Focus(nuevoFoco)
				self.lista.Select(nuevoFoco)
		finally:
			self.lista.Thaw()
		self._actualizarResumen()

	def _actualizarResumen(self) -> None:
		n = len(self.visibles)
		marcados = len(self._marcados())
		instalados = sum(1 for e in self.entradas if e.get("installed"))
		partes = [
			# Translators: Summary line of the model manager.
			_("{n} modelos en la lista, {m} marcados, {i} instalados en total.").format(n=n, m=marcados, i=instalados),
		]
		o = self._valor(self.filtroOrigen, self._codigosOrigen)
		d = self._valor(self.filtroDestino, self._codigosDestino)
		if o != FILTRO_TODOS and d != FILTRO_TODOS and o != d:
			try:
				ruta = self.xt.resolve_route(o, d)
				if not ruta.get("direct"):
					# Translators: The pair is covered by chaining two installed models.
					partes.append(_("Este par requiere dos modelos: se traducirá a través de {p}.").format(
						p=nombreIdioma(ruta["languages"][1])))
				else:
					partes.append(_("Par instalado: {m}.").format(m=ruta["stages"][0]["model"]))
			except XeTranslateError:
				if not any(e.get("src") == o and e.get("tgt") == d for e in self.entradas):
					# Translators: No direct model exists for the pair.
					partes.append(_("No hay modelo directo para este par; instale dos modelos que pasen por otro idioma (por ejemplo, el inglés) o "
						"un multilingüe (SMaLL-100, M2M-100 o NLLB-200), que traduce directamente."))
		fecha = getattr(self, "fechaCatalogo", "")
		# Translators: Date of the last catalog update.
		partes.append(_("Catálogo actualizado: {f}.").format(f=fecha) if fecha else _("Catálogo sin actualizar: pulse Actualizar catálogo."))
		self.resumen.SetValue(" ".join(partes))

	def _marcados(self) -> list:
		return [self.visibles[i] for i in range(self.lista.GetItemCount()) if self.lista.IsItemChecked(i) and i < len(self.visibles)]

	def _enfocado(self):
		i = self.lista.GetFocusedItem()
		return self.visibles[i] if 0 <= i < len(self.visibles) else None

	# ------------------------------------------------------------ eventos de lista
	def _alEnfocar(self, evt):
		evt.Skip()

	def _alMarcar(self, evt):
		self._actualizarResumen()
		evt.Skip()

	# ------------------------------------------------------------ acciones
	def _pedidos(self) -> list:
		"""Los modelos marcados; el enfocado solo cuenta si no hay ninguna marca."""
		e = self._enfocado()
		return self._marcados() or ([e] if e else [])

	def _repartir(self, pedidos: list, descargar: bool) -> tuple:
		"""(los que admiten la acción, frase con los que se omiten y por qué).

		Se pregunta a la DLL en ese momento: la lista puede haberse quedado atrás si algo terminó o se quitó."""
		instalados = {m.get("id") for m in self.xt.installed().get("models", [])}
		enCurso = {t["target"] for t in self.xt.tasks() if t["state"] in ("queued", "running")}
		validos, enMarcha, sobran, incompatibles = [], 0, 0, 0
		for e in pedidos:
			if e["id"] in enCurso:
				enMarcha += 1
			elif (e["id"] in instalados) == descargar:
				sobran += 1
			elif descargar and e.get("compatibility") == "incompatible":
				incompatibles += 1
			else:
				validos.append(e)
		frases = []
		if sobran:
			frases.append(
				# Translators: Checked models that are skipped when downloading because they are already installed.
				(_("Ya instalados, no se vuelven a descargar: {n}.") if descargar
				# Translators: Checked models that are skipped when removing because they are not installed.
				else _("Sin instalar, no hay nada que quitar: {n}.")).format(n=sobran))
		if enMarcha:
			# Translators: Checked models that are skipped because a download or installation is running for them.
			frases.append(_("Con una descarga en curso: {n}.").format(n=enMarcha))
		if incompatibles:
			# Translators: Checked models that are skipped when downloading because they are not compatible.
			frases.append(_("No compatibles: {n}.").format(n=incompatibles))
		return validos, " ".join(frases)

	def _desmarcar(self, ids) -> None:
		for i, e in enumerate(self.visibles):
			if e.get("id") in ids and i < self.lista.GetItemCount():
				self.lista.CheckItem(i, False)

	def descargar(self, evt):
		pedidos = self._pedidos()
		if not pedidos:
			# Translators: Nothing to download.
			gui.messageBox(_("Marque con Espacio los modelos disponibles que quiera descargar."), _("Descargar"), wx.OK, self)
			return
		try:
			validos, omitidos = self._repartir(pedidos, True)
			if not validos:
				# Translators: None of the chosen models can be downloaded; the reasons follow.
				gui.messageBox(_("No hay nada que descargar.") + " " + omitidos, _("Descargar"), wx.OK, self)
				return
			total = sum(int(e.get("size") or 0) for e in validos)
			desconocidos = sum(1 for e in validos if not e.get("size"))
			texto = _("Se descargarán {n} modelos ({t}{extra}). Necesita conexión a Internet; después funcionarán sin conexión. ¿Continuar?").format(
				n=len(validos), t=tamanoLegible(total),
				extra=_(" más {k} de tamaño desconocido").format(k=desconocidos) if desconocidos else "")
			if omitidos:
				texto = omitidos + "\n\n" + texto
			libre = int(self.xt.installed().get("disk_free") or 0)
			if libre and total > libre:
				# Translators: Warning before downloading; {l} is the free disk space.
				texto = _("Atención: puede que no quepan. Solo hay {l} libres en el disco.").format(l=tamanoLegible(libre)) + "\n\n" + texto
			if gui.messageBox(texto, _("Descargar modelos"), wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
				return
			# Mientras se respondía pudo terminar o empezar otra descarga.
			validos, omitidos = self._repartir(validos, True)
			iniciados, fallos = self._lanzarDescargas([e["id"] for e in validos])
		except XeTranslateError as e:
			gui.messageBox(self._explicarFalloDescarga(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		if iniciados:
			self.plugin.vigilarTareas()
			self._desmarcar(iniciados)
			self.plugin.interceptor.anunciar(_("Descargando {n} modelos. Le avisaré al terminar.").format(n=len(iniciados)))
		elif not fallos:
			gui.messageBox(_("No hay nada que descargar.") + " " + omitidos, _("Descargar"), wx.OK, self)
		self._tick(None)
		if fallos:
			# Translators: Some downloads could not be started; {l} is the list of models with the reason.
			gui.messageBox(_("No se pudieron descargar:\n{l}").format(l="\n".join(fallos)), _("Error"), wx.OK | wx.ICON_ERROR, self)

	def _lanzarDescargas(self, ids: list) -> tuple:
		"""(ids encargados, fallos). Si la DLL rechaza el lote por un modelo, los demás se descargan igualmente."""
		if not ids:
			return [], []
		try:
			self.xt.download(ids)
			return ids, []
		except XeTranslateError as e:
			# 13: ya no está en el catálogo; 16: no compatible. El resto de errores afecta a todos.
			if e.code not in (13, 16):
				raise
		iniciados, fallos = [], []
		for i in ids:
			try:
				self.xt.download([i])
				iniciados.append(i)
			except XeTranslateError as e:
				if e.code not in (13, 16):
					raise
				fallos.append(f"{i}: " + (_("El servidor ya no ofrece este archivo.") if e.code == 13 else _("Este modelo no es compatible con XeTranslate.")))
		return iniciados, fallos

	@staticmethod
	def _explicarFalloDescarga(e) -> str:
		if e.code == 9:
			# Translators: Shown when trying to download with the Internet connection disabled in the options.
			return _("La conexión a Internet de XeTranslate está desactivada. Actívela en Opciones, «Permitir conexión a Internet para "
				"descargar modelos», y vuelva a intentarlo.")
		return str(e)

	def eliminar(self, evt):
		pedidos = self._pedidos()
		if not pedidos:
			gui.messageBox(_("Marque con Espacio los modelos instalados que quiera quitar."), _("Quitar"), wx.OK, self)
			return
		try:
			validos, omitidos = self._repartir(pedidos, False)
			if not validos:
				# Translators: None of the chosen models can be removed; the reasons follow.
				gui.messageBox(_("No hay nada que quitar.") + " " + omitidos, _("Quitar"), wx.OK, self)
				return
			nombres = "\n".join(f"{self._textoPar(e)} ({e.get('id')})" for e in validos)
			# Translators: Confirmation before deleting models.
			texto = _("Se borrarán del disco estos {n} modelos. No se puede deshacer; podrá volver a descargarlos.\n\n{lista}\n\n¿Quitar los modelos?").format(
				n=len(validos), lista=nombres)
			# Los importados que no están en el catálogo llegan con los datos de su manifiesto.
			importados = sum(1 for e in validos if e.get("installed_at"))
			if importados:
				# Translators: Warning before removing models imported from a package that are not in the catalog.
				texto = _("Atención: {n} se importaron de un paquete y no están en el catálogo; para recuperarlos necesitará ese paquete.").format(
					n=importados) + "\n\n" + texto
			if omitidos:
				texto = omitidos + "\n\n" + texto
			if gui.messageBox(texto, _("Quitar modelos"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self) != wx.YES:
				return
			res = self.xt.remove([e["id"] for e in validos])
		except XeTranslateError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		quitados = [r for r in res if r.get("ok")]
		# 4: ya no estaba instalado (se quitó mientras se respondía): es lo que se pedía, no un error.
		fallos = [r for r in res if not r.get("ok") and r.get("error_code") != 4]
		foco = max(0, self.lista.GetFocusedItem())
		idFoco = (self._enfocado() or {}).get("id")
		self._desmarcar({r["id"] for r in res} - {r["id"] for r in fallos if not r.get("pending")})
		self.plugin.alCambiarModelos()
		self.cargarDatos()
		if self.visibles and (self._enfocado() or {}).get("id") != idFoco:
			# El enfocado ya no está en la lista: el foco queda en el que ocupa su lugar.
			foco = min(foco, len(self.visibles) - 1)
			self.lista.Select(self.lista.GetFocusedItem(), False)
			self.lista.Focus(foco)
			self.lista.Select(foco)
		if quitados or not fallos:
			self.plugin.interceptor.anunciar(_("Quitados {n} modelos; liberados {t}.").format(
				n=len(quitados), t=tamanoLegible(sum(int(r.get("freed") or 0) for r in quitados))))
		if fallos:
			gui.messageBox(_("No se pudieron quitar: {l}").format(l="\n" + "\n".join(f"{r['id']}: {self._motivoNoQuitado(r)}" for r in fallos)),
				_("Quitar"), wx.OK | wx.ICON_WARNING, self)

	@staticmethod
	def _motivoNoQuitado(r: dict) -> str:
		if r.get("pending"):
			# Translators: A model could not be fully deleted because another program is using its files.
			return _("algún archivo está en uso; ya no se usará y se terminará de borrar al reiniciar NVDA.")
		if r.get("error_code") == 12:
			# Translators: A model could not be removed because it is being downloaded or installed.
			return _("se está descargando o instalando; espere a que termine o cancélelo.")
		return r.get("error") or ""

	def cancelarDescargas(self, evt):
		activas = [t for t in self._estadoTareas.values() if t["state"] in ("queued", "running")]
		if not activas:
			gui.messageBox(_("No hay descargas activas."), _("Cancelar descargas"), wx.OK, self)
			return
		for t in activas:
			try:
				self.xt.task_cancel(t["id"])
			except XeTranslateError:
				pass
		self.plugin.interceptor.anunciar(_("Cancelando {n} descargas.").format(n=len(activas)))

	def actualizarCatalogo(self, evt):
		try:
			self.xt.catalog_refresh()
		except XeTranslateError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin.vigilarTareas()
		self.plugin.interceptor.anunciar(_("Actualizando el catálogo..."))

	def info(self, evt):
		e = self._enfocado()
		if not e:
			return
		try:
			datos = self.xt.model_info(e["id"])
		except XeTranslateError as err:
			gui.messageBox(str(err), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		cat = datos.get("catalog") or {}
		man = datos.get("manifest") or {}
		lineas = [
			_("Identificador: {v}").format(v=e["id"]),
			_("Par: {v}").format(v=self._textoPar(e)),
			_("Proveedor: {v}").format(v=_etiquetaProveedor(e.get("provider", ""))),
			_("Versión: {v}").format(v=e.get("version", "")),
			_("Variante: {v}").format(v=e.get("variant", "")),
			_("Estado: {v}").format(v=self._textoEstado(e)),
			_("Licencia: {v}").format(v=cat.get("license") or man.get("license", "")),
			_("Origen de la descarga: {v}").format(v=cat.get("url") or man.get("source_url", "")),
			_("Tamaño de la descarga: {v}").format(v=tamanoLegible(int(cat.get("size") or man.get("download_size") or 0))),
		]
		if datos.get("installed"):
			lineas += [
				_("Ocupa en disco: {v}").format(v=tamanoLegible(int(datos.get("size_on_disk") or 0))),
				_("Carpeta: {v}").format(v=datos.get("path", "")),
				_("Arquitectura: {v}").format(v=man.get("architecture", "")),
				_("Cálculo: {v}").format(v=man.get("compute_type", "")),
				_("Instalado: {v}").format(v=man.get("installed_at", "")),
				_("SHA-256 de la descarga: {v}").format(v=man.get("download_sha256", "")),
				_("Cargado en memoria: {v}").format(v=_("sí") if datos.get("loaded") else _("no")),
			]
		if cat.get("notes"):
			lineas.append(_("Notas: {v}").format(v=cat["notes"]))
		if cat.get("reason"):
			lineas.append(_("Motivo: {v}").format(v=cat["reason"]))
		if datos.get("license_text"):
			lineas += ["", _("Texto de la licencia:"), datos["license_text"]]
		if datos.get("readme"):
			lineas += ["", _("Atribución (README):"), datos["readme"]]
		DialogoTexto(self, _("Información del modelo"), "\n".join(lineas)).ShowModal()

	def preferido(self, evt):
		e = self._enfocado()
		if not e or not e.get("installed") or e.get("provider") in DETECTORES:
			gui.messageBox(_("Sitúese en un modelo de traducción instalado."), _("Usar como preferido"), wx.OK, self)
			return
		if "*" in (e["src"], e["tgt"]):
			self._preferidoMultilingue(e)
			return
		try:
			self.xt.set_preferred_model(e["src"], e["tgt"], e["id"])
		except XeTranslateError as err:
			gui.messageBox(str(err), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin.guardarPreferido(e["src"], e["tgt"], e["id"])
		self.plugin.interceptor.anunciar(_("Preferido para {par}: {m}").format(par=self._textoPar(e), m=e["id"]))

	def _alcancesPreferido(self, e) -> list:
		"""Para qué pares puede preferirse un multilingüe: [(origen, destino, texto)], del más concreto al más general.

		Usa los idiomas elegidos en los filtros del gestor; «*» significa cualquier idioma."""
		o = e["src"] if e["src"] != "*" else self._valor(self.filtroOrigen, self._codigosOrigen)
		d = e["tgt"] if e["tgt"] != "*" else self._valor(self.filtroDestino, self._codigosDestino)
		res = []
		if o != "*" and d != "*" and o != d and self._admite(e, "src", o) and self._admite(e, "tgt", d):
			# Translators: Scope of a preferred multilingual model: a single language pair.
			res.append((o, d, _("Solo de {o} a {d}").format(o=nombreIdioma(o), d=nombreIdioma(d))))
		if e["src"] == "*" and d != "*" and self._admite(e, "tgt", d):
			# Translators: Scope of a preferred multilingual model: from any language to one language.
			res.append(("*", d, _("De cualquier idioma a {d}").format(d=nombreIdioma(d))))
		if e["tgt"] == "*" and o != "*" and self._admite(e, "src", o):
			# Translators: Scope of a preferred multilingual model: from one language to any language.
			res.append((o, "*", _("De {o} a cualquier idioma").format(o=nombreIdioma(o))))
		if e["src"] == "*" and e["tgt"] == "*":
			# Translators: Scope of a preferred multilingual model: every language pair.
			res.append(("*", "*", _("De cualquier idioma a cualquier idioma")))
		return res

	def _cambiosPreferido(self, e, o: str, d: str, guardados: dict) -> list:
		"""Cambios (origen, destino, modelo) para que el modelo se use en todo el alcance elegido.

		En el núcleo gana el preferido más concreto, así que se quitan los anteriores que el nuevo alcance abarca
		(si el modelo tiene esos idiomas): manda siempre lo último que se eligió."""
		cambios = [(o, d, e["id"])]
		for clave in guardados:
			o2, sep, d2 = clave.partition(">")
			if not sep or (o2, d2) == (o, d):
				continue
			admite = (o2 == "*" or self._admite(e, "src", o2)) and (d2 == "*" or self._admite(e, "tgt", d2))
			if o in ("*", o2) and d in ("*", d2) and admite:
				cambios.append((o2, d2, ""))
			elif o != "*" and d == "*" and o2 == "*" and d2 not in ("*", o) and self._admite(e, "tgt", d2):
				# «*>d2» gana a «o>*»: el par común se fija aparte, sin tocar los demás orígenes.
				cambios.append((o, d2, e["id"]))
		return cambios

	def _preferidoMultilingue(self, e) -> None:
		"""Un multilingüe no tiene un par propio: se pregunta para qué idiomas se prefiere."""
		alcances = self._alcancesPreferido(e)
		guardados = configuracion.preferidos()
		# Translators: Choice that removes the preference of a multilingual model.
		textos = [a[2] for a in alcances] + [_("Solo cuando no haya otro modelo directo (lo normal)")]
		actual = next((i for i, (o, d, _t) in enumerate(alcances) if guardados.get(f"{o}>{d}") == e["id"]), len(alcances))
		dlg = wx.SingleChoiceDialog(self,
			# Translators: Question when a multilingual model is made the preferred one.
			_("Este modelo ya traduce directamente, sin pasar por el inglés, los pares que no tienen otro modelo directo. Si lo "
				"prefiere, se usará también en lugar de los demás, que suelen ser más rápidos. ¿Cuándo quiere usarlo?"),
			_("Usar como preferido"), textos)
		dlg.SetSelection(actual)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			i = dlg.GetSelection()
		finally:
			dlg.Destroy()
		if i < len(alcances):
			cambios = self._cambiosPreferido(e, alcances[i][0], alcances[i][1], guardados)
		else:
			cambios = [(*k.split(">", 1), "") for k, m in guardados.items() if m == e["id"] and ">" in k]
		try:
			for o, d, modelo in cambios:
				self.xt.set_preferred_model(o, d, modelo)
				self.plugin.guardarPreferido(o, d, modelo)
		except XeTranslateError as err:
			gui.messageBox(str(err), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self._actualizarResumen()
		# Translators: Announced after choosing when to use a multilingual model; {m} is the model and {c} the choice.
		self.plugin.interceptor.anunciar(_("{m}: {c}").format(m=_etiquetaProveedor(e.get("provider", "")), c=textos[i]))

	def verificar(self, evt):
		e = self._enfocado()
		if not e or not e.get("installed"):
			gui.messageBox(_("Sitúese en un modelo instalado."), _("Verificar"), wx.OK, self)
			return
		try:
			with wx.BusyCursor():
				r = self.xt.verify(e["id"])
		except XeTranslateError as err:
			gui.messageBox(str(err), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		lineas = [r.get("message", "")] + [
			f"{f['file']}: " + (_("correcto") if f.get("ok") else f.get("problem", "")) for f in r.get("files", [])
		]
		DialogoTexto(self, _("Verificación"), "\n".join(lineas)).ShowModal()

	def exportar(self, evt):
		e = self._enfocado()
		if not e or not e.get("installed"):
			gui.messageBox(_("Sitúese en un modelo instalado."), _("Exportar"), wx.OK, self)
			return
		nombre = e["id"].replace(":", "_").replace("/", "_").replace("@", "_") + ".xtmodel"
		with wx.FileDialog(self, _("Exportar paquete de modelo"), defaultFile=nombre,
				wildcard=_("Paquetes de XeTranslate (*.xtmodel)|*.xtmodel"), style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		try:
			self.xt.export_package(e["id"], ruta)
		except XeTranslateError as err:
			gui.messageBox(str(err), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin.vigilarTareas()

	def importar(self, evt):
		with wx.FileDialog(self, _("Importar paquete de modelo"), wildcard=_("Paquetes de XeTranslate (*.xtmodel)|*.xtmodel"),
				style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		try:
			self.xt.import_package(ruta)
		except XeTranslateError as err:
			gui.messageBox(str(err), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin.vigilarTareas()

	# ------------------------------------------------------------ progreso
	def _tick(self, evt):
		try:
			tareas = self.xt.tasks()
		except (XeTranslateError, AttributeError):
			return
		anterior = self._estadoTareas
		self._estadoTareas = {t["target"]: t for t in tareas}
		cambio = False
		for t in tareas:
			previa = anterior.get(t["target"])
			if previa and previa["state"] in ("queued", "running") and t["state"] in ("done", "failed", "cancelled"):
				cambio = True
		self._rellenarTareas(tareas)
		if cambio:
			self.cargarDatos()
		else:
			# Solo se actualiza el texto de la columna Estado: el foco no se mueve.
			col = self._cols.index("estado") if "estado" in self._cols else -1
			for i, e in enumerate(self.visibles):
				if col >= 0 and (e.get("id") in self._estadoTareas or e.get("id") in anterior):
					nuevo = self._textoEstado(e)
					if self.lista.GetItemText(i, col) != nuevo:
						self.lista.SetItem(i, col, nuevo)
		try:
			inst = self.xt.installed()
			self.espacio.SetLabel(_("Espacio libre en disco: {l}. Ocupado por los modelos: {o}.").format(
				l=tamanoLegible(int(inst.get("disk_free") or 0)), o=tamanoLegible(int(inst.get("total_size") or 0))))
		except XeTranslateError:
			pass

	ESTADOS_TAREA = {
		"queued": lambda: _("En cola"), "running": lambda: _("En curso"), "done": lambda: _("Completada"),
		"cancelled": lambda: _("Cancelada"), "failed": lambda: _("Con error"), "paused": lambda: _("En pausa"),
	}

	def _rellenarTareas(self, tareas: list) -> None:
		# Orden: activas primero, después en pausa, con error y completadas (las más recientes arriba).
		prioridad = {"running": 0, "queued": 1, "paused": 2, "failed": 3, "cancelled": 4, "done": 5}
		tareas = sorted(tareas, key=lambda t: (prioridad.get(t["state"], 9), -t["id"]))
		filas = []
		for t in tareas:
			nombre = _("Catálogo") if t["kind"] == "catalog" else t["target"]
			if t["state"] == "running" and t.get("total"):
				prog = _("{a} de {b} ({p} %)").format(a=tamanoLegible(t["bytes"]), b=tamanoLegible(t["total"]), p=int(t["fraction"] * 100))
			elif t["state"] in ("paused", "failed", "cancelled") and t.get("total"):
				prog = _("{a} de {b}").format(a=tamanoLegible(t["bytes"]), b=tamanoLegible(t["total"]))
			elif t.get("fraction") and t["state"] == "running":
				prog = f"{int(t['fraction'] * 100)} %"
			else:
				prog = ""
			estado = self.ESTADOS_TAREA.get(t["state"], lambda: t["state"])()
			if t["state"] == "running":
				estado = self._etapa(t["stage"])
			vel = (tamanoLegible(int(t["speed"])) + "/s") if t.get("speed") and t["state"] == "running" else ""
			filas.append([nombre, estado, prog, vel, tiempoLegible(t.get("eta_s")) if t["state"] == "running" else ""])
		# Se conserva la tarea enfocada y se actualiza en el sitio para no mover al usuario.
		foco = self.tareas.GetFocusedItem()
		idFoco = self._filasTareas[foco]["id"] if 0 <= foco < len(self._filasTareas) else None
		self._filasTareas = tareas
		while self.tareas.GetItemCount() > len(filas):
			self.tareas.DeleteItem(self.tareas.GetItemCount() - 1)
		for i, f in enumerate(filas):
			if i >= self.tareas.GetItemCount():
				self.tareas.InsertItem(i, f[0])
			for c, v in enumerate(f):
				if self.tareas.GetItemText(i, c) != v:
					self.tareas.SetItem(i, c, v)
		if idFoco is not None:
			for i, t in enumerate(tareas):
				if t["id"] == idFoco and i != foco:
					self.tareas.Focus(i)
					self.tareas.Select(i)
					break
		self._actualizarBotonesTareas()

	def _tareaEnfocada(self):
		i = self.tareas.GetFocusedItem()
		return self._filasTareas[i] if 0 <= i < len(self._filasTareas) else None

	def _actualizarBotonesTareas(self) -> None:
		"""Solo se activan las acciones que tienen sentido para la tarea enfocada."""
		t = self._tareaEnfocada()
		self.bPausar.Enable(bool(t and t.get("pausable")))
		self.bReanudar.Enable(bool(t and t.get("resumable")))
		self.bError.Enable(bool(t and t["state"] in ("failed", "cancelled")))
		hay_terminadas = any(x["state"] in ("done", "failed", "cancelled", "paused") for x in self._filasTareas)
		self.bLimpiar.Enable(hay_terminadas)
		self.bCancelar.Enable(any(x["state"] in ("queued", "running") for x in self._filasTareas))

	def pausarTarea(self) -> None:
		t = self._tareaEnfocada()
		if not t or not t.get("pausable"):
			return
		try:
			self.xt.task_pause(t["id"])
			self.plugin.interceptor.anunciar(_("En pausa: {m}").format(m=t["target"]))
		except XeTranslateError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
		self._tick(None)

	def reanudarTarea(self) -> None:
		t = self._tareaEnfocada()
		if not t or not t.get("resumable"):
			return
		try:
			self.xt.task_resume(t["id"])
			self.plugin.vigilarTareas()
			self.plugin.interceptor.anunciar(_("Reanudando: {m}").format(m=t["target"]))
		except XeTranslateError as e:
			gui.messageBox(self._explicarError(e.code, str(e))[1], _("No se pudo reanudar"), wx.OK | wx.ICON_ERROR, self)
		self._tick(None)

	def cancelarTarea(self) -> None:
		t = self._tareaEnfocada()
		if t and t["state"] in ("queued", "running"):
			try:
				self.xt.task_cancel(t["id"])
			except XeTranslateError:
				pass
			self._tick(None)

	@staticmethod
	def _explicarError(codigo: int, mensaje: str) -> tuple:
		"""(qué ha pasado, qué hacer) en lenguaje llano para cada código de error de la DLL."""
		tabla = {
			8: (_("La descarga se canceló."), _("Pulse Reanudar para continuar donde se quedó.")),
			9: (_("La conexión a Internet de XeTranslate está desactivada."),
				_("Actívela en Opciones, «Permitir conexión a Internet para descargar modelos», y pulse Reanudar.")),
			10: (_("Hubo un problema de red o del servidor (sin conexión, corte o servidor ocupado)."),
				_("Compruebe su conexión y pulse Reanudar: se continuará donde se quedó.")),
			13: (_("El servidor ya no ofrece este archivo."),
				_("Pulse Actualizar catálogo para obtener la versión vigente y descárguela de nuevo.")),
			# Translators: Explanation of a download error and what to do about it.
			12: (_("Este modelo ya se está descargando."), _("Espere a que termine; no hace falta reanudar esta entrada.")),
			5: (_("El archivo descargado está dañado o no coincide con la suma de control publicada."),
				_("Limpie esta entrada y vuelva a descargar el modelo; se descargará de cero.")),
			16: (_("Este modelo no es compatible con XeTranslate."), _("Elija otro modelo para el mismo par de idiomas.")),
			17: (_("No queda espacio suficiente en el disco."), _("Libere espacio (por ejemplo, quitando modelos que no use) y pulse Reanudar.")),
			7: (_("No hay memoria suficiente."), _("Cierre otros programas y vuelva a intentarlo.")),
			11: (_("No se pudo escribir en el disco."), _("Compruebe los permisos de la carpeta de configuración de NVDA y vuelva a intentarlo.")),
			14: (_("Se agotó el tiempo de espera."), _("Pulse Reanudar.")),
		}
		que, hacer = tabla.get(codigo, (_("Se produjo un error inesperado."), _("Pulse Reanudar o vuelva a descargar el modelo.")))
		return que, f"{que}\n{hacer}\n\n{_('Detalle técnico')}: {mensaje}"

	def detalleError(self) -> None:
		t = self._tareaEnfocada()
		if not t or t["state"] not in ("failed", "cancelled"):
			return
		que, texto = self._explicarError(int(t.get("error_code") or 0), t.get("error") or t.get("message") or "")
		lineas = [
			_("Modelo: {m}").format(m=t["target"]),
			_("Estado: {e}").format(e=self.ESTADOS_TAREA.get(t["state"], lambda: t["state"])()),
			_("Etapa en la que ocurrió: {e}").format(e=self._etapa(t.get("stage", ""))),
			_("Descargado: {a} de {b}").format(a=tamanoLegible(t.get("bytes") or 0), b=tamanoLegible(t.get("total") or 0)),
			_("Código de error: {c}").format(c=t.get("error_code")),
			"",
			texto,
		]
		DialogoTexto(self, _("Detalle del error"), "\n".join(lineas)).ShowModal()

	def menuLimpiar(self, ventana) -> None:
		menu = wx.Menu()
		opciones = [
			# Translators: Items of the menu to clear the download history.
			(_("Limpiar &completadas"), "done"), (_("Limpiar con &error o canceladas"), "failed"),
			(_("Limpiar en &pausa (descarta lo descargado)"), "paused"), (_("Limpiar &todas las terminadas"), "all"),
		]
		for etiqueta, filtro in opciones:
			item = menu.Append(wx.ID_ANY, etiqueta)
			self.Bind(wx.EVT_MENU, lambda e, f=filtro: self.limpiar(f), item)
		ventana.PopupMenu(menu)
		menu.Destroy()

	def limpiar(self, filtro: str) -> None:
		try:
			antes = len(self._filasTareas)
			self.xt.tasks_clear(filtro)
			self._tick(None)
			self.plugin.interceptor.anunciar(_("Quitadas {n} entradas del historial.").format(n=max(0, antes - len(self._filasTareas))))
		except XeTranslateError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)

	def _menuTareas(self, evt) -> None:
		"""Menú contextual (tecla Aplicaciones o Mayúsculas+F10) con las acciones válidas para la tarea enfocada."""
		t = self._tareaEnfocada()
		menu = wx.Menu()
		acciones = [
			(_("Pau&sar"), self.pausarTarea, bool(t and t.get("pausable"))),
			(_("Rea&nudar"), self.reanudarTarea, bool(t and t.get("resumable"))),
			(_("&Cancelar esta descarga"), self.cancelarTarea, bool(t and t["state"] in ("queued", "running"))),
			(_("&Detalle del error"), self.detalleError, bool(t and t["state"] in ("failed", "cancelled"))),
		]
		for etiqueta, funcion, activa in acciones:
			item = menu.Append(wx.ID_ANY, etiqueta)
			item.Enable(activa)
			self.Bind(wx.EVT_MENU, lambda e, f=funcion: f(), item)
		menu.AppendSeparator()
		for etiqueta, filtro in ((_("Limpiar &completadas"), "done"), (_("Limpiar con &error o canceladas"), "failed"),
				(_("Limpiar &todas las terminadas"), "all")):
			item = menu.Append(wx.ID_ANY, etiqueta)
			self.Bind(wx.EVT_MENU, lambda e, f=filtro: self.limpiar(f), item)
		self.tareas.PopupMenu(menu)
		menu.Destroy()

	def _alCerrar(self, evt):
		self.temporizador.Stop()
		self.plugin.ventanaAbierta = max(0, self.plugin.ventanaAbierta - 1)
		GestorModelos._instancia = None
		self.Destroy()


class DialogoTexto(wx.Dialog):
	"""Texto largo en un campo de solo lectura navegable con el cursor."""

	def __init__(self, parent, titulo: str, texto: str, copiar: bool = False):
		super().__init__(parent, title=titulo, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of a read-only text field.
		self.texto = sh.addLabeledControl(_("&Detalles:"), wx.TextCtrl, value=texto,
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(640, 380))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		if copiar:
			self.copiar = botones.addButton(self, label=_("&Copiar al portapapeles"))
			self.copiar.Bind(wx.EVT_BUTTON, self._copiar)
			ponerAyuda(self.copiar, _("Copia todo el texto, para pegarlo en un mensaje."))
		cerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		cerrar.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
		sh.addDialogDismissButtons(botones, separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND, proportion=1)
		self.SetSizer(caja)
		caja.Fit(self)
		self.SetEscapeId(wx.ID_CLOSE)
		ponerAyuda(self.texto, _("Texto de solo lectura: recórralo con las flechas. Escape o Cerrar vuelven a la ventana anterior."))
		ponerAyuda(cerrar, _("Cierra esta ventana y vuelve a la anterior. También con Escape."))
		instalarAyuda(self)
		self.CentreOnScreen()
		self.texto.SetFocus()
		self.texto.SetInsertionPoint(0)

	def _copiar(self, evt):
		import api
		decir(_("Copiado al portapapeles") if api.copyToClip(self.texto.GetValue()) else _("No se pudo copiar al portapapeles."))

