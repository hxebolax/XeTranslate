# API C de XeTranslate.dll (ABI 1)

Cabecera: `include/XeTranslate.h`. Cliente Python: `python/xetranslate.py` (ctypes, solo biblioteca estándar).

## Convenciones

* `extern "C"`, `__cdecl`, solo x64. Comprobación: `xt_abi_version() == XT_ABI_VERSION`.
* Textos UTF-8; longitudes en bytes; longitud negativa = texto terminado en cero. Las secuencias UTF-8 no válidas se sustituyen por U+FFFD.
* Rutas en UTF-8 (convertidas a UTF-16 dentro de la DLL; admiten espacios y caracteres no latinos).
* Todo `char**` de salida lo reserva la DLL y se libera con `xt_free_buffer`. Nunca se pasan objetos STL ni excepciones por la frontera.
* Cada función devuelve `xt_status`. Tras un error, `xt_last_error` da `{"code","op","message"}` del hilo llamante.
* JSON con campo `"schema": 1`.
* Todas las funciones con `xt_handle` son seguras entre hilos, salvo `xt_destroy` (una sola vez, sin otros hilos usando la instancia).
* La DLL nunca llama al cliente: el progreso y los resultados se consultan. No crea hilos, no usa red ni carga pesos en `DllMain`.
* Red: solo `xt_catalog_refresh` y `xt_download`, y solo con `network_enabled = true`. Detectar, traducir y resolver rutas no generan tráfico.

## Códigos de estado

| Código | Nombre | Significado |
|---|---|---|
| 0 | XT_OK | correcto |
| 1 | XT_E_INVALID_ARG | argumento nulo, mal formado o fuera de rango |
| 2 | XT_E_UNKNOWN_LANG | código de idioma desconocido |
| 3 | XT_E_NO_PAIR | no hay ruta para el par |
| 4 | XT_E_MODEL_MISSING | modelo no instalado |
| 5 | XT_E_CORRUPT | archivo dañado o formato no válido |
| 6 | XT_E_CPU | CPU o arquitectura incompatible |
| 7 | XT_E_NOMEM | memoria insuficiente |
| 8 | XT_E_CANCELLED | cancelado |
| 9 | XT_E_NETWORK_DISABLED | red deshabilitada por configuración |
| 10 | XT_E_NETWORK | error de red o del servidor |
| 11 | XT_E_IO | error de disco |
| 12 | XT_E_BUSY | ocupado, reintentar |
| 13 | XT_E_NOT_FOUND | identificador inexistente |
| 14 | XT_E_TIMEOUT | tiempo agotado (`xt_wait`) |
| 15 | XT_E_SHUTDOWN | la instancia se está cerrando |
| 16 | XT_E_INCOMPATIBLE | modelo no compatible con el motor |
| 17 | XT_E_DISK_FULL | disco lleno |
| 18 | XT_E_ABI | versión de estructura o ABI no compatible |
| 99 | XT_E_INTERNAL | error interno |

## Ciclo de vida

```c
xt_create_options o = {0};
o.struct_size = sizeof(o);
o.abi_version = XT_ABI_VERSION;
o.data_dir = "C:\\Users\\Ana\\AppData\\Roaming\\nvda\\xeTranslate";  /* absoluta */
o.config_json = "{\"network_enabled\":false}";                    /* opcional */
xt_handle h;
xt_create(&o, &h);
...
int32_t inactiva;
xt_shutdown(h, &inactiva);   /* fase 1: no bloquea, cancela todo */
xt_destroy(h);               /* fase 2: espera a los hilos y libera */
```

Carpeta de datos: `catalogo/catalogo.json` (última copia válida), `modelos/<id>/` (cada modelo con `manifest.json`), `tmp/` (descargas parciales reanudables).

## Configuración (`xt_configure`, `xt_get_config`)

Si un valor no es válido se rechaza toda la llamada y se conserva la configuración anterior.

