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
Usa modelos neuronales de Firefox Translations (Mozilla), OPUS-MT (Universidad de Helsinki) y Argos Translate,
ejecutados localmente por un núcleo nativo de 64 bits (XeTranslate.dll). Incluye detección de idioma, gestor de
modelos con descargas por lotes que se pueden pausar, reanudar y cancelar, perfiles por aplicación, glosario y
ayuda Control+H en todas las opciones. Traduce también archivos completos (EPUB, Word, OpenDocument, subtítulos y muchos
más) conservando su formato. El texto nunca sale del equipo."""),
	addon_version="1.0.3",
	# Translators: What's new in this version.
	addon_changelog=_("""Nuevo: actualizador del complemento. Al encontrar una versión nueva muestra sus novedades y la instala
con un clic; cada versión va firmada digitalmente y se comprueban su tamaño y su SHA-256 antes de instalarla.
Nuevo: «Buscar actualizaciones» en el menú del complemento y opción para buscarlas automáticamente (opciones avanzadas).
Nuevo: las traducciones y los manuales se actualizan solos desde GitHub en cuanto se publican, sin esperar a una
versión nueva (por ejemplo, cuando alguien añade un idioma), con el sistema Actualizador-Recursos-NVDA."""),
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
