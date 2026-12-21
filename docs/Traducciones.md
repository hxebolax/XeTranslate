# Traducir la interfaz del complemento

Las cadenas originales del complemento están en español (idioma base `es` en `nvda/buildVars.py`) y usan gettext, como todos los complementos de NVDA.

1. Plantilla: `dist/xeTranslate.pot` (generada por `scripts/Empaquetar.ps1` con `scons pot`).
2. Cree `nvda/addon/locale/<idioma>/LC_MESSAGES/nvda.po` con Poedit a partir de la plantilla (por ejemplo `en`, `fr`, `pt_BR`).
3. Traduzca. Respete los marcadores `{n}`, `{m}`, `{idioma}`... y las letras de acceso `&` (sin repetirlas en una misma ventana).
4. Para traducir el manual, cree `nvda/addon/doc/<idioma>/readme.md`.
5. Vuelva a ejecutar `scripts/Empaquetar.ps1`: SCons compila los `.po` a `.mo` y los manifiestos traducidos.

Los nombres de idiomas se muestran con `languageHandler.getLanguageDescription` de NVDA, así que salen automáticamente en el idioma de la interfaz de NVDA.
