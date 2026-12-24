# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Asistente de idiomas y medida de velocidad de los modelos (versión 1.1.3).

El asistente pregunta «¿De qué idiomas quiere traducir?» y descarga lo necesario, sin tener que conocer
familias ni modelos. La medida dice cuánto tarda cada modelo instalado en el equipo del usuario.
"""

from __future__ import annotations

import threading
import time

import gui
import wx
from gui import guiHelper
from logHandler import log

from . import configuracion, planes, sonidos
from .controles import CheckListBoxAccesible, ListaAccesible, ponerAyuda
from .gui_ajustes import _seleccionar, listaIdiomas
from .gui_extras import _DialogoUnico
from .idioma_ui import iniciar as iniciarTraduccion
from .idiomas import DETECTORES, nombreIdioma, tamanoLegible
from .xetranslate import TF_NO_CACHE

iniciarTraduccion()


def _base(codigo: str) -> str:
	return (codigo or "").split("-")[0].lower()


# ====================================================================== asistente de idiomas
class DialogoAsistente(_DialogoUnico):
	"""Elige idiomas y descarga los modelos necesarios sin pasar por el gestor."""

	_instancia = None
	PREFERENCIAS = (planes.LIGERO, planes.CALIDAD)

	def __init__(self, parent, plugin, origenes: tuple = ()):
		# Translators: Title of the language assistant.
		super().__init__(parent, title=_("XeTranslate: asistente de idiomas"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self.xt = plugin.nucleo.xt
		self.entradas: list = []
		self._codigos: list = []
		self._modelos: list = []
		self._marcados = {_base(o) for o in origenes}
		self._tarea = 0
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self._codD, nD = listaIdiomas(plugin)
		# Translators: Labels of the language assistant.
		self.destino = sh.addLabeledControl(_("&Traducir al:"), wx.Choice, choices=nD)
		_seleccionar(self.destino, self._codD, configuracion.destino())
		self.idiomas = sh.addLabeledControl(_("¿De qué &idiomas quiere traducir?"), CheckListBoxAccesible, choices=[], size=(420, 220))
		self.preferencia = sh.addLabeledControl(_("&Prefiero modelos:"), wx.Choice, choices=[
			_("Ligeros y rápidos (aconsejado)"), _("De más calidad, aunque sean más grandes y lentos")])
		self.preferencia.SetSelection(0)
		self.resumen = sh.addLabeledControl(_("&Se descargará:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(620, 100))
		self.activar = sh.addItem(wx.CheckBox(self, label=_("&Activar la traducción simultánea al descargar")))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the language assistant.
		self.bDescargar = botones.addButton(self, label=_("&Descargar"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ahora &no"))
		sh.addDialogDismissButtons(botones, separated=True)
		A = ponerAyuda
		A(self.destino, _("Idioma en el que quiere que NVDA le hable. Normalmente, el suyo."))
		A(self.idiomas, _("Marque con Espacio los idiomas en los que lee contenido. Los que no tienen un modelo directo se "
			"traducen a través del inglés."))
		A(self.preferencia, _("Los ligeros ocupan entre 25 y 75 MB por idioma y responden al instante. Los de más calidad ocupan "
			"unos 300 MB y tardan más, sobre todo en equipos modestos."))
		A(self.resumen, _("Modelos que se descargarán con lo que ha marcado y su tamaño total. No se descarga nada hasta que pulse Descargar."))
		A(self.activar, _("Si lo marca, al pulsar Descargar se activa también la traducción simultánea; empezará a traducir "
			"en cuanto termine la descarga."))
		A(self.bDescargar, _("Empieza la descarga en segundo plano. Puede seguir usando el equipo: NVDA le avisará al terminar."))
		A(bCerrar, _("Cierra sin descargar nada. Puede volver a abrir este asistente desde el menú de XeTranslate. También con Escape."))
		self.destino.Bind(wx.EVT_CHOICE, lambda e: self._rellenar())
		self.preferencia.Bind(wx.EVT_CHOICE, lambda e: self._calcular())
		self.idiomas.Bind(wx.EVT_CHECKLISTBOX, self._alMarcar)
		self.bDescargar.Bind(wx.EVT_BUTTON, self._descargar)
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self._reloj = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._mirarCatalogo, self._reloj)
		self._leerCatalogo()
		if len(self.entradas) < 200 and configuracion.conf()["red"] and self.xt:
			# Instalación nueva: hace falta la lista de modelos disponibles (unos segundos).
			try:
				self._tarea = self.xt.catalog_refresh()
				self._reloj.Start(500)
			except Exception:
				log.debugWarning("XeTranslate: no se pudo actualizar el catálogo", exc_info=True)
		self._rellenar()
		self._terminar(sh, self.idiomas)

	def _leerCatalogo(self):
		try:
			self.entradas = self.xt.catalog_list().get("entries", []) if self.xt else []
		except Exception:
			self.entradas = []

	def _mirarCatalogo(self, evt):
		try:
			estado = self.xt.task_status(self._tarea)["state"]
		except Exception:
			estado = "failed"
		if estado in ("queued", "running"):
			return
		self._reloj.Stop()
		self._tarea = 0
		self._leerCatalogo()
		destino = self._destino()
		self._codD, nD = listaIdiomas(self.plugin)
		self.destino.SetItems(nD)
		_seleccionar(self.destino, self._codD, destino)
		self._rellenar()
		self.plugin.interceptor.anunciar(_("Lista de idiomas actualizada.") if estado == "done" else
			_("No se pudo actualizar la lista de idiomas. Compruebe la conexión a Internet."))

	def _destino(self) -> str:
		return self._codD[max(0, self.destino.GetSelection())]

	def _rellenar(self):
		destino = self._destino()
		previo = self._codigos[self.idiomas.GetSelection()] if 0 <= self.idiomas.GetSelection() < len(self._codigos) else "en"
		posibles = planes.origenesPosibles(self.entradas, destino)
		self._codigos = sorted(posibles, key=lambda c: nombreIdioma(c).lower())
		listos = {_base(e.get("src")) for e in self.entradas if e.get("installed")}
		self.idiomas.SetItems([_("{idioma} (instalado)").format(idioma=nombreIdioma(c))
			if c in listos and planes.plan(self.entradas, c, destino) == [] else nombreIdioma(c) for c in self._codigos])
		for i, c in enumerate(self._codigos):
			self.idiomas.Check(i, c in self._marcados)
		if self._codigos:
			marcado = next((c for c in self._codigos if c in self._marcados), previo)
			self.idiomas.SetSelection(self._codigos.index(marcado) if marcado in self._codigos else 0)
		self._calcular()

	def _alMarcar(self, evt):
		self._marcados = {c for i, c in enumerate(self._codigos) if self.idiomas.IsChecked(i)}
		self._calcular()
		evt.Skip()

	def _calcular(self):
		elegidos = [c for c in self._codigos if c in self._marcados]
		preferencia = self.PREFERENCIAS[max(0, self.preferencia.GetSelection())]
		self._modelos = planes.planVarios(self.entradas, elegidos, self._destino(), preferencia)[0]
		red = bool(configuracion.conf()["red"])
		if self._tarea:
			texto = _("Buscando los idiomas disponibles...")
		elif not red:
			texto = _("La conexión a Internet está desactivada en las opciones de XeTranslate, pestaña General.")
		elif not elegidos:
			texto = _("Marque uno o más idiomas.")
		elif not self._modelos:
			texto = _("Nada: ya tiene todo lo necesario.")
		else:
			total = tamanoLegible(sum(planes.tamano(e) for e in self._modelos))
			texto = _("Modelos: {n}. Tamaño total aproximado: {t}.").format(n=len(self._modelos), t=total)
			for e in self._modelos:
				texto += "\n{} → {}: {}".format(nombreIdioma(e["src"]), nombreIdioma(e["tgt"]), tamanoLegible(planes.tamano(e)))
		self.resumen.SetValue(texto)
		self.bDescargar.Enable(bool(self._modelos) and red)

	def _descargar(self, evt):
		c = configuracion.conf()
		destino = self._destino()
		try:
			self.xt.download([e["id"] for e in self._modelos])
		except Exception as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		if _base(destino) != _base(configuracion.destino()):
			c["destino"] = destino
			self.plugin.alCambiarConfiguracion()
		self.plugin.vigilarTareas()
		self.plugin.interceptor.anunciar(_("Descargando {n} modelos. Le avisaré al terminar.").format(n=len(self._modelos)))
		if self.activar.GetValue() and not self.plugin.activo:
			self.plugin._fijarActivo(True, anunciar=False)
		self.Close()

	def _alCerrar(self, evt):
		self._reloj.Stop()
		super()._alCerrar(evt)


# ====================================================================== medida de velocidad
# Frases del tipo que dice NVDA: botones, avisos y texto corrido.
_FRASES = {
	"en": ("Save changes before closing?", "The download has finished.", "Settings", "3 new messages from your contacts",
		"The meeting has been moved to Thursday at ten in the morning.",
		"You can change this option at any time from the preferences menu of the application."),
	"es": ("¿Guardar los cambios antes de cerrar?", "La descarga ha terminado.", "Configuración", "3 mensajes nuevos de sus contactos",
		"La reunión se ha pasado al jueves a las diez de la mañana.",
		"Puede cambiar esta opción en cualquier momento desde el menú de preferencias de la aplicación."),
}


def medirModelo(xt, modelo: dict, destino: str, parar=None) -> list:
	"""Milisegundos de cada frase con el modelo ya cargado: tres vueltas y, de cada frase, la mejor."""
	src, tgt = _base(modelo.get("src")), _base(modelo.get("tgt"))
	par = {}
	if "*" in (src, tgt):
		src = "en" if src == "*" else src
		tgt = (_base(destino) if _base(destino) != src else "es") if tgt == "*" else tgt
		par = {"src": src, "tgt": tgt}
	frases = _FRASES.get(src, _FRASES["en"])
	xt.translate_with_model(modelo["id"], frases[0], TF_NO_CACHE, **par)  # carga y calentamiento
	mejores = [float("inf")] * len(frases)
	for _vuelta in range(3):
		for i, frase in enumerate(frases):
			if parar is not None and parar.is_set():
				return []
			t0 = time.perf_counter()
			xt.translate_with_model(modelo["id"], frase, TF_NO_CACHE, **par)
			mejores[i] = min(mejores[i], (time.perf_counter() - t0) * 1000)
	return mejores


class DialogoVelocidad(_DialogoUnico):
	"""Mide cuánto tarda cada modelo instalado en este equipo, para elegir con datos."""

	_instancia = None

	def __init__(self, parent, plugin):
		# Translators: Title of the speed measurement dialog.
		super().__init__(parent, title=_("XeTranslate: velocidad de los modelos en este equipo"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.plugin = plugin
		self._parar = threading.Event()
		self._midiendo = False
		self._resultados: list = []  # (media, peor, modelo)
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Labels of the speed measurement dialog.
		self.lista = sh.addLabeledControl(_("&Modelos, del más rápido al más lento:"), ListaAccesible, size=(760, 240))
		for i, (t, a) in enumerate(((_("Modelo"), 280), (_("Familia"), 110), (_("Tiempo medio"), 110), (_("Frase más lenta"), 110),
				(_("Para la voz simultánea"), 150))):
			self.lista.InsertColumn(i, t, width=a)
		self.estado = sh.addLabeledControl(_("&Estado:"), wx.TextCtrl, style=wx.TE_READONLY,
			value=_("Pulse Medir. Con varios modelos puede tardar uno o dos minutos."))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the speed measurement dialog.
		self.bMedir = botones.addButton(self, label=_("Me&dir"))
		self.bCopiar = botones.addButton(self, label=_("&Copiar resultados"))
		bCerrar = botones.addButton(self, id=wx.ID_CLOSE, label=_("Ce&rrar"))
		sh.addDialogDismissButtons(botones, separated=True)
		self.bCopiar.Disable()
		A = ponerAyuda
		A(self.lista, _("Tiempo que tarda cada modelo en traducir frases cortas como las que dice NVDA, con el modelo ya cargado. "
			"Flechas izquierda y derecha leen cada columna."))
		A(self.estado, _("Modelo que se está midiendo o resultado."))
		A(self.bMedir, _("Mide todos los modelos instalados, uno tras otro. Para que sea fiable, no use el equipo mientras tanto. "
			"Durante la medida, este mismo botón la detiene."))
		A(self.bCopiar, _("Copia la tabla de resultados al portapapeles."))
		A(bCerrar, _("Cierra este diálogo y detiene la medida. También con Escape."))
		self.bMedir.Bind(wx.EVT_BUTTON, self._medir)
		self.bCopiar.Bind(wx.EVT_BUTTON, lambda e: self._copiar("\n".join("\t".join(self._fila(r)) for r in self._resultados)))
		bCerrar.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self._terminar(sh, self.bMedir)

	@staticmethod
	def valoracion(ms: float) -> str:
		if ms < 60:
			# Translators: Rating of a model for simultaneous speech, from best to worst.
			return _("ideal")
		if ms < 150:
			return _("buena")
		if ms < 400:
			return _("se nota la espera")
		return _("mejor solo a petición")

	def _medir(self, evt):
		if self._midiendo:
			self._parar.set()
			return
		xt = self.plugin.nucleo.xt
		modelos = [m for m in xt.installed().get("models", []) if m.get("engine") not in DETECTORES] if xt else []
		if not modelos:
			self._decir(_("No hay modelos instalados."))
			return
		if not self.plugin.empezarAccion(_("medida de velocidad")):
			return
		self._midiendo = True
		self._parar.clear()
		self._resultados = []
		self.lista.DeleteAllItems()
		self.bMedir.SetLabel(_("&Detener"))
		threading.Thread(target=self._hilo, args=(xt, modelos, configuracion.destino()), name="XeTranslate-medida", daemon=True).start()
		self._decir(_("Midiendo {n} modelos...").format(n=len(modelos)))

	def _decir(self, texto: str):
		self.estado.SetValue(texto)
		self.plugin.interceptor.anunciar(texto)

	def _hilo(self, xt, modelos, destino):
		error = ""
		for n, m in enumerate(modelos, 1):
			if self._parar.is_set():
				break
			wx.CallAfter(self._progreso, n, len(modelos), m)
			try:
				tiempos = sorted(medirModelo(xt, m, destino, self._parar))
				if tiempos:
					self._resultados.append((sum(tiempos) / len(tiempos), tiempos[-1], m))
			except Exception as e:
				log.debugWarning("XeTranslate: no se pudo medir %s", m.get("id"), exc_info=True)
				error = f"{m.get('id')}: {e}"
		wx.CallAfter(self._fin, error)

	def _progreso(self, n, total, m):
		if self:
			self.estado.SetValue(_("Midiendo {n} de {t}: {m}").format(n=n, t=total, m=m.get("id", "")))

	def _fila(self, r) -> list:
		from .gui_gestor import GestorModelos, _etiquetaProveedor
		media, peor, m = r
		familia = m.get("provider") or m.get("id", "").split(":")[0]
		return [GestorModelos._textoPar(dict(m, provider=familia)), _etiquetaProveedor(familia), _("{n} ms").format(n=round(media)),
			_("{n} ms").format(n=round(peor)), self.valoracion(media)]

	def _fin(self, error):
		self.plugin.terminarAccion()
		if not self:
			return
		self._midiendo = False
		self.bMedir.SetLabel(_("Me&dir"))
		self._resultados.sort(key=lambda r: r[0])
		self.lista.DeleteAllItems()
		for i, r in enumerate(self._resultados):
			for col, t in enumerate(self._fila(r)):
				if col:
					self.lista.SetItem(i, col, t)
				else:
					self.lista.InsertItem(i, t)
		self.bCopiar.Enable(bool(self._resultados))
		sonidos.reproducir("terminado" if self._resultados else "error")
		if self._resultados:
			self.lista.Focus(0)
			self.lista.Select(0)
			self.lista.SetFocus()
		if self._parar.is_set():
			self._decir(_("Medida detenida."))
		elif self._resultados:
			f = self._fila(self._resultados[0])
			self._decir(_("Terminado. El más rápido: {m}, {f}, {t}.").format(m=f[0], f=f[1], t=f[2]))
		else:
			self._decir(_("No se pudo medir ningún modelo. {e}").format(e=error))

	def _alCerrar(self, evt):
		self._parar.set()
		super()._alCerrar(evt)
