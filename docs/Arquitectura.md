# Arquitectura

## Núcleo (`src/`)

* `api.cpp`: frontera C. Cada función envuelve su cuerpo en `proteger()`, que convierte excepciones en `xt_status` y guarda el último error por hilo. `DllMain` vacío.
* `instancia.{h,cpp}`: estado de un `xt_handle`: configuración, registro de modelos instalados (escaneo de `modelos/*/manifest.json`), recuperación tras cierre abrupto (carpetas `.staging-*`, `.anterior-*`), instalación, eliminación, exportación, importación y verificación.
* `traductor.cpp`: resolución de rutas (directa, preferida, por familia, pivote), detección por tramo, glosario, caché, ejecución por lotes por modelo, reintento por marcadores y cola de trabajos asíncronos con tres prioridades.
* `motor.{h,cpp}`: `ModeloCargado` (CTranslate2 `Translator` + SentencePiece, lector de archivos con rutas Unicode) y `GestorModelos` (LRU con carga única aunque varios hilos pidan el mismo modelo).
* `motor_marian.{h,cpp}`: motor propio para los modelos de Firefox (estudiantes Marian: codificador Transformer post-norm, decodificador SSRU `c = σ(f)·c + (1-σ(f))·x`, salida `relu(c)`, normalización de capa ε = 1e-6, posiciones sinusoidales con la fórmula de Marian, embeddings compartidos, shortlist léxica binaria). Pesos intgemm8 sin descuantizar y activaciones cuantizadas por fila con `dnnl_gemm_s8s8s32`. Seguro entre hilos: los pesos son de solo lectura y la memoria de trabajo es por llamada.
* `moses.{h,cpp}` y `moses_datos.inc`: port nativo, sin expresiones regulares, de sacremoses 0.1.1 (normalizador, tokenizador y destokenizador Moses) y de apply_bpe de subword-nmt, para los paquetes Argos con `bpe.model`. Las clases Unicode y los prefijos se generan desde los datos de sacremoses (`scripts/generar_datos_moses.py`). Verificado línea a línea con `tests/python/comparar_moses.py` (396/396 idénticas).
* `conversor_marian.{h,cpp}`: lector NPZ/NPY, parser de vocabularios YAML de Marian y escritor `model.bin` (formato binario 6, `TransformerSpec` revisión 7) con cuantización int8 por filas.
* `catalogo.{h,cpp}`: descubrimiento y normalización de OPUS-MT (Tatoeba `released-models.txt`), Argos (`index.json` + sondeo `Range` del directorio central ZIP) y fastText. Última copia válida en disco; entradas mínimas integradas para inglés↔español.
* `detector_eld.{h,cpp}`: port a C++ de ELD-C 0.4.0 (Apache-2.0); lee `large_db.h` del paquete de su autor al instalar y lo guarda como `eld.bin`.
* `detector.{h,cpp}`, `segmentador.{h,cpp}`, `idiomas.{h,cpp}`: detección combinada, frases con desplazamientos UTF-8 y tabla de idiomas BCP 47 / ISO 639-3.
* `red.{h,cpp}`: WinHTTP con TLS 1.2/1.3, dominios permitidos (URL inicial y final), redirecciones HTTPS→HTTP prohibidas, límites, espacio en disco, reanudación y cancelación inmediata (cierre de la asa desde el hilo que cancela).
* `zipseguro.{h,cpp}`: miniz con validación de nombres, tipos, tamaños declarados y CRC.
* `tareas.{h,cpp}`: tareas de mantenimiento con hilos creados bajo demanda y estados terminales únicos.

### Hilos

* Hilos de traducción (`workers`), creados en `xt_create`.
* Réplicas de CTranslate2 (`inter_threads`), cada una con su hilo; comparten los pesos.
* Hilos de tareas (`parallel_downloads`), creados al lanzar la primera tarea.
Ninguno llama al cliente. El apagado en dos fases (`xt_shutdown`, `xt_destroy`) cancela, aborta las peticiones HTTP abiertas y espera a todos los hilos antes de liberar.

### Confianza e integridad