| Clave | Por defecto | Descripción |
|---|---|---|
| network_enabled | true | permite catálogo y descargas |
| workers | 2 | hilos de trabajos de traducción asíncronos (1-8) |
| inter_threads | 1 | réplicas del modelo que traducen en paralelo; comparten los pesos (1-8) |
| intra_threads | 1 | hilos por réplica (sin efecto con la compilación secuencial actual) |
| max_loaded_models | 2 | caché LRU de modelos en memoria (1-8) |
| beam_size | 1 | haz de búsqueda; 1 = voraz, permite cancelar a mitad de frase |
| max_decoding_length | 256 | tokens de salida máximos por frase |
| cache_entries | 4000 | caché LRU de traducciones en RAM (0 = sin caché) |
| pivot_enabled / pivot_language | true / "en" | rutas de dos etapas |
| family_preference | ["opusmt","argos"] | orden de preferencia entre familias |
| preferred_models | {} | `{"en>es": "opusmt:eng-spa/..."}`, sin sustituciones silenciosas |
| blocked_models | [] | modelos que nunca se usan |
| detect_threshold | 0.45 | confianza mínima de la detección |
| fallback_source | "" | idioma supuesto si la detección falla ("" = conservar el original) |
| parallel_downloads | 2 | descargas simultáneas (1-6) |
| smart_case | true | textos en mayúsculas: se traducen capitalizados y se devuelven en mayúsculas |
| max_queued_jobs | 64 | cola acotada; al llenarse se descartan los trabajos más antiguos |
| mixed_min_letters | 12 | letras mínimas para que un tramo largo se detecte por separado |
| force_float32 | false | desactiva int8 (diagnóstico) |

## Catálogo y modelos

* `xt_catalog_refresh(h, "{\"probe\":true}", &tarea)`: descarga los índices de Firefox (Mozilla Remote Settings `translations-models-v2`; se elige por par y arquitectura la versión completa más alta y se descartan los modelos exclusivos de Android), OPUS-MT (Tatoeba-Challenge `released-models.txt`) y Argos (`argospm-index/index.json`). Las entradas de Firefox llevan `files` con URL, tamaño y SHA-256 comprimido y descomprimido de cada archivo. Con `probe`, lee el directorio central de cada ZIP de Argos con una petición `Range` para conocer el tamaño y el tokenizador sin descargarlo. Si falla, se conserva el catálogo anterior.
* `xt_catalog_list(h, filtro, &json)`: filtro `{"provider","src","tgt","installed","compatible"}`. Cada entrada: `id, provider, family, engine, src, tgt, src_name, tgt_name, version, variant, url, license, tokenizer, compatibility (compatible|incompatible|desconocida), reason, size, sha256, chrf, bleu, installed, downloading`.
* `xt_language_list`, `xt_pair_list`, `xt_model_info`, `xt_installed_list` (incluye `disk_free`, `total_size`), `xt_list_engines`, `xt_list_variants`.
* `xt_download(h, "[\"id1\",\"id2\"]", &grupo)`: una tarea por modelo dentro de un grupo. `xt_task_cancel(h, grupo)` cancela todas.
* `xt_install(h, id, archivo, &tarea)`: instala sin red un archivo ya descargado del proveedor.
* `xt_export_package` / `xt_import_package`: paquetes `.xtmodel` (ZIP con `xtpackage.json` y `model/…` con sumas SHA-256 verificadas al importar).
* `xt_remove(h, "[ids]", &json)`: resultado por modelo (`ok`, `freed`, `error`). Los trabajos en curso conservan su referencia al modelo hasta terminar.
* `xt_verify`: recalcula las sumas SHA-256 del manifiesto.

Instalación Firefox: cada archivo se descarga, se verifica con el SHA-256 publicado por Mozilla, se descomprime con zstd (con límite de tamaño) y se vuelve a verificar descomprimido; el manifiesto usa `engine: marian`, `model_file`, `shortlist` y `tokenizer`.

