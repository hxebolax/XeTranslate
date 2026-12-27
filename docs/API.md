# API C de XeTranslate.dll (ABI 1, versión 1.1.6)

Cabecera: `include/XeTranslate.h`. Cliente Python de referencia: `python/xetranslate.py` (ctypes, solo biblioteca estándar; cada función de la DLL tiene su método, indicado entre paréntesis en cada apartado).

La DLL exporta 56 funciones, todas descritas aquí. Esta página se ha comprobado contra la cabecera, `src/api.cpp`, la tabla de exportaciones de la DLL y las respuestas reales de la DLL (versión 1.1.3, 22 de diciembre de 2026; los preferidos con `*`, con la 1.1.4).

## Índice

1. Convenciones
2. Códigos de estado y estados de trabajo
3. Banderas y prioridades
4. Ciclo de vida e información general
5. Configuración
6. Catálogo y modelos
7. Tareas
8. Detección de idioma
9. Rutas y modelos en memoria
10. Traducción
11. Alternativas y puntuaciones
12. Glosario y caché
13. Carpeta de datos, identificadores y manifiestos
14. Ejemplo completo en C
15. Añadir un proveedor o un motor

## 1. Convenciones

* `extern "C"`, convención `__cdecl` (`XT_CALL`), nombres sin decorar, solo x64. Al cargar la DLL, compruebe `xt_abi_version() == XT_ABI_VERSION` (1).
* Textos en UTF-8 y longitudes en bytes. Una longitud negativa indica texto terminado en cero. Las secuencias UTF-8 no válidas se sustituyen por U+FFFD.
* Rutas en UTF-8: la DLL las convierte a UTF-16, así que admiten espacios y caracteres no latinos.
* Todo búfer de salida (`char**`) lo reserva la DLL y se libera con `xt_free_buffer`, nunca con el `free` del cliente. Nunca se pasan objetos C++ ni excepciones por la frontera.
* Cada función devuelve un `xt_status`. Tras un error, `xt_last_error` da el detalle del hilo llamante.
* Toda respuesta JSON lleva `"schema": 1`.
* Todas las funciones que reciben un `xt_handle` son seguras desde varios hilos a la vez, salvo `xt_destroy`, que se llama una sola vez cuando ningún otro hilo usa la instancia.
* La DLL nunca llama al cliente desde sus hilos: el progreso y los resultados se consultan. `DllMain` está vacío: no crea hilos, no usa la red y no carga pesos.
* Red: solo `xt_catalog_refresh`, `xt_download` y `xt_task_resume` la usan, y solo con `network_enabled = true`. Detectar, traducir, resolver rutas e instalar desde archivo no generan tráfico. El texto del usuario nunca se envía a ningún servidor.

## 2. Códigos de estado y estados de trabajo

| Código | Nombre | Significado |
|---|---|---|
| 0 | XT_OK | correcto |
| 1 | XT_E_INVALID_ARG | argumento nulo, mal formado o fuera de rango |
| 2 | XT_E_UNKNOWN_LANG | código de idioma desconocido |
| 3 | XT_E_NO_PAIR | no hay ninguna ruta para el par |
| 4 | XT_E_MODEL_MISSING | el modelo no está instalado |
| 5 | XT_E_CORRUPT | archivo dañado o formato no válido |
| 6 | XT_E_CPU | CPU incompatible |
| 7 | XT_E_NOMEM | memoria insuficiente |
| 8 | XT_E_CANCELLED | operación cancelada |
| 9 | XT_E_NETWORK_DISABLED | la red está deshabilitada por configuración |
| 10 | XT_E_NETWORK | error de red o del servidor |
| 11 | XT_E_IO | error de disco o del sistema de archivos |
| 12 | XT_E_BUSY | recurso ocupado; reintentar (por ejemplo, pedir el resultado de un trabajo sin terminar) |
| 13 | XT_E_NOT_FOUND | identificador inexistente (trabajo, tarea o modelo) |
| 14 | XT_E_TIMEOUT | se agotó el tiempo de `xt_wait` |
| 15 | XT_E_SHUTDOWN | la instancia se está cerrando |
| 16 | XT_E_INCOMPATIBLE | modelo o paquete no compatible con el motor |
| 17 | XT_E_DISK_FULL | espacio en disco insuficiente |
| 18 | XT_E_ABI | versión de estructura o de ABI no compatible |
| 99 | XT_E_INTERNAL | error interno inesperado |

`xt_last_error(&json)` (Python: las excepciones `XeTranslateError` llevan `code`, `op` y `message`): `{"schema":1,"code":4,"op":"xt_translate","message":"..."}` del último error del hilo llamante. No necesita instancia.

Estados de trabajos de traducción y de tareas (`XT_JOB_*`):

| Valor | Nombre | Significado |
|---|---|---|
| 0 | XT_JOB_QUEUED | en cola |
| 1 | XT_JOB_RUNNING | en curso |
| 2 | XT_JOB_DONE | terminado (final) |
| 3 | XT_JOB_CANCELLED | cancelado (final) |
| 4 | XT_JOB_FAILED | con error (final) |
| 5 | XT_JOB_PAUSED | solo tareas de descarga: detenida, reanudable con `xt_task_resume` |

## 3. Banderas y prioridades

Banderas de traducción (`XT_TF_*`, se combinan con OR):

