# XeTranslate

**Traducción simultánea y sin conexión para el lector de pantalla NVDA.**

XeTranslate traduce en tiempo real todo lo que NVDA dice (menús, diálogos, páginas web, documentos, juegos) con modelos neuronales que se ejecutan en su propio ordenador: más de 2000 modelos de ocho familias, para más de 200 idiomas. No envía su texto a ningún servidor y, una vez descargados los idiomas, funciona sin Internet.

Además traduce la selección, el portapapeles, lo que usted escribe, archivos y carpetas completos (también PDF e imágenes), páginas web enteras y el texto de la pantalla que NVDA no puede leer (con el reconocimiento de texto de Windows), y consulta diccionarios sin conexión.

* Autor: Héctor J. Benítez Corredera.
* Licencia: GNU GPL versión 2 o posterior (GPL-2.0-or-later), compatible con NVDA.
* Requisitos: Windows 10 u 11 de 64 bits y NVDA 2026.1 o 2027.1 de 64 bits.

---

## Novedades de la versión 1.1.8

* **Corregido**: si fallaba la búsqueda automática de versiones nuevas, se repetía cada minuto sin fin y podía agotar las consultas que GitHub permite a su conexión, que comparten todos los equipos de la casa. Ahora se espera entre una hora y un día según el error, también después de reiniciar NVDA, y se respeta el tiempo que pida GitHub. Las traducciones y los manuales siguen la misma regla.
* Al buscar a mano, se explica si GitHub ha limitado las consultas, en lugar de hablar de un problema de conexión.

## Novedades de la versión 1.1.7

* **Instalación a mano, una sola vez**: esta versión se instala a mano, una sola vez: cambia la clave que firma las actualizaciones y las versiones anteriores no la reconocen. Las siguientes volverán a llegar desde el actualizador. Se instala encima de la anterior y conserva los modelos y la configuración.

## Novedades de la versión 1.1.6

* **Los textos largos empiezan a sonar mucho antes**: NVDA dice la primera frase de un párrafo en cuanto está traducida y sigue con las demás. Además, las frases se traducen a la vez en varios núcleos del procesador: un párrafo de diez frases tarda menos de la mitad.
* **Sin espera al bajar por una página**: mientras NVDA dice una línea o un párrafo en modo exploración, se traduce el siguiente.
* **Perfiles por sitio web**: traducir siempre, nunca o con otros idiomas en un sitio concreto, sin afectar al resto de páginas (Mayús+P en la capa de órdenes).
* **¿Por qué no se ha traducido?** (Mayús+Q): explica qué pasó con el último texto: ya estaba en su idioma, falta un modelo, lo impide un perfil...
* **Informe para pedir ayuda** (Mayús+R o el menú): versiones, equipo, modelos, opciones cambiadas y últimos errores, sin textos ni datos personales.
* **El texto reconocido (OCR) también en los dos sentidos.** Al activar los dos sentidos, NVDA avisa si falta el modelo de vuelta, y si pide traducir algo que ya está en su idioma, le recuerda que existe esa opción.
* **Corregido**: un texto ya conocido podía decirse antes que otro anterior que aún se estaba traduciendo.

## Novedades de la versión 1.1.5

* **Detector de idioma preciso**: acierta mucho más con palabras sueltas, botones y textos cortos. Se descarga en el gestor de modelos (16 MB) y desde ese momento se usa solo.
* **Gestor de modelos más robusto**: al descargar o quitar varios a la vez, los marcados que no admiten la acción se omiten y se dice por qué.

## Novedades de la versión 1.1.4

* **Usar como preferido** funciona también con los modelos multilingües y de grupo, que daban «[2] Idioma desconocido». Pregunta para qué idiomas usarlos y manda siempre el último que se elige.

## Novedades de la versión 1.1.3

