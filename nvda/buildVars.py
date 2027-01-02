# Variables de compilación del complemento XeTranslate (plantilla oficial AddonTemplate).
# Las cadenas de interfaz están en español (idioma base) y se traducen con gettext.

from site_scons.site_tools.NVDATool.typings import AddonInfo, BrailleTables, SymbolDictionaries

# Since some strings in `addon_info` are translated,
# we need to include them in the .po files.
# Gettext recognizes only strings given as parameters to the `_` function.
# To avoid initializing translations in this module we simply import a "fake" `_` function
# which returns whatever is given to it as an argument.
from site_scons.site_tools.NVDATool.utils import _


addon_info = AddonInfo(
	addon_name="xeTranslate",
	# Translators: Summary of the add-on shown in the add-on store and the add-ons manager.
	addon_summary=_("XeTranslate: traductor simultáneo offline"),
	# Translators: Long description of the add-on.
	addon_description=_("""Traduce en tiempo real, sin conexión, todo lo que NVDA verbaliza.
Usa modelos neuronales de ocho familias (Firefox Translations, OPUS-MT, Argos Translate, HPLT, Softcatalà, NLLB-200,
SMaLL-100 y M2M-100), más de 2000 modelos para más de 200 idiomas, ejecutados localmente por un núcleo nativo de 64 bits
(XeTranslate.dll). Traduce también la selección, el portapapeles, lo que usted escribe, los subtítulos de vídeos,
archivos y carpetas completos (EPUB, Word, PDF, archivos de traducción de programas y muchos más), páginas web enteras y
el texto de la pantalla con reconocimiento de texto. Incluye asistente de idiomas, traducciones corregibles, diccionarios
sin conexión, gestor de modelos, perfiles por aplicación, glosario y ayuda Control+H en todas las opciones. El texto
nunca sale del equipo."""),
	addon_version="1.1.8",
	# Translators: What's new in this version.
	addon_changelog=_("""Corregido (1.1.8): si fallaba la búsqueda automática de actualizaciones, se repetía cada minuto y podía agotar las consultas que GitHub permite a su conexión. Ahora se espera entre una hora y un día, según el error.
Importante (1.1.7): esta versión se instala a mano, una sola vez: cambia la clave que firma las actualizaciones y las versiones anteriores no la reconocen. Las siguientes volverán a llegar desde el actualizador.
Nuevo (1.1.6): los textos largos se empiezan a decir con la primera frase, y sus frases se traducen a la vez en varios núcleos.
Nuevo (1.1.6): en modo exploración, la línea o el párrafo siguiente se traduce por adelantado.
Nuevo (1.1.6): perfiles por sitio web, la orden «¿Por qué no se ha traducido?» y un informe para pedir ayuda sin datos personales.
Nuevo (1.1.6): el texto reconocido con OCR también se traduce en los dos sentidos, y NVDA avisa si falta el modelo de vuelta.
Corregido (1.1.6): un texto ya conocido podía decirse antes que otro anterior que aún se estaba traduciendo.
Nuevo (1.1.5): detector de idioma preciso, que se descarga en el gestor de modelos: acierta mucho más con palabras sueltas y textos cortos.
El gestor de modelos omite, y lo dice, los marcados que no admiten la acción: al quitar, los que no están instalados; al descargar, los que ya lo están, los que se están descargando y los no compatibles.
Corregido (1.1.4): «Usar como preferido» funciona con los modelos multilingües y de grupo, que daban «Idioma desconocido»; pregunta para
qué idiomas usarlos y manda siempre el último que se elige.
Nuevo (1.1.3): traducir lo último que dijo NVDA, el objeto del navegador y la palabra, línea o párrafo de revisión.
Nuevo (1.1.3): traducción en los dos sentidos, idiomas favoritos y sustituir la selección por su traducción.
Nuevo (1.1.3): traducción de los subtítulos de vídeos y de los subtítulos en directo de Windows, de lo que se copia al
portapapeles y del texto nuevo de un objeto.
Nuevo (1.1.3): traducciones que se pueden corregir, por aplicación, y compartir en paquetes.
Nuevo (1.1.3): asistente de idiomas, aviso del idioma que falta y medida de la velocidad de los modelos.
Nuevo (1.1.3): familias SMaLL-100 y Softcatalà, y los modelos «tiny» de OPUS-MT.
Nuevo (1.1.3): traducción fija en la línea braille y repaso de las últimas traducciones con las cifras.
Mejorado (1.1.3): la interfaz sale en inglés si no hay traducción al idioma de NVDA.
Nuevo (1.1.2): interfaz y manual en turco, gracias a Umut KORKMAZ.
Nuevo (1.1.2): con Windows bloqueado no se traduce ni se guarda nada (aporte de AAyoubelbakhti).
Mejorado (1.1.2): con la voz de NVDA desactivada o en pitidos ya no se traduce para nada, y en el modo de voz
«a petición» las órdenes que hablan dicen la traducción en vez de quedarse mudas.
Corregido (1.1.2): al cambiar opciones que afectan al resultado (conservar el idioma destino, idiomas mezclados,
umbral, filtro de idiomas o idioma supuesto) se borra también la memoria de traducciones guardada en disco.
Corregido (1.1.1): en las listas de idiomas de las opciones ya no aparece un idioma «*» (venía de los modelos de grupo
de OPUS-MT al actualizar el catálogo).
Corregido (1.1.1): el gestor muestra NLLB-200 y M2M-100 como variantes de los pares que traducen, y el núcleo informa de
las familias HPLT, NLLB-200 y M2M-100.
Nuevo: familias de modelos HPLT, NLLB-200 y M2M-100 y modelos de grupo de OPUS-MT; con NLLB-200 o M2M-100 se traduce
directamente entre cualquier par de sus idiomas, sin pasar por el inglés.
Nuevo: opciones ordenadas en pestañas.
Nuevo: modo bilingüe, alternativas, volver a traducir con más calidad y aviso sonoro de traducción dudosa.
Nuevo: reconocimiento de texto (OCR) y traducción del objeto del navegador, la ventana o la pantalla, y modo juego.
Nuevo: diccionarios sin conexión (FreeDict), traducción de la página completa e historial de traducciones.
Nuevo: filtro de idiomas y opción de traducir solo los mensajes y notificaciones.
Nuevo: traducción de PDF, imágenes y carpetas completas, con comparación del original y la traducción; en los .po se
respetan los marcadores, las letras de acceso y las formas plurales.
Nuevo: memoria de traducciones por aplicación entre sesiones y descarga de la memoria de los modelos sin uso.
Nuevo: términos del glosario que se respetan dentro de las frases, exportar e importar la configuración, y opción para
borrar todo rastro del complemento al desinstalarlo.
Mejorado: sonidos nuevos libres de derechos para cada momento; ahora también suena al salir de la capa de órdenes.
Mejorado: núcleo con CTranslate2 4.9.4, 78 idiomas más y protección de los marcadores de programación al traducir."""),
	addon_author="Héctor J. Benítez Corredera <xebolax@gmail.com>",
	addon_url="https://github.com/hxebolax/XeTranslate",
	addon_sourceURL="https://github.com/hxebolax/XeTranslate",
	addon_docFileName="readme.html",
	addon_minimumNVDAVersion="2026.1.0",
	addon_lastTestedNVDAVersion="2027.1.0",
	addon_updateChannel=None,
	addon_license="GPL-2.0-or-later",
	addon_licenseURL="https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",  # versión 2 o posterior
)

# Archivos Python del complemento (para extraer cadenas traducibles).
pythonSources: list[str] = [
	"addon/globalPlugins/xeTranslate/*.py",
]

# Archivos con cadenas traducibles.
i18nSources: list[str] = pythonSources + ["buildVars.py"]

# Archivos que no se incluyen en el paquete.
excludedFiles: list[str] = []

# Idioma base del complemento: las cadenas originales están en español.
baseLanguage: str = "es"

markdownExtensions: list[str] = ["markdown.extensions.tables", "markdown.extensions.toc"]

brailleTables: BrailleTables = {}

symbolDictionaries: SymbolDictionaries = {}