Los índices de OPUS-MT y Argos no publican sumas ni firmas. XeTranslate garantiza **integridad** (HTTPS con verificación TLS del sistema, dominios permitidos, tamaño anunciado completo, CRC de cada entrada ZIP, prueba de carga) y registra el SHA-256 de cada descarga y archivo instalado para verificar después, pero **no autenticidad** criptográfica del autor. Nunca se ejecuta nada de un paquete: solo se leen pesos, vocabularios y modelos SentencePiece; los `.pt` (pickle) de Stanza no se extraen. La DLL no descarga DLL ni ejecutables.

## Complemento NVDA (`nvda/addon/globalPlugins/xeTranslate/`)

* `__init__.py`: `GlobalPlugin` (desactivado en modo seguro), órdenes y capa de teclas, menú, avisos de descargas, perfiles por aplicación.
* `interceptor.py`: filtro `filter_speechSequence` + `pre_speechCanceled`. Caché inmediata o aplazamiento con trabajo asíncrono; entrega ordenada en el hilo principal mediante un temporizador que solo corre con trabajo pendiente (CPU en reposo nula); reinyección con `speech.speak` conservando prioridad, nivel de símbolos y todos los comandos (callbacks de lectura continua incluidos); la reentrada se marca para no traducir dos veces. La prioridad y el nivel de símbolos se leen del marco de `speech.speak` sin modificar funciones de NVDA.
* `nucleo.py`: ciclo de vida de la instancia y glosario.
* `gui_gestor.py`, `gui_ajustes.py` (panel en pestañas, `wx.Notebook` dentro del `SettingsPanel`, como la tienda de complementos de NVDA), `gui_extras.py` (historial, alternativas, diccionarios): interfaz accesible.
* `funciones.py`: modo bilingüe, alternativas, OCR, modo juego, diccionario y página completa. `ocr.py` y `ocr_archivos.py`: OCR de Windows con el método de `contentRecog.recogUi` de NVDA. `diccionario.py`: catálogo y lector StarDict de FreeDict sin bibliotecas. `historial.py`: historial y caché por aplicación en disco.
* `installTasks.py`: `onUninstall` borra, si el usuario lo pidió, la sección de configuración (base y perfiles), los gestos y la carpeta de datos; nunca en una actualización (la versión nueva está en `PENDING_INSTALL`).
* Datos en `%APPDATA%\nvda\xeTranslate` (o en la configuración de la copia portátil), fuera del complemento.

## Decisiones

* **CTranslate2 + oneDNN para OPUS-MT y Argos**: int8 con despacho por CPU, biblioteca estática con MSVC y sin OpenMP.
* **Motor Marian propio para Firefox** en lugar de integrar bergamot-translator: evita dos copias de SentencePiece y protobuf, intgemm y la compilación de Marian; reutiliza oneDNN. Reproduce las operaciones de inferencia de Marian; la calidad se ha comprobado con traducciones reales, pero no se ha comparado salida a salida con bergamot-translator.
* **Conversión en la DLL**: los paquetes oficiales de OPUS-MT son Marian `.npz`; convertirlos al instalar evita depender de pesos convertidos por terceros.
* **Sin OpenMP**: `vcomp140.dll` no viene con Windows. La latencia por frase es secuencial; el paralelismo se obtiene con réplicas.

## Traducción de archivos (complemento, versión 1.0.2)

Todo en Python de la biblioteca estándar, sin dependencias, dentro de `nvda/addon/globalPlugins/xeTranslate/`:

* `formatos/`: un lector y escritor por formato. `formatos.abrir(ruta)` devuelve un `Documento` con los segmentos que hay que traducir y una función `escribir(traducciones, ruta, destino)` que crea el archivo traducido conservando su estructura. No depende de NVDA ni de wx.
  * `marcado.py`: motor para XML y HTML. Divide el documento en piezas (etiquetas y texto) con expresiones regulares, sin reescribirlo: lo que no se traduce queda byte a byte igual. Cada tramo (párrafo, título, celda...) se traduce entero aunque esté repartido entre etiquetas en línea, y la traducción va en la primera pieza de texto. Las reglas de cada formato dicen qué etiquetas cortan, cuáles se saltan, dónde hay texto (`<w:t>` en Word) y qué atributos se traducen.
  * `documentos.py`: HTML, XML, SVG, FB2, XLIFF, Qt TS, RESX, Office Open XML, OpenDocument y EPUB. Los ZIP se reescriben con las mismas entradas, orden y compresión; `mimetype` queda primero y sin comprimir.
  * `rtf.py`: analizador de RTF (grupos, palabras de control, `\uN`, `\'hh` con la página de códigos del documento) que salta los destinos no visibles.
  * `texto.py`, `subtitulos.py`, `datos.py`: texto y Markdown, subtítulos y letras, datos y localización.
  * `creacion.py`: documentos nuevos con formato (DOCX, ODT, RTF, HTML, EPUB, Markdown y texto) para guardar un texto traducido.