* **Traducir a petición sin activar nada**: lo último que dijo NVDA, el objeto del navegador y la palabra, la línea o el párrafo del cursor de revisión.
* **Traducción en los dos sentidos** y **sustituir la selección**: una sola orden traduce a su idioma lo que recibe y al otro lo que usted escribe, y puede cambiar en el propio campo el texto seleccionado por su traducción.
* **Idiomas favoritos**: hasta nueve pares de idiomas que se ponen con un número.
* **Subtítulos**: traduce los de los vídeos de la web (YouTube, Netflix, Prime Video, Vimeo...) y los subtítulos en directo de Windows 11, con voz, braille o los dos.
* **Vigilar el portapapeles** o **un objeto**: traduce solo lo que copie, o el texto nuevo que aparezca en un chat, un registro o un juego.
* **Traducciones corregidas**: corrija una traducción para siempre, en todas las aplicaciones o solo en una, y compártalas en paquetes. El glosario también admite términos para una sola aplicación.
* **Asistente de idiomas**: elija de qué idiomas quiere traducir y descargue lo necesario sin conocer los modelos. Además, NVDA puede avisar cuando falta el modelo de un idioma.
* **Modelos nuevos**: SMaLL-100 (100 idiomas, más ligero y rápido que M2M-100, que se mantiene), Softcatalà (catalán con diez idiomas) y los «tiny» de OPUS-MT, varias veces más rápidos que los normales.
* **Medir la velocidad** de los modelos en su equipo.
* **Braille**: la traducción puede quedarse fija en la línea braille.
* **Repasar las últimas traducciones** con las cifras y copiarlas.
* Las traducciones que solo cambian en los números se reutilizan al instante, las palabras unidas con guiones bajos se separan antes de traducir, y el aviso «Traduciendo...» puede ser un sonido o nada.
* La interfaz sale en inglés, en lugar de en español, si no hay traducción al idioma de NVDA.

## Novedades de la versión 1.1.2