Instalación OPUS-MT y Argos: descarga a `.part` con reanudación (`Range` + `If-Range` con ETag) → SHA-256 de la descarga → extracción segura (sin rutas absolutas, `..`, enlaces ni ejecutables; nunca los `.pt` de Stanza) → preparación (Argos: copia; OPUS-MT: conversión nativa Marian→CTranslate2 int8) → inventario con SHA-256 por archivo → **prueba de carga y traducción en una instancia temporal del motor** → activación atómica con conservación de la versión anterior hasta el final y recuperación tras un cierre abrupto.

## Tareas

* `xt_task_pause(h, id_o_grupo)`: detiene una descarga conservando lo descargado (estado `paused`, `XT_JOB_PAUSED = 5`).
* `xt_task_resume(h, id, &nueva)`: reanuda una descarga pausada, cancelada o con error desde el archivo `.part` (`Range` + `If-Range` con ETag); en Firefox omite los archivos ya completos y verificados. Devuelve la nueva tarea.
* `xt_task_clear_filter(h, "done" | "failed" | "paused" | "all")`: limpia el historial de forma selectiva.
* Cada tarea indica `pausable` y `resumable` para que el cliente active solo las acciones válidas.

`xt_task_list`, `xt_task_status`: `{id, group, kind, target, state (queued|running|done|cancelled|failed), stage (en_cola|descargando|verificando|extrayendo|convirtiendo|probando|activando|terminado|error|cancelado), message, bytes, total, speed (B/s), fraction, eta_s, error_code, error, elapsed_ms, data}`. Cada tarea alcanza un único estado terminal. `xt_task_clear` olvida las terminadas.

## Detección

`xt_detect(h, texto, lon, opciones, &json)` con opciones `{"hint","candidates","min_letters","threshold"}`. Devuelve `{lang, confidence, reason, script, alternatives:[{lang,p}]}`. Orden de decisión: escritura Unicode exclusiva (`escritura`), fastText si está instalado (`fasttext`; si duda en textos cortos de escritura latina se combina con el detector de palabras: `fasttext+palabras`), detector integrado de palabras y caracteres (`palabras`), pista del cliente (`pista`). Sin indicios: `lang` vacío (`indeterminado`, `sin_letras`).

`xt_detect_segments`: tramos con desplazamientos en bytes UTF-8 (`start`, `end`); `offsets_a_indices()` del cliente Python los convierte a índices de cadena.

## Traducción

* `src`: `"auto"`, un idioma, o una lista priorizada `"auto:en,fr"` (candidatos de la detección).
* Banderas: `XT_TF_KEEP_TARGET` (conserva lo que ya está en destino), `XT_TF_MIXED` (detección por tramo), `XT_TF_NO_CACHE`, `XT_TF_NO_PIVOT`, `XT_TF_NO_SEGMENT`. `XT_TF_DEFAULTS = KEEP_TARGET | MIXED`.
* `xt_translate(h, texto, lon, src, tgt, banderas, &texto_out, &info_json)`: síncrona.
* `xt_translate_with_model`: fija el modelo, sin sustituciones.
* `xt_translate_async(h, textos, lons, n, src, tgt, banderas, prioridad, grupo, &trabajo)`: copia las entradas antes de volver. Prioridades: `XT_PRIO_HIGH` (la más reciente primero), `XT_PRIO_NORMAL` (orden estricto), `XT_PRIO_LOW`.
* `xt_poll` (sin bloquear), `xt_wait` (con plazo), `xt_job_result`, `xt_cancel`, `xt_cancel_group`, `xt_release_job` (obligatorio).

Resultado: `{"items":[{"text","status":"ok|partial|kept","detected":{...},"segments":[{"start","end","src","route","status","reason","cached"}],"warnings":[{"code","lang","message"}],"ms"}],"ms","queue_ms"}`. Un tramo sin modelo se conserva y genera un aviso con `code = 3` (sin interrumpir el resto). Los marcadores protegidos (URL, correos, rutas) deben volver intactos; si el modelo los altera, se reintenta traduciendo solo el texto entre ellos.

