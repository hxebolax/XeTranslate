# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""El complemento dentro de los módulos auténticos del NVDA instalado (ver arranque.py).

	C:\\Python313-64\\python -X utf8 tests/nvda_real/prueba_nvda.py

Comprueba con el código real de NVDA: carga del complemento, capa de órdenes y gestos, voz después de los
filtros, mensajes en braille (con el controlador de la línea braille virtual, si está), panel de opciones y
diálogos. No sustituye el uso real: ni hay sintetizador, ni foco del sistema, ni ganchos de teclado.
"""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arranque as A

DATOS = os.environ.get("XT_DATOS", os.path.join(A.RAIZ, "adjuntos", "pruebas", "datos1"))
VBD = os.path.join(os.environ.get("APPDATA", ""), "nvda", "addons", "virtualBrailleDisplay")
VBD = VBD if os.path.isdir(VBD) else ""


def setUpModule():
	global app, plugin, conf, braille, inputCore, KG, queueHandler, wx, speech, gui, core
	if not A.disponible():
		raise unittest.SkipTest("Hace falta NVDA instalado y Python 3.13 de 64 bits")
	A.prepararComplementos(DATOS, VBD)
	A.arrancar("es")
	import socket

	def sinRed(*a, **k):
		raise OSError("sin red en las pruebas")
	socket.create_connection = sinRed
	app = A.iniciarSubsistemas()
	import braille
	import config
	import core
	import globalPluginHandler
	import gui
	import inputCore
	import queueHandler
	import speech
	import wx
	from keyboardHandler import KeyboardInputGesture as KG
	globalPluginHandler.initialize()
	plugin = next(p for p in globalPluginHandler.runningPlugins if p.__module__ == "globalPlugins.xeTranslate")
	conf = config.conf["xeTranslate"]
	if VBD:
		braille.handler.setDisplayByName("virtualBraille")
	inputCore.manager.userGestureMap.add("kb:NVDA+shift+x", "globalPlugins.xeTranslate", "GlobalPlugin", "capa")


def tearDownModule():
	plugin.terminate()


def bombear(condicion=lambda: False, limite=15.0):
	"""Bucle de NVDA: cola de funciones y eventos de wx."""
	fin = time.monotonic() + limite
	while time.monotonic() < fin:
		queueHandler.pumpAll()
		bucle = wx.GUIEventLoop.GetActive()
		while bucle.Pending():
			bucle.Dispatch()
		bucle.ProcessIdle()
		braille.handler._handlePendingUpdate()
		if condicion():
			return True
		time.sleep(0.005)
	return False


def dicho():
	return [" ".join(x for x in s if isinstance(x, str)) for s in A.DICHO]


def tecla(nombre):
	try:
		inputCore.manager.executeGesture(KG.fromName(nombre))
	except inputCore.NoInputGestureAction:
		return False
	bombear(limite=0.05)
	return True


def capa(*teclas):
	tecla("NVDA+shift+x")
	for t in teclas:
		tecla(t)


class PruebasNVDA(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.bucle = wx.GUIEventLoop()
		cls.activador = wx.EventLoopActivator(cls.bucle)

	@classmethod
	def tearDownClass(cls):
		del cls.activador

	def setUp(self):
		plugin._salirCapa()
		plugin.interceptor.limpiarCache()
		bombear(limite=0.05)
		A.DICHO.clear()

	def _espera(self, texto, limite=20):
		ok = bombear(lambda: any(texto.lower() in d.lower() for d in dicho()), limite)
		self.assertTrue(ok, f"{texto!r} no está en {dicho()}")

	def test_01_carga(self):
		self.assertTrue(plugin.nucleo.disponible(), plugin.nucleo.error)
		with open(os.path.join(A.CONFIG, "prueba.log"), encoding="utf-8") as f:
			registro = f.read()
		malas = [l for l in registro.splitlines() if l.startswith(("ERROR", "CRITICAL")) and "xetranslate" in l.lower()]
		self.assertEqual(malas, [])

	def test_02_simultanea_y_ultimo(self):
		speech.speakMessage("The file could not be opened.")
		bombear(limite=0.2)
		self.assertIn("The file could not be opened.", dicho())  # desactivada: original
		A.DICHO.clear()
		capa("4")
		self._espera("archivo")
		plugin._fijarActivo(True, anunciar=False)
		try:
			A.DICHO.clear()
			speech.speakMessage("The window is closed.")
			self._espera("ventana")
			self.assertFalse(any("window" in d for d in dicho()), dicho())
		finally:
			plugin._fijarActivo(False, anunciar=False)

	def test_03_favoritos_y_cifras(self):
		from globalPlugins.xeTranslate import configuracion
		configuracion.guardarFavoritos([("en", "es"), ("es", "en")])
		capa("0")
		self._espera("Pulse el número")
		tecla("2")
		self._espera("Favorito 2")
		self.assertEqual((conf["origen"], conf["destino"]), ("es", "en"))
		self.assertFalse(plugin._enCapa)
		capa("9")
		self._espera("Favorito 1")
		self.assertEqual((conf["origen"], conf["destino"]), ("en", "es"))
		conf["origen"] = "auto"
		plugin.alCambiarConfiguracion()

	def test_04_dos_sentidos(self):
		conf["segundoIdioma"] = "en"
		capa("shift+i")
		self._espera("dos sentidos activada")
		try:
			A.DICHO.clear()
			from globalPlugins.xeTranslate import ordenes
			ordenes.traducirPedido(plugin, "Quiero cerrar la ventana y guardar el archivo.", "prueba")
			self._espera("window")
		finally:
			conf["dosSentidos"] = False

	def test_05_recientes(self):
		import api
		copiado = []
		original, api.copyToClip = api.copyToClip, lambda t, notify=False: copiado.append(t) or True
		try:
			plugin.interceptor.historial.vaciar()
			plugin.interceptor.historial.anadir("prueba", "en", "es", "First", "Primero")
			plugin.interceptor.historial.anadir("prueba", "en", "es", "Second", "Segundo")
			capa("shift+u")
			tecla("2")
			self._espera("Primero")
			tecla("1")
			self._espera("Segundo")
			tecla("1")
			self.assertEqual(copiado, ["Segundo"])
			tecla("escape")
			self.assertFalse(plugin._enCapa)
		finally:
			api.copyToClip = original

	def test_06_mayusculas_no_cierran_la_capa(self):
		tecla("NVDA+shift+x")
		self.assertTrue(plugin._enCapa)
		tecla("shift")
		self.assertTrue(plugin._enCapa)
		tecla("j")  # sin orden: cierra
		bombear(limite=0.1)
		self.assertFalse(plugin._enCapa)

	def test_07_todas_las_teclas_existen(self):
		for nombre in list(plugin._GlobalPlugin__capa.values()):
			self.assertTrue(callable(getattr(plugin, "script_" + nombre, None)), nombre)

	def _braille(self):
		return braille.handler.messageBuffer.regions[0].rawText if braille.handler.messageBuffer.regions else ""

	@unittest.skipUnless(VBD, "sin la línea braille virtual")
	def test_08_braille(self):
		self.assertEqual(braille.handler.display.name, "virtualBraille")
		it = plugin.interceptor
		conf["braillePersistente"] = False
		it.mostrarBraille("Mensaje pasajero")
		self.assertIs(braille.handler.buffer, braille.handler.messageBuffer)
		self.assertTrue(braille.handler._messageCallLater.IsRunning())
		conf["braillePersistente"] = True
		speech.cancelSpeech()  # como al pulsar una tecla: no se junta con el mensaje anterior
		it.mostrarBraille("Mensaje fijo")
		bombear(limite=6)
		self.assertIs(braille.handler.buffer, braille.handler.messageBuffer, "el mensaje fijo ha desaparecido")
		self.assertEqual(self._braille(), "Mensaje fijo")
		# Lo mismo, visto por la línea virtual: celdas no vacías.
		from globalPlugins.virtualBrailleDisplay.runtime import runtime
		self.assertTrue(runtime.driverConnected)
		self.assertTrue(any(braille.handler.buffer.windowBrailleCells))
		it.mostrarBraille("y su continuación")  # otra parte del mismo objeto, seguida: se junta
		# Un mensaje normal de NVDA lo sustituye y vuelve a tener su temporizador.
		braille.handler.message("Otro mensaje")
		self.assertTrue(braille.handler._messageCallLater.IsRunning())
		braille.handler._dismissMessage()
		conf["braillePersistente"] = False

	def test_09_panel_y_dialogos(self):
		from globalPlugins.xeTranslate.gui_ajustes import PanelAjustes
		from globalPlugins.xeTranslate.gui_correcciones import DialogoFavoritos
		from gui import settingsDialogs
		f = settingsDialogs.NVDASettingsDialog(gui.mainFrame, PanelAjustes)
		try:
			self.assertIsInstance(f.currentCategory, PanelAjustes)
			f.currentCategory.onSave()
		finally:
			f.DestroyLater()
		d = DialogoFavoritos(gui.mainFrame, plugin)
		d.Destroy()
		for abrir in (plugin.abrirAsistente, plugin.abrirCorrecciones, plugin.abrirVelocidad):
			abrir()
			bombear(limite=0.1)
		from globalPlugins.xeTranslate import gui_asistente, gui_correcciones
		for clase in (gui_asistente.DialogoAsistente, gui_asistente.DialogoVelocidad, gui_correcciones.DialogoCorrecciones):
			self.assertTrue(clase._instancia, clase.__name__)
			clase._instancia.Close()

	def test_10_correccion(self):
		c = plugin.interceptor.correcciones
		c.anadir("Open 3 files", "Abre ya 3 ficheros", "es")
		c.guardar()
		plugin._fijarActivo(True, anunciar=False)
		try:
			speech.speakMessage("Open 7 files")
			self._espera("Abre ya 7 ficheros")
		finally:
			plugin._fijarActivo(False, anunciar=False)

	def test_11_idioma_que_falta(self):
		conf["red"] = True
		pedidos = []
		original = plugin._planIdioma
		plugin._planIdioma = lambda par: pedidos.append(par) or [{"id": "x", "size": 25 << 20, "src": par[0], "tgt": "en"}]
		plugin._fijarActivo(True, anunciar=False)
		try:
			for _n in range(2):
				speech.speakMessage("Das Fenster wurde geschlossen und die Datei wurde gespeichert.")
				bombear(limite=1.5)
			self._espera("Falta el modelo")
			self.assertEqual(sum("Falta el modelo" in d for d in dicho()), 1, dicho())
			self.assertEqual(pedidos, [("de", "es")])
		finally:
			conf["red"] = False
			plugin._planIdioma = original
			plugin._fijarActivo(False, anunciar=False)

	def test_12_portapapeles_y_subtitulos(self):
		conf["portapapelesAmbito"] = "todas"
		capa("shift+c")
		self._espera("cualquier aplicación")
		v = plugin.vigilantePortapapeles
		import api
		original = api.getClipData
		try:
			# Sin tocar el portapapeles del equipo: se simula el cambio de secuencia y su texto.
			api.getClipData = lambda: "The meeting is tomorrow."
			v._pulso.Stop()
			v._numero = lambda: v._secuencia + 1
			from globalPlugins.xeTranslate import vigilantes
			privado, vigilantes._portapapelesPrivado = vigilantes._portapapelesPrivado, lambda: False
			v.mirar()
			self._espera("reunión")
			vigilantes._portapapelesPrivado = privado
		finally:
			api.getClipData = original
		capa("shift+c")
		self._espera("desactivada")
		capa("shift+v")
		self._espera("subtítulos activada")
		self.assertTrue(plugin.vigilanteSubtitulos)
		bombear(limite=1)
		plugin.detenerSubtitulos()

	def _campo(self, texto):
		"""Campo de edición auténtico de Windows, visto por NVDA como cualquier otro."""
		import api
		import NVDAObjects.IAccessible
		marco = wx.Frame(gui.mainFrame, title="Prueba")
		self.addCleanup(marco.Destroy)
		campo = wx.TextCtrl(marco, style=wx.TE_MULTILINE, value=texto)
		obj = NVDAObjects.IAccessible.getNVDAObjectFromEvent(campo.GetHandle(), -4, 0)
		original = api.getFocusObject()
		self.addCleanup(api.setFocusObject, original)
		self.addCleanup(api.setNavigatorObject, original)
		api.setFocusObject(obj)
		api.setNavigatorObject(obj)
		return campo, obj

	def test_14_revision_y_objeto(self):
		import api
		import textInfos
		campo, obj = self._campo("The house is big.\nThe window is open.")
		info = obj.makeTextInfo(textInfos.POSITION_FIRST)
		info.move(textInfos.UNIT_LINE, 1)
		api.setReviewPosition(info)
		capa("7")
		self._espera("ventana")
		self.assertFalse(any("casa" in d for d in dicho()), dicho())
		A.DICHO.clear()
		info = obj.makeTextInfo(textInfos.POSITION_FIRST)
		info.move(textInfos.UNIT_WORD, 1)
		api.setReviewPosition(info)
		capa("6")
		self._espera("casa")
		A.DICHO.clear()
		capa("5")
		self._espera("ventana")

	def test_15_sustituir_seleccion(self):
		from globalPlugins.xeTranslate import gui_texto, ordenes
		campo, obj = self._campo("Hola. Quiero cerrar la ventana. Gracias.")
		inicio = campo.GetValue().index("Quiero")
		campo.SetSelection(inicio, inicio + len("Quiero cerrar la ventana."))
		conf["segundoIdioma"] = "en"
		# El pegado se hace con Control+V en la ventana activa: aquí se escribe en el campo directamente.
		pegado, gui_texto._pegar = gui_texto._pegar, lambda p, t: campo.WriteText(t)
		sueltas, ordenes.teclasSueltas = ordenes.teclasSueltas, lambda: True
		try:
			capa("shift+s")
			self._espera("Sustituido")
			self.assertTrue(campo.GetValue().startswith("Hola. "), campo.GetValue())
			self.assertTrue(campo.GetValue().endswith(" Gracias."), campo.GetValue())
			self.assertIn("window", campo.GetValue())
		finally:
			gui_texto._pegar, ordenes.teclasSueltas = pegado, sueltas

	def test_16_objeto_vigilado(self):
		campo, obj = self._campo("Line that was already here.")
		capa("shift+o")
		self._espera("texto nuevo")
		bombear(limite=1)
		campo.AppendText("\nThe game is about to start.")
		self._espera("juego")
		self.assertFalse(any("ya estaba" in d for d in dicho()), dicho())
		capa("shift+o")
		self._espera("desactivada")

	def test_17_lector_de_subtitulos_en_directo(self):
		"""El hilo de UI Automation, con una ventana propia en lugar de la de Windows (que pide consentimiento)."""
		from globalPlugins.xeTranslate import vigilantes as v
		marco = wx.Frame(gui.mainFrame, title="Subtítulos", pos=(-3000, -3000))  # fuera de la pantalla
		self.addCleanup(marco.Destroy)
		texto = wx.StaticText(marco, id=4321, label="Good morning everyone.")
		marco.ShowWithoutActivating()
		originales = v.ventanaDirectos, v.ID_TEXTO_DIRECTOS
		v.ventanaDirectos, v.ID_TEXTO_DIRECTOS = marco.GetHandle, "4321"
		conf["subtitulosFuente"] = "directos"
		try:
			capa("shift+v")
			self._espera("días")
			texto.SetLabel("Good morning everyone. The class starts now.")
			self._espera("clase")
		finally:
			plugin.detenerSubtitulos()
			v.ventanaDirectos, v.ID_TEXTO_DIRECTOS = originales
			conf["subtitulosFuente"] = "auto"

	def test_13_manual_de_la_capa(self):
		capa("h")
		bombear(limite=0.3)

	def test_99_sin_errores(self):
		with open(os.path.join(A.CONFIG, "prueba.log"), encoding="utf-8") as f:
			registro = f.read()
		i = registro.find("XeTranslate: error")
		self.assertEqual(i, -1, registro[max(0, i - 300):i + 2500])
		self.assertNotIn("error executing script", registro.lower())


if __name__ == "__main__":
	unittest.main(verbosity=2)