* **Turco**: interfaz y manual en turco, gracias a Umut KORKMAZ.
* **Pantalla de bloqueo**: con Windows bloqueado no se traduce ni se guarda nada. Aporte de [AAyoubelbakhti](https://github.com/AAyoubelbakhti).
* **Modos de voz de NVDA**: con la voz desactivada o en pitidos no se traduce para nada; en el modo «a petición», las órdenes que hablan dicen la traducción en lugar de quedarse mudas.
* **Memoria de traducciones**: al cambiar las opciones que afectan al resultado se borra también la copia guardada en disco.
* Comentarios para traductores en todas las órdenes (aporte de AAyoubelbakhti) y núcleo recompilado.
* La 1.1.1 corrigió el idioma «*» de las listas de idiomas y mostró NLLB-200 y M2M-100 como variantes en el gestor.

## Novedades de la versión 1.1

* **Tres familias de modelos nuevas**: HPLT, NLLB-200 y M2M-100, y los modelos de grupo de OPUS-MT. Con NLLB-200 o M2M-100 se traduce directamente entre cualquier par de sus idiomas, sin pasar por el inglés.
* **Opciones en pestañas**: General, Traducción simultánea, Detección y tiempos, Sonidos, Herramientas, Motor y memoria, Descargas y actualizaciones, y Perfiles y copias.
* **Modo bilingüe** (original y traducción), **alternativas**, **volver a traducir con más calidad** y **aviso sonoro de traducción dudosa**.
* **Reconocimiento de texto (OCR) y traducción** del objeto del navegador, la ventana o la pantalla, y **modo juego**, que traduce el texto nuevo que aparece en la ventana.
* **Diccionarios bilingües sin conexión** de FreeDict.
* **Traducción de la página completa** del modo exploración, conservando títulos y listas.
* **Historial** de traducciones con búsqueda, y orden para **copiar la última traducción**.
* **Filtro de idiomas** (no traducir nunca algunos o traducir solo algunos) y **traducir solo los mensajes y notificaciones**.
* **Traducción de archivos**: PDF (con texto o escaneados), imágenes, carpetas completas y comparación del original y la traducción en una tabla. En los archivos de traducción de programas (.po y otros) se respetan los marcadores (`%s`, `{nombre}`, `%(n)s`...), las letras de acceso y las formas plurales; probado con los .po de NVDA, GNOME Calculator y Gajim, que pasan `msgfmt --check`.
* **Memoria de traducciones por aplicación** entre sesiones y **descarga de la memoria de los modelos sin uso**.
* **Glosario**: términos que se respetan dentro de las frases.
* **Exportar e importar la configuración**, y opción para **borrar todo rastro del complemento al desinstalarlo** (configuración, gestos y datos; nunca al actualizar).
* **Sonidos nuevos** libres de derechos (CC0) para cada momento; ahora también suena al salir de la capa de órdenes después de una orden.
* Núcleo: CTranslate2 4.9.4, motor multilingüe, puntuaciones y alternativas, caché persistente, descarga de modelos inactivos, 78 idiomas más y protección de los marcadores de programación al traducir cualquier texto.

---

## Para usuarios

### Qué trae el complemento

**Traducción simultánea**

* Traduce lo que NVDA va a decir antes de que lo diga el sintetizador, sin bloquear NVDA.
* Respeta el orden, las pausas, los cambios de tono y la lectura continua. Pulsar Control o cambiar de foco descarta lo pendiente: nada cancelado vuelve a sonar.
* Conserva lo que ya está en su idioma y no vuelve a traducir los roles y estados que NVDA ya dice («botón», «marcado»).
* Detecta el idioma frase a frase en textos que mezclan idiomas.
* Puede cambiar la voz al idioma de la traducción.
* Modo bilingüe (original y traducción), alternativas, «volver a traducir con más calidad» y aviso sonoro de traducción dudosa.
* Filtro de idiomas (nunca traducir o traducir solo algunos) y opción de traducir solo los mensajes y notificaciones.
* Memoria de traducciones por aplicación que se conserva entre sesiones, e historial con búsqueda.
* Nunca traduce los campos de contraseña, el deletreo, la interfaz de NVDA ni el escritorio seguro.

**Modelos de idioma**

* Ocho familias, que se pueden combinar:
  * **Firefox Translations** (Mozilla): unos 120 modelos (115 pares de 59 idiomas, todos con el inglés), los más rápidos y ligeros.
  * **OPUS-MT** (Universidad de Helsinki): unos 1000 modelos bilingües (más de 600 pares de 104 idiomas; 81 son «tiny», mucho más rápidos) y unos 550 modelos de grupo (por ejemplo inglés → lenguas romances).
  * **Argos Translate**: 100 pares de 50 idiomas.
  * **HPLT**: unos 260 modelos (101 pares de 52 idiomas), muchos de idiomas con pocos recursos.
  * **Softcatalà**: 20 modelos entre el catalán y otros diez idiomas (MIT).
  * **SMaLL-100** (100 idiomas, MIT): multilingüe, más ligero y rápido que M2M-100.
  * **NLLB-200** (200 idiomas, licencia no comercial) y **M2M-100** (100 idiomas, MIT) de Meta: traducción directa entre cualquier par, sin pasar por el inglés.
* Si no hay un modelo directo, XeTranslate encadena dos a través del inglés (francés → inglés → español), o usa un modelo multilingüe si está instalado.
* Detección de idioma integrada, y dos detectores opcionales de 176 idiomas: uno preciso (ELD combinado con fastText, 16 MB) y otro muy pequeño (fastText, 1 MB).
* Las cifras son las del catálogo de diciembre de 2026; los idiomas nuevos que publiquen los proveedores aparecen al actualizar el catálogo.

**Más allá de la voz**

* Traducción a petición de lo último que dijo NVDA, del objeto del navegador y de la palabra, línea o párrafo de revisión, sin activar la traducción simultánea y también en los dos sentidos.
* Subtítulos de los vídeos de la web y subtítulos en directo de Windows 11, con voz, braille o los dos; vigilancia del portapapeles y de un objeto.
* Reconocimiento de texto (OCR de Windows) y traducción del objeto del navegador, la ventana o la pantalla, y modo juego.
* Diccionarios bilingües sin conexión (FreeDict, unos 350).
* Traducción de la página completa del modo exploración, conservando títulos y listas.
* Traducción de archivos (67 extensiones, también PDF, imágenes y carpetas enteras) con comparación lado a lado; en los .po se respetan marcadores, letras de acceso y formas plurales, validado con `msgfmt --check`.

**Gestor de modelos y asistente de idiomas**

* Asistente que elige y descarga los modelos según los idiomas que marque, aviso cuando falta uno y medida de la velocidad en su equipo.
* Catálogo filtrable por idioma de origen y de destino, proveedor y texto, con modelos recomendados.
* Lista con casillas: Espacio marca y Control+A marca todo; las descargas y eliminaciones se hacen por lotes.
* Descargas con progreso, velocidad y tiempo restante, que se pueden **pausar, reanudar y cancelar**. Una descarga interrumpida continúa donde se quedó.
* Detalle de cada error explicado en lenguaje llano, con lo que conviene hacer.
* Limpieza del historial de descargas: completadas, con error, en pausa o todas.
* Información, licencia y atribución de cada modelo; verificación de integridad; exportación e importación de paquetes para equipos sin Internet.

**Accesibilidad y comodidad**

* Todas las listas se recorren también por columnas (flechas izquierda y derecha, o Control+1 a 9). Usted elige qué se dice: número de fila, nombre de la columna y contenido. Las columnas visibles del gestor y su orden se configuran y se guardan.
* **Control+H** en cualquier control de cualquier ventana del complemento explica para qué sirve, qué cambia y qué se aconseja.
* Opciones ordenadas en nueve pestañas dentro de las opciones de NVDA, con letras de acceso únicas en cada pestaña (comprobado automáticamente en español, inglés y turco).
* Sin teclas asignadas de fábrica: cada usuario elige las suyas en Gestos de entrada (el menú del complemento tiene un acceso directo). Una capa de órdenes con letras y cifras permite, con una sola tecla asignada, cambiar idiomas, repetir el original, traducir la selección o el portapapeles, el modo bilingüe, el historial, las alternativas, el OCR, el diccionario, la página completa, consultar el estado y más.
* Traducción de la selección y del portapapeles, que se puede mostrar en un diálogo con el original, volver a traducir a otro idioma y copiar.
* **Escribir traducido**: escriba en su idioma, elija el idioma de destino y la traducción se pega en el campo enfocado (un chat, un correo, un formulario).
* Sonidos libres de derechos para cada momento (activar, capa de órdenes, descargas, errores, captura de OCR) y un aviso sonoro mientras se traduce un texto largo de la selección, el portapapeles o lo escrito (nunca en la voz simultánea).
* **Traducir un archivo o una carpeta**: libros EPUB y FB2, Word, OpenDocument, RTF, PDF, PowerPoint, Excel, HTML, subtítulos (SRT, VTT, ASS...), archivos de localización (PO, XLIFF, JSON...) e imágenes, 67 extensiones, con progreso y cancelación, conservando el formato y sin programas externos. La voz simultánea sigue funcionando mientras tanto.
* **Traducir un texto largo**: escribir, pegar o abrir un texto, traducirlo con progreso y guardarlo con formato (Word, OpenDocument, RTF, HTML, EPUB, Markdown o texto).
* Las traducciones largas se hacen de una en una, para no frenar nunca la voz.
* **Actualizaciones**: avisa de cada versión nueva con sus novedades y la instala con un clic; las versiones van firmadas digitalmente (RSA-3072) y se comprueban su tamaño y su SHA-256. Las traducciones y los manuales se actualizan solos desde GitHub con [Actualizador-Recursos-NVDA](https://github.com/hxebolax/Actualizador-Recursos-NVDA). Las dos cosas se pueden desactivar.
* Perfiles por aplicación: traducir siempre, nunca o según la configuración general, con idiomas propios.
* Traducciones corregidas por el usuario, por aplicación, que se comparten en paquetes, y pares de idiomas favoritos.
* Glosario de términos fijos, generales o por aplicación (por ejemplo, «Home» se dirá siempre «Inicio»), correcciones de la salida y términos que se respetan dentro de las frases.
* Exportar e importar toda la configuración, y opción para borrar todo rastro del complemento al desinstalarlo.
* Interfaz y manual en español, inglés y turco (traducción de Umut KORKMAZ), traducible a otros idiomas.

**Privacidad**

* Traducción y detección completamente locales.
* El reconocimiento de texto usa el OCR de Windows, también sin conexión.
* Solo la actualización del catálogo, las descargas de modelos y diccionarios y las actualizaciones usan Internet, siempre por HTTPS con los servidores oficiales de cada proveedor y comprobando sumas SHA-256 (SHA-512 en FreeDict). Se puede desactivar del todo.
* El historial vive solo en memoria. La memoria de traducciones por aplicación se guarda en su equipo, se puede desactivar y nunca sale de él.

### Instalación y primeros pasos

1. Descargue `xeTranslate-x.y.z.nvda-addon` desde la sección de publicaciones y ábralo; NVDA pedirá confirmación y reiniciará.
2. Al reiniciar, si no hay ningún modelo, se abre el asistente de idiomas (también en Herramientas, XeTranslate).
3. Marque con Espacio los idiomas de los que quiere traducir y pulse Descargar. Si prefiere elegir los modelos, use el gestor de modelos.
4. Asigne sus teclas en Herramientas, XeTranslate, «Asignar teclas (gestos de entrada)» (categoría «XeTranslate») y active la traducción con la tecla elegida o desde ese mismo menú.

El manual completo está en el propio complemento (Herramientas, XeTranslate, Documentación), en español en [nvda/readme.md](nvda/readme.md), en inglés en [nvda/addon/doc/en/readme.md](nvda/addon/doc/en/readme.md) y en turco en [nvda/addon/doc/tr/readme.md](nvda/addon/doc/tr/readme.md).

---

## Para desarrolladores

### Arquitectura

| Pieza | Dónde | Qué hace |
|---|---|---|
| `XeTranslate.dll` | `src/`, `include/XeTranslate.h` | Núcleo nativo C++20 con API C estable: catálogo, descargas, instalación, detección y traducción |
| Cliente Python | `python/xetranslate.py` | Envoltorio `ctypes` sin dependencias, con interfaz síncrona y asíncrona |
| Complemento NVDA | `nvda/` | Plantilla oficial AddonTemplate; interfaz accesible y filtro de voz |

Motores dentro de la DLL:

* **CTranslate2 4.9.4** con **oneDNN 3.7.3** (estáticos): OPUS-MT, Softcatalà, Argos, HPLT, NLLB-200, SMaLL-100 y M2M-100, en int8 con despacho por CPU. Los paquetes Marian originales de OPUS-MT y HPLT se convierten dentro de la DLL con el mismo conversor nativo; con OPUS-MT se comprobó que el resultado es idéntico byte a byte al del conversor oficial.
* **Motor multilingüe**: tokens de idioma de NLLB, SMaLL-100 y M2M-100 (`target_prefix`) y `>>xxx<<` en los OPUS-MT de grupo; los idiomas se leen del vocabulario al instalar.
* **Marcadores de programación** (printf, llaves, etiquetas, entidades, direcciones, términos del glosario) apartados antes de traducir y repuestos después; **puntuaciones**, **alternativas** (`xt_translate_alternatives`), **caché persistente** (`xt_cache_save`/`xt_cache_load`) y **descarga de modelos inactivos** (`xt_unload_idle`).
* **Motor Marian propio** (`src/motor_marian.cpp`): ejecuta los estudiantes de Firefox y los OPUS-MT «tiny» con SSRU (codificador Transformer y decodificador SSRU, pesos intgemm8, shortlist léxica) con GEMM int8 de oneDNN.
* **Tokenizadores**: SentencePiece 0.2.1 y un port nativo de Moses + BPE (`src/moses.cpp`), idéntico a sacremoses y subword-nmt en el corpus de prueba.
* **Detección**: escritura Unicode, palabras frecuentes y fastText opcional.
* **Red**: WinHTTP (HTTPS, dominios permitidos, reanudación con ETag); ZIP con miniz y zstd para los adjuntos de Firefox.

La DLL solo depende de `KERNEL32`, `WINHTTP` y `bcrypt`, todas incluidas en Windows. API documentada en [docs/API.md](docs/API.md) y arquitectura en [docs/Arquitectura.md](docs/Arquitectura.md).

### Publicar una versión

1. Suba la versión en `nvda/buildVars.py` (y sus novedades en `addon_changelog`) y genere el paquete con `scripts\Empaquetar.ps1`.
2. Firme el manifiesto de actualización: `python scripts/firma.py manifiesto dist/xeTranslate-X.Y.Z.nvda-addon` crea `dist/xeTranslate-actualizacion.json` con la versión, la URL, el tamaño, el SHA-256 y las novedades en español, inglés y turco, firmado con la clave privada de `firma\clave_firma.json` (Git la ignora: nunca en el repositorio; haga copia de seguridad).
3. Publique la versión `vX.Y.Z` en GitHub con los dos archivos: el paquete y el manifiesto. Las versiones instaladas solo aceptan un manifiesto firmado con esa clave.
4. Las traducciones y los manuales se publican solos: el workflow `.github/workflows/compilar_idiomas.yml` (de Actualizador-Recursos-NVDA) compila los `.po`, genera los manifiestos traducidos y el HTML, y publica la versión de recursos `recursos_X.Y` cada vez que cambian `nvda/addon/locale`, `nvda/addon/doc` o `nvda/readme.md`.

### Requisitos de compilación

* Windows 10 u 11 x64.
* Visual Studio 2022 o 2026 con «Desarrollo para el escritorio con C++» (MSVC x64).
* CMake 3.21 o posterior, Ninja y Git.
* Python 3.13 x64 y [uv](https://docs.astral.sh/uv/) (solo para las herramientas de desarrollo: SCons, Markdown y las referencias de prueba).
* Gettext (`msgfmt`, `xgettext`) en el PATH para compilar traducciones; Poedit lo incluye.

### Compilación paso a paso

Todas las órdenes se ejecutan desde la raíz del repositorio en PowerShell.

1. Preparar la carpeta `adjuntos/`: clona las dependencias en las revisiones fijadas en `scripts/fuentes.lock.json` y crea el entorno de herramientas.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\PrepararAdjuntos.ps1
```

2. Compilar las dependencias estáticas (oneDNN, CTranslate2, SentencePiece). Tarda varios minutos solo la primera vez.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\CompilarDependencias.ps1
```

3. Compilar `XeTranslate.dll` y las herramientas nativas de prueba.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Compilar.ps1
```

4. Empaquetar el complemento: copia la DLL y el cliente al complemento, genera el manual HTML y la plantilla de traducción, y verifica que el único binario es `XeTranslate.dll` AMD64. El resultado queda en `dist/`.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Empaquetar.ps1
```

5. Ejecutar las pruebas (necesitan modelos instalados en `adjuntos/pruebas/datos1`; ver [docs/Pruebas.md](docs/Pruebas.md)).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Probar.ps1
```

Todo de una vez, desde un árbol limpio:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Todo.ps1
```

Sin red, con `adjuntos/` ya preparado:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Todo.ps1 -SinRed
```

### Estructura del repositorio

* `src/`, `include/`: núcleo C++.
* `python/`: cliente `ctypes`. `ejemplos/xt_cli.py`: herramienta de línea de órdenes de ejemplo.
* `nvda/`: complemento. Código en `nvda/addon/globalPlugins/xeTranslate/`; `nvda/addon/installTasks.py`, tareas de desinstalación.
* `tests/`: pruebas Python (cliente, interceptor de voz con NVDA simulado, diálogos con wx real en español, inglés y turco, motores, formatos, PDF, diccionarios, traducción de archivos y desinstalación) y herramientas nativas. `tests/nvda_real/` prueba el complemento con el código auténtico de un NVDA instalado. Datos de prueba pequeños en `tests/python/datos/`.
* `scripts/`: preparación, compilación, empaquetado, pruebas, banco de rendimiento y generadores.
* `docs/`: API, arquitectura, pruebas, rendimiento, traducciones e índice de idiomas.
* `licencias/`: licencias de terceros; `AVISOS_TERCEROS.txt` viaja dentro del complemento.
* `adjuntos/`: dependencias, descargas y herramientas de desarrollo. La crea `scripts\PrepararAdjuntos.ps1`; no se versiona ni se distribuye.

### Traducir la interfaz

Las cadenas originales están en español y hay traducciones al inglés y al turco (`nvda/addon/locale/<idioma>/LC_MESSAGES/nvda.po` y manuales en `nvda/addon/doc/<idioma>/readme.md`). El manual en español se edita en `nvda/readme.md`: SCons lo copia a `nvda/addon/doc/es/readme.md` al empaquetar, así que deben ser iguales. `scripts\Empaquetar.ps1` genera `dist/xeTranslate.pot`; cree `nvda/addon/locale/<idioma>/LC_MESSAGES/nvda.po` con Poedit y vuelva a empaquetar. Detalles en [docs/Traducciones.md](docs/Traducciones.md).

### Añadir un proveedor o un motor

Un proveedor nuevo es una función de descubrimiento en `src/catalogo.cpp` y una de preparación en `src/instancia.cpp`; un motor nuevo se elige por el campo `engine` del manifiesto en `src/motor.cpp`. El cliente Python y el complemento no cambian. Ver [docs/API.md](docs/API.md).

### Estado

Lo verificado, lo medido y lo pendiente se recoge en [ESTADO.md](ESTADO.md); el rendimiento, en [docs/Rendimiento.md](docs/Rendimiento.md).

---

Copyright (C) 2026 Héctor J. Benítez Corredera. Este programa es software libre: puede redistribuirlo y modificarlo bajo los términos de la GNU General Public License publicada por la Free Software Foundation, versión 2 o (a su elección) cualquier versión posterior. Se distribuye sin ninguna garantía. Consulte [COPYING.txt](COPYING.txt).