| Valor | Nombre | Efecto |
|---|---|---|
| 0 | XT_TF_NONE | ninguna |
| 1 | XT_TF_NO_CACHE | no lee ni escribe la caché de traducciones (por ejemplo, para archivos) |
| 2 | XT_TF_KEEP_TARGET | conserva sin traducir los tramos que ya están en el idioma de destino |
| 4 | XT_TF_MIXED | detecta el idioma tramo a tramo (textos que mezclan idiomas) |
| 8 | XT_TF_NO_PIVOT | prohíbe rutas de dos etapas |
| 16 | XT_TF_NO_SEGMENT | traduce el texto entero sin partirlo en frases |
| 32 | XT_TF_PARTIAL | en un trabajo asíncrono, permite leer con `xt_job_partial` lo que ya está traducido (desde la 1.1.6) |
| 6 | XT_TF_DEFAULTS | `KEEP_TARGET | MIXED` |

Prioridades de `xt_translate_async`:

| Valor | Nombre | Orden |
|---|---|---|
| 0 | XT_PRIO_HIGH | navegación y foco: el más reciente primero |
| 1 | XT_PRIO_NORMAL | lectura continua: orden estricto de llegada |
| 2 | XT_PRIO_LOW | trabajo de fondo (archivos) |

## 4. Ciclo de vida e información general

```c
xt_create_options o = {0};
o.struct_size = sizeof(o);        /* obligatorio */
o.abi_version = XT_ABI_VERSION;   /* obligatorio */
o.data_dir = "C:\\Users\\Ana\\AppData\\Roaming\\nvda\\xeTranslate";  /* carpeta escribible, absoluta */
o.config_json = "{\"network_enabled\":false}";                    /* opcional (NULL) */
xt_handle h;
xt_status s = xt_create(&o, &h);
...
int32_t inactiva;
xt_shutdown(h, &inactiva);   /* fase 1: no bloquea; cancela todo; inactiva = 1 cuando no queda ningún hilo trabajando */
xt_destroy(h);               /* fase 2: espera a los hilos internos y libera */
```

* `xt_abi_version()`: devuelve `XT_ABI_VERSION`.
* `xt_version_string()` (Python: `version`): cadena estática, no se libera. Ejemplo: `XeTranslate 1.1.6 (CTranslate2 4.9.4 + oneDNN 3.7.3, SentencePiece 0.2.1, fastText) x64`.
* `xt_create(&opciones, &h)`: rápido; no carga modelos ni usa la red. `flags` y `reserved` están reservados: déjelos a 0. Errores: `XT_E_ABI` si `struct_size` es menor que el de la estructura o `abi_version` no coincide; `XT_E_INVALID_ARG` si falta `data_dir` o no es una ruta absoluta; `XT_E_IO` si la carpeta no se puede crear.
* `xt_shutdown(h, &inactiva)` (Python: `shutdown`) y `xt_destroy(h)` (Python: `close`): apagado en dos fases. Tras `xt_shutdown`, las funciones que aceptan trabajo devuelven `XT_E_SHUTDOWN`.
* `xt_free_buffer(ptr)`: libera cualquier búfer de salida. Acepta `NULL`.
* `xt_capabilities(h, &json)` (Python: `capabilities`):

```json
{"schema":1, "version":"1.1.6", "abi_version":1, "arch":"x64", "async":true, "thread_safe":true,
 "cpu":{"brand":"...", "logical_processors":24, "sse4_1":true, "sse4_2":true, "avx":true, "avx2":true, "fma":true,
        "avx512f":false, "avx512bw":false, "avx512_vnni":false, "avx_vnni":true},
 "cpu_supported":true, "memory_total_mb":32000, "memory_available_mb":20000, "data_dir":"...",
 "network_enabled":false, "engines":["ctranslate2","marian"],
 "providers":["firefox","softcatala","opusmt","argos","hplt","nllb","small100","m2m100","fasttext","eldc"],
 "families":["firefox","softcatala","opusmt","argos","hplt","nllb","small100","m2m100"],
 "detector":{"builtin":true, "fasttext_loaded":false, "eld_loaded":true}}
```

* `xt_stats(h, &json)` (Python: `stats`): `{"schema":1, "uptime_s", "translations", "segments", "segments_kept", "errors", "jobs_pending", "jobs_running", "jobs_retained", "jobs_cancelled", "jobs_dropped", "cache":{"entries","hits","misses"}, "latency_ms":{"p50","p95","p99","samples"}, "loaded_models":[{"id","compute_type","load_ms"}], "process_private_mb", "process_peak_working_set_mb"}`. Las latencias son `null` mientras no hay muestras.

## 5. Configuración

`xt_configure(h, json)` (Python: `configure(**opciones)`) cambia solo las claves indicadas. Si un valor no es válido se rechaza toda la llamada con `XT_E_INVALID_ARG` (o `XT_E_UNKNOWN_LANG` en `pivot_language`) y se conserva la configuración anterior. `xt_get_config(h, &json)` (Python: `get_config`) devuelve la configuración completa con `schema`.