* `traductor_archivos.py`: `TraduccionArchivo` traduce en un hilo, con progreso y cancelación. Detecta el idioma del documento una vez, traduce cada segmento único una sola vez, envía lotes pequeños con prioridad baja y sin caché, y escribe en un temporal que solo se renombra al terminar.
* `gui_archivo.py` y `gui_textolargo.py`: diálogos accesibles. El trabajo pertenece al complemento: el diálogo se puede cerrar y NVDA avisa al terminar.

### Convivencia con la voz simultánea

Medido en un i9-12900K con 2 traducciones simultáneas (valor por defecto) mientras se traducía un DOCX de 468 000 caracteres:

| Configuración del archivo | Voz: mediana | Voz: p95 | Voz: máximo | Tiempo del archivo |
|---|---|---|---|---|
| 3 lotes de 16 segmentos en vuelo | 546 ms | 2116 ms | 3600 ms | 155 s |
| 1 lote de 4 segmentos en vuelo (elegida) | 51 ms | 62 ms | 86 ms | 315 s |

Con un solo lote en vuelo siempre queda un hilo libre para la voz. Además, el complemento solo permite una acción larga a la vez (archivo, texto largo, selección, portapapeles, escribir traducido): una segunda ocuparía ese hilo.

## Versión 1.1.6

* **Frases a la vez** (`MotorMarian::traducir`): los hilos toman las frases por orden; los pesos son de solo lectura y cada frase tiene su memoria de trabajo. Los hilos de más se crean en cada llamada y salen de un cupo global (uno para la voz y otro para el fondo), de modo que varios trabajos no multiplican los hilos. La primera excepción (cancelación incluida) detiene a los demás.
* **Resultado parcial** (`XT_TF_PARTIAL`, `xt_job_partial`): solo se publica el principio sin huecos, ya con señales, mayúsculas y glosario aplicados. Un tramo cuyas señales se pierden no se publica hasta el final.
* **Voz por frases** (`interceptor.py`, `_hablarAvance`): dice el primer trozo en cuanto hay veinte letras y no añade otro hasta que la voz entregada está a punto de acabarse. Cada trozo repite los parámetros de voz en vigor, porque NVDA los restablece en cada `speech.speak`. No se usa si la secuencia lleva comandos que NVDA necesita juntos (`_CancellableSpeechCommand`, `ConfigProfileTriggerCommand`).
* **Turno**: lo que llega ya resuelto mientras hay voz aplazada se pone en la cola; antes se adelantaba.
* **Adelanto** (`adelanto.py`): tras `script_moveByLine_*` y `script_moveByParagraph_*` se pide a `speech.getTextInfoSpeech` el texto siguiente con una copia de `SpeakTextInfoState`, como hace `sayAll`, y se traduce con `XT_PRIO_LOW`. En la lectura continua no hace falta: NVDA pide cada línea al empezar a decir la anterior.
* **Perfiles por sitio**: en `perfiles`, con el prefijo `web:`; el dominio sale de `treeInterceptor.documentConstantIdentifier`.
* **`diagnostico.py`**: explica el último texto (repite la traducción sin caché para tener los motivos de la DLL) y compone el informe. Del registro de NVDA solo toma avisos y errores del complemento; las entradas de voz y teclas no se miran.

## Versión 1.1.3

### Núcleo

* **OPUS-MT «tiny»**: los de Hugging Face (Transformer pequeño) se convierten a CTranslate2; los de Tatoeba con decodificador SSRU los cuantiza `conversor_marian` y los ejecuta `motor_marian`, que ahora admite la activación swish y los embeddings de origen y destino separados. Se comprueba que el vocabulario de Marian sigue el orden de SentencePiece.
* **Softcatalà**: modelos CTranslate2 publicados en Hugging Face, sin conversión.
* **SMaLL-100**: como M2M-100, pero con el símbolo del idioma de destino en la entrada y sin prefijo en la salida.
* **`vmap.txt`**: vocabulario de salida reducido en los multilingües cuando los dos idiomas usan letra latina.
* `xt_translate_with_model` admite el par en los modelos multilingües (`id|origen>destino`).

