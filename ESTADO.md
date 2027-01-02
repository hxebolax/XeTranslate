# Estado de XeTranslate (2027-01-02, versión 1.1.8)

Autor: Héctor J. Benítez Corredera. Licencia: GPL-2.0-or-later.

## Funciona hoy (verificado ejecutándolo)

* `XeTranslate.dll` x64 (17,7 MiB), MSVC 19.51, C++20, runtime estático. Importa solo `KERNEL32`, `WINHTTP` y `bcrypt`.
* **Tres familias de modelos** en la misma DLL y la misma sesión:
  * **Firefox Translations**: 122 modelos descubiertos en Mozilla Remote Settings; descarga multiarchivo con zstd y doble verificación SHA-256; motor Marian propio (Transformer + SSRU, intgemm8, shortlist). Probados en→es, es→en, fr→en (base-memory) y az→en (tiny).
  * **OPUS-MT**: 951 compatibles; conversión Marian → CTranslate2 nativa, idéntica byte a byte a la oficial.
  * **Argos**: 100 de 100 compatibles. Los 15 con Moses + BPE funcionan gracias al port nativo, idéntico a sacremoses y subword-nmt (396/396 líneas) y con las mismas traducciones que Argos original.
* Rutas encadenadas entre modelos (fr → en → es) y textos mixtos traducidos tramo a tramo.
* Descargas con pausa, reanudación HTTP (Range + ETag; comprobado: continuó desde 29 MB), cancelación y limpieza selectiva del historial.
* Complemento NVDA:
  * gestor de modelos con lista accesible (Espacio marca sin activar, lectura por columnas configurable, Control+A);
  * lista de descargas con acciones según el estado, menú contextual y detalle de errores explicado;
  * diálogo «Configurar listas y columnas»;
  * Control+H con ayuda en todos los controles;
  * «Acerca de» con autoría y licencias.
* Pruebas: 51 automáticas correctas:
  * 36 del cliente con la DLL y modelos reales;
  * 12 del interceptor con NVDA simulado;
  * 3 de diálogos con wxPython real y el `guiHelper` auténtico de NVDA, que comprueban letras de acceso, etiquetas, ayudas Control+H y teclado de las listas.
* Rendimiento medido de las tres familias en `docs/Rendimiento.md`.

* **Versión 1.1.3** (rama `desarrollo-1.1.3`): ocho familias (se añaden SMaLL-100, Softcatalà y los OPUS-MT «tiny», también con SSRU), traducción a petición, dos sentidos, favoritos, subtítulos, vigilancia del portapapeles y de objetos, correcciones y paquetes, asistente de idiomas, medida de velocidad y braille fijo. Probada además con los módulos auténticos de NVDA 2026.3.2 (`tests/nvda_real`).
* **Versión 1.1.4**: «Usar como preferido» con modelos multilingües y de grupo (`*` como idioma en los preferidos).
* **Versión 1.1.5**: detector preciso `eldc:0.4.0+lid.176` (ELD-C combinado con fastText). Para volver a la 1.1.4: rama `punto-guardado-1.1.4` o etiqueta `v1.1.4`. Descargar y quitar admiten marcas mezcladas.
* **Versión 1.1.6**: frases repartidas entre hilos y resultado parcial en la DLL, voz por frases, adelanto de la línea siguiente, perfiles por sitio web, «¿Por qué no se ha traducido?», informe para pedir ayuda y OCR en los dos sentidos. Probada con los módulos auténticos de NVDA 2026.3.2; falta el uso real con sintetizador y navegador.
* **Versión 1.1.7**: clave nueva para firmar las actualizaciones, que se instala a mano una vez. La DLL es la misma de la 1.1.6.
* **Versión 1.1.8**: los dos actualizadores esperan entre una hora y un día tras un error, en lugar de repetir la consulta a GitHub cada minuto (`reintentos.py`, `tests/python/test_reintentos.py`). La DLL es la misma de la 1.1.6.

## Reproducir la primera traducción offline

1. `python -X utf8 ejemplos\xt_cli.py --datos C:\xt actualizar`
2. `python -X utf8 ejemplos\xt_cli.py --datos C:\xt descargar firefox:en-es@3.0-base-memory`
3. Sin red: `python -X utf8 ejemplos\xt_cli.py --datos C:\xt --sin-red traducir "The file was saved." --origen en --destino es`

## Pendiente

* **Validación con NVDA real** (2026.1 y 2027.1) según `docs/Pruebas.md`. El usuario informó de que Espacio abría la información en el gestor; está corregido y probado con wx real, pero falta confirmarlo dentro de NVDA.
* Comparar salida a salida el motor Marian propio con bergamot-translator (no compila de forma sencilla en Windows; la calidad se ha revisado con traducciones reales).
* Medir los umbrales de «traducción dudosa» de SMaLL-100 y Softcatalà.
* Probar los subtítulos en directo de Windows con la ventana auténtica.
* Medir cero intentos de conexión con cortafuegos activo; probar en un equipo antiguo (SSE4.1 sin AVX2).

## Siguiente acción

Instalar `dist/xeTranslate-1.1.8.nvda-addon` en NVDA y seguir la guía de validación manual de `docs/Pruebas.md`.