| Clave | Tipo | Por defecto | Rango | Descripción |
|---|---|---|---|---|
| network_enabled | bool | true | | permite catálogo, descargas y reanudaciones |
| workers | entero | 2 | 1-8 | hilos de trabajos de traducción asíncronos |
| inter_threads | entero | 1 | 1-8 | réplicas de cada modelo que traducen en paralelo; comparten los pesos |
| intra_threads | entero | 1 | 1-16 | hilos por réplica (sin efecto con la compilación secuencial actual, sin OpenMP) |
| sentence_threads | entero | 0 | 0-8 | frases de un mismo texto que se traducen a la vez con el motor Marian (Firefox); 0 = según el equipo: un cuarto de los hilos lógicos, entre 2 y 4 (1 con menos de 4). El resultado es el mismo con cualquier valor. Los hilos de más se toman de un cupo común, distinto para las prioridades normales y para `XT_PRIO_LOW` (desde la 1.1.6) |
| max_loaded_models | entero | 2 | 1-8 | modelos en memoria a la vez (LRU) |
| beam_size | entero | 1 | 1-8 | haz de búsqueda; 1 = voraz, el más rápido, y permite cancelar a mitad de frase |
| max_decoding_length | entero | 256 | 16-1024 | tokens de salida máximos por frase |
| cache_entries | entero | 4000 | 0-200000 | caché LRU de traducciones en memoria (0 = sin caché) |
| pivot_enabled | bool | true | | permite rutas de dos etapas |
| pivot_language | idioma | "en" | | idioma pivote preferido |
| family_preference | lista | ["firefox","softcatala","opusmt","argos","hplt","nllb","small100","m2m100"] | | orden de preferencia entre familias cuando hay varios modelos para un par |
| preferred_models | objeto | {} | | `{"en>es":"opusmt:eng-spa/..."}`: modelo fijo por par, sin sustituciones silenciosas; los códigos se normalizan (`"eng>spa"` se guarda como `"en>es"`) |
| blocked_models | lista | [] | | modelos que nunca se usan |
| detect_threshold | real | 0.45 | 0-1 | confianza mínima de la detección |
| fallback_source | idioma | "" | | idioma supuesto si la detección falla ("" = conservar el original) |
| parallel_downloads | entero | 2 | 1-6 | descargas simultáneas |
| smart_case | bool | true | | textos en mayúsculas: se traducen capitalizados y se devuelven en mayúsculas |
| max_queued_jobs | entero | 64 | 4-4096 | cola de trabajos acotada; al llenarse se descartan los más antiguos (cuentan en `jobs_dropped`) |
| mixed_min_letters | entero | 12 | 1-1000 | letras mínimas para que un tramo se detecte por separado con `XT_TF_MIXED` |
| force_float32 | bool | false | | desactiva int8 (diagnóstico) |

## 6. Catálogo y modelos

* `xt_catalog_refresh(h, opciones, &tarea)` (Python: `catalog_refresh(probe=True)`): tarea asíncrona (`kind = "catalog"`) que descarga los índices de los proveedores:
  * Firefox: Mozilla Remote Settings `translations-models-v2`; por par y arquitectura se elige la versión completa más alta y se descartan los modelos solo para Android. Cada entrada lleva `files` con URL, tamaño y SHA-256 comprimido y descomprimido.
  * OPUS-MT: Tatoeba-Challenge `released-models.txt`, incluidos los modelos de grupo (con `*` en un lado, `group` y `name`). Desde la 1.1.3, además los «tiny» de Hugging Face (`models?author=Helsinki-NLP&search=tiny`; se omiten los que no publican licencia) y los «tiny» con decodificador SSRU de `released-models.txt`, que antes salían como incompatibles.
  * Softcatalà (1.1.3): API de Hugging Face (`models?author=softcatala&search=translate-`), 20 pares con el catalán.
  * Un proveedor que falle no impide actualizar los demás.
  * Argos: `argospm-index/index.json`. Con `{"probe":true}` (por defecto) se lee el directorio central de cada ZIP con una petición `Range` para conocer el tamaño y el tokenizador sin descargarlo.
  * HPLT: API de Hugging Face (`models?author=HPLT&search=translate-`).
  * NLLB-200, SMaLL-100 (1.1.3) y M2M-100: entradas integradas en la DLL, con revisión de Hugging Face y SHA-256 fijados por archivo.
  * fastText `lid.176`: entrada integrada.
  * Detector preciso (`eldc`): entrada integrada. Descarga el paquete de código de ELD-C de PyPI y `lid.176.ftz`, con SHA-256 fijado, y convierte la base de datos a `eld.bin`.
  Si falla, se conserva el catálogo anterior. Las entradas de modelos ya instalados no se pierden aunque el proveedor las retire.
