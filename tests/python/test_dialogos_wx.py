# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Construye los diálogos del complemento con wxPython real, guiHelper auténtico de NVDA y la DLL real.

Comprueba: que se construyen sin errores, letras de acceso y etiquetas (revision_teclado del agente
de accesibilidad), que todo control enfocable tiene ayuda Ctrl+H, y el teclado de ListaAccesible
(Espacio marca sin activar, Intro activa, Control+A marca todo). No sustituye la prueba con NVDA.
"""
import importlib
import importlib.util
import os
import sys
import types
import unittest

import comun
import test_interceptor as ti  # reutiliza la simulación de módulos de NVDA

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "apoyo"))

try:
	import wx
except ImportError:  # pragma: no cover
	wx = None


def _instalarGui():
	"""Sustituye la simulación de wx del arnés por wx real y añade gui/guiHelper de NVDA."""
	wxreal = wx  # módulo real importado al cargar la prueba (el arnés lo sustituye por una simulación)
	sys.modules["wx"] = wxreal
	gui = types.ModuleType("gui")
	ruta = os.path.join(comun.RAIZ, "adjuntos", "nvda", "source", "gui", "guiHelper.py")
	spec = importlib.util.spec_from_file_location("gui.guiHelper", ruta)
	guiHelper = importlib.util.module_from_spec(spec)
	sys.modules["gui.guiHelper"] = guiHelper
	spec.loader.exec_module(guiHelper)
	gui.guiHelper = guiHelper
	nvdaControls = types.ModuleType("gui.nvdaControls")

	class SelectOnFocusSpinCtrl(wxreal.SpinCtrl):
		# Igual que el control real de NVDA: nombre interno por defecto «labelStr».
		def __init__(self, parent, id=wxreal.ID_ANY, value="", pos=wxreal.DefaultPosition, size=wxreal.DefaultSize,
				style=wxreal.SP_ARROW_KEYS, min=0, max=100, initial=0, name="labelStr"):
			super().__init__(parent, id, value, pos, size, style, min, max, initial, name)
	nvdaControls.SelectOnFocusSpinCtrl = SelectOnFocusSpinCtrl
	gui.nvdaControls = nvdaControls
	sys.modules["gui.nvdaControls"] = nvdaControls
	settingsDialogs = types.ModuleType("gui.settingsDialogs")

	class SettingsPanel(wxreal.Panel):
		def __init__(self, parent):
			super().__init__(parent)
			sizer = wxreal.BoxSizer(wxreal.VERTICAL)
			self.makeSettings(sizer)
			self.SetSizer(sizer)
	settingsDialogs.SettingsPanel = SettingsPanel
	gui.settingsDialogs = settingsDialogs
	sys.modules["gui.settingsDialogs"] = settingsDialogs
	gui.messageBox = lambda *a, **k: wxreal.ID_OK
	gui.mainFrame = None
	sys.modules["gui"] = gui
	sys.modules["ui"] = types.SimpleNamespace(message=lambda m: None)
	sys.modules.setdefault("core", types.SimpleNamespace(callLater=lambda ms, f, *a: None))
	sys.modules.setdefault("winUser", types.SimpleNamespace(setForegroundWindow=lambda h: None))
	sys.modules.setdefault("nvwave", types.SimpleNamespace(playWaveFile=lambda *a, **k: None))


@unittest.skipIf(wx is None, "wxPython no disponible")
class PruebasDialogos(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		# Se guarda el estado de los módulos para no contaminar otras baterías (wx real frente a simulado).
		cls._modulos = dict(sys.modules)
		ti.setUpModule()
		_instalarGui()
		cls.app = sys.modules["wx"].App(False)
		import builtins
		builtins._ = lambda s: s
		# XT_IDIOMA=en ejecuta las mismas comprobaciones con la traducción inglesa (letras de acceso incluidas).
		idioma = os.environ.get("XT_IDIOMA", "")
		if idioma:
			import gettext
			ruta = os.path.join(comun.RAIZ, "nvda", "addon", "locale")
			builtins._ = gettext.translation("nvda", ruta, languages=[idioma]).gettext
		cls.idioma = idioma
		pkg = "xeTranslate"
		for m in ("controles", "gui_gestor", "gui_ajustes", "gui_texto", "gui_archivo", "gui_textolargo"):
			sys.modules.pop(f"{pkg}.{m}", None)
		cls.controles = importlib.import_module(f"{pkg}.controles")
		cls.gestor = importlib.import_module(f"{pkg}.gui_gestor")
		cls.ajustes = importlib.import_module(f"{pkg}.gui_ajustes")
		cls.texto = importlib.import_module(f"{pkg}.gui_texto")
		cls.archivo = importlib.import_module(f"{pkg}.gui_archivo")
		cls.textolargo = importlib.import_module(f"{pkg}.gui_textolargo")
		cls.dichos = []
		cls.controles.configurarVoz(lambda t, i=False: cls.dichos.append(t))
		conf = sys.modules["config"].conf["xeTranslate"]
		conf.update({"listaFila": True, "listaCabecera": True, "listaContenido": True,
			"columnasGestor": "par,proveedor,version,tamano,estado,calidad"})
		interceptor = types.SimpleNamespace(anunciar=lambda t, i=False: cls.dichos.append(t), limpiarCache=lambda: None)
		cls.plugin = types.SimpleNamespace(nucleo=ti.nucleo, interceptor=interceptor, ventanaAbierta=0, ultimaApp="notepad",
			vigilarTareas=lambda: None, alCambiarModelos=lambda: None, alCambiarConfiguracion=lambda: None,
			guardarPreferido=lambda *a: None, abrirGestor=lambda: None, suscribirArchivo=lambda d: None,
			archivoEnCurso=lambda: False, progresoArchivo=None, ultimoResultado=None, ultimoArchivo="", textoResultado=lambda: "")
		cls.ajustes.PanelAjustes.plugin = cls.plugin
		cls.frame = sys.modules["wx"].Frame(None)

	@classmethod
	def tearDownClass(cls):
		cls.frame.Destroy()
		ti.tearDownModule()
		for nombre in list(sys.modules):
			if nombre not in cls._modulos:
				del sys.modules[nombre]
		sys.modules.update(cls._modulos)

	def _revisar(self, ventana, teclas=()):
		from revision_teclado import revisar_teclado
		problemas = [p for p in revisar_teclado(ventana, teclas_propias=teclas) if not p.aviso]
		self.assertEqual(problemas, [], "\n".join(str(p) for p in problemas))

	def _nombresCtrlH(self, ventana):
		"""Ctrl+H debe decir la etiqueta visible de cada control, nunca un nombre interno."""
		wxm = sys.modules["wx"]
		malos = []
		for c in ventana.GetChildren():
			if isinstance(c, (wxm.StaticText, wxm.StaticLine)) or not c.IsShown() or not c.AcceptsFocus():
				continue
			if isinstance(c, wxm.Panel) and not isinstance(c, self.ajustes.PanelAjustes):
				continue
			self.controles.describirControlEnfocado(c)
			dicho = self.dichos[-1]
			nombre = dicho.split(":", 1)[0].replace("Ayuda sobre ", "").replace("Help for ", "")
			if self.controles._generico(nombre) or "labelStr" in dicho or nombre in ("este control", "this control"):
				malos.append(f"{type(c).__name__} -> {dicho[:60]}")
		self.assertEqual(malos, [], "Nombres internos en Ctrl+H: " + "; ".join(malos))

	def _ayudas(self, ventana):
		wxm = sys.modules["wx"]
		sin = []
		for c in ventana.GetChildren():
			if isinstance(c, (wxm.StaticText, wxm.StaticLine, wxm.Panel)) and not isinstance(c, self.ajustes.PanelAjustes):
				continue
			if not c.IsShown() or not c.AcceptsFocus():
				continue
			if not (getattr(c, "ayuda_texto", "") or c.GetHelpText()):
				sin.append(f"{type(c).__name__}:{c.GetLabel() or c.GetName()}")
		self.assertEqual(sin, [], "Controles sin ayuda Ctrl+H: " + ", ".join(sin))

	def test_gestor(self):
		d = self.gestor.GestorModelos(self.frame, self.plugin)
		try:
			d.temporizador.Stop()
			self.assertGreater(d.lista.GetItemCount(), 0)
			self.assertEqual(d.lista.GetColumnCount(), 6)
			self._revisar(d, teclas=["Ctrl+A", "Ctrl+Shift+A"])
			self._ayudas(d)
			self._nombresCtrlH(d)
			d._tick(None)
			# Espacio marca sin activar (antes abría la información).
			activados = []
			d.lista.Bind(sys.modules["wx"].EVT_LIST_ITEM_ACTIVATED, lambda e: activados.append(e.GetIndex()))
			d.lista.Focus(0)
			d.lista.Select(0)
			antes = d.lista.IsItemChecked(0)
			ev = sys.modules["wx"].KeyEvent(sys.modules["wx"].wxEVT_KEY_DOWN)
			ev.SetKeyCode(sys.modules["wx"].WXK_SPACE)
			d.lista._alTecla(ev)
			self.assertNotEqual(d.lista.IsItemChecked(0), antes)
			self.assertEqual(activados, [])
			ev2 = sys.modules["wx"].KeyEvent(sys.modules["wx"].wxEVT_KEY_DOWN)
			ev2.SetKeyCode(sys.modules["wx"].WXK_RIGHT)
			d.lista._alTecla(ev2)
			self.assertTrue(self.dichos[-1].startswith("Row 1, Provider" if self.idioma == "en" else "Fila 1, Proveedor"), self.dichos[-1])
			# Ctrl+H en la lista.
			self.controles.describirControlEnfocado(d.lista)
			self.assertIn("Space checks" if self.idioma == "en" else "Espacio marca", self.dichos[-1])
		finally:
			d.Destroy()

	def test_columnas_configurables(self):
		sys.modules["config"].conf["xeTranslate"]["columnasGestor"] = "par,estado"
		d = self.gestor.GestorModelos(self.frame, self.plugin)
		try:
			d.temporizador.Stop()
			self.assertEqual(d.lista.GetColumnCount(), 2)
			self.assertEqual(d.lista.GetColumn(1).GetText(), "State" if self.idioma == "en" else "Estado")
		finally:
			d.Destroy()
			sys.modules["config"].conf["xeTranslate"]["columnasGestor"] = "par,proveedor,version,tamano,estado,calidad"

	def test_panel_y_dialogos(self):
		panel = self.ajustes.PanelAjustes(self.frame)
		try:
			self._revisar(panel, teclas=())
			self._ayudas(panel)
			self._nombresCtrlH(panel)
			# El caso concreto del umbral (SpinCtrl de NVDA llamado «labelStr»).
			self.controles.describirControlEnfocado(panel.umbral)
			esperado = "Help for Detection confidence threshold (%)" if self.idioma == "en" else "Ayuda sobre Umbral de confianza de la detección (%)"
			self.assertTrue(self.dichos[-1].startswith(esperado), self.dichos[-1])
		finally:
			panel.Destroy()
		for clase in (self.ajustes.DialogoAvanzado, self.ajustes.DialogoPerfiles, self.ajustes.DialogoGlosario,
				self.ajustes.DialogoHerramientas):
			d = clase(self.frame, self.plugin)
			try:
				self._revisar(d, teclas=())
				self._ayudas(d)
				self._nombresCtrlH(d)
			finally:
				d.Destroy()
		d = self.controles.DialogoListas(self.frame)
		try:
			self._revisar(d, teclas=())
			self._ayudas(d)
			self._nombresCtrlH(d)
		finally:
			d.Destroy()

	def test_dialogos_de_texto(self):
		d = self.texto.DialogoResultado(self.frame, self.plugin, "Open the file", "Abra el archivo", "en", "es",
			"XeTranslate", "")
		try:
			self._revisar(d, teclas=())
			self._ayudas(d)
			self._nombresCtrlH(d)
			self.assertEqual(d.txtTraduccion.GetValue(), "Abra el archivo")
			self.assertEqual(d._destinos[d.destino.GetSelection()], "es")
		finally:
			d.Destroy()
		conf = sys.modules["config"].conf["xeTranslate"]
		conf["escribirDestino"] = ""
		d = self.texto.DialogoEscribir(self.frame, self.plugin, None, 0)
		try:
			self._revisar(d, teclas=())
			self._ayudas(d)
			self._nombresCtrlH(d)
			# Sin destino recordado se propone el inglés si está instalado.
			self.assertEqual(d._idiomas(), ("auto", "en"))
			self.assertIn("en", d._destinos)
		finally:
			d.Destroy()

	def test_archivo_y_texto_largo(self):
		for clase in (self.archivo.DialogoArchivo, self.textolargo.DialogoTextoLargo):
			d = clase(self.frame, self.plugin)
			try:
				self._revisar(d, teclas=())
				self._ayudas(d)
				self._nombresCtrlH(d)
			finally:
				d.Destroy()
		# El nombre propuesto para el archivo traducido sigue al archivo y al idioma de destino.
		d = self.archivo.DialogoArchivo(self.frame, self.plugin)
		try:
			d.archivo.SetValue(os.path.join("C:\\libros", "novela.epub"))
			self.assertTrue(d.salida.GetValue().endswith("novela (%s).epub" % d._idiomas()[1]), d.salida.GetValue())
			self.assertFalse(d.bCancelar.IsEnabled())
			self.assertFalse(d.bAbrir.IsEnabled())
		finally:
			d.Destroy()

	def test_sonidos_existen(self):
		sonidos = importlib.import_module("xeTranslate.sonidos")
		for archivo in set(sonidos.ARCHIVOS.values()):
			self.assertTrue(os.path.isfile(os.path.join(sonidos.CARPETA, archivo)), archivo)


if __name__ == "__main__":
	unittest.main()