Rutas: `xt_resolve_route` da `{languages, direct, cost, stages:[{model,family,engine,src,tgt,variant,version}], potential_loss}`. Prioridad: preferido del usuario → coincidencia exacta de código → preferencia de familia → variante base (más rápida) → chrF. Sin ruta directa: pivote de dos etapas (primero el idioma pivote configurado), sin ciclos.

## Glosario y caché

`xt_glossary_set(h, "[{\"src\":\"en\",\"tgt\":\"es\",\"from\":\"Home\",\"to\":\"Inicio\",\"mode\":\"exact\",\"case\":false}]")`. Modos: `exact` (el tramo completo coincide: se sustituye sin traducir), `output` (corrección de palabras completas en la salida) y `term` (ver más abajo). `xt_glossary_import` admite JSON o texto tabulado (`origen<TAB>destino<TAB>original<TAB>traducción`). Cambiar el glosario vacía la caché. La clave de la caché incluye los identificadores (con versión) de los modelos de la ruta, así que cambiar de modelo nunca reutiliza traducciones de otra variante.

Modo `term` (versión 1.1): el término `from` se protege dentro de cualquier frase (palabra completa; `case` decide si distingue mayúsculas) y se escribe como `to` en la traducción, sin estropear el resto de la frase.

Caché persistente: `xt_cache_save(h, ruta, &n)` guarda la caché en un JSON (`{"schema":1,"entries":[[clave,valor]...]}`, escritura atómica) y `xt_cache_load(h, ruta, &n)` la recupera; `n` es el número de entradas. Las entradas se guardan con los marcadores de programación ya apartados.

## Modelos en memoria y alternativas (versión 1.1)

* `xt_unload_idle(h, segundos, &n)`: descarga de la memoria los modelos que no se han usado en los últimos `segundos` (0 los descarga todos); `n` es cuántos se liberaron. Se vuelven a cargar solos al pedir una traducción.
* `xt_translate_alternatives(h, texto, len, src, tgt, n, &json)`: hasta `n` (1 a 8) traducciones de un texto corto (máximo 2000 bytes), la más probable primero: `{"src":"en","tgt":"es","alternatives":[{"text":"...","score":-0.12}, ...]}`. Con CTranslate2 son hipótesis de la búsqueda en haz; con Marian (Firefox), variantes con otro primer token, filtradas por puntuación. Con origen `auto` se detecta el idioma; con ruta pivote se encadenan las etapas.
* Puntuación (`score`): media del logaritmo de la probabilidad por token; cuanto más cerca de 0, más segura. Aparece también en los resultados de traducción, por tramo (`segments[].score`) y por texto (`items[].score`, la peor de sus tramos).
* `xt_list_engines` incluye `cpu`: `avx2`, `avx512f`, `avx512_vnni`, `avx_vnni` e `int8_acelerado`.

## Modelos multilingües

El manifiesto de un modelo puede llevar `multilingual` (`nllb`, `m2m100` o `marian` para los OPUS-MT de grupo), `src_langs` y `tgt_langs` (cuando `src` o `tgt` es `*`) y `lang_tokens` (código canónico → token del modelo). NLLB y M2M-100 reciben el token del idioma de origen y `target_prefix` con el de destino; los OPUS-MT de grupo, `>>xxx<<` al principio. La resolución de rutas prefiere un modelo bilingüe; si no lo hay, un multilingüe directo antes que un pivote.

## Añadir un proveedor o motor sin cambiar los clientes

1. `src/catalogo.cpp`: función de descubrimiento que devuelve `EntradaCatalogo` (id estable `proveedor:...`, URL HTTPS de un dominio de la lista de `src/red.cpp`).
2. `src/instancia.cpp`: función `preparar_<proveedor>` que deja en la carpeta temporal los archivos del modelo y rellena el manifiesto (`engine`, `tokenizer`, `ct2_dir`, `preprocess`...).
3. Si es un motor nuevo: clase en `src/motor.cpp` con la misma interfaz que `ModeloCargado` y selección por `manifest.engine`.
Los clientes (Python, NVDA) no cambian: ven entradas nuevas en el catálogo y rutas nuevas.