* `xt_catalog_list(h, filtro, &json)` (Python: `catalog_list(**filtro)`): filtro opcional `{"provider":"opusmt","src":"en","tgt":"es","installed":true,"compatible":true}` (todas las claves son opcionales; `compatible: true` oculta los incompatibles). Devuelve `{"schema":1,"updated":"2026-12-22T08:48:38Z","entries":[...]}`. Cada entrada: `id, provider, family, engine, src, tgt, src_name, tgt_name, version, variant, url, license, notes, tokenizer, compatibility (compatible | incompatible | desconocida), reason, size, sha256, chrf, bleu, date, builtin, installed, downloading`, y según el caso `files` (Firefox, NLLB, SMaLL-100, M2M-100), `name` y `group` (modelos de grupo), `src_langs`/`tgt_langs` (multilingües instalados).
* `xt_language_list(h, &json)` (Python: `languages`): `{"schema":1,"languages":[{"code","name","name_en","iso3","script","available_as_source","available_as_target","installed_as_source","installed_as_target"}]}`. Incluye los idiomas de los modelos multilingües instalados. `*` nunca aparece como idioma.
* `xt_pair_list(h, &json)` (Python: `pairs`): `{"schema":1,"pairs":[{"src","tgt","src_name","tgt_name","available","installed","families":[...]}]}`. Solo pares de modelos bilingües; los multilingües y los de grupo se ven en `xt_language_list`.
* `xt_model_info(h, id, &json)` (Python: `model_info`): `{"schema":1,"id","installed","loaded","path","size_on_disk","catalog":{entrada del catálogo},"manifest":{manifiesto instalado}}`. `XT_E_NOT_FOUND` si el modelo no está ni en el catálogo ni instalado.
* `xt_installed_list(h, &json)` (Python: `installed`): `{"schema":1,"models":[manifiestos con loaded y blocked],"models_dir","disk_free","total_size"}`. Los campos del manifiesto se describen en el apartado 13.
* `xt_list_engines(h, &json)` (Python: `engines`): `{"schema":1,"engines":[{"id":"ctranslate2","version":"4.9.4","backend":"oneDNN 3.7 (estático)","quantization":["int8"],"families":[...]}, {"id":"marian",...}, {"id":"fasttext",...}],"families":[{"id","name","engine","provider","format"}],"cpu":{"avx2","avx512f","avx512_vnni","avx_vnni","int8_acelerado"}}`.
* `xt_list_variants(h, src, tgt, &json)` (Python: `variants`): `{"schema":1,"src","tgt","variants":[...],"active":{ruta activa como en xt_get_active_model, o null}}`. `variants` son las entradas del catálogo de ese par exacto y, además, los modelos multilingües o de grupo instalados que tienen los dos idiomas (con `"multilingual": true`).
* `xt_download(h, "[\"id1\",\"id2\"]", &grupo)` (Python: `download([ids])`): una tarea `download` por modelo dentro de un grupo; `xt_task_cancel(h, grupo)` las cancela todas.
  * Se comprueba la lista entera antes de empezar: si un identificador no está en el catálogo (`XT_E_NOT_FOUND`) o no es compatible (`XT_E_INCOMPATIBLE`), no se descarga ninguno. Lista vacía: `XT_E_INVALID_ARG`. Red desactivada: `XT_E_NETWORK_DISABLED`.
  * Los repetidos y los que ya se están descargando se omiten sin error, así que el grupo puede quedar sin tareas.
  * La tarea nueva sustituye a las pausadas, canceladas o con error del mismo modelo y continúa lo que dejaron descargado.
  * Un modelo ya instalado se vuelve a descargar e instalar (sirve para reparar uno dañado). Si no es lo que se quiere, consulte antes `xt_installed_list`; el gestor del complemento los omite.
* `xt_install(h, id, archivo, &tarea)` (Python: `install_file`): instala sin red un archivo ya descargado del proveedor (tarea `install`).
* `xt_export_package(h, id, archivo, &tarea)` y `xt_import_package(h, archivo, &tarea)` (Python: `export_package`, `import_package`): paquetes `.xtmodel` (ZIP con `xtpackage.json` y `model/...`, con sumas SHA-256 comprobadas al importar) para equipos sin Internet. Tareas `export` e `import`.
* `xt_remove(h, "[ids]", &json)` (Python: `remove`): `{"schema":1,"results":[{"id","ok","freed","error_code","error","pending"}]}`. Cada modelo se trata por separado: que uno falle no impide quitar los demás ni hace fallar la llamada.
  * Los repetidos dan un solo resultado. Uno sin instalar da `ok: false` con `XT_E_MODEL_MISSING`, y uno con una tarea en curso, `XT_E_BUSY`.
  * Si otro programa tiene abierto algún archivo, da `XT_E_IO` con `pending: true`: el modelo deja de estar instalado y su carpeta, marcada con el archivo `.eliminar`, se borra en el siguiente `xt_create`. Con `pending: false` no se pudo ni marcar y sigue registrado.
  * Los trabajos de traducción en marcha conservan su referencia al modelo hasta terminar.
* `xt_verify(h, id, &json)` (Python: `verify`): recalcula las sumas SHA-256 del manifiesto: `{"schema":1,"id","ok","message","files":[{"file","ok"}]}`.

Instalación según el proveedor:

* Firefox: cada archivo se descarga, se comprueba con el SHA-256 publicado por Mozilla, se descomprime con zstd (con límite de tamaño) y se vuelve a comprobar; manifiesto con `engine: "marian"`, `model_file`, `shortlist` y `tokenizer`.
* OPUS-MT, Argos y HPLT: descarga a `.part` con reanudación (`Range` + `If-Range` con ETag), SHA-256 de la descarga (HPLT: el SHA-256 LFS de Hugging Face), extracción segura (sin rutas absolutas, `..`, enlaces ni ejecutables; nunca los `.pt` de Stanza) y preparación: Argos se copia; OPUS-MT y HPLT se convierten de Marian a CTranslate2 int8 con el conversor nativo. En los OPUS-MT de grupo, los idiomas de destino se leen de los tokens `>>xxx<<` del vocabulario (o del README).
* NLLB-200, SMaLL-100 y M2M-100: cada archivo se descarga de la revisión fijada de Hugging Face y se comprueban su tamaño y su SHA-256; los idiomas se leen del vocabulario (`lang_tokens`).
* Softcatalà y OPUS-MT «tiny» de Hugging Face (1.1.3): se pregunta la revisión actual del repositorio y cada archivo se descarga de esa revisión, comprobando el tamaño y, en los archivos LFS (los pesos), el SHA-256 que publica Hugging Face. Softcatalà ya viene en formato CTranslate2; los «tiny» se convierten a CTranslate2 int8 al instalar.
* OPUS-MT «tiny» con SSRU (1.1.3): el `.npz` se cuantiza a int8 en el formato binario de Marian y lo ejecuta el motor Marian propio (`engine: "marian"`), igual que los de Firefox.
* En todos: inventario con SHA-256 por archivo, **prueba de carga y traducción en una instancia temporal del motor**, y activación atómica, conservando la versión anterior hasta el final y con recuperación tras un cierre abrupto.

