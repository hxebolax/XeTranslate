# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Panel de ajustes en las opciones de NVDA, en pestañas, más los perfiles por aplicación y el glosario.

El panel sigue el patrón de NVDA (gui.addonStoreGui usa un wx.Notebook dentro de un SettingsPanel):
cada pestaña es un wx.Panel con su BoxSizerHelper, todas las etiquetas se crean antes que su control
y cada pestaña tiene letras de acceso únicas, que tampoco chocan con «&Aplicar» ni con «&Categorías»
del diálogo de opciones de NVDA. Control+Tab sigue cambiando de categoría, como en todo NVDA; dentro
del panel, Control+AvPág y Control+RePág cambian de pestaña (además de las flechas sobre las pestañas).
"""

from __future__ import annotations

import core
import gui
import wx
from gui import guiHelper, nvdaControls
from gui.settingsDialogs import SettingsPanel

from . import configuracion
from .controles import (CheckListBoxAccesible, ListaAccesible, abrirDialogoListas, botonesAceptarCancelar, instalarAyuda,
	ponerAyuda)
from .idiomas import nombreIdioma
from .xetranslate import XeTranslateError

from .idioma_ui import iniciar as iniciarTraduccion

iniciarTraduccion()


def listaIdiomas(plugin, incluirAuto: bool = False, incluirVacio: str = "") -> tuple:
	"""(códigos, nombres) de los idiomas conocidos por el catálogo; los instalados primero."""
	idiomas = []
	if plugin.nucleo.xt:
		try:
			idiomas = plugin.nucleo.xt.languages()
		except XeTranslateError:
			idiomas = []
	conocidos = {i["code"]: i for i in idiomas}
	for c in ("en", "es", configuracion.idiomaNVDA()):
		conocidos.setdefault(c, {"code": c, "name": c})
	filas = []
	for c, i in conocidos.items():
		instalado = i.get("installed_as_source") or i.get("installed_as_target")
		nombre = nombreIdioma(c, i.get("name", ""))
		if instalado:
			# Translators: Marks a language that has installed models.
			nombre = _("{idioma} (instalado)").format(idioma=nombre)
		filas.append((not instalado, nombre.lower(), c, nombre))
	filas.sort()
	codigos = [f[2] for f in filas]
	nombres = [f[3] for f in filas]
	if incluirAuto:
		codigos.insert(0, "auto")
		nombres.insert(0, nombreIdioma("auto"))
	if incluirVacio:
		codigos.insert(0, "")
		nombres.insert(0, incluirVacio)
	return codigos, nombres


def _seleccionar(ctrl: wx.Choice, codigos: list, valor: str) -> None:
	if valor in codigos:
		ctrl.SetSelection(codigos.index(valor))
	elif codigos:
		ctrl.SetSelection(0)


class PanelAjustes(SettingsPanel):
	# Translators: Title of the add-on settings category.
	title = _("XeTranslate (traductor)")
	plugin = None  # lo asigna el GlobalPlugin

	FAMILIAS = ["firefox", "opusmt", "softcatala", "argos", "hplt"]
	INICIOS = ["voz", "sonido", "ninguno"]
	FALTAS = ["no", "voz", "dialogo"]
	AMBITOS = ["aplicacion", "todas"]
	FUENTES = ["auto", "web", "directos"]
	SALIDAS = ["todo", "voz", "braille"]
	AVISOS = ["ninguno", "fases", "hitos"]
	FILTROS = ["ninguno", "nunca", "solo"]

	# Casillas: (atributo, clave de configuración)
	CASILLAS = (
		("alIniciar", "activarAlIniciar"), ("red", "red"),
		("mezcla", "mezclaIdiomas"), ("conservar", "conservarDestino"), ("vocab", "omitirVocabularioNVDA"),
		("voz", "cambiarIdiomaVoz"), ("lectura", "traducirLecturaContinua"), ("braille", "brailleTraducido"),
		("bilingue", "modoBilingue"), ("soloMensajes", "soloMensajes"),
		("sonidos", "sonidos"), ("sonidoTrad", "sonidoTraduciendo"), ("dudoso", "avisoDudoso"),
		("dlgSel", "dialogoSeleccion"), ("dlgPort", "dialogoPortapapeles"), ("copiar", "copiarTraduccion"),
		("restaurar", "restaurarPortapapeles"),
		("cachePersistente", "cachePersistente"), ("pivote", "pivote"),
		("actualizaciones", "buscarActualizaciones"), ("recursos", "actualizarRecursos"),
		("borrarTodo", "borrarAlDesinstalar"),
		("dosSentidos", "dosSentidos"), ("braillePersistente", "braillePersistente"), ("guiones", "guionesBajos"),
		("patrones", "patronesNumeros"), ("subPropios", "subtitulosPropios"),
		("porFrases", "hablarPorFrases"), ("adelantar", "adelantar"),
	)
	# Números: (atributo, clave)
	NUMEROS = (
		("umbral", "umbralDeteccion"), ("minimo", "longitudMinima"), ("tiempo", "tiempoMaximo"), ("espera", "esperaSincrona"),
		("nAlternativas", "alternativas"), ("nHistorial", "historial"), ("juego", "intervaloJuego"),
		("haz", "haz"), ("hilos", "hilosModelo"), ("trab", "trabajadores"), ("maxm", "maxModelos"), ("cache", "cache"),
		("inactivos", "descargarInactivos"), ("descargas", "descargasParalelas"),
		("subIntervalo", "subtitulosIntervalo"), ("subEspera", "subtitulosEspera"),
		("frases", "hilosFrases"),
	)
	# Listas de opciones: (atributo, clave, valores)
	LISTAS = (
		("filtro", "filtroIdiomas", FILTROS), ("familia", "familia", FAMILIAS), ("avisos", "avisosDescarga", AVISOS),
		("inicio", "avisoInicio", INICIOS), ("falta", "idiomaFaltante", FALTAS), ("portAmbito", "portapapelesAmbito", AMBITOS),
		("subFuente", "subtitulosFuente", FUENTES), ("subSalida", "subtitulosSalida", SALIDAS),
	)

	def makeSettings(self, settingsSizer):
		sh = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		self.pestanas = wx.Notebook(self)
		self._paginas = []
		self._crearGeneral()
		self._crearSimultanea()
		self._crearDeteccion()
		self._crearSonidos()
		self._crearHerramientas()
		self._crearVigilancia()
		self._crearMotor()
		self._crearDescargas()
		self._crearPerfiles()
		sh.addItem(self.pestanas, flag=wx.EXPAND, proportion=1)
		ponerAyuda(self.pestanas, _("Pestañas de las opciones de XeTranslate. Flechas izquierda y derecha, o Control+AvPág "
			"y Control+RePág desde cualquier control del panel, cambian de pestaña."))
		if not self.plugin.nucleo.xt:
			# Translators: Shown when the native core could not be loaded.
			aviso = _("El núcleo de traducción no está disponible: {e}").format(e=self.plugin.nucleo.error)
			sh.addItem(wx.StaticText(self, label=aviso))
		self._cargar()
		instalarAyuda(self)
		self.Bind(wx.EVT_CHAR_HOOK, self._alTecla)

	def _alTecla(self, evt):
		if evt.GetModifiers() == wx.MOD_CONTROL and evt.GetKeyCode() in (wx.WXK_PAGEDOWN, wx.WXK_PAGEUP):
			n = self.pestanas.GetPageCount()
			paso = 1 if evt.GetKeyCode() == wx.WXK_PAGEDOWN else -1
			self.pestanas.SetSelection((self.pestanas.GetSelection() + paso) % n)
			self.pestanas.SetFocus()
			return
		evt.Skip()

	def _pagina(self, titulo: str):
		pagina = wx.Panel(self.pestanas)
		sh = guiHelper.BoxSizerHelper(pagina, orientation=wx.VERTICAL)
		self.pestanas.AddPage(pagina, titulo)
		self._paginas.append((pagina, sh))
		return pagina, sh

	def _cerrarPagina(self, pagina, sh):
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		pagina.SetSizer(caja)

	# ------------------------------------------------------------ pestañas
	def _crearGeneral(self):
		# Translators: Title of a tab of the settings panel.
		p, sh = self._pagina(_("General"))
		self._codO, nombresO = listaIdiomas(self.plugin, incluirAuto=True)
		# Translators: Label of the source language choice.
		self.origen = sh.addLabeledControl(_("Idioma de &origen:"), wx.Choice, choices=nombresO)
		# Translators: Empty target means "the NVDA interface language".
		self._codD, nombresD = listaIdiomas(self.plugin, incluirVacio=_("Idioma de NVDA ({l})").format(
			l=nombreIdioma(configuracion.idiomaNVDA())))
		self.destino = sh.addLabeledControl(_("Idioma de &destino:"), wx.Choice, choices=nombresD)
		# Translators: First option of the fallback language: keep the original text.
		self._codR, nombresR = listaIdiomas(self.plugin, incluirVacio=_("No suponer: conservar el original"))
		self.reserva = sh.addLabeledControl(_("Si no se detecta el &idioma, suponer:"), wx.Choice, choices=nombresR)
		self.dosSentidos = sh.addItem(wx.CheckBox(p, label=_("Traducir en los dos &sentidos los textos que se piden")))
		self._cod2, nombres2 = listaIdiomas(self.plugin, incluirVacio=_("El de «Escribir traducido» o inglés"))
		# Translators: Label of the second language: what is already in the target language is translated to it.
		self.segundo = sh.addLabeledControl(_("Segundo idioma, &para lo que ya está en el de destino:"), wx.Choice, choices=nombres2)
		self.alIniciar = sh.addItem(wx.CheckBox(p, label=_("Activar la traducción al i&niciar NVDA")))
		self.red = sh.addItem(wx.CheckBox(p, label=_("Permitir la conexión a Inte&rnet para descargar modelos y diccionarios")))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		bAsistente = botones.addButton(p, label=_("Asistente de idio&mas..."))
		bGestor = botones.addButton(p, label=_("&Gestor de modelos..."))
		bDic = botones.addButton(p, label=_("Diccionarios sin cone&xión..."))
		sh.addItem(botones)
		A = ponerAyuda
		A(self.origen, _("Idioma del texto que se va a traducir. «Automático» detecta el idioma de cada frase, lo más "
			"cómodo si lee contenido en varios idiomas. Elija un idioma fijo si siempre lee en el mismo: es algo más rápido "
			"y fiable con textos muy cortos."))
		A(self.destino, _("Idioma al que se traduce. Por defecto, el de la interfaz de NVDA. Necesita al menos un modelo "
			"instalado que llegue a este idioma (directamente o a través del inglés)."))
		A(self.reserva, _("Qué idioma suponer cuando la detección no está segura, por ejemplo con palabras sueltas como "
			"«OK». «Conservar el original» deja ese texto sin traducir. Aconsejado: el idioma que más lee, normalmente inglés."))
		A(self.dosSentidos, _("Al traducir la selección, el portapapeles, lo último que dijo NVDA u otro texto que usted pida: si ya "
			"está en el idioma de destino, se traduce al segundo idioma. Así una sola orden sirve para leer lo que recibe y para "
			"preparar lo que envía. No afecta a la traducción simultánea."))
		A(self.segundo, _("Idioma al que se traduce lo que ya está en el de destino. Lo usan la opción anterior y la orden de "
			"sustituir la selección por su traducción, que siempre trabaja en los dos sentidos."))
		A(self.alIniciar, _("Si se marca, la traducción simultánea queda activa cada vez que arranca NVDA. Si no, se activa "
			"desde el menú Herramientas, XeTranslate, o con la tecla que usted asigne en Gestos de entrada."))
		A(self.red, _("Permite que XeTranslate use Internet, solo para actualizar los catálogos y descargar modelos, "
			"diccionarios y actualizaciones. Si lo desmarca, nada sale del equipo. La traducción nunca usa Internet."))
		A(bAsistente, _("Pregunta de qué idiomas quiere traducir y descarga lo necesario. Es la forma más sencilla de empezar."))
		A(bGestor, _("Abre el gestor de modelos para descargar, quitar, verificar, exportar o importar modelos de idioma."))
		A(bDic, _("Abre el gestor de diccionarios bilingües sin conexión (FreeDict) para consultar palabras sueltas."))
		bAsistente.Bind(wx.EVT_BUTTON, lambda e: self.plugin.abrirAsistente())
		bGestor.Bind(wx.EVT_BUTTON, lambda e: self.plugin.abrirGestor())
		bDic.Bind(wx.EVT_BUTTON, lambda e: self.plugin.abrirDiccionarios())
		self._cerrarPagina(p, sh)

	def _crearSimultanea(self):
		p, sh = self._pagina(_("Traducción simultánea"))
		self.mezcla = sh.addItem(wx.CheckBox(p, label=_("Detectar idiomas &mezclados frase a frase")))
		self.conservar = sh.addItem(wx.CheckBox(p, label=_("Conser&var lo que ya está en el idioma destino")))
		self.vocab = sh.addItem(wx.CheckBox(p, label=_("No traducir &roles y estados que NVDA ya dice en su idioma")))
		self.voz = sh.addItem(wx.CheckBox(p, label=_("Cam&biar la voz al idioma destino")))
		self.lectura = sh.addItem(wx.CheckBox(p, label=_("Traducir la &lectura continua")))
		self.porFrases = sh.addItem(wx.CheckBox(p, label=_("Empezar a &hablar con la primera frase de los textos largos")))
		self.adelantar = sh.addItem(wx.CheckBox(p, label=_("Traducir por adelantado la línea sig&uiente en modo exploración")))
		self.braille = sh.addItem(wx.CheckBox(p, label=_("Mostrar la traducción en braill&e")))
		self.braillePersistente = sh.addItem(wx.CheckBox(p, label=_("De&jar fija la traducción en braille hasta cambiar de sitio")))
		self.guiones = sh.addItem(wx.CheckBox(p, label=_("Separar las palabras unidas con &guiones bajos antes de traducir")))
		self.bilingue = sh.addItem(wx.CheckBox(p, label=_("Modo bili&ngüe: decir el original y después la traducción")))
		self.soloMensajes = sh.addItem(wx.CheckBox(p, label=_("Traducir &solo los mensajes y notificaciones")))
		self.filtro = sh.addLabeledControl(_("&Filtro de idiomas:"), wx.Choice, choices=[
			_("Traducir todos los idiomas"), _("No traducir nunca los idiomas marcados"), _("Traducir solo los idiomas marcados")])
		self._codF, nombresF = listaIdiomas(self.plugin)
		self.idiomasFiltro = sh.addLabeledControl(_("Idiomas del fil&tro:"), CheckListBoxAccesible, choices=nombresF, size=(-1, 140))
		A = ponerAyuda
		A(self.mezcla, _("Detecta el idioma de cada frase por separado, para textos que mezclan idiomas. Aconsejado: activado."))
		A(self.conservar, _("No traduce lo que ya está en el idioma destino, aunque haya elegido un idioma de origen fijo. "
			"Aconsejado: activado."))
		A(self.vocab, _("Evita volver a traducir palabras que NVDA ya dice en su idioma, como «botón» o «marcado». Aconsejado: activado."))
		A(self.voz, _("Cambia la voz del sintetizador al idioma de la traducción, para que se pronuncie bien. Necesita que "
			"el sintetizador tenga una voz de ese idioma. Aconsejado: activado."))
		A(self.lectura, _("Traduce también la lectura continua (NVDA+Flecha abajo). Desactívelo si quiere leer documentos "
			"largos en su idioma original."))
		A(self.porFrases, _("En un párrafo largo, NVDA dice la primera frase en cuanto está traducida y sigue con las demás, en vez de "
			"esperar a tenerlas todas. No se aplica con el modo bilingüe ni con el filtro de idiomas. Aconsejado: activado."))
		A(self.adelantar, _("Al moverse con las flechas por una página, línea a línea o párrafo a párrafo, traduce la siguiente mientras NVDA "
			"dice la actual, para que no haya espera al llegar. Gasta algo más de procesador. Aconsejado: activado."))
		A(self.braille, _("Muestra en la línea braille el texto traducido. Desactivado por defecto: el braille se queda con el original."))
		A(self.braillePersistente, _("La traducción se queda en la línea braille mientras no se mueva, como el texto normal, en vez de "
			"desaparecer a los pocos segundos. Necesita la opción anterior y que los mensajes en braille estén activados en NVDA. "
			"Con la voz apagada también se traduce para el braille."))
		A(self.guiones, _("Nombres como «guardar_archivo_nuevo» se traducen como «guardar archivo nuevo». Las rutas, direcciones "
			"web y correos no se tocan. Aconsejado: activado."))
		A(self.bilingue, _("Dice primero el texto original y después su traducción. Útil para aprender un idioma o comprobar "
			"la traducción. También se cambia con la letra B de la capa de órdenes."))
		A(self.soloMensajes, _("Traduce solo los avisos y notificaciones (mensajes de NVDA, de las aplicaciones y "
			"notificaciones de Windows) y deja en su idioma la navegación por menús, botones y documentos."))
		A(self.filtro, _("Permite no traducir nunca ciertos idiomas (por ejemplo, uno que usted entiende) o traducir solo "
			"algunos. Los idiomas se marcan en la lista siguiente. Se aplica a la voz simultánea y a la página completa."))
		A(self.idiomasFiltro, _("Idiomas a los que se aplica el filtro. Espacio marca o desmarca; Control+A marca todos."))
		self.braille.Bind(wx.EVT_CHECKBOX, lambda e: (self.braillePersistente.Enable(self.braille.GetValue()), e.Skip()))
		self.filtro.Bind(wx.EVT_CHOICE, lambda e: self.idiomasFiltro.Enable(self.filtro.GetSelection() > 0))
		self._cerrarPagina(p, sh)

	def _crearDeteccion(self):
		p, sh = self._pagina(_("Detección y tiempos"))
		spin = nvdaControls.SelectOnFocusSpinCtrl
		self.umbral = sh.addLabeledControl(_("&Umbral de confianza de la detección (%):"), spin, min=5, max=95)
		self.minimo = sh.addLabeledControl(_("Le&tras mínimas para traducir un texto:"), spin, min=1, max=50)
		self.tiempo = sh.addLabeledControl(_("Tiempo má&ximo de espera de una traducción (milisegundos):"), spin, min=200, max=15000)
		self.espera = sh.addLabeledControl(_("Espera síncrona (milisegundos; 0 = nunca blo&quear NVDA):"), spin, min=0, max=300)
		A = ponerAyuda
		A(self.umbral, _("Seguridad mínima que debe tener la detección para fiarse del idioma detectado. Más alto: menos "
			"errores pero más textos sin traducir. Aconsejado: 45."))
		A(self.minimo, _("Los textos con menos letras que este número no se traducen (por ejemplo, letras sueltas). Aconsejado: 2."))
		A(self.tiempo, _("Si una traducción tarda más de este tiempo, se lee el texto original para no dejarle en silencio. "
			"Aconsejado: 2500 milisegundos."))
		A(self.espera, _("Tiempo que NVDA puede esperar una traducción antes de seguir. 0 significa que NVDA nunca se detiene "
			"esperando, lo más seguro y aconsejado. Valores de 30 a 80 pueden sonar más fluidos en equipos rápidos."))
		self._cerrarPagina(p, sh)

	def _crearSonidos(self):
		p, sh = self._pagina(_("Sonidos"))
		self.sonidos = sh.addItem(wx.CheckBox(p, label=_("&Sonidos al activar y desactivar y en la capa de órdenes")))
		self.sonidoTrad = sh.addItem(wx.CheckBox(p, label=_("Re&producir un sonido mientras se traduce un texto largo")))
		self.inicio = sh.addLabeledControl(_("Al &empezar una traducción pedida:"), wx.Choice,
			choices=[_("Decir «Traduciendo...»"), _("Solo un sonido"), _("Nada")])
		self.dudoso = sh.addItem(wx.CheckBox(p, label=_("A&viso sonoro cuando una traducción parece dudosa")))
		A = ponerAyuda
		A(self.sonidos, _("Sonidos al activar y desactivar la traducción, al entrar y salir de la capa de órdenes, al "
			"terminar descargas y traducciones largas, y en los errores. Aconsejado: activado."))
		A(self.sonidoTrad, _("Cuando traduce la selección, el portapapeles o un texto escrito y la traducción tarda (por "
			"ejemplo, un texto largo), suena un aviso suave que se repite hasta que termina. La traducción simultánea de la "
			"voz nunca suena. Aconsejado: activado."))
		A(self.inicio, _("Qué ocurre al pedir la traducción de la selección, el portapapeles, una página o un texto reconocido: "
			"decirlo con la voz, solo un sonido corto o nada."))
		A(self.dudoso, _("Suena un aviso corto cuando el modelo tiene poca confianza en su traducción (por ejemplo, con texto "
			"sin sentido o en un idioma mal detectado). Puede pedir alternativas con la letra N de la capa de órdenes."))
		self._cerrarPagina(p, sh)

	def _crearHerramientas(self):
		p, sh = self._pagina(_("Herramientas"))
		spin = nvdaControls.SelectOnFocusSpinCtrl
		self.dlgSel = sh.addItem(wx.CheckBox(p, label=_("Mostrar en un diálogo la traducción de la &selección y del texto reconocido")))
		self.dlgPort = sh.addItem(wx.CheckBox(p, label=_("Mostrar en un diálogo la traducción del &portapapeles")))
		self.copiar = sh.addItem(wx.CheckBox(p, label=_("C&opiar también la traducción al portapapeles")))
		self.restaurar = sh.addItem(wx.CheckBox(p, label=_("&Restaurar el portapapeles después de pegar un texto escrito")))
		self.nAlternativas = sh.addLabeledControl(_("&Número de alternativas de traducción:"), spin, min=2, max=8)
		self.nHistorial = sh.addLabeledControl(_("Traducciones que guarda el &historial (0 = ninguna):"), spin, min=0, max=1000)
		from . import ocr
		self._codOcr = [""] + ocr.idiomasOcr()
		self.idiomaOcr = sh.addLabeledControl(_("&Idioma del reconocimiento de texto (OCR):"), wx.Choice,
			choices=[_("Según el idioma de origen")] + [nombreIdioma(c) for c in self._codOcr[1:]])
		self.juego = sh.addLabeledControl(_("Intervalo del &modo juego (milisegundos):"), spin, min=500, max=10000)
		A = ponerAyuda
		A(self.dlgSel, _("Al traducir el texto seleccionado o el reconocido con OCR, abre un diálogo con el original y la "
			"traducción, donde puede leerlos con calma, copiarlos o traducir a otro idioma. Desmarcado: NVDA dice la traducción."))
		A(self.dlgPort, _("Igual que la opción anterior, pero para la traducción del portapapeles."))
		A(self.copiar, _("Deja la traducción de la selección o del portapapeles en el portapapeles, lista para pegarla "
			"donde quiera. Desmarcado: el portapapeles no se toca."))
		A(self.restaurar, _("La función «Escribir traducido» usa el portapapeles para pegar. Marcado, después de pegar "
			"vuelve a dejar en el portapapeles lo que tenía antes (si era texto). Aconsejado: activado."))
		A(self.nAlternativas, _("Cuántas traducciones distintas se piden al buscar alternativas (letra N de la capa) o al "
			"volver a traducir con más calidad (letra Q). Más alternativas tardan un poco más. Aconsejado: 4."))
		A(self.nHistorial, _("Cuántas traducciones recientes se recuerdan en el historial (letra Y de la capa). Solo se "
			"guardan en memoria, nunca en disco. 0 desactiva el historial. Aconsejado: 100."))
		A(self.idiomaOcr, _("Idioma que usa el reconocimiento de texto de Windows. «Según el idioma de origen» usa el del "
			"origen si está instalado en Windows y, si no, el configurado en NVDA. Solo aparecen los idiomas de OCR instalados."))
		A(self.juego, _("Cada cuánto tiempo el modo juego vuelve a leer la ventana para buscar texto nuevo. Menos tiempo "
			"avisa antes pero usa más procesador. Aconsejado: 1500."))
		self._cerrarPagina(p, sh)

	def _crearVigilancia(self):
		# Translators: Title of the settings tab about subtitles and clipboard watching.
		p, sh = self._pagina(_("Subtítulos y portapapeles"))
		spin = nvdaControls.SelectOnFocusSpinCtrl
		self.subFuente = sh.addLabeledControl(_("&Subtítulos que se traducen:"), wx.Choice, choices=[
			_("Los del vídeo de la página o, si no hay, los subtítulos en directo de Windows"), _("Solo los del vídeo de la página"),
			_("Solo los subtítulos en directo de Windows")])
		self.subSalida = sh.addLabeledControl(_("&Decir los subtítulos con:"), wx.Choice,
			choices=[_("Voz y braille"), _("Solo voz"), _("Solo braille")])
		self.subPropios = sh.addItem(wx.CheckBox(p, label=_("Decir también los que &ya están en el idioma de destino")))
		self.subEspera = sh.addLabeledControl(_("&Esperar a que el subtítulo deje de cambiar (milisegundos):"), spin, min=0, max=5000)
		self.subIntervalo = sh.addLabeledControl(_("Leer los subtítulos cada (&milisegundos):"), spin, min=150, max=3000)
		self.portAmbito = sh.addLabeledControl(_("&Traducir lo que se copie al portapapeles en:"), wx.Choice,
			choices=[_("La aplicación donde se activa"), _("Todas las aplicaciones")])
		A = ponerAyuda
		A(self.subFuente, _("De dónde se leen los subtítulos al activar su traducción (Mayús+V en la capa de órdenes). Los del vídeo "
			"funcionan en reproductores web como YouTube, Netflix, Prime Video o Vimeo, con los subtítulos activados. Los subtítulos en "
			"directo de Windows 11 (Windows+Control+L) transcriben cualquier sonido del equipo."))
		A(self.subSalida, _("Dónde se presenta la traducción. «Solo braille» deja oír el vídeo sin que hable NVDA."))
		A(self.subPropios, _("Marcado, NVDA dice también los subtítulos que no hace falta traducir. Desmarcado, solo los de otros idiomas."))
		A(self.subEspera, _("Los subtítulos automáticos aparecen palabra a palabra. NVDA traduce cada frase al terminar o cuando pasa este "
			"tiempo sin cambios. Menos tiempo: responde antes pero parte más las frases. Aconsejado: 900."))
		A(self.subIntervalo, _("Cada cuánto se miran los subtítulos o el objeto vigilado. Menos tiempo responde antes y usa más procesador. "
			"Aconsejado: 400."))
		A(self.portAmbito, _("Al activar la traducción automática del portapapeles (Mayús+C en la capa de órdenes), si vale solo para la "
			"aplicación en la que está o para todas. Las contraseñas que copian los gestores de contraseñas no se leen."))
		self._cerrarPagina(p, sh)

	def _crearMotor(self):
		p, sh = self._pagina(_("Motor y memoria"))
		spin = nvdaControls.SelectOnFocusSpinCtrl
		self.haz = sh.addLabeledControl(_("&Haz de búsqueda (1 = más rápido, más = algo mejor):"), spin, min=1, max=4)
		self.hilos = sh.addLabeledControl(_("Hilos por &modelo:"), spin, min=1, max=4)
		self.frases = sh.addLabeledControl(_("Frases de un te&xto a la vez (0 = según el equipo):"), spin, min=0, max=8)
		self.trab = sh.addLabeledControl(_("Traducciones &simultáneas:"), spin, min=1, max=4)
		self.maxm = sh.addLabeledControl(_("Modelos cargados a la ve&z:"), spin, min=1, max=4)
		self.cache = sh.addLabeledControl(_("Entradas de la caché de &traducciones:"), spin, min=0, max=50000)
		self.cachePersistente = sh.addItem(wx.CheckBox(p, label=_("&Guardar las traducciones de cada aplicación entre sesiones")))
		self.patrones = sh.addItem(wx.CheckBox(p, label=_("&Reutilizar las traducciones que solo cambian en los números")))
		self.inactivos = sh.addLabeledControl(_("&Descargar de la memoria los modelos sin uso tras (minutos; 0 = nunca):"), spin, min=0, max=240)
		self.pivote = sh.addItem(wx.CheckBox(p, label=_("Permitir rutas con idioma &pivote (dos modelos encadenados)")))
		self.familia = sh.addLabeledControl(_("&Familia preferida si hay varias:"), wx.Choice,
			choices=["Firefox Translations (Mozilla)", "OPUS-MT (Helsinki-NLP)", "Softcatalà", "Argos Translate", "HPLT"])
		bMedir = sh.addItem(wx.Button(p, label=_("Medir la &velocidad de los modelos...")))
		bMedir.Bind(wx.EVT_BUTTON, lambda e: self.plugin.abrirVelocidad())
		A = ponerAyuda
		A(self.haz, _("Cuántas alternativas explora el traductor. 1 es lo más rápido y permite cancelar al instante; 2 o más "
			"puede mejorar un poco la calidad a costa de rapidez. Aconsejado para traducción simultánea: 1."))
		A(self.hilos, _("Copias del modelo que traducen a la vez (comparten la memoria de los pesos). Más copias ayudan con "
			"lectura continua en procesadores con muchos núcleos. Aconsejado: 1."))
		A(self.frases, _("Un párrafo de varias frases se reparte entre varios núcleos del procesador y tarda bastante menos. 1 las "
			"traduce de una en una. Solo se nota con los modelos de Firefox y otros del motor Marian. Aconsejado: 0."))
		A(self.trab, _("Traducciones que se procesan en paralelo. Aconsejado: 2."))
		A(self.maxm, _("Cuántos modelos se mantienen cargados en memoria. Más modelos cambian de idioma sin esperas pero "
			"usan más memoria (unos 75 a 140 MB cada uno; los multilingües, entre 350 y 650). Aconsejado: 2."))
		A(self.cache, _("Cuántas traducciones recientes se recuerdan para repetirlas al instante. 0 desactiva la memoria. Aconsejado: 4000."))
		A(self.cachePersistente, _("Guarda en disco lo que ya se tradujo en cada aplicación, para que los menús y botones se "
			"digan traducidos al instante también después de reiniciar NVDA. Se borra al cambiar de modelo o de glosario. "
			"Aconsejado: activado."))
		A(self.patrones, _("Si ya se tradujo «3 mensajes nuevos», «7 mensajes nuevos» se dice al instante con la misma traducción. Solo se "
			"hace cuando la traducción conserva los números y en idiomas donde el plural no cambia con la cifra. Aconsejado: activado."))
		A(self.inactivos, _("Libera la memoria de los modelos que no se han usado durante estos minutos; se vuelven a cargar "
			"solos al necesitarlos (la primera frase tarda un poco más). 0 los mantiene siempre cargados. Aconsejado: 15."))
		A(self.pivote, _("Si no hay un modelo directo, permite traducir encadenando dos (por ejemplo francés → inglés → español). "
			"Aconsejado: activado."))
		A(self.familia, _("Qué familia usar cuando hay varios modelos para el mismo par. Firefox: la más rápida y ligera, "
			"aconsejada. OPUS-MT: sus modelos «tiny» son aún más rápidos. Softcatalà: catalán. Argos y HPLT: alternativas. Los "
			"multilingües (NLLB, SMaLL-100, M2M-100) se usan solo si no hay otro."))
		A(bMedir, _("Mide en este equipo cuánto tarda cada modelo instalado, para saber cuál conviene a la voz simultánea."))
		self._cerrarPagina(p, sh)

	def _crearDescargas(self):
		p, sh = self._pagina(_("Descargas y actualizaciones"))
		spin = nvdaControls.SelectOnFocusSpinCtrl
		self.descargas = sh.addLabeledControl(_("&Descargas simultáneas:"), spin, min=1, max=4)
		self.avisos = sh.addLabeledControl(_("A&visos de las descargas:"), wx.Choice,
			choices=[_("Ninguno"), _("Al terminar o fallar"), _("Cada 25 % y al terminar")])
		self.falta = sh.addLabeledControl(_("Cuando &falte el modelo de un idioma:"), wx.Choice,
			choices=[_("No avisar"), _("Avisar con la voz, una vez por idioma"), _("Preguntar si se descarga")])
		self.actualizaciones = sh.addItem(wx.CheckBox(p, label=_("Buscar act&ualizaciones del complemento automáticamente")))
		self.recursos = sh.addItem(wx.CheckBox(p, label=_("Actualizar &idiomas y documentación automáticamente")))
		A = ponerAyuda
		A(self.descargas, _("Cuántos modelos se descargan a la vez. Aconsejado: 2."))
		A(self.avisos, _("Qué avisos por voz da NVDA sobre las descargas: ninguno, al terminar o fallar, o también cada 25 %."))
		A(self.falta, _("Qué hacer al encontrar un texto en un idioma sin modelo instalado. El aviso se da una vez por idioma en cada "
			"sesión y dice el tamaño; después puede descargarlo con Mayús+D en la capa de órdenes. Nunca se descarga nada sin su permiso."))
		A(self.actualizaciones, _("Si está marcado, XeTranslate comprueba una vez al día (y al poco de arrancar NVDA) si hay una "
			"versión nueva en GitHub y, si la hay, muestra sus novedades y ofrece instalarla. Si lo desmarca, solo se busca cuando "
			"use «Buscar actualizaciones» en el menú del complemento. Aconsejado: activado."))
		A(self.recursos, _("Descarga automáticamente las traducciones de la interfaz y los manuales nuevos o corregidos en cuanto se "
			"publican, sin esperar a una versión nueva del complemento (por ejemplo, cuando alguien añade un idioma). Se comprueba "
			"como mucho una vez al día. Aconsejado: activado."))
		self._cerrarPagina(p, sh)

	def _crearPerfiles(self):
		p, sh = self._pagina(_("Perfiles y copias"))
		botones = guiHelper.ButtonHelper(wx.VERTICAL)
		bPerfiles = botones.addButton(p, label=_("Per&files por aplicación y sitio web..."))
		bGlosario = botones.addButton(p, label=_("Términos fi&jos (glosario)..."))
		bCorrecciones = botones.addButton(p, label=_("Traducciones co&rregidas y paquetes..."))
		bFavoritos = botones.addButton(p, label=_("Idiomas fa&voritos..."))
		bListas = botones.addButton(p, label=_("Configurar listas &y columnas..."))
		bExportar = botones.addButton(p, label=_("&Exportar la configuración..."))
		bImportar = botones.addButton(p, label=_("I&mportar la configuración..."))
		sh.addItem(botones)
		self.borrarTodo = sh.addItem(wx.CheckBox(p, label=_("&Borrar todo rastro de XeTranslate al desinstalarlo (configuración, gestos y datos)")))
		A = ponerAyuda
		A(bPerfiles, _("Permite que una aplicación o un sitio web concretos traduzcan siempre, nunca o según la configuración general, con idiomas propios."))
		A(bGlosario, _("Traducciones fijas que tienen prioridad, por ejemplo «Home» se dirá siempre «Inicio», o nombres que "
			"deben respetarse dentro de cualquier frase."))
		A(bCorrecciones, _("Corrige traducciones para todas las aplicaciones o solo para una, y las comparte o recibe en paquetes, por "
			"ejemplo los de un juego. Las correcciones no se pierden al cambiar de modelo."))
		A(bFavoritos, _("Guarda hasta nueve pares de idiomas para cambiar entre ellos con un número."))
		A(bListas, _("Elige qué se dice al moverse por las columnas de las listas (fila, nombre de la columna, contenido) y "
			"qué columnas muestra el gestor de modelos y en qué orden."))
		A(bExportar, _("Guarda en un archivo todas las opciones de XeTranslate, los perfiles, los modelos preferidos, el "
			"glosario y las traducciones corregidas, para tener una copia o llevarlos a otro equipo. Los modelos no se incluyen."))
		A(bImportar, _("Carga las opciones, perfiles y glosario desde un archivo exportado antes. Las opciones que no existan "
			"o no sean válidas se ignoran."))
		A(self.borrarTodo, _("Si está marcada cuando quite el complemento en la tienda de complementos, al reiniciar NVDA se borra "
			"todo lo de XeTranslate: su sección de la configuración de NVDA (nvda.ini y los perfiles), las teclas que le asignó en "
			"Gestos de entrada y la carpeta «xeTranslate» de la configuración de usuario con los modelos, diccionarios, memoria de "
			"traducciones y glosario. Al actualizar el complemento nunca se borra nada. Desmarcada (por defecto), todo se "
			"conserva para una reinstalación."))
		bPerfiles.Bind(wx.EVT_BUTTON, lambda e: self._modal(DialogoPerfiles))
		bGlosario.Bind(wx.EVT_BUTTON, lambda e: self._modal(DialogoGlosario))
		bCorrecciones.Bind(wx.EVT_BUTTON, lambda e: self.plugin.abrirCorrecciones())
		bFavoritos.Bind(wx.EVT_BUTTON, self._favoritos)
		bListas.Bind(wx.EVT_BUTTON, lambda e: abrirDialogoListas(self))
		bExportar.Bind(wx.EVT_BUTTON, self._exportar)
		bImportar.Bind(wx.EVT_BUTTON, self._importar)
		self._cerrarPagina(p, sh)

	# ------------------------------------------------------------ valores
	def _cargar(self):
		"""Pone en los controles los valores de la configuración (al abrir y después de importar)."""
		c = configuracion.conf()
		_seleccionar(self.origen, self._codO, c["origen"])
		_seleccionar(self.destino, self._codD, c["destino"])
		_seleccionar(self.reserva, self._codR, c["origenReserva"])
		for attr, clave in self.CASILLAS:
			getattr(self, attr).SetValue(bool(c[clave]))
		for attr, clave in self.NUMEROS:
			getattr(self, attr).SetValue(int(c[clave]))
		_seleccionar(self.segundo, self._cod2, c["segundoIdioma"])
		for attr, clave, valores in self.LISTAS:
			getattr(self, attr).SetSelection(valores.index(c[clave]) if c[clave] in valores else 0)
		marcados = configuracion.idiomasFiltrados()
		for i, cod in enumerate(self._codF):
			self.idiomasFiltro.Check(i, cod.split("-")[0].lower() in marcados)
		self.idiomasFiltro.Enable(self.filtro.GetSelection() > 0)
		self.idiomaOcr.SetSelection(self._codOcr.index(c["idiomaOcr"]) if c["idiomaOcr"] in self._codOcr else 0)
		self.braillePersistente.Enable(self.braille.GetValue())

	def _favoritos(self, evt):
		from .gui_correcciones import DialogoFavoritos
		self._modal(DialogoFavoritos)

	def _modal(self, clase):
		d = clase(self, self.plugin)
		try:
			d.ShowModal()
		finally:
			d.Destroy()

	def onSave(self):
		c = configuracion.conf()
		sentidos = (c["dosSentidos"], configuracion.destino(), configuracion.segundoIdioma())
		c["origen"] = self._codO[self.origen.GetSelection()] if self.origen.GetSelection() >= 0 else "auto"
		c["destino"] = self._codD[self.destino.GetSelection()] if self.destino.GetSelection() >= 0 else ""
		c["origenReserva"] = self._codR[self.reserva.GetSelection()] if self.reserva.GetSelection() >= 0 else ""
		for attr, clave in self.CASILLAS:
			c[clave] = getattr(self, attr).GetValue()
		for attr, clave in self.NUMEROS:
			c[clave] = getattr(self, attr).GetValue()
		c["segundoIdioma"] = self._cod2[max(0, self.segundo.GetSelection())]
		for attr, clave, valores in self.LISTAS:
			c[clave] = valores[max(0, getattr(self, attr).GetSelection())]
		c["idiomasFiltro"] = ",".join(cod for i, cod in enumerate(self._codF) if self.idiomasFiltro.IsChecked(i))
		c["idiomaOcr"] = self._codOcr[max(0, self.idiomaOcr.GetSelection())]
		self.plugin.alCambiarConfiguracion()
		if c["dosSentidos"] and sentidos != (True, configuracion.destino(), configuracion.segundoIdioma()):
			# Con una pausa, para que no lo corte lo que dice NVDA al cerrarse las opciones.
			core.callLater(1500, self.plugin.avisarSegundoIdioma)

	# ------------------------------------------------------------ copia de la configuración
	def _exportar(self, evt):
		with wx.FileDialog(self, _("Exportar la configuración de XeTranslate"), defaultFile="xeTranslate-configuracion.json",
				wildcard=_("Configuración de XeTranslate (*.json)|*.json"), style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		try:
			# Se exporta lo que se ve en el panel, aunque aún no se haya pulsado Aceptar.
			self.onSave()
			n = configuracion.exportar(ruta, self.plugin.nucleo.leerGlosario(),
				self.plugin.interceptor.correcciones.entradas)
		except OSError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin.interceptor.anunciar(_("Configuración exportada: {n} opciones.").format(n=n))

	def _importar(self, evt):
		with wx.FileDialog(self, _("Importar la configuración de XeTranslate"),
				wildcard=_("Configuración de XeTranslate (*.json)|*.json"), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		try:
			n, glosario, correcciones = configuracion.importar(ruta)
		except (OSError, ValueError) as e:
			gui.messageBox(_("No se pudo importar la configuración: {e}").format(e=e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		if glosario is not None:
			self.plugin.nucleo.guardarGlosario(glosario)
		if correcciones:
			self.plugin.interceptor.correcciones.incorporar(correcciones)
			self.plugin.interceptor.correcciones.guardar()
		self._cargar()
		self.plugin.alCambiarConfiguracion()
		self.plugin._borrarCaches()
		self.plugin.interceptor.anunciar(_("Configuración importada: {n} opciones.").format(n=n))


class DialogoPerfiles(wx.Dialog):
	"""Perfiles por aplicación y por sitio web: activar o desactivar la traducción e idiomas propios."""

	MODOS = (None, True, False)

	def __init__(self, parent, plugin):
		# Translators: Title of the per-application profiles dialog.
		super().__init__(parent, title=_("XeTranslate: perfiles por aplicación y sitio web"))
		self.plugin = plugin
		self.perfiles = configuracion.perfiles()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of the profile list.
		self.lista = sh.addLabeledControl(_("Perfi&les:"), wx.ListBox, choices=[], size=(360, 160))
		# Translators: Translation mode of a profile.
		self.modo = sh.addLabeledControl(_("&Traducción en esta aplicación o sitio:"), wx.Choice,
			choices=[_("Según la configuración general"), _("Siempre activa"), _("Nunca")])
		self._codO, nO = listaIdiomas(plugin, incluirAuto=True, incluirVacio=_("Usar el general"))
		self.origen = sh.addLabeledControl(_("&Origen:"), wx.Choice, choices=nO)
		self._codD, nD = listaIdiomas(plugin, incluirVacio=_("Usar el general"))
		self.destino = sh.addLabeledControl(_("&Destino:"), wx.Choice, choices=nD)
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Buttons of the profile dialog.
		bAnadir = botones.addButton(self, label=_("Añadir apl&icación..."))
		bSitio = botones.addButton(self, label=_("Añadir sitio &web..."))
		bQuitar = botones.addButton(self, label=_("&Quitar perfil"))
		sh.addItem(botones)
		sh.addDialogDismissButtons(botonesAceptarCancelar(self), separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizer(caja)
		caja.Fit(self)
		ponerAyuda(self.lista, _("Aplicaciones y sitios web con un comportamiento propio. Elija uno para ver y cambiar su configuración. El de un "
			"sitio web tiene prioridad sobre el del navegador."))
		ponerAyuda(self.modo, _("«Según la configuración general» sigue el atajo de activar y desactivar; «Siempre activa» "
			"traduce en esta aplicación aunque la traducción general esté desactivada; «Nunca» no traduce aquí."))
		ponerAyuda(self.origen, _("Idioma de origen solo para esta aplicación. «Usar el general» toma el de las opciones."))
		ponerAyuda(self.destino, _("Idioma de destino solo para esta aplicación. «Usar el general» toma el de las opciones."))
		ponerAyuda(bAnadir, _("Añade una aplicación por el nombre de su módulo de NVDA. Se propone la última aplicación usada."))
		ponerAyuda(bSitio, _("Añade un sitio web por su dirección, por ejemplo «bbc.com». Vale también para sus subdominios. Se propone el de "
			"la página en la que estaba."))
		ponerAyuda(bQuitar, _("Quita el perfil elegido; volverá a usar la configuración general."))
		instalarAyuda(self)
		self.lista.Bind(wx.EVT_LISTBOX, lambda e: self._mostrar())
		for ctrl in (self.modo, self.origen, self.destino):
			ctrl.Bind(wx.EVT_CHOICE, lambda e: self._guardarActual())
		bAnadir.Bind(wx.EVT_BUTTON, self._anadir)
		bSitio.Bind(wx.EVT_BUTTON, self._anadirSitio)
		bQuitar.Bind(wx.EVT_BUTTON, self._quitar)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		self._rellenar()
		self.CentreOnScreen()
		self.lista.SetFocus()

	def _rellenar(self, seleccion: str = ""):
		apps = self._claves = sorted(self.perfiles, key=lambda k: (configuracion.esSitio(k), k))
		# Translators: A website in the list of profiles.
		self.lista.SetItems([_("{sitio}, sitio web").format(sitio=k.removeprefix(configuracion.PREFIJO_SITIO))
			if configuracion.esSitio(k) else k for k in apps])
		if apps:
			self.lista.SetSelection(apps.index(seleccion) if seleccion in apps else 0)
		self._mostrar()

	def _actual(self):
		i = self.lista.GetSelection()
		return self._claves[i] if i >= 0 else None

	def _mostrar(self):
		app = self._actual()
		habilitar = app is not None
		for ctrl in (self.modo, self.origen, self.destino):
			ctrl.Enable(habilitar)
		if not app:
			return
		p = self.perfiles.get(app, {})
		self.modo.SetSelection(self.MODOS.index(p.get("activo")) if p.get("activo") in self.MODOS else 0)
		_seleccionar(self.origen, self._codO, p.get("origen", ""))
		_seleccionar(self.destino, self._codD, p.get("destino", ""))

	def _guardarActual(self):
		app = self._actual()
		if not app:
			return
		self.perfiles[app] = {
			"activo": self.MODOS[max(0, self.modo.GetSelection())],
			"origen": self._codO[max(0, self.origen.GetSelection())],
			"destino": self._codD[max(0, self.destino.GetSelection())],
		}

	def _anadir(self, evt):
		with wx.TextEntryDialog(self, _("Nombre de la aplicación (módulo de NVDA, por ejemplo «firefox» o «winword»):"),
				_("Añadir aplicación"), value=self.plugin.ultimaApp or "") as d:
			if d.ShowModal() != wx.ID_OK:
				return
			app = d.GetValue().strip().lower()
		if app:
			self.perfiles.setdefault(app, {"activo": None, "origen": "", "destino": ""})
			self._rellenar(app)

	def _anadirSitio(self, evt):
		propuesta = self.plugin.sitioActual(getattr(gui.mainFrame, "prevFocus", None))
		with wx.TextEntryDialog(self, _("Dirección del sitio web, por ejemplo «bbc.com»:"), _("Añadir sitio web"), value=propuesta) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			texto = d.GetValue().strip()
		if texto:
			self.anadirSitio(texto)

	def anadirSitio(self, texto: str) -> None:
		sitio = configuracion.sitioDe(texto if "://" in texto else "https://" + texto)
		if not sitio or " " in sitio:
			gui.messageBox(_("Eso no es la dirección de un sitio web."), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		clave = configuracion.PREFIJO_SITIO + sitio
		self.perfiles.setdefault(clave, {"activo": None, "origen": "", "destino": ""})
		self._rellenar(clave)

	def _quitar(self, evt):
		app = self._actual()
		if app:
			self.perfiles.pop(app, None)
			self._rellenar()

	def _aceptar(self, evt):
		configuracion.guardarPerfiles(self.perfiles)
		self.plugin.alCambiarConfiguracion()
		self.EndModal(wx.ID_OK)


class DialogoGlosario(wx.Dialog):
	"""Términos fijos: sustituciones exactas antes de traducir o correcciones de la salida."""

	MODOS = ("exact", "output", "term")

	def __init__(self, parent, plugin):
		# Translators: Title of the glossary dialog.
		super().__init__(parent, title=_("XeTranslate: términos fijos (glosario)"))
		self.plugin = plugin
		self.entradas = plugin.nucleo.leerGlosario()
		sh = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of the glossary list.
		self.lista = sh.addLabeledControl(_("&Entradas:"), ListaAccesible, size=(620, 180))
		for i, (t, a) in enumerate(((_("Original"), 180), (_("Traducción"), 180), (_("Idiomas"), 120), (_("Modo"), 120), (_("Aplicación"), 90))):
			self.lista.InsertColumn(i, t, width=a)
		self._codO, nO = listaIdiomas(plugin, incluirVacio=_("Cualquiera"))
		self.origen = sh.addLabeledControl(_("Idioma de &origen:"), wx.Choice, choices=nO)
		self._codD, nD = listaIdiomas(plugin)
		self.destino = sh.addLabeledControl(_("Idioma de &destino:"), wx.Choice, choices=nD)
		_seleccionar(self.destino, self._codD, configuracion.destino())
		self.de = sh.addLabeledControl(_("&Texto original:"), wx.TextCtrl)
		self.a = sh.addLabeledControl(_("T&raducción:"), wx.TextCtrl)
		self.modo = sh.addLabeledControl(_("&Modo:"), wx.Choice,
			choices=[_("Sustituir el texto completo antes de traducir"), _("Corregir palabras en la traducción"),
				_("Respetar el término dentro de las frases")])
		self.modo.SetSelection(0)
		self.app = sh.addLabeledControl(_("Solo en la aplicación (&vacío: en todas):"), wx.TextCtrl)
		self.mayus = sh.addItem(wx.CheckBox(self, label=_("Distinguir ma&yúsculas")))
		botones = guiHelper.ButtonHelper(wx.HORIZONTAL)
		bAnadir = botones.addButton(self, label=_("A&ñadir"))
		bQuitar = botones.addButton(self, label=_("&Quitar"))
		bImportar = botones.addButton(self, label=_("&Importar..."))
		sh.addItem(botones)
		sh.addDialogDismissButtons(botonesAceptarCancelar(self), separated=True)
		caja = wx.BoxSizer(wx.VERTICAL)
		caja.Add(sh.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizer(caja)
		caja.Fit(self)
		A = ponerAyuda
		A(self.lista, _("Términos fijos guardados. Flechas izquierda y derecha leen cada columna."))
		A(self.origen, _("Idioma del texto original al que se aplica la entrada. «Cualquiera» la aplica sea cual sea el origen."))
		A(self.destino, _("Idioma de la traducción al que se aplica la entrada."))
		A(self.de, _("Texto tal como aparece en el original, por ejemplo «Home»."))
		A(self.a, _("Cómo debe decirse, por ejemplo «Inicio»."))
		A(self.modo, _("«Sustituir el texto completo» se usa cuando todo el fragmento coincide (ideal para nombres de botones). "
			"«Corregir palabras en la traducción» cambia una palabra dentro de cualquier traducción. «Respetar el término "
			"dentro de las frases» protege una palabra o nombre al traducir (por ejemplo, el nombre de un programa) y la "
			"pone como usted indique, sin estropear el resto de la frase."))
		A(self.app, _("Nombre de la aplicación en NVDA, por ejemplo «firefox», si el término solo vale en ella. Vacío: en todas."))
		A(self.mayus, _("Si se marca, «Home» y «home» se consideran distintos. Aconsejado: desmarcado."))
		A(bAnadir, _("Añade la entrada con los datos escritos arriba."))
		A(bQuitar, _("Quita la entrada seleccionada en la lista."))
		A(bImportar, _("Añade entradas desde un archivo JSON o de texto tabulado: origen, destino, original y traducción."))
		instalarAyuda(self)
		bAnadir.Bind(wx.EVT_BUTTON, self._anadir)
		bQuitar.Bind(wx.EVT_BUTTON, self._quitar)
		bImportar.Bind(wx.EVT_BUTTON, self._importar)
		self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
		self._rellenar()
		self.CentreOnScreen()
		self.lista.SetFocus()

	def _rellenar(self):
		self.lista.DeleteAllItems()
		for i, e in enumerate(self.entradas):
			self.lista.InsertItem(i, e.get("from", ""))
			self.lista.SetItem(i, 1, e.get("to", ""))
			self.lista.SetItem(i, 2, "{} → {}".format(nombreIdioma(e.get("src", "")) if e.get("src") not in ("", "*") else _("cualquiera"),
				nombreIdioma(e.get("tgt", ""))))
			self.lista.SetItem(i, 3, {"exact": _("Sustituir"), "output": _("Corregir salida"), "term": _("Respetar término")}.get(
				e.get("mode", "exact"), e.get("mode", "")))
			self.lista.SetItem(i, 4, e.get("app") or _("todas"))
		if self.entradas:
			self.lista.Focus(0)
			self.lista.Select(0)

	def _anadir(self, evt):
		de = self.de.GetValue().strip()
		if not de:
			gui.messageBox(_("Escriba el texto original."), _("Glosario"), wx.OK, self)
			self.de.SetFocus()
			return
		self.entradas.append({
			"src": self._codO[max(0, self.origen.GetSelection())] or "*",
			"tgt": self._codD[max(0, self.destino.GetSelection())],
			"from": de, "to": self.a.GetValue(),
			"mode": self.MODOS[max(0, self.modo.GetSelection())],
			"case": self.mayus.GetValue(), "whole": True, "app": self.app.GetValue().strip().lower(),
		})
		self._rellenar()
		self.de.SetValue("")
		self.a.SetValue("")
		self.plugin.interceptor.anunciar(_("Añadido"))
		self.de.SetFocus()

	def _quitar(self, evt):
		i = self.lista.GetFocusedItem()
		if 0 <= i < len(self.entradas):
			del self.entradas[i]
			self._rellenar()

	def _importar(self, evt):
		with wx.FileDialog(self, _("Importar glosario (JSON o texto tabulado: origen, destino, original, traducción)"),
				wildcard=_("Glosarios (*.json;*.txt;*.tsv)|*.json;*.txt;*.tsv"), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			ruta = fd.GetPath()
		import json
		try:
			with open(ruta, "r", encoding="utf-8-sig") as f:
				texto = f.read()
			try:
				datos = json.loads(texto)
				nuevas = [d for d in datos if isinstance(d, dict) and d.get("from")]
			except ValueError:
				nuevas = []
				for linea in texto.splitlines():
					c = linea.split("\t")
					if len(c) >= 4 and not linea.startswith("#"):
						nuevas.append({"src": c[0] or "*", "tgt": c[1], "from": c[2], "to": c[3], "mode": "exact"})
		except OSError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.entradas.extend(nuevas)
		self._rellenar()
		self.plugin.interceptor.anunciar(_("Importadas {n} entradas.").format(n=len(nuevas)))

	def _aceptar(self, evt):
		try:
			self.plugin.nucleo.guardarGlosario(self.entradas)
		except OSError as e:
			gui.messageBox(str(e), _("Error"), wx.OK | wx.ICON_ERROR, self)
			return
		self.plugin._borrarCaches()
		self.EndModal(wx.ID_OK)
