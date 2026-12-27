# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Pruebas del interceptor de voz del complemento con módulos de NVDA simulados y la DLL real.

Los módulos simulados reproducen el contrato de NVDA que usa el interceptor:
speech.speak aplica filter_speechSequence y, si la secuencia no queda vacía, la «pronuncia».
Esto NO sustituye la prueba manual con NVDA (docs/Pruebas.md); comprueba la lógica de orden,
cancelación, caché, prioridades, callbacks y plazos sin bloquear.
"""

import enum
import importlib
import os
import shutil
import sys
import tempfile
import time
import types
import unittest

import comun

ADDON = os.path.join(comun.RAIZ, "nvda", "addon", "globalPlugins")


# ------------------------------------------------------------------ simulación de NVDA
class _Filtro:
	def __init__(self):
		self.manejadores = []

	def register(self, f):
		self.manejadores.append(f)

	def unregister(self, f):
		self.manejadores.remove(f)

	def apply(self, valor):
		for f in self.manejadores:
			valor = f(valor)
		return valor


class _Accion(_Filtro):
	def notify(self, **kw):
		for f in list(self.manejadores):
			f(**kw)


class Spri(enum.IntEnum):
	NORMAL = 0
	NEXT = 1
	NOW = 2


class SynthParamCommand:
	pass


class BaseCallbackCommand:
	pass


class PitchCommand(SynthParamCommand):
	def __init__(self, offset=0):
		self.offset = offset


class CharacterModeCommand(SynthParamCommand):
	def __init__(self, state):
		self.state = state


class LangChangeCommand(SynthParamCommand):
	def __init__(self, lang):
		self.lang = lang

	def __repr__(self):
		return f"LangChangeCommand({self.lang!r})"


class CallbackCommand(BaseCallbackCommand):
	def __init__(self, nombre):
		self.nombre = nombre


PRONUNCIADO = []
SONIDOS = []


def _instalarSimulacion(datos):
	mods = {}
	# Cada batería usa su carpeta: los módulos ya importados recordarían la de la anterior.
	for nombre in [n for n in sys.modules if n == "xeTranslate" or n.startswith("xeTranslate.")]:
		del sys.modules[nombre]

	def mod(nombre, **attrs):
		m = types.ModuleType(nombre)
		m.__dict__.update(attrs)
		sys.modules[nombre] = m
		mods[nombre] = m
		return m

	import builtins
	builtins._ = lambda s: s
	mod("addonHandler", initTranslation=lambda: None)
	mod("nvwave", playWaveFile=lambda ruta, asynchronous=True, **k: SONIDOS.append(os.path.basename(ruta)))
	mod("api", getFocusObject=lambda: None)
	mod("braille", handler=types.SimpleNamespace(message=lambda m: None))

	mod("core", callLater=lambda ms, f, *a: None)
	mod("baseObject", AutoPropertyObject=types.SimpleNamespace(invalidateCaches=lambda: None))
	mod("winUser", setForegroundWindow=lambda h: None, getAsyncKeyState=lambda vk: 0)
	mod("textInfos", UNIT_WORD="word", UNIT_LINE="line", UNIT_PARAGRAPH="paragraph", POSITION_ALL="all", POSITION_SELECTION="selection")

	class _Rol(enum.Enum):
		BUTTON = "botón"
		LINK = "enlace"

		@property
		def displayString(self):
			return self.value

	class _Estado(enum.Enum):
		CHECKED = "marcado"

		@property
		def displayString(self):
			return self.value

		@property
		def negativeDisplayString(self):
			return "no " + self.value

	mod("controlTypes", Role=_Rol, State=_Estado)
	filtro = _Filtro()
	cancelado = _Accion()

	def speak(speechSequence, symbolLevel=None, priority=Spri.NORMAL):
		s = filtro.apply(list(speechSequence))
		if s:
			PRONUNCIADO.append((s, priority, symbolLevel))

	speech_speech = types.ModuleType("speech.speech")
	speech_speech.speak = speak

	def speakMessage(text, priority=None):
		# Como en NVDA: ui.message -> speech.speakMessage -> speech.speak.
		speak([text], priority=priority or Spri.NORMAL)
	speech_speech.speakMessage = speakMessage
	speech_speech.pre_speechCanceled = cancelado
	sp = mod("speech", speak=speak, speech=speech_speech, filter_speechSequence=filtro)
	sys.modules["speech.speech"] = speech_speech
	mod("speech.extensions", filter_speechSequence=filtro, pre_speechCanceled=cancelado)
	sp.commands = mod("speech.commands", CharacterModeCommand=CharacterModeCommand, LangChangeCommand=LangChangeCommand,
		SynthParamCommand=SynthParamCommand, BaseCallbackCommand=BaseCallbackCommand, PitchCommand=PitchCommand)
	mod("speech.priorities", Spri=Spri)
	sp.extensions = sys.modules["speech.extensions"]

	class _Timer:
		def __init__(self, *a, **k):
			self._on = False

		def Start(self, ms):
			self._on = True

		def Stop(self):
			self._on = False

		def IsRunning(self):
			return self._on

	mod("wx", Timer=_Timer, CallLater=lambda ms, f, *a: f(*a))

	class _Log:
		def __getattr__(self, n):
			return lambda *a, **k: None
	mod("logHandler", log=_Log())
	class _Conf(dict):
		spec = {}
	cconf = _Conf()
	mod("config", conf=cconf)
	mod("globalVars", appArgs=types.SimpleNamespace(configPath=datos, secure=False))
	mod("languageHandler", getLanguage=lambda: "es", getLanguageDescription=lambda c: None)
	# Paquete del complemento sin ejecutar su __init__.py (que necesita la interfaz de NVDA).
	pkg = types.ModuleType("xeTranslate")
	pkg.__path__ = [os.path.join(ADDON, "xeTranslate")]
	sys.modules["xeTranslate"] = pkg
	configuracion = importlib.import_module("xeTranslate.configuracion")
	valores = {}
	for k, v in configuracion.ESPECIFICACION.items():
		por_defecto = v.split("default=")[1].rsplit(")", 1)[0].strip("'")
		if v.startswith("boolean"):
			valores[k] = por_defecto == "True"
		elif v.startswith("integer"):
			valores[k] = int(por_defecto.split(",")[0])
		else:
			valores[k] = por_defecto
	cconf["xeTranslate"] = valores
	return filtro, cancelado, speak


class _PluginFalso:
	def __init__(self, nucleo, contexto):
		self.nucleo = nucleo
		self.posibleTraducir = True
		self._ctx = contexto

	def contextoActual(self):
		return self._ctx


def setUpModule():
	global TMP, filtro, cancelado, speak, interceptor_mod, nucleo, conf
	TMP = tempfile.mkdtemp(prefix="xt_interceptor_")
	# Copia ligera: enlaza los modelos reales de datos1 en una carpeta de configuración simulada.
	destino = os.path.join(TMP, "xeTranslate")
	shutil.copytree(comun.DATOS, destino, ignore=shutil.ignore_patterns("tmp", "catalogo"))
	filtro, cancelado, speak = _instalarSimulacion(TMP)
	interceptor_mod = importlib.import_module("xeTranslate.interceptor")
	nucleo_mod = importlib.import_module("xeTranslate.nucleo")
	nucleo_mod.RUTA_DLL = comun.DLL
	conf = sys.modules["config"].conf["xeTranslate"]
	conf["red"] = False
	nucleo = nucleo_mod.Nucleo()
	assert nucleo.iniciar(), nucleo.error


def tearDownModule():
	nucleo.cerrar()
	shutil.rmtree(TMP, ignore_errors=True)


FRASES = ["The file you are trying to open is already in use.", "Please restart the computer to finish installing updates.",
	"Do not turn off the device while it is updating.", "The connection to the server was lost a moment ago.",
	"This message will be deleted automatically in ten days.", "The battery level is low, please connect the charger."]
PARRAFO = " ".join(FRASES)


class PruebasInterceptor(unittest.TestCase):
	def setUp(self):
		PRONUNCIADO.clear()
		ctx = interceptor_mod.Contexto("notepad", "en", "es")
		self.plugin = _PluginFalso(nucleo, ctx)
		self.it = interceptor_mod.Interceptor(self.plugin)
		self.it.instalar()
		self.it.limpiarCache()

	def tearDown(self):
		self.it.desinstalar()

	def _esperar(self, segundos=20):
		fin = time.monotonic() + segundos
		while self.it._pendientes and time.monotonic() < fin:
			self.it._procesar()
			time.sleep(0.005)
		self.it._procesar()

	def _textos(self):
		return [" ".join(x for x in s if isinstance(x, str)) for s, _p, _n in PRONUNCIADO]

	def test_aplaza_y_pronuncia_traducido(self):
		speak(["Open the file"])
		self.assertEqual(PRONUNCIADO, [])  # aplazado: no se dijo el original
		self._esperar()
		self.assertEqual(len(PRONUNCIADO), 1)
		secuencia = PRONUNCIADO[0][0]
		self.assertIsInstance(secuencia[0], LangChangeCommand)
		self.assertEqual(secuencia[0].lang, "es")
		self.assertIn("archivo", self._textos()[0].lower())

	# ---- versión 1.1.6: voz por frases, turno y adelanto
	def _entero(self, secuencia):
		"""Lo que se dice sin repartir por frases, como referencia."""
		conf["hablarPorFrases"] = False
		try:
			speak(list(secuencia))
			self._esperar()
		finally:
			conf["hablarPorFrases"] = True
		r = list(PRONUNCIADO)
		PRONUNCIADO.clear()
		self.it.limpiarCache()
		nucleo.xt.cache_clear()
		return r

	def test_por_frases_dice_lo_mismo(self):
		fin, cambio = CallbackCommand("fin"), CallbackCommand("mitad")
		secuencia = [PitchCommand(10), "Settings", cambio, PARRAFO, PitchCommand(), PARRAFO + " Goodbye my friend.", fin]
		entero = self._entero(secuencia)
		self.assertEqual(len(entero), 1)
		nucleo.xt.configure(sentence_threads=1)
		interceptor_mod.LETRAS_POR_SEGUNDO, antes = 1e6, interceptor_mod.LETRAS_POR_SEGUNDO
		try:
			speak(list(secuencia))
			self._esperar()
		finally:
			interceptor_mod.LETRAS_POR_SEGUNDO = antes
			nucleo.xt.configure(sentence_threads=0)
		self.assertGreater(len(PRONUNCIADO), 2)
		unir = lambda partes: "|".join("".join(x for x in s if isinstance(x, str)) for s in partes)
		self.assertEqual(unir([s for s, _p, _n in PRONUNCIADO]).replace("|", ""), unir([entero[0][0]]))
		# Cada marca, una sola vez y en su sitio; el tono en vigor se repite en cada trozo.
		todos = [x for s, _p, _n in PRONUNCIADO for x in s]
		self.assertEqual([x for x in todos if isinstance(x, CallbackCommand)], [cambio, fin])
		for s, _p, _n in PRONUNCIADO:
			self.assertEqual(s[0].lang, "es")
			self.assertEqual(sum(isinstance(x, LangChangeCommand) for x in s), 1)
		self.assertEqual(PRONUNCIADO[0][0][1].offset, 10)
		self.assertEqual(PRONUNCIADO[-1][0][1].offset, 0)
		# El historial guarda la traducción entera, una vez.
		self.assertEqual(self.it.historial.entradas()[0].traduccion, " ".join(x for x in entero[0][0] if isinstance(x, str)))

	def test_por_frases_no_trocea_sin_necesidad(self):
		"""Mientras dure la voz ya entregada no se añaden más trozos: como mucho, la primera frase y el resto."""
		self.it.limpiarCache()
		nucleo.xt.cache_clear()
		speak([PARRAFO])
		self._esperar()
		self.assertLessEqual(len(PRONUNCIADO), 2)

	def test_por_frases_desactivada(self):
		for clave, valor in (("hablarPorFrases", False), ("modoBilingue", True), ("filtroIdiomas", "nunca")):
			antes = conf[clave]
			conf[clave] = valor
			try:
				PRONUNCIADO.clear()
				self.it.limpiarCache()
				nucleo.xt.cache_clear()
				speak([PARRAFO])
				self._esperar()
				self.assertEqual(len(PRONUNCIADO), 1, clave)
			finally:
				conf[clave] = antes
		# Un comando que NVDA necesita ver junto (voz cancelable, cambio de perfil) tampoco se reparte.
		self.assertFalse(self.it._admiteFrases([PARRAFO, object()], PARRAFO, conf))

	def test_por_frases_cancelar_a_medias(self):
		nucleo.xt.cache_clear()
		nucleo.xt.configure(sentence_threads=1)
		try:
			speak([PARRAFO + " " + PARRAFO])
			fin = time.monotonic() + 20
			while not PRONUNCIADO and time.monotonic() < fin:
				self.it._procesar()
				time.sleep(0.003)
			self.assertTrue(self.it._pendientes, "terminó antes de poder cancelar")
			n = len(PRONUNCIADO)
			cancelado.notify()
			for _i in range(60):
				self.it._procesar()
				time.sleep(0.01)
			self.assertEqual(len(PRONUNCIADO), n)
		finally:
			nucleo.xt.configure(sentence_threads=0)

	def test_por_frases_error_a_medias_no_repite(self):
		"""Si falla después de decir una parte, sigue con el original desde el texto que quedó a medias."""
		p = interceptor_mod.Pendiente(None, ["Uno", "Two", "Three"], [], Spri.NORMAL, None, 0, None, dicho=1, prefijo="Do")
		self.it._hablarOriginal(p)
		self.assertEqual(self._textos(), ["Two Three"])

	def test_lo_conocido_espera_su_turno(self):
		speak(["Settings"])
		self._esperar()
		PRONUNCIADO.clear()
		nucleo.xt.cache_clear()
		speak(["The battery level is very low today."])
		speak(["Settings"])  # en la caché
		speak(["botón"])  # vocabulario de NVDA
		speak([CharacterModeCommand(True), "a"])  # deletreo
		self.assertEqual(PRONUNCIADO, [])
		self._esperar()
		t = self._textos()
		self.assertEqual(len(t), 4)
		self.assertIn("batería", t[0])
		self.assertEqual(t[2:], ["botón", "a"])
		# Lo urgente se adelanta, como en NVDA.
		PRONUNCIADO.clear()
		speak(["The meeting starts in the afternoon."])
		speak(["botón"], priority=Spri.NOW)
		self.assertEqual(self._textos(), ["botón"])
		self._esperar()
		self.assertEqual(len(PRONUNCIADO), 2)

	def test_adelanto_llena_la_cache_sin_hablar(self):
		nucleo.xt.cache_clear()
		self.it._adelantar([["The library opens at nine in the morning."]])
		self.assertIsNotNone(self.it._adelanto)
		fin = time.monotonic() + 20
		while self.it._adelanto and time.monotonic() < fin:
			self.it._procesar()
			time.sleep(0.005)
		self.assertEqual(PRONUNCIADO, [])
		self.assertEqual(self.it.historial.entradas(), [])
		speak(["The library opens at nine in the morning."])
		self.assertEqual(len(PRONUNCIADO), 1)  # al momento, sin esperar
		self.assertIn("biblioteca", self._textos()[0])

	def test_adelanto_en_marcha_se_aprovecha(self):
		nucleo.xt.cache_clear()
		self.it._adelantar([[PARRAFO]])
		trabajo = self.it._adelanto[0]
		fin = time.monotonic() + 5
		while trabajo.poll() == 0 and time.monotonic() < fin:
			time.sleep(0.001)
		speak([PARRAFO])
		if self.it._pendientes:
			self.assertIs(self.it._pendientes[0].trabajo, trabajo)
		self._esperar()
		self.assertIn("archivo", self._textos()[0])
		# Si se va a otro sitio, el adelanto se cancela.
		self.it._adelantar([["The museum is closed on Mondays and holidays."]])
		speak(["The train leaves from platform number four."])
		self.assertIsNone(self.it._adelanto)
		self._esperar()

	def test_motivos(self):
		casos = ((["ab"], "corto", {"longitudMinima": 5}), (["botón"], "vocabulario", {}), (["The door is open."], "soloMensajes", {"soloMensajes": True}),
			(["The door is open."], "", {}))
		for secuencia, motivo, opciones in casos:
			antes = {k: conf[k] for k in opciones}
			conf.update(opciones)
			try:
				speak(secuencia)
				self.assertEqual(self.it.ultimaVoz.motivo, motivo)
			finally:
				conf.update(antes)
		self._esperar()
		self.plugin.posibleTraducir = False
		speak(["Anything else"])
		self.assertEqual((self.it.ultimaVoz.texto, self.it.ultimaVoz.motivo), ("Anything else", "desactivada"))
		self.plugin.posibleTraducir = True
		self.plugin._ctx, self.plugin.motivoSinContexto = None, "protegido"
		speak(["secreto"])
		self.assertEqual((self.it.ultimaVoz.texto, self.it.ultimaVoz.motivo), ("", "protegido"))

	def test_orden_de_entrega(self):
		for t in ["First message.", "Second message.", "Third message."]:
			speak([t])
		self._esperar()
		textos = self._textos()
		self.assertEqual(len(textos), 3)
		self.assertIn("primer", textos[0].lower())
		self.assertIn("segundo", textos[1].lower())
		self.assertIn("tercer", textos[2].lower())

	def test_cancelacion_descarta(self):
		speak(["This must never be spoken after cancel."])
		cancelado.notify()
		speak(["Final focus."])
		self._esperar()
		self.assertEqual(len(PRONUNCIADO), 1)
		self.assertNotIn("nunca", self._textos()[0].lower())

	def test_veinte_flechas(self):
		for i in range(20):
			speak([f"Item number {i} in the list"])
			if i < 19:
				cancelado.notify()
		self._esperar()
		self.assertEqual(len(PRONUNCIADO), 1)
		self.assertIn("19", self._textos()[0])

	def test_cache_inmediata(self):
		speak(["Save changes"])
		self._esperar()
		PRONUNCIADO.clear()
		speak(["Save changes"])
		self.assertEqual(len(PRONUNCIADO), 1)  # desde la caché, sin aplazar
		self.assertFalse(self.it._pendientes)

	def test_deletreo_intacto(self):
		cm = CharacterModeCommand(True)
		speak([cm, "a"])
		self.assertEqual(PRONUNCIADO[0][0], [cm, "a"])

	def test_callbacks_y_prioridad(self):
		cb = CallbackCommand("indice-1")
		speak(["Reading continues here.", cb], priority=Spri.NOW)
		self._esperar()
		seq, prio, _n = PRONUNCIADO[0]
		self.assertIn(cb, seq)  # el mismo objeto: el índice de lectura continua sigue vivo
		self.assertEqual(prio, Spri.NOW)

	def test_anuncio_propio_no_se_traduce(self):
		self.it.anunciar("Traducción simultánea activada")
		self.assertEqual(self._textos(), ["Traducción simultánea activada"])

	def test_vocabulario_nvda(self):
		speak(["botón"])
		self.assertEqual(self._textos(), ["botón"])

	def test_plazo_vencido_dice_original(self):
		conf["tiempoMaximo"] = 200

		class Lento:
			def poll(self):
				return 1

			def cancel(self):
				pass

			def release(self):
				pass
		ctx = self.plugin._ctx
		self.it._pendientes.append(interceptor_mod.Pendiente(Lento(), ["Original text"], [(0, "Original text")],
			Spri.NORMAL, None, self.it._generacion, ctx))
		time.sleep(0.25)
		self.it._procesar()
		conf["tiempoMaximo"] = 2500
		self.assertEqual(self._textos(), ["Original text"])

	def test_destino_conservado(self):
		self.plugin._ctx = interceptor_mod.Contexto("notepad", "auto", "es")
		speak(["Archivo guardado correctamente"])
		self._esperar()
		self.assertEqual(self._textos(), ["Archivo guardado correctamente"])

	def _textoAsync(self, texto, origen, destino, **kw):
		"""Ejecuta traducirTextoAsync con un wx.CallLater diferido (como el real) y un aviso falso."""
		cola = []
		wxm = sys.modules["wx"]
		anterior = wxm.CallLater
		wxm.CallLater = lambda ms, f, *a: cola.append((f, a))
		avisos = []
		self.plugin.aviso = types.SimpleNamespace(empezar=lambda c, d=None: avisos.append(("+", c)),
			terminar=lambda c: avisos.append(("-", c)))
		resultado = []
		try:
			self.it.traducirTextoAsync(texto, origen, destino, lambda r, e: resultado.append((r, e)), **kw)
			fin = time.monotonic() + 20
			while cola and not resultado and time.monotonic() < fin:
				f, a = cola.pop(0)
				time.sleep(0.01)
				f(*a)
		finally:
			wxm.CallLater = anterior
			del self.plugin.aviso
		return resultado, avisos

	def test_texto_async_varias_consultas(self):
		# Regresión 1.0.1: el trabajo se liberaba tras la primera consulta y la segunda fallaba con
		# «Trabajo desconocido o ya liberado» (error 13) al traducir la selección o el portapapeles.
		texto = "The backup could not be restored because the destination folder is not available right now."
		resultado, avisos = self._textoAsync(texto, "en", "es")
		self.assertEqual(len(resultado), 1)
		traduccion, error = resultado[0]
		self.assertTrue(traduccion and "copia" in traduccion.lower(), (traduccion, error))
		self.assertNotIn("liberado", error or "")
		self.assertEqual([x[0] for x in avisos], ["+", "-"])  # el aviso sonoro empieza y termina

	def test_texto_async_explicito_no_conserva(self):
		# «Escribir traducido»: la petición es explícita, así que no se conserva el texto aunque se detecte destino.
		resultado, _avisos = self._textoAsync("Hola, ¿cómo estás?", "es", "en", conservar=False)
		self.assertIn("how", resultado[0][0].lower())

	def test_portapapeles_grande_suena_y_traduce(self):
		# Texto largo (como un portapapeles con muchos párrafos): debe sonar el aviso mientras tarda y
		# después entregar la traducción completa, sin errores ni texto a medias.
		reproducidos = []
		sys.modules["nvwave"] = types.SimpleNamespace(playWaveFile=lambda ruta, asynchronous=True: reproducidos.append(
			(time.monotonic(), os.path.basename(ruta))))
		sys.modules.pop("xeTranslate.sonidos", None)
		sonidos = importlib.import_module("xeTranslate.sonidos")
		aviso = sonidos.AvisoTraduciendo()
		self.plugin.aviso = aviso
		frases = ["The meeting was moved to Thursday because the director is travelling.",
			"Please remember to save your work before closing the application.",
			"The new version improves the speed of the translation engine.",
			"Our team will answer your questions as soon as possible."]
		texto = "\n\n".join(f"{frases[i % 4]} Paragraph number {i}." for i in range(160))
		cola = []
		wxm = sys.modules["wx"]
		anterior = wxm.CallLater
		wxm.CallLater = lambda ms, f, *a: cola.append((f, a))
		resultado = []
		inicio = time.monotonic()
		try:
			self.it.traducirTextoAsync(texto, "en", "es", lambda r, e: resultado.append((r, e, time.monotonic())))
			fin = time.monotonic() + 300
			while cola and not resultado and time.monotonic() < fin:
				f, a = cola.pop(0)
				for _k in range(5):  # el temporizador del aviso late cada 100 ms; el sondeo, cada 50 ms
					time.sleep(0.01)
					if aviso._temporizador and aviso._temporizador.IsRunning():
						aviso._tic()
				f(*a)
		finally:
			wxm.CallLater = anterior
			del self.plugin.aviso
		self.assertEqual(len(resultado), 1)
		traduccion, error, final = resultado[0]
		duracion = final - inicio
		self.assertFalse(error, error)
		self.assertEqual(traduccion.count("\n\n"), 159, "se conservan los 160 párrafos")
		self.assertIn("reunión", traduccion.lower())
		sonidosTrad = [t for t, n in reproducidos if n == "traduciendo.wav"]
		self.assertGreaterEqual(duracion, 1.0, "el texto debe tardar lo suficiente para la prueba")
		self.assertGreaterEqual(len(sonidosTrad), 1, f"sin aviso sonoro en {duracion:.1f} s")
		self.assertGreaterEqual(sonidosTrad[0] - inicio, sonidos.AvisoTraduciendo.RETRASO_MS / 1000 - 0.05)
		self.assertFalse(aviso._esperas, "el aviso se detiene al terminar")
		print(f"\n  portapapeles de {len(texto)} caracteres: {duracion:.1f} s, aviso sonoro {len(sonidosTrad)} veces", flush=True)

	def test_solo_modelo_firefox_hay_ruta(self):
		# Regresión 1.0.4: con origen automático y solo el detector y el modelo Firefox inglés-español
		# instalados, al activar la traducción se avisaba «No hay modelos instalados para traducir a
		# español», porque solo se contaban los modelos del motor CTranslate2 (Firefox usa Marian).
		datos = tempfile.mkdtemp(prefix="xt_solofirefox_")
		os.makedirs(os.path.join(datos, "modelos"))
		for m in ("fasttext_lid.176", "firefox_en-es_3.0-base-memory", "firefox_fr-en_3.0-base-memory"):
			shutil.copytree(os.path.join(comun.DATOS, "modelos", m), os.path.join(datos, "modelos", m))
		xetr = importlib.import_module("xeTranslate.xetranslate")
		xt = xetr.XeTranslate(datos, config={"network_enabled": False}, dll_path=comun.DLL)
		try:
			motores = {m["engine"] for m in xt.installed()["models"]}
			self.assertIn("marian", motores)
			n = sys.modules["xeTranslate.nucleo"].Nucleo()
			n.xt = xt
			# Inglés directo con Firefox y francés a través del inglés (fr-en + en-es), los dos válidos.
			self.assertEqual(sorted(n.origenesConRuta("auto", "", "es")), ["en", "fr"])
			self.assertEqual(n.origenesConRuta("en", "", "es"), ["en"])
			self.assertEqual(n.origenesConRuta("auto", "", "de"), [])  # sin modelos hacia alemán
			# Y la traducción simultánea traduce de verdad con ese único modelo.
			self.assertIn("archivo", xt.translate("Open the file now.", "auto", "es").lower())
		finally:
			xt.close()
			shutil.rmtree(datos, ignore_errors=True)

	def test_sin_contexto_pasa_intacto(self):
		self.plugin._ctx = None
		speak(["Password field"])
		self.assertEqual(self._textos(), ["Password field"])

	# ------------------------------------------------------------ versión 1.1
	def _con(self, **opciones):
		anteriores = {k: conf[k] for k in opciones}
		conf.update(opciones)
		self.addCleanup(conf.update, anteriores)

	def test_bilingue_dice_original_y_traduccion(self):
		self._con(modoBilingue=True)
		speak(["Open the file"])
		self._esperar()
		texto = self._textos()[0]
		self.assertTrue(texto.startswith("Open the file"), texto)
		self.assertIn("archivo", texto.lower())
		# Con el origen fijo, la voz cambia al idioma del original y luego al del destino.
		idiomas = [x.lang for x in PRONUNCIADO[0][0] if isinstance(x, LangChangeCommand)]
		self.assertEqual(idiomas, ["en", "es"])

	def test_filtro_nunca_traducir(self):
		self._con(filtroIdiomas="nunca", idiomasFiltro="en")
		self.plugin._ctx = interceptor_mod.Contexto("notepad", "auto", "es")
		speak(["Open the file"])
		self._esperar()
		self.assertEqual(self._textos()[0], "Open the file")

	def test_filtro_solo_traducir(self):
		self._con(filtroIdiomas="solo", idiomasFiltro="fr,de")
		self.plugin._ctx = interceptor_mod.Contexto("notepad", "auto", "es")
		speak(["Open the file"])
		self._esperar()
		self.assertEqual(self._textos()[0], "Open the file")
		PRONUNCIADO.clear()
		self._con(idiomasFiltro="fr,de,en")
		self.it.limpiarCache()
		speak(["Open the file"])
		self._esperar()
		self.assertIn("archivo", self._textos()[0].lower())

	def test_solo_mensajes(self):
		self._con(soloMensajes=True)
		speak(["Open the file"])  # navegación: no se traduce
		self.assertEqual(self._textos(), ["Open the file"])
		PRONUNCIADO.clear()
		sys.modules["speech.speech"].speakMessage("Download complete")  # aviso (ui.message): sí
		self._esperar()
		self.assertNotIn("Download", self._textos()[0])

	def test_historial_y_cache_por_aplicacion(self):
		speak(["Save changes"])
		self._esperar()
		entradas = self.it.historial.entradas()
		self.assertEqual(entradas[0].original, "Save changes")
		self.assertEqual(entradas[0].app, "notepad")
		self.it.guardarCache()
		ruta = os.path.join(TMP, "xeTranslate", "cache", "notepad.json")
		self.assertTrue(os.path.isfile(ruta))
		# Un interceptor nuevo (NVDA reiniciado) dice la traducción al instante, sin aplazarla.
		otro = interceptor_mod.Interceptor(self.plugin)
		self.it.desinstalar()
		otro.instalar()
		try:
			PRONUNCIADO.clear()
			speak(["Save changes"])
			self.assertEqual(len(PRONUNCIADO), 1)
			self.assertFalse(otro._pendientes)
			self.assertNotIn("Save", self._textos()[0])
			# Cambiar de modelo o de glosario borra también la copia en disco.
			otro.limpiarCache(borrarDisco=True)
			self.assertFalse(os.path.isfile(ruta))
		finally:
			otro.desinstalar()
			self.it.instalar()

	def test_aviso_dudoso(self):
		configuracion = sys.modules["xeTranslate.configuracion"]
		bueno = {"status": "ok", "score": -0.1, "segments": [{"route": "firefox:en-es@3.0"}]}
		malo = {"status": "ok", "score": -0.9, "segments": [{"route": "opusmt:eng-spa/opus"}]}
		conservado = {"status": "kept", "score": -5.0, "segments": [{}]}
		self.assertFalse(configuracion.esDudosa(bueno))
		self.assertTrue(configuracion.esDudosa(malo))
		self.assertFalse(configuracion.esDudosa(conservado))
		SONIDOS.clear()
		self._con(avisoDudoso=True)
		speak(["asdf qwer zxcv tyui ghjk plorb"])
		self._esperar()
		# Firefox puntúa alto incluso el texto sin sentido: puede o no sonar, pero nunca con texto normal.
		SONIDOS.clear()
		self.it.limpiarCache()
		speak(["Please save the file before closing."])
		self._esperar()
		self.assertNotIn("dudoso.wav", SONIDOS)

	def test_lista_async_pagina(self):
		resultados = []
		cola = []
		wxm = sys.modules["wx"]
		anterior = wxm.CallLater
		wxm.CallLater = lambda ms, f, *a: cola.append((f, a))
		try:
			self.it.traducirListaAsync(["Main menu", "Open the file", "Nombre del archivo"], "auto", "es",
				lambda lista, error: resultados.append((lista, error)))
			fin = time.monotonic() + 30
			while cola and not resultados and time.monotonic() < fin:
				f, a = cola.pop(0)
				time.sleep(0.01)
				f(*a)
		finally:
			wxm.CallLater = anterior
		self.assertTrue(resultados)
		lista, error = resultados[0]
		self.assertEqual(len(lista), 3)
		self.assertIn("archivo", lista[1].lower())
		self.assertEqual(lista[2], "Nombre del archivo")  # ya en español: se conserva

	def _modoVoz(self, modo, script=None):
		"""Simula speech.getState().speechMode y la orden en curso de NVDA."""
		import enum
		sp = sys.modules["speech"]

		class SpeechMode(enum.IntEnum):
			off = 0
			beeps = 1
			talk = 2
			onDemand = 3
		estado = types.SimpleNamespace(speechMode=getattr(SpeechMode, modo))
		anteriores = {k: sys.modules.get(k) for k in ("scriptHandler", "inputCore", "speech.sayAll")}
		sp.SpeechMode, sp.getState = SpeechMode, lambda: estado
		sys.modules["scriptHandler"] = types.SimpleNamespace(getCurrentScript=lambda: script)
		sys.modules["inputCore"] = types.SimpleNamespace(manager=types.SimpleNamespace(isInputHelpActive=False))
		sys.modules["speech.sayAll"] = types.SimpleNamespace(SayAllHandler=types.SimpleNamespace(isRunning=lambda: False, startedFromScript=False))

		def restaurar():
			del sp.SpeechMode, sp.getState
			for k, v in anteriores.items():
				if v is None:
					sys.modules.pop(k, None)
				else:
					sys.modules[k] = v
		self.addCleanup(restaurar)

	def test_voz_desactivada_o_pitidos_no_traduce(self):
		for modo in ("off", "beeps"):
			self._modoVoz(modo)
			self.assertEqual(self.it._filtrar(["Open the file"]), ["Open the file"])
			self.assertFalse(self.it._pendientes)
			self.doCleanups()

	def test_modo_a_peticion(self):
		# Fuera de una orden que habla a petición, NVDA descartará la frase: no se traduce.
		self._modoVoz("onDemand", script=None)
		self.assertEqual(self.it._filtrar(["Open the file"]), ["Open the file"])
		self.assertFalse(self.it._pendientes)
		self.doCleanups()
		# Dentro de una orden con speakOnDemand: se traduce sin aplazar (aplazada se perdería).
		orden = lambda g: None
		orden.speakOnDemand = True
		self._modoVoz("onDemand", script=orden)
		r = self.it._filtrar(["Open the file"])
		self.assertTrue(r and r != ["Open the file"], r)
		self.assertIn("archivo", " ".join(x for x in r if isinstance(x, str)).lower())
		self.assertFalse(self.it._pendientes)

	def test_exportar_importar_configuracion(self):
		configuracion = sys.modules["xeTranslate.configuracion"]
		ruta = os.path.join(TMP, "config.json")
		self._con(haz=3, modoBilingue=True)
		n = configuracion.exportar(ruta, [{"src": "en", "tgt": "es", "from": "Home", "to": "Inicio", "mode": "term"}],
			[{"from": "Close", "to": "Cerrar", "tgt": "es", "src": "*", "app": ""}])
		self.assertEqual(n, len(configuracion.ESPECIFICACION))
		conf["haz"] = 1
		conf["modoBilingue"] = False
		import json as _json
		with open(ruta, encoding="utf-8") as f:
			datos = _json.load(f)
		datos["opciones"]["maxModelos"] = 99  # fuera de rango: se ignora
		datos["opciones"]["inventada"] = 1  # desconocida: se ignora
		datos["opciones"]["familia"] = "otra"  # opción no válida: se ignora
		with open(ruta, "w", encoding="utf-8") as f:
			_json.dump(datos, f)
		maxAntes = conf["maxModelos"]
		aplicadas, glosario, correcciones = configuracion.importar(ruta)
		self.assertEqual(conf["haz"], 3)
		self.assertTrue(conf["modoBilingue"])
		self.assertEqual(conf["maxModelos"], maxAntes)
		self.assertEqual(aplicadas, len(configuracion.ESPECIFICACION) - 2)
		self.assertEqual(glosario[0]["mode"], "term")
		self.assertEqual(correcciones[0]["to"], "Cerrar")
		with open(ruta, "w", encoding="utf-8") as f:
			f.write("{}")
		with self.assertRaises(ValueError):
			configuracion.importar(ruta)


if __name__ == "__main__":
	unittest.main()