## 7. Tareas

Las tareas (catálogo, descargas, instalaciones, exportaciones, importaciones) corren en sus propios hilos.

* `xt_task_list(h, &json)` (Python: `tasks`): `{"schema":1,"tasks":[tarea]}`.
* `xt_task_status(h, id, &json)` (Python: `task_status`): una tarea:

```json
{"schema":1, "id":7, "group":6, "kind":"download", "target":"opusmt:eng-spa/opus-2021-02-19",
 "state":"running", "state_code":1, "stage":"descargando", "message":"...",
 "bytes":1048576, "total":289668492, "speed":5242880, "fraction":0.0036, "eta_s":55,
 "pausable":true, "resumable":false, "error_code":0, "error":"", "elapsed_ms":200, "data":{}}
```

  * `kind`: `catalog`, `download`, `install`, `export` o `import`.
  * `state`: `queued`, `running`, `done`, `cancelled`, `failed` o `paused` (`state_code` con los valores `XT_JOB_*`). Cada tarea llega a un único estado final.
  * `stage`: `en_cola`, `descargando`, `verificando`, `extrayendo`, `convirtiendo`, `probando`, `activando`, `exportando`, `pausado`, `terminado`, `error` o `cancelado`.
  * `eta_s` es `null` si no se puede estimar. `data` lleva el resultado al terminar (por ejemplo `size_on_disk` de un modelo instalado).
  * `pausable` y `resumable` dicen qué acciones son válidas (solo en descargas).
* `xt_task_cancel(h, id_o_grupo)` (Python: `task_cancel`): cancela una tarea o todas las de un grupo.
* `xt_task_pause(h, id_o_grupo)` (Python: `task_pause`): detiene una descarga conservando lo descargado (estado `paused`).
* `xt_task_resume(h, id, &nueva)` (Python: `task_resume`): reanuda una descarga pausada, cancelada o con error desde el archivo `.part`; en Firefox omite los archivos ya completos y verificados. Devuelve el identificador de la nueva tarea. Si el modelo ya se está descargando en otra tarea da `XT_E_BUSY`, y si ya no está en el catálogo, `XT_E_NOT_FOUND`; en los dos casos la tarea sigue en la lista.
* `xt_task_clear(h)` (Python: `tasks_clear()`): olvida las tareas terminadas.
* `xt_task_clear_filter(h, filtro)` (Python: `tasks_clear(filtro)`): `"done"`, `"failed"` (con error y canceladas), `"paused"` (descarta lo descargado) o `"all"` (todas las terminadas).

## 8. Detección de idioma

* `xt_detect(h, texto, lon, opciones, &json)` (Python: `detect`). Opciones opcionales: `{"hint":"en","candidates":["en","es"],"min_letters":2,"threshold":0.45}` (pista de contexto, idiomas a los que limitarse, letras mínimas y confianza mínima sin pista). Devuelve:

```json
{"schema":1, "lang":"fr", "confidence":0.93, "script":"Latn", "reason":"palabras",
 "alternatives":[{"lang":"es","p":0.03}]}
```

  Orden de decisión (`reason`): escritura Unicode exclusiva (`escritura`); detector preciso si está instalado (`eld`: ELD combinado con fastText y con las palabras frecuentes); si no, fastText si está instalado (`fasttext`, o `fasttext+palabras` si en un texto corto de escritura latina duda y se combina con el detector de palabras); detector integrado de palabras y caracteres (`palabras`); pista del cliente (`pista`). Sin indicios, `lang` vacío con `reason` `indeterminado` o `sin_letras`.
* `xt_detect_segments(h, texto, lon, opciones, &json)` (Python: `detect_segments`): `{"schema":1,"global":{detección del texto entero},"segments":[{"start","end","text","translatable","detection":{...}}]}`. `start` y `end` son desplazamientos en bytes UTF-8; el cliente Python los convierte a índices de cadena con `offsets_a_indices()`.

## 9. Rutas y modelos en memoria

* `xt_resolve_route(h, src, tgt, &json)` (Python: `resolve_route`): sin red y sin cargar nada.

```json
{"schema":1, "languages":["fr","es"], "direct":true, "cost":1.0, "potential_loss":"ninguna",
 "stages":[{"model":"nllb:200-distilled-600M@int8","family":"nllb","engine":"ctranslate2",
            "src":"fr","tgt":"es","variant":"int8","version":"200-distilled-600M"}]}
```

  `potential_loss`: `"ninguna"` en una ruta directa, o un aviso de posible pérdida de matices en una ruta de dos etapas.

  Prioridad: modelo preferido del usuario; coincidencia exacta de código; modelo bilingüe por preferencia de familia; variante base (más rápida); chrF. Si no hay modelo bilingüe, un modelo multilingüe directo (NLLB-200, SMaLL-100, M2M-100, OPUS-MT de grupo) antes que un pivote. Sin ruta directa, pivote de dos etapas (primero el idioma pivote configurado), sin ciclos. Errores: `XT_E_UNKNOWN_LANG`, `XT_E_NO_PAIR`.