### Complemento

* `vigilantes.py`: portapapeles, subtítulos (de la página por IAccessible2 y de los subtítulos en directo de Windows por UIA en un hilo propio) y objeto vigilado. Cada lectura invalida antes la caché de propiedades de NVDA (`AutoPropertyObject.invalidateCaches`).
* `memoria.py`: correcciones (`correcciones.json`), con generalización de números, y paquetes.
* `ordenes.py`: órdenes a petición, dos sentidos, favoritos, repaso y sustitución de la selección. `planes.py`: qué modelos hacen falta para un idioma. `gui_asistente.py`, `gui_correcciones.py`: diálogos nuevos.
* `idioma_ui.py`: interfaz en inglés cuando no hay traducción al idioma de NVDA.
* `reintentos.py`: cuánto esperan los dos actualizadores antes de repetir una consulta fallida a GitHub (`tests/python/test_reintentos.py`).

## Versión 1.1

### Núcleo

* **Modelos multilingües** (`ManifiestoModelo.multilingue`: «nllb», «m2m100» o «marian» para los OPUS-MT de grupo). NLLB y M2M100 añaden el token del idioma de origen y usan `target_prefix` con el de destino; los OPUS-MT de grupo anteponen `>>xxx<<`. Los idiomas se leen del vocabulario al instalar. La ruta prefiere un modelo bilingüe; si no lo hay, un multilingüe directo antes que un pivote.
* **HPLT**: descubrimiento con la API de Hugging Face y conversión Marian nativa (vocabularios `.spm`). NLLB y M2M100 se descargan de revisiones fijadas con SHA-256 por archivo.
* **Marcadores**: printf (también `%(clave con espacios)s`), llaves de Python/.NET, etiquetas, entidades, `${var}`, direcciones y términos del glosario en modo «term» se sustituyen por `XQn`, se traduce la frase entera y se reponen; si se pierde alguno, se traduce por trozos.
* **Puntuaciones y alternativas**: media del logaritmo de la probabilidad por token; `num_hypotheses` en CTranslate2 y primer token forzado (k-ésimo) en Marian. `xt_translate_alternatives`.
* **Caché persistente** (`xt_cache_save`/`xt_cache_load`) y **descarga de modelos inactivos** (`xt_unload_idle`).
* Información de la CPU (AVX2, AVX-512, VNNI) en `xt_list_engines`. CTranslate2 actualizado de 4.6.0 a 4.9.4 (mismos resultados, pruebas completas).

### Umbrales de «traducción dudosa»

Medidos con 10 frases correctas y 10 sin sentido (inglés a español). Peor frase correcta y media de las frases sin sentido:

| Familia | Peor correcta | Media sin sentido | Umbral |
|---|---|---|---|
| Firefox | -0.19 | -0.25 | -0.30 |
| OPUS-MT | -0.44 | -0.33 | -0.60 |
| Argos | -0.25 | -0.32 | -0.45 |
| NLLB | -0.37 | -1.16 | -0.65 |
| M2M100 | -0.51 | -0.98 | -0.75 |

SMaLL-100 (-0.75) y Softcatalà (-0.60) usan valores tomados de las familias parecidas, sin medir todavía.

Los modelos pequeños (Firefox, OPUS-MT) dan puntuaciones altas también al texto sin sentido: el aviso solo salta en casos claros.

### Archivos .po

`formatos/datos.py` aparta la letra de acceso (`&` también en medio de palabra; `_` de GTK al principio de palabra), el atajo tras tabulador y los espacios de los extremos; adapta `Plural-Forms` y el número de `msgstr[n]` al idioma de destino; deja intactos `msgctxt`, comentarios, marcas y obsoletas. Validado con `msgfmt --check` en NVDA (3683 mensajes), GNOME Calculator (791), Gajim (1822) y XeTranslate (666), sin marcadores, letras de acceso ni saltos perdidos.
