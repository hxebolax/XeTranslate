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
	sys.modules.setdefault("systemUtils", types.SimpleNamespace(ExecAndPump=None))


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
		for m in ("controles", "gui_gestor", "gui_ajustes", "gui_texto", "gui_archivo", "gui_textolargo", "actualizador", "gui_extras",
				"gui_correcciones", "gui_asistente", "ordenes", "vigilantes"):
			sys.modules.pop(f"{pkg}.{m}", None)
		cls.controles = importlib.import_module(f"{pkg}.controles")
		cls.gestor = importlib.import_module(f"{pkg}.gui_gestor")
		cls.ajustes = importlib.import_module(f"{pkg}.gui_ajustes")
		cls.texto = importlib.import_module(f"{pkg}.gui_texto")
		cls.archivo = importlib.import_module(f"{pkg}.gui_archivo")
		cls.textolargo = importlib.import_module(f"{pkg}.gui_textolargo")
		cls.act = importlib.import_module(f"{pkg}.actualizador")
		cls.extras = importlib.import_module(f"{pkg}.gui_extras")
		cls.correcciones = importlib.import_module(f"{pkg}.gui_correcciones")
		cls.asistente = importlib.import_module(f"{pkg}.gui_asistente")
		cls.memoria = importlib.import_module(f"{pkg}.memoria")
		cls.historial = importlib.import_module(f"{pkg}.historial")
		cls.dichos = []
		cls.controles.configurarVoz(lambda t, i=False: cls.dichos.append(t))
		conf = sys.modules["config"].conf["xeTranslate"]
		conf.update({"listaFila": True, "listaCabecera": True, "listaContenido": True,
			"columnasGestor": "par,proveedor,version,tamano,estado,calidad"})
		interceptor = types.SimpleNamespace(anunciar=lambda t, i=False: cls.dichos.append(t), limpiarCache=lambda *a: None,
			historial=cls.historial.Historial(), ultimaTraduccion="", correcciones=cls.memoria.Correcciones(),
			recordadas=lambda: [{"app": "notepad", "src": "*", "tgt": "es", "from": "Save", "to": "Guardar"}])
		interceptor.historial.anadir("notepad", "en", "es", "Open the file", "Abra el archivo")
		interceptor.historial.anadir("firefox", "en", "es", "Save changes?", "¿Guardar los cambios?", True)
		cls.plugin = types.SimpleNamespace(nucleo=ti.nucleo, interceptor=interceptor, ventanaAbierta=0, ultimaApp="notepad",
			vigilarTareas=lambda: None, alCambiarModelos=lambda: None, alCambiarConfiguracion=lambda: None,
			guardarPreferido=lambda *a: None, abrirGestor=lambda: None, suscribirArchivo=lambda d: None,
			archivoEnCurso=lambda: False, progresoArchivo=None, ultimoResultado=None, ultimoArchivo="", textoResultado=lambda: "",
			abrirDiccionarios=lambda: None, _borrarCaches=lambda: None, ignorarPortapapeles=lambda s=2: None,
			abrirAsistente=lambda: None, abrirVelocidad=lambda: None, abrirCorrecciones=lambda *a: None, activo=False,
			empezarAccion=lambda n: True, terminarAccion=lambda: None)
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

	def _t(self, es, en, tr):
		return {"en": en, "tr": tr}.get(self.idioma, es)

	def _descendientes(self, ventana):
		"""Controles de la ventana, entrando en las páginas de las pestañas (wx.Notebook)."""
		wxm = sys.modules["wx"]
		for c in ventana.GetChildren():
			if isinstance(c, wxm.Notebook):
				yield c
				for i in range(c.GetPageCount()):
					yield from self._descendientes(c.GetPage(i))
			elif isinstance(c, wxm.Panel) and not isinstance(c, self.ajustes.PanelAjustes):
				yield from self._descendientes(c)
			else:
				yield c

	def _nombresCtrlH(self, ventana):
		"""Ctrl+H debe decir la etiqueta visible de cada control, nunca un nombre interno."""
		wxm = sys.modules["wx"]
		malos = []
		for c in self._descendientes(ventana):
			if isinstance(c, (wxm.StaticText, wxm.StaticLine)) or not c.AcceptsFocus():
				continue
			if isinstance(c, wxm.Notebook):
				continue  # las pestañas tienen su propia ayuda; su nombre lo da el título de la pestaña
			self.controles.describirControlEnfocado(c)
			dicho = self.dichos[-1]
			nombre = dicho.split(":", 1)[0].replace("Ayuda sobre ", "").replace("Help for ", "")
			if self.controles._generico(nombre) or "labelStr" in dicho or nombre in ("este control", "this control"):
				malos.append(f"{type(c).__name__} -> {dicho[:60]}")
		self.assertEqual(malos, [], "Nombres internos en Ctrl+H: " + "; ".join(malos))

	def _ayudas(self, ventana):
		wxm = sys.modules["wx"]
		sin = []
		for c in self._descendientes(ventana):
			if isinstance(c, (wxm.StaticText, wxm.StaticLine)):
				continue
			if not c.AcceptsFocus():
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
			self.assertTrue(self.dichos[-1].startswith(self._t("Fila 1, Proveedor", "Row 1, Provider", "Satır 1, Sağlayıcı")), self.dichos[-1])
			# Ctrl+H en la lista.
			self.controles.describirControlEnfocado(d.lista)
			self.assertIn(self._t("Espacio marca", "Space checks", "Aralık"), self.dichos[-1])
		finally:
			d.Destroy()

	def test_detectores(self):
		"""Los dos detectores salen con su nombre, con el filtro «Detector de idioma» y entre los recomendados."""
		d = self.gestor.GestorModelos(self.frame, self.plugin)
		try:
			d.temporizador.Stop()
			base = {"src": "*", "tgt": "*", "compatibility": "compatible", "builtin": True, "installed": False}
			d.entradas = [{**base, "id": "fasttext:lid.176", "provider": "fasttext"}, {**base, "id": "eldc:0.4.0+lid.176", "provider": "eldc"},
				{**base, "id": "m2m100:418M@int8", "provider": "m2m100"}]
			d.filtroProveedor.SetSelection(d.opcionesProveedor.index("detector"))
			d.filtroMostrar.SetSelection(d.opcionesMostrar.index("recomendados"))
			self.assertEqual({e["provider"] for e in d._filtradas()}, {"fasttext", "eldc"})
			nombres = {d._textoPar(e) for e in d._filtradas()}
			self.assertEqual(len(nombres), 2)
			self.assertFalse(any("*" in n or "→" in n for n in nombres), nombres)
			self.assertEqual(d.filtroProveedor.GetCount(), len(d.opcionesProveedor))
		finally:
			d.Destroy()

	def test_marcas_mezcladas(self):
		"""Quitar y Descargar solo actúan sobre los modelos que admiten la acción, sin errores por los demás."""
		wxm, gui = sys.modules["wx"], self.gestor.gui
		error = self.gestor.XeTranslateError
		d = self.gestor.GestorModelos(self.frame, self.plugin)
		d.temporizador.Stop()
		original, mensajes = gui.messageBox, []
		estado = {}

		class Falso:
			def _e(self, i, **k):
				return {"id": i, "provider": "firefox", "src": i, "tgt": "es", "size": 1000, "compatibility": "compatible",
					"installed": i in estado["inst"], **k}

			def catalog_list(self):
				extra = [self._e("imp", installed_at="2026")] if "imp" in estado["inst"] else []
				return {"entries": [self._e(i) for i in ("aa", "bb", "cc", "dd")] + [self._e("mal", compatibility="incompatible")] + extra}

			def languages(self):
				return []

			def installed(self):
				return {"models": [{"id": i} for i in estado["inst"]], "disk_free": estado["libre"], "total_size": 0}

			def tasks(self):
				return [{"id": n, "kind": "download", "target": i, "state": "running", "stage": "descargando", "fraction": 0}
					for n, i in enumerate(sorted(estado["curso"]))]

			def download(self, ids):
				estado["pedidas"].append(list(ids))
				if estado["error"] and (estado["error"] == 9 or "bb" in ids):
					raise error(estado["error"], "fallo")
				estado["curso"] |= set(ids)

			def remove(self, ids):
				estado["quitadas"].append(list(ids))
				res = []
				for i in ids:
					if i in estado["bloqueado"]:
						res.append({"id": i, "ok": False, **estado["bloqueado"][i]})
					elif i not in estado["inst"]:
						res.append({"id": i, "ok": False, "error_code": 4, "error": "No está instalado."})
					else:
						res.append({"id": i, "ok": True, "freed": 10})
					estado["inst"].discard(i)
				return res

		def preparar(marcas, foco="aa", respuesta=wxm.YES, alResponder=None, **k):
			estado.clear()
			estado.update({"inst": {"aa", "cc"}, "curso": set(), "libre": 10**9, "error": 0, "bloqueado": {}, "pedidas": [], "quitadas": []}, **k)
			mensajes.clear()
			self.dichos.clear()

			def caja(texto, titulo="", estilo=0, padre=None):
				mensajes.append(texto)
				if estilo & wxm.YES_NO:
					if alResponder:
						alResponder()
					return respuesta
				return wxm.OK
			gui.messageBox = caja
			d.cargarDatos()
			for i, e in enumerate(d.visibles):
				d.lista.CheckItem(i, e["id"] in marcas)
				if e["id"] == foco:
					d.lista.Focus(i)

		def marcados():
			return {e["id"] for e in d._marcados()}

		try:
			d.xt = Falso()
			d.filtroProveedor.SetSelection(0)
			d.filtroOrigen.SetSelection(0)
			d.filtroDestino.SetSelection(0)
			d.busqueda.ChangeValue("")
			d.filtroMostrar.SetSelection(d.opcionesMostrar.index("todos"))
			# Uno instalado y otro no: solo se quita el instalado, se explica y el otro sigue marcado.
			preparar({"aa", "bb"})
			d.eliminar(None)
			self.assertEqual(estado["quitadas"], [["aa"]])
			self.assertEqual(len(mensajes), 1)
			self.assertNotIn("(bb)", mensajes[0])
			self.assertEqual(marcados(), {"bb"})
			self.assertEqual(len(self.dichos), 1)
			# Marcado solo uno sin instalar y el foco en uno instalado: no se toca nada.
			preparar({"bb"}, foco="aa")
			d.eliminar(None)
			self.assertEqual((estado["quitadas"], len(mensajes)), ([], 1))
			# Sin marcas cuenta el enfocado; al responder No no se hace nada.
			preparar(set(), foco="cc")
			d.eliminar(None)
			self.assertEqual(estado["quitadas"], [["cc"]])
			preparar({"aa"}, respuesta=wxm.NO)
			d.eliminar(None)
			self.assertEqual((estado["quitadas"], marcados()), ([], {"aa"}))
			# Se quitó en otro sitio mientras se respondía: no es un error.
			preparar({"aa", "cc"}, alResponder=lambda: estado["inst"].discard("aa"))
			d.eliminar(None)
			self.assertEqual((len(mensajes), len(self.dichos)), (1, 1))
			# Con un archivo en uso se avisa de ese y los demás se quitan.
			preparar({"aa", "cc"}, bloqueado={"aa": {"error_code": 11, "pending": True, "error": "x"}})
			d.eliminar(None)
			self.assertEqual((len(mensajes), len(self.dichos)), (2, 1))
			self.assertIn("aa: ", mensajes[1])
			self.assertNotIn("cc: ", mensajes[1])
			# Uno instalado con una descarga en curso se omite.
			preparar({"aa", "cc"}, curso={"aa"})
			d.eliminar(None)
			self.assertEqual(estado["quitadas"], [["cc"]])
			# Los importados que no están en el catálogo llevan aviso.
			preparar({"aa"})
			d.eliminar(None)
			normal = mensajes[0].count("\n")
			preparar({"imp"}, inst={"imp"})
			d.eliminar(None)
			self.assertGreater(mensajes[0].count("\n"), normal)
			# Descargar: solo lo que falta, ni instalados, ni en curso, ni incompatibles.
			preparar({"aa", "bb", "dd"}, curso={"dd"})
			d.descargar(None)
			self.assertEqual(estado["pedidas"], [["bb"]])
			self.assertEqual(marcados(), {"aa", "dd"})
			preparar({"aa", "cc"}, foco="bb")
			d.descargar(None)
			self.assertEqual((estado["pedidas"], len(mensajes)), ([], 1))
			d.filtroMostrar.SetSelection(d.opcionesMostrar.index("disponibles"))  # aquí sí salen los incompatibles
			preparar({"mal"}, foco="bb")
			self.assertEqual(marcados(), {"mal"})
			d.descargar(None)
			self.assertEqual((estado["pedidas"], len(mensajes)), ([], 1))
			preparar({"mal", "bb"})
			d.descargar(None)
			self.assertEqual(estado["pedidas"], [["bb"]])
			d.filtroMostrar.SetSelection(d.opcionesMostrar.index("todos"))
			# Se instaló mientras se respondía: no se vuelve a descargar.
			preparar({"bb"}, alResponder=lambda: estado["inst"].add("bb"))
			d.descargar(None)
			self.assertEqual(estado["pedidas"], [])
			# Uno que ya no está en el catálogo no impide descargar los demás.
			preparar({"bb", "dd"}, error=13)
			d.descargar(None)
			self.assertEqual(estado["curso"], {"dd"})
			self.assertIn("bb: ", mensajes[-1])
			self.assertNotIn("dd: ", mensajes[-1])
			self.assertEqual(marcados(), {"bb"})
			# Sin red se explica y se conservan las marcas; con poco disco se avisa antes.
			preparar({"bb"}, error=9)
			d.descargar(None)
			self.assertEqual((len(mensajes), marcados()), (2, {"bb"}))
			self.assertNotIn("[9]", mensajes[-1])
			preparar({"bb"}, libre=10, respuesta=wxm.NO)
			d.descargar(None)
			self.assertIn(self._t("Atención", "Warning", "Dikkat"), mensajes[0])
			self.assertEqual(estado["pedidas"], [])
			# Lista vacía.
			d.busqueda.ChangeValue("zzzz")
			preparar(set())
			d.descargar(None)
			d.eliminar(None)
			self.assertEqual((estado["pedidas"], estado["quitadas"], len(mensajes)), ([], [], 2))
		finally:
			gui.messageBox = original
			d.Destroy()

	def test_preferido_multilingue(self):
		"""Un multilingüe pregunta el alcance y nunca se guarda sin que la DLL lo acepte."""
		wxm = sys.modules["wx"]
		d = self.gestor.GestorModelos(self.frame, self.plugin)
		fijados, guardados, vistos = [], [], []
		eleccion = {"i": 1}

		class Dlg:
			def __init__(self, padre, mensaje, titulo, textos):
				vistos.append(textos)

			def SetSelection(self, i):
				vistos.append(i)

			def ShowModal(self):
				return wxm.ID_OK

			def GetSelection(self):
				return eleccion["i"]

			def Destroy(self):
				pass
		original = wxm.SingleChoiceDialog
		guardar = self.plugin.guardarPreferido
		conf = sys.modules["config"].conf["xeTranslate"]
		previo = conf.get("preferidos", "{}")
		try:
			d.temporizador.Stop()
			e = {"id": "m2m100:418M@int8", "provider": "m2m100", "src": "*", "tgt": "*", "installed": True,
				"src_langs": ["zh", "en", "es"], "tgt_langs": ["zh", "en", "es"]}
			d._enfocado = lambda: e
			d._codigosOrigen, d._codigosDestino = ["*", "zh"], ["*", "es"]
			for f in (d.filtroOrigen, d.filtroDestino):
				f.SetItems(["a", "b"])
				f.SetSelection(1)
			d.xt = types.SimpleNamespace(set_preferred_model=lambda *a: fijados.append(a),
				resolve_route=lambda o, t: {"direct": True, "stages": [{"model": e["id"]}]})
			self.plugin.guardarPreferido = lambda *a: guardados.append(a)
			wxm.SingleChoiceDialog = Dlg
			conf["preferidos"] = "{}"
			self.assertEqual([a[:2] for a in d._alcancesPreferido(e)], [("zh", "es"), ("*", "es"), ("zh", "*"), ("*", "*")])
			d.preferido(None)
			self.assertEqual(vistos[1], 4)  # sin preferencia: «lo normal»
			self.assertEqual(fijados, [("*", "es", e["id"])])
			self.assertEqual(guardados, fijados)
			# Manda lo último elegido: se quitan los preferidos más concretos que el nuevo alcance abarca.
			previos = {"en>es": "opus", "en>fr": "opus", "*>en": "otro", "zh>es": "opus"}
			self.assertEqual(d._cambiosPreferido(e, "*", "es", previos),
				[("*", "es", e["id"]), ("en", "es", ""), ("zh", "es", "")])
			self.assertEqual(d._cambiosPreferido(e, "*", "*", previos),
				[("*", "*", e["id"]), ("en", "es", ""), ("*", "en", ""), ("zh", "es", "")])  # no tiene francés
			self.assertEqual(d._cambiosPreferido(e, "zh", "*", previos),
				[("zh", "*", e["id"]), ("zh", "en", e["id"]), ("zh", "es", "")])
			conf["preferidos"] = '{"*>es": "m2m100:418M@int8", "en>es": "otro"}'
			eleccion["i"] = 4
			d.preferido(None)
			self.assertEqual(vistos[3], 1)
			self.assertEqual(guardados[1:], [("*", "es", "")])
		finally:
			wxm.SingleChoiceDialog = original
			self.plugin.guardarPreferido = guardar
			conf["preferidos"] = previo
			d.Destroy()

	def test_columnas_configurables(self):
		sys.modules["config"].conf["xeTranslate"]["columnasGestor"] = "par,estado"
		d = self.gestor.GestorModelos(self.frame, self.plugin)
		try:
			d.temporizador.Stop()
			self.assertEqual(d.lista.GetColumnCount(), 2)
			self.assertEqual(d.lista.GetColumn(1).GetText(), self._t("Estado", "State", "Durum"))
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
			esperado = self._t("Ayuda sobre Umbral de confianza de la detección (%)",
				"Help for Detection confidence threshold (%)", "Algılama güven eşiği (%) hakkında yardım")
			self.assertTrue(self.dichos[-1].startswith(esperado), self.dichos[-1])
		finally:
			panel.Destroy()
		for clase in (self.ajustes.DialogoPerfiles, self.ajustes.DialogoGlosario):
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

	def test_pestanas(self):
		"""El panel tiene sus pestañas en orden y los valores van y vuelven de la configuración."""
		conf = sys.modules["config"].conf["xeTranslate"]
		panel = self.ajustes.PanelAjustes(self.frame)
		try:
			titulos = [panel.pestanas.GetPageText(i) for i in range(panel.pestanas.GetPageCount())]
			esperados = self._t(["General", "Traducción simultánea", "Detección y tiempos", "Sonidos", "Herramientas",
				"Subtítulos y portapapeles", "Motor y memoria", "Descargas y actualizaciones", "Perfiles y copias"],
				["General", "Simultaneous translation", "Detection and timing", "Sounds", "Tools", "Subtitles and clipboard",
				"Engine and memory", "Downloads and updates", "Profiles and backup"],
				["Genel", "Anlık çeviri", "Algılama ve süreler", "Sesler", "Araçlar", "Altyazılar ve pano", "Motor ve bellek",
				"İndirmeler ve güncellemeler", "Profiller ve yedek"])
			self.assertEqual(titulos, esperados)
			panel.bilingue.SetValue(True)
			panel.filtro.SetSelection(1)
			panel.idiomasFiltro.Check(panel._codF.index("es"), True)
			panel.inactivos.SetValue(30)
			panel.onSave()
			self.assertTrue(conf["modoBilingue"])
			self.assertEqual(conf["filtroIdiomas"], "nunca")
			self.assertIn("es", conf["idiomasFiltro"].split(","))
			self.assertEqual(conf["descargarInactivos"], 30)
			# Control+AvPág cambia de pestaña.
			wxm = sys.modules["wx"]
			ev = wxm.KeyEvent(wxm.wxEVT_CHAR_HOOK)
			ev.SetKeyCode(wxm.WXK_PAGEDOWN)
			ev.SetControlDown(True)
			panel.pestanas.SetSelection(0)
			panel._alTecla(ev)
			self.assertEqual(panel.pestanas.GetSelection(), 1)
		finally:
			panel.Destroy()
			conf.update({"modoBilingue": False, "filtroIdiomas": "ninguno", "idiomasFiltro": "", "descargarInactivos": 15})

	def test_dialogo_texto_del_gestor(self):
		d = self.gestor.DialogoTexto(self.frame, "XeTranslate", "Formatos admitidos:\nEPUB, PDF")
		try:
			self._revisar(d, teclas=())
			self._ayudas(d)
			self._nombresCtrlH(d)
		finally:
			d.Destroy()

	def test_dialogos_extras(self):
		for clase, args in ((self.extras.DialogoHistorial, ()), (self.extras.DialogoAlternativas,
				("Close the window.", [{"text": "Cierra la ventana.", "score": -0.2}, {"text": "Cierre la ventana.", "score": -0.4}])),
				(self.extras.DialogoDiccionarios, ())):
			d = clase(self.frame, self.plugin, *args)
			try:
				self._revisar(d, teclas=())
				self._ayudas(d)
				self._nombresCtrlH(d)
				if clase is self.extras.DialogoHistorial:
					self.assertEqual(d.lista.GetItemCount(), 2)
					self.assertEqual(d.lista.GetItemText(0, 0), "¿Guardar los cambios?")  # la más reciente primero
					d.buscar.SetValue("archivo")
					self.assertEqual(d.lista.GetItemCount(), 1)
			finally:
				d.Destroy()

	def test_dialogos_113(self):
		conf = sys.modules["config"].conf["xeTranslate"]
		configuracion = sys.modules["xeTranslate.configuracion"]
		d = self.correcciones.DialogoFavoritos(self.frame, self.plugin)
		try:
			self._revisar(d)
			self._ayudas(d)
			self._nombresCtrlH(d)
			d.pares = []
			for _n in range(2):  # el segundo está repetido
				d._anadir(None)
			self.assertEqual(len(d.pares), 1)
			configuracion.guardarFavoritos(d.pares)
			self.assertEqual(configuracion.favoritos(), d.pares)
		finally:
			d.Destroy()
			conf["favoritos"] = ""
		d = self.correcciones.DialogoCorrecciones(self.frame, self.plugin, "Close", "Cierra", "notepad", "es")
		try:
			self._revisar(d)
			self._ayudas(d)
			self._nombresCtrlH(d)
			self.assertEqual((d.original.GetValue(), d.traduccion.GetValue()), ("Close", "Cierra"))
			d.traduccion.SetValue("Cerrar")
			d._guardar(None)
			self.assertEqual(self.plugin.interceptor.correcciones.buscar("notepad", "en", "es", "close"), "Cerrar")
			d.ver.SetSelection(1)
			d._rellenar()
			self.assertEqual(d.original.GetValue(), "Save")
			self.assertFalse(d.bQuitar.IsEnabled())
			d.ver.SetSelection(0)
			d._rellenar()
			d._quitar(None)
			self.assertEqual(self.plugin.interceptor.correcciones.entradas, [])
		finally:
			d.Destroy()
		d = self.asistente.DialogoAsistente(self.frame, self.plugin, ("en",))
		try:
			self._revisar(d)
			self._ayudas(d)
			self._nombresCtrlH(d)
			self.assertIn("en", d._codigos)
		finally:
			d._reloj.Stop()
			d.Destroy()
		d = self.asistente.DialogoVelocidad(self.frame, self.plugin)
		try:
			self._revisar(d)
			self._ayudas(d)
			self._nombresCtrlH(d)
			xt = self.plugin.nucleo.xt
			m = next(m for m in xt.installed()["models"] if m["id"].startswith("firefox:en-es"))
			tiempos = self.asistente.medirModelo(xt, m, "es")
			self.assertEqual(len(tiempos), 6)
			d._resultados = [(sum(tiempos) / 6, max(tiempos), m)]
			d._fin("")
			self.assertEqual(d.lista.GetItemCount(), 1)
			self.assertTrue(d.bCopiar.IsEnabled())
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

	def test_ventana_nueva_version(self):
		info = {"version": "9.9.9", "tamano": 5 * 1048576, "novedades": {"es": "Nuevo: algo.", "en": "New: something."}}
		d = self.act.DialogoNuevaVersion(self.frame, types.SimpleNamespace(), info, "1.0.2")
		try:
			self._revisar(d, teclas=())
			self._ayudas(d)
			self._nombresCtrlH(d)
			self.assertIn("9.9.9", d.resumen.GetValue())
			self.assertIn("1.0.2", d.resumen.GetValue())
			# Las novedades siguen el idioma de NVDA (en el arnés, español), no el de la traducción de la interfaz.
			esperado = info["novedades"].get(sys.modules["xeTranslate.configuracion"].idiomaNVDA(), info["novedades"]["en"])
			self.assertEqual(d.novedades.GetValue(), esperado)
		finally:
			d.Destroy()

	def test_actualizador_firma_y_descarga(self):
		import hashlib
		import tempfile
		import threading
		sys.path.insert(0, os.path.join(comun.RAIZ, "scripts"))
		import firma
		clave = firma.generarClaves(1024)  # clave pequeña solo para la prueba
		publica = firma.clavePublicaB64(clave["n"])
		af = importlib.import_module("xeTranslate.actualizador_firma")
		original = self.act.firmaValida
		self.act.firmaValida = lambda info: af.firmaValida(info, publica)
		try:
			base = {"addon": "xeTranslate", "version": "1.2.3", "tamano": 10, "sha256": "a" * 64,
				"url": "https://github.com/hxebolax/XeTranslate/releases/download/v1.2.3/xeTranslate-1.2.3.nvda-addon"}
			bueno = dict(base, firma=firma.firmar(base, clave))
			self.assertEqual(self.act.validarManifiesto(dict(bueno), "v1.2.3")["version"], "1.2.3")
			malos = [
				dict(bueno, version="1.2.4"),                        # alterado tras firmar
				dict(bueno, firma="AAAA"),                            # firma basura
				{k: v for k, v in bueno.items() if k != "firma"},     # sin firma
			]
			for m in malos:
				with self.assertRaises(self.act.ErrorActualizacion):
					self.act.validarManifiesto(m, "v1.2.3")
			for cambio, etiqueta in (({"addon": "otro"}, "v1.2.3"), ({}, "v1.2.4"),
					({"url": "https://ejemplo.org/x.nvda-addon"}, "v1.2.3"), ({"tamano": 0}, "v1.2.3"), ({"sha256": "XYZ"}, "v1.2.3")):
				info = dict(base, **cambio)
				info["firma"] = firma.firmar(info, clave)  # bien firmado, pero con contenido inválido
				with self.assertRaises(self.act.ErrorActualizacion, msg=str(cambio)):
					self.act.validarManifiesto(info, etiqueta)
			# El manifiesto firmado con otra clave no vale con la clave real del complemento.
			self.assertFalse(af.firmaValida(bueno))
		finally:
			self.act.firmaValida = original
		self.assertGreater(self.act.versionTupla("1.0.10"), self.act.versionTupla("1.0.9"))
		self.assertEqual(self.act.versionTupla("v1.0"), self.act.versionTupla("1.0.0"))
		# Descarga verificada por tamaño y SHA-256 (con una URL file://), y cancelación.
		carpeta = tempfile.mkdtemp()
		origen = os.path.join(carpeta, "paquete.nvda-addon")
		datos = os.urandom(300000)
		with open(origen, "wb") as f:
			f.write(datos)
		url = "file:///" + origen.replace("\\", "/")
		info = {"url": url, "tamano": len(datos), "sha256": hashlib.sha256(datos).hexdigest()}
		destino = os.path.join(carpeta, "bajado")
		progreso = []
		self.assertTrue(self.act.descargar(info, destino, progreso.append, threading.Event()))
		self.assertEqual(progreso[-1], 100)
		with self.assertRaises(self.act.ErrorActualizacion):
			self.act.descargar(dict(info, sha256="b" * 64), destino, lambda p: None, threading.Event())
		with self.assertRaises(self.act.ErrorActualizacion):
			self.act.descargar(dict(info, tamano=1000), destino, lambda p: None, threading.Event())
		cancelado = threading.Event()
		cancelado.set()
		self.assertFalse(self.act.descargar(info, destino, lambda p: None, cancelado))

	def test_sonidos_existen(self):
		sonidos = importlib.import_module("xeTranslate.sonidos")
		for archivo in set(sonidos.ARCHIVOS.values()):
			self.assertTrue(os.path.isfile(os.path.join(sonidos.CARPETA, archivo)), archivo)


if __name__ == "__main__":
	unittest.main()