* `xt_get_active_model(h, src, tgt, &json)` (Python: `active_model`): la ruta que se usaría, como `xt_resolve_route`, con `loaded` (si sus modelos están en memoria).
* `xt_load(h, src, tgt)` (Python: `load`): carga en memoria los modelos de la ruta (calentamiento). No usa red.
* `xt_unload(h, id)` (Python: `unload`): descarga de la memoria un modelo; con `NULL` o `""`, todos. Los trabajos en curso terminan con su referencia.
* `xt_unload_idle(h, segundos, &n)` (Python: `unload_idle`, versión 1.1): descarga los modelos que no se han usado en los últimos `segundos` (0 = todos); `n` es cuántos se liberaron. Se vuelven a cargar solos al pedir una traducción.
* `xt_set_preferred_model(h, src, tgt, id)` (Python: `set_preferred_model`): fija el modelo de un par (equivale a una entrada de `preferred_models`); con `NULL` o `""`, quita la preferencia. El modelo debe estar instalado (`XT_E_MODEL_MISSING`) y traducir ese par (`XT_E_INVALID_ARG`); en un multilingüe basta con que tenga los dos idiomas. En el lado en que el modelo es multilingüe se admite desde la 1.1.4 `*` (cualquier idioma): `*>es`, `en>*` o `*>*`, también en `preferred_models`. Gana el par exacto, después `*>destino`, `origen>*` y `*>*`.

## 10. Traducción

* `src`: `"auto"`, un idioma, o una lista priorizada `"auto:en,fr"` (candidatos de la detección). `tgt`: un idioma. Los códigos se normalizan (BCP 47 o ISO 639-3: `"eng"` es `"en"`, `"pt-BR"` se reconoce).
* `xt_translate(h, texto, lon, src, tgt, banderas, &texto_out, &info)` (Python: `translate`, `translate_info`): síncrona. `info` es opcional (`NULL` si no se quiere) y tiene la forma `{"schema":1,"items":[item],"ms"}`.
* `xt_translate_with_model(h, id, texto, lon, banderas, &texto_out, &info)` (Python: `translate_with_model`): fija el modelo, sin sustituciones; usa sus idiomas. Con un modelo multilingüe o de grupo hay que decir el par: `"small100:330M@int8|en>es"` (desde la 1.1.3).
* `xt_translate_async(h, textos, lons, n, src, tgt, banderas, prioridad, grupo, &trabajo)` (Python: `translate_async`, que devuelve un objeto con `poll`, `wait`, `result`, `texts`, `cancel` y `release`): hasta 4096 textos; las entradas se copian antes de volver. `grupo` es una etiqueta del cliente para cancelar en bloque (por ejemplo, una generación de voz; -1 si no se usa).
* `xt_poll(h, trabajo, &estado)`: consulta sin bloquear.
* `xt_wait(h, trabajo, ms, &estado)`: espera hasta `ms` (0 = no esperar). Si el trabajo no termina devuelve `XT_E_TIMEOUT` con el estado actual en `estado`.
* `xt_job_result(h, trabajo, &json)`: resultado de un trabajo terminado; `XT_E_BUSY` si aún no ha terminado y `XT_E_NOT_FOUND` si no existe o ya se liberó.
* `xt_job_partial(h, trabajo, &json)` (Python: `partial`, desde la 1.1.6): lo ya traducido de un trabajo pedido con `XT_TF_PARTIAL`, haya terminado o no: `{"schema":1,"job":12,"complete":1,"texts":["...","..."]}`. Los primeros `complete` textos están enteros; si hay uno más, es el principio exacto de su traducción final, por frases completas. Con dos modelos encadenados cuenta la última etapa; con CTranslate2 solo se adelanta la primera frase. Sin la bandera, `texts` está vacío.
* `xt_cancel(h, trabajo)` y `xt_cancel_group(h, grupo)` (Python: `cancel_group`): cancelan; un trabajo en curso se detiene entre frases (con `beam_size` 1, también a mitad de frase).
* `xt_release_job(h, trabajo)`: libera el trabajo. Es obligatorio tras recoger el resultado o al abandonarlo.

Resultado de un trabajo asíncrono:

```json
{"schema":1, "job":12, "group":3, "ms":84.3, "queue_ms":0.4,
 "items":[{"text":"Por favor, guarde el archivo antes de cerrar.", "status":"ok", "dst":"es", "ms":84.3,
           "score":-0.159,
           "detected":{"lang":"en","confidence":0.94,"script":"Latn","reason":"fasttext","alternatives":[...]},
           "segments":[{"start":0, "end":36, "src":"en", "route":"firefox:en-es@3.0-base-memory",
                        "status":"ok", "score":-0.159, "markers":0}],
           "warnings":[]}]}
```

Si el trabajo falla o se cancela: `{"schema":1,"job":12,"error_code":8,"error":"Cancelado."}`.

Campos de cada item:

* `status`: `ok` (todo traducido), `partial` (algún tramo conservado sin traducir) o `kept` (nada traducido).
* `score`: la puntuación más baja de sus tramos (apartado 11). No aparece si no se tradujo nada.
* `warnings`: `[{"code","lang","lang_name","message"}]`. Un tramo sin modelo se conserva y genera un aviso con `code = 3` (`XT_E_NO_PAIR`), sin interrumpir el resto.

Campos de cada tramo (`segments`):

* `start`, `end`: desplazamientos en bytes UTF-8 en el texto original.
* `src`: idioma del tramo; `confidence` si se detectó; `fallback: true` si se usó `fallback_source`.
* `route`: identificador del modelo usado; en un pivote, los dos separados por `|` (por ejemplo `hplt:ga-en@v1.0-hplt_opus|hplt:en-eu@v2.0-hplt_opus`); `glosario` si lo resolvió el glosario.
* `status`: `ok` o `kept`. Si es `kept`, `reason` dice por qué: `ya_en_destino`, `no_traducible`, `idioma_indeterminado`, `sin_modelo`, `salida_vacia`, `error_motor` o `error`.
* `cached: true` si salió de la caché.
* `score`: puntuación del tramo.
* `markers`: cuántos marcadores protegidos tenía; `markers_retry: true` si el modelo perdió alguno y el tramo se tradujo por trozos.

Marcadores protegidos (versión 1.1): antes de traducir, la DLL aparta lo que no debe traducirse y lo vuelve a poner en su sitio después:

* direcciones web, correos y rutas de archivo;
* marcadores de printf: `%s`, `%d`, `%5.2f`, `%1$s`, `%%`, `%(nombre)s` (también con espacios en el nombre, como `%(number of participants)s`);
* llaves de Python y .NET: `{0}`, `{nombre}`, `{0:.2f}`, `{{` y `}}`;
* etiquetas (`<b>`, `</a>`), entidades (`&amp;`) y variables `${var}` y `$1`;
* términos del glosario en modo `term`.

Cada uno se sustituye por un token neutro (`XQ1`, `XQ2`...), se traduce la frase entera y se repone. Si el modelo pierde o duplica algún token, el tramo se traduce por trozos entre los marcadores, para que ninguno se pierda.

## 11. Alternativas y puntuaciones

* `xt_translate_alternatives(h, texto, lon, src, tgt, n, &json)` (Python: `translate_alternatives`, versión 1.1): hasta `n` (1 a 8) traducciones de un texto corto (máximo 2000 bytes), la más probable primero:

```json
{"schema":1, "src":"en", "tgt":"es",
 "alternatives":[{"text":"Cierra la ventana.","score":-0.12}, {"text":"Cierre la ventana.","score":-0.31}],
 "route":{ruta usada, como en xt_resolve_route}}
```

  Con CTranslate2 son hipótesis de la búsqueda en haz (`num_hypotheses`); con Marian (Firefox), variantes que empiezan por otro token, descartando las que puntúan más de 0,6 por debajo de la mejor. Con origen `auto` se detecta el idioma; con una ruta pivote, la primera etapa usa la mejor traducción y las alternativas salen de la última. La primera alternativa equivale a «traducir con más calidad».
* Puntuación (`score`): media del logaritmo de la probabilidad por token. Cuanto más cerca de 0, más segura. Sirve para comparar alternativas del mismo modelo y para detectar traducciones dudosas, con un umbral distinto por familia (los modelos pequeños de Firefox puntúan alto incluso el texto sin sentido); el complemento usa los umbrales medidos en `docs/Arquitectura.md`.

## 12. Glosario y caché

* `xt_glossary_set(h, json)` (Python: `glossary_set`): sustituye el glosario entero:

```json
[{"src":"en", "tgt":"es", "from":"Home", "to":"Inicio", "mode":"exact", "case":false, "whole":true, "app":""}]
```

  * `src` puede ser `"*"` (cualquier origen, por defecto); `tgt` y `from` son obligatorios.
  * `mode`: `exact` (el tramo completo coincide: se sustituye sin traducir), `output` (corrige palabras en la salida de cualquier traducción) o `term` (versión 1.1: el término se protege dentro de cualquier frase y se escribe como `to`, sin estropear el resto).
  * `case`: distingue mayúsculas (por defecto, no). `whole`: solo palabras completas (por defecto, sí).
  * `app`: reservado para clientes que filtran por aplicación; la DLL ignora las entradas con `app` no vacía.
* `xt_glossary_import(h, archivo, &n)` (Python: `glossary_import`): añade entradas desde JSON o texto tabulado (`origen<TAB>destino<TAB>original<TAB>traducción`); `n` es cuántas.
* `xt_glossary_remove(h, src, tgt, from)` (Python: `glossary_remove`): quita las entradas con ese origen (`"*"` o vacío = cualquiera), destino y texto original.
* Cambiar el glosario vacía la caché.
* `xt_cache_clear(h)` (Python: `cache_clear`): vacía la caché de traducciones.
* `xt_cache_save(h, archivo, &n)` y `xt_cache_load(h, archivo, &n)` (Python: `cache_save`, `cache_load`, versión 1.1): guardan y recuperan la caché en un JSON (`{"schema":1,"entries":[[clave, valor], ...]}`, escritura atómica); `n` es el número de entradas. Las entradas se guardan con los marcadores ya apartados.
* La clave de la caché incluye los identificadores (con versión) de los modelos de la ruta y si el texto estaba en mayúsculas (`smart_case`): cambiar de modelo nunca reutiliza traducciones de otra variante. `XT_TF_NO_CACHE` evita leerla y escribirla.

## 13. Carpeta de datos, identificadores y manifiestos

Carpeta de datos (`data_dir`):

* `catalogo/catalogo.json`: última copia válida del catálogo.
* `modelos/<id>/`: cada modelo instalado, con su `manifest.json`.
* `tmp/`: descargas parciales reanudables (`.part`) y carpetas de preparación (`.staging-*`, `.anterior-*`, que se limpian o recuperan al arrancar).

Identificadores de modelo (estables):

| Proveedor | Forma | Ejemplo |
|---|---|---|
| Firefox | `firefox:<src>-<tgt>@<versión>-<variante>` | `firefox:en-es@3.0-base-memory` |
| OPUS-MT | `opusmt:<src>-<tgt>/<versión>` (códigos ISO 639-3 o de grupo) | `opusmt:eng-spa/opus-2021-02-19`, `opusmt:eng-roa/opus2m-2020-08-01` |
| Argos | `argos:<src>-<tgt>@<versión>` | `argos:en-es@1.0` |
| HPLT | `hplt:<src>-<tgt>@<versión>-hplt_opus` | `hplt:en-eu@v2.0-hplt_opus` |
| NLLB-200 | `nllb:<versión>@<variante>` | `nllb:200-distilled-600M@int8` |
| SMaLL-100 | `small100:<versión>@<variante>` | `small100:330M@int8` |
| M2M-100 | `m2m100:<versión>@<variante>` | `m2m100:418M@int8` |
| OPUS-MT «tiny» de Hugging Face | `opusmt:hf/<repositorio>` | `opusmt:hf/opus-mt_tiny_eng-spa` |
| Softcatalà | `softcatala:<src>-<tgt>` (códigos del repositorio) | `softcatala:eng-cat` |
| fastText | `fasttext:lid.176` | `fasttext:lid.176` |
| Detector preciso | `eldc:<versión>+lid.176` | `eldc:0.4.0+lid.176` |

Manifiesto de un modelo instalado (`manifest.json`, también en `xt_installed_list` y `xt_model_info`). Campos comunes: `id, provider, family, engine (ctranslate2 | marian | fasttext | eldc), src, tgt, src_name, tgt_name, version, variant, license, source_url, installed_at, size_on_disk, download_size, downloaded_files, files {ruta: {size, sha256}}, tokenizer {type, source, target}, test_load_ms`. Según el motor:

* CTranslate2: `ct2_dir`, `compute_type`, `architecture`, `parameters`, `shared_vocabulary`, `preprocess` (`opusmt`, `argos`...), `converted_by` (modelos convertidos por la DLL), `revision` (HPLT, NLLB, SMaLL-100, M2M-100, Softcatalà, OPUS-MT «tiny»).
* Marian (Firefox y OPUS-MT «tiny» con SSRU): `model_file`, `shortlist` (Firefox).
* Multilingües (versión 1.1): `multilingual` (`nllb`, `m2m100`, `small100` o `marian` para los OPUS-MT de grupo), `src_langs` y `tgt_langs` (cuando `src` o `tgt` es `*`), `lang_tokens` (código canónico → token del modelo, por ejemplo `"es":"spa_Latn"`), `unknown_languages` (tokens del vocabulario sin idioma conocido en la tabla de la DLL) y `name`. NLLB-200 y M2M-100 reciben el token del idioma de origen al principio y `target_prefix` con el de destino; los OPUS-MT de grupo, `>>xxx<<` al principio del texto. Al traducir con un multilingüe, cada etapa de la ruta lleva sus idiomas concretos.

SMaLL-100 recibe el símbolo del idioma de **destino** en la entrada y no lleva prefijo en la salida.

Mapa de vocabulario (1.1.3): al instalar o cargar un modelo multilingüe con símbolos de idioma, la DLL escribe `vmap.txt` en su carpeta. Si el origen y el destino se escriben en letra latina, el motor solo puntúa las piezas que pueden aparecer, lo que acelera la traducción. Si falta el archivo, el modelo funciona igual, más despacio.

## 14. Ejemplo completo en C

```c
#include "XeTranslate.h"
#include <stdio.h>

int main(void) {
	xt_create_options o = {0};
	o.struct_size = sizeof(o);
	o.abi_version = XT_ABI_VERSION;
	o.data_dir = "C:\\datos\\xeTranslate";
	xt_handle h;
	if (xt_create(&o, &h) != XT_OK) {
		char* e = NULL;
		xt_last_error(&e);
		printf("%s\n", e);
		xt_free_buffer(e);
		return 1;
	}
	char* texto = NULL;
	char* info = NULL;
	if (xt_translate(h, "Open the file", -1, "auto", "es", XT_TF_DEFAULTS, &texto, &info) == XT_OK) {
		printf("%s\n%s\n", texto, info);
	}
	xt_free_buffer(texto);
	xt_free_buffer(info);

	const char* textos[] = {"First message.", "Second message."};
	int64_t trabajo;
	int32_t estado;
	xt_translate_async(h, textos, NULL, 2, "en", "es", XT_TF_DEFAULTS, XT_PRIO_NORMAL, -1, &trabajo);
	if (xt_wait(h, trabajo, 10000, &estado) == XT_OK && estado == XT_JOB_DONE) {
		char* r = NULL;
		xt_job_result(h, trabajo, &r);
		printf("%s\n", r);
		xt_free_buffer(r);
	}
	xt_release_job(h, trabajo);

	int32_t inactiva;
	xt_shutdown(h, &inactiva);
	xt_destroy(h);
	return 0;
}
```

`text_lens` puede ser `NULL` en `xt_translate_async`: entonces todos los textos se leen hasta el cero final.

## 15. Añadir un proveedor o un motor

1. `src/catalogo.cpp`: función de descubrimiento que devuelve `EntradaCatalogo` (id estable `proveedor:...`, URL HTTPS de un dominio de la lista de `src/red.cpp`).
2. `src/instancia.cpp`: preparación que deja en la carpeta temporal los archivos del modelo y rellena el manifiesto (`engine`, `tokenizer`, `ct2_dir`, `preprocess`...), y su caso en `tarea_descarga`.
3. Si es un motor nuevo: clase en `src/motor.cpp` con la misma interfaz que `ModeloCargado` y selección por `manifest.engine`. Si es multilingüe, `multilingual`, `lang_tokens` y la forma de marcar los idiomas en `ModeloCargado::tokenizar` y `prefijo_destino`.

Los clientes (Python, NVDA) no cambian: ven entradas nuevas en el catálogo y rutas nuevas.
