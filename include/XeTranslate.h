/*
 * XeTranslate.h - API C estable del núcleo de traducción offline XeTranslate.
 *
 * Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>.
 * Licencia: GNU GPL versión 2 o posterior (GPL-2.0-or-later). Ver COPYING.txt.
 *
 * Convenciones (ABI versión 1):
 *   - Convención de llamada cdecl, nombres sin decorar (extern "C"), solo x64.
 *   - Todos los textos son UTF-8. Las longitudes se expresan en bytes.
 *     Un parámetro de longitud negativa indica texto terminado en cero.
 *   - Las rutas se pasan en UTF-8 y se convierten internamente a UTF-16.
 *   - Todo búfer devuelto por la DLL (char** salida) se reserva dentro de la DLL
 *     y DEBE liberarse con xt_free_buffer(). Nunca con free() del cliente.
 *   - Los metadatos estructurados se devuelven como JSON UTF-8 con el campo
 *     "schema" indicando la versión del esquema.
 *   - Ninguna función lanza excepciones C++ a través de la frontera.
 *   - Cada función devuelve un xt_status. Tras un error, xt_last_error()
 *     devuelve un JSON con el código, la operación y el mensaje del hilo actual.
 *
 * Seguridad entre hilos:
 *   Todas las funciones que reciben un xt_handle son seguras desde varios hilos
 *   simultáneamente, salvo xt_destroy(), que debe llamarse una sola vez cuando
 *   ningún otro hilo use el identificador. La DLL nunca llama al cliente desde
 *   sus hilos internos: el progreso y los resultados se consultan (poll).
 *
 * Red:
 *   Solo las operaciones de mantenimiento explícitas (catálogo, descargas)
 *   usan la red, y solo si la configuración "network_enabled" es verdadera.
 *   Crear, detectar, traducir y resolver rutas no generan tráfico de red.
 *   El texto del usuario nunca se envía a ningún servidor.
 */
#ifndef XETRANSLATE_H
#define XETRANSLATE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#if defined(XT_BUILDING_DLL)
#define XT_API __declspec(dllexport)
#else
#define XT_API __declspec(dllimport)
#endif
#define XT_CALL __cdecl

#define XT_ABI_VERSION 1u

/* ------------------------------------------------------------ estados */
typedef int32_t xt_status;
#define XT_OK                    0
#define XT_E_INVALID_ARG         1   /* argumento nulo, mal formado o fuera de rango */
#define XT_E_UNKNOWN_LANG        2   /* código de idioma desconocido */
#define XT_E_NO_PAIR             3   /* no existe ninguna ruta para el par */
#define XT_E_MODEL_MISSING       4   /* el modelo no está instalado */
#define XT_E_CORRUPT             5   /* archivo dañado o formato no válido */
#define XT_E_CPU                 6   /* CPU incompatible */
#define XT_E_NOMEM               7   /* memoria insuficiente */
#define XT_E_CANCELLED           8   /* operación cancelada */
#define XT_E_NETWORK_DISABLED    9   /* la red está deshabilitada por configuración */
#define XT_E_NETWORK            10   /* error de red o del servidor */
#define XT_E_IO                 11   /* error de disco o de sistema de archivos */
#define XT_E_BUSY               12   /* recurso ocupado; reintentar más tarde */
#define XT_E_NOT_FOUND          13   /* identificador inexistente */
#define XT_E_TIMEOUT            14   /* se agotó el tiempo de espera */
#define XT_E_SHUTDOWN           15   /* la instancia se está cerrando */
#define XT_E_INCOMPATIBLE       16   /* modelo o paquete no compatible con el motor */
#define XT_E_DISK_FULL          17   /* espacio en disco insuficiente */
#define XT_E_ABI                18   /* versión de estructura o ABI no compatible */
#define XT_E_INTERNAL           99   /* error interno inesperado */

/* ------------------------------------------------------- estados de trabajo */
#define XT_JOB_QUEUED     0
#define XT_JOB_RUNNING    1
#define XT_JOB_DONE       2   /* terminal */
#define XT_JOB_CANCELLED  3   /* terminal */
#define XT_JOB_FAILED     4   /* terminal */
#define XT_JOB_PAUSED     5   /* solo tareas de descarga: detenida, reanudable con xt_task_resume */

/* ------------------------------------------------- banderas de traducción */
#define XT_TF_NONE            0u
#define XT_TF_NO_CACHE        1u   /* no leer ni escribir la caché de traducciones */
#define XT_TF_KEEP_TARGET     2u   /* conservar tramos que ya están en el idioma destino */
#define XT_TF_MIXED           4u   /* detectar el idioma por tramo (textos mixtos) */
#define XT_TF_NO_PIVOT        8u   /* prohibir rutas de dos etapas */
#define XT_TF_NO_SEGMENT     16u   /* traducir el texto entero sin segmentar en frases */
#define XT_TF_PARTIAL        32u   /* trabajo asíncrono: permite leer con xt_job_partial lo ya traducido */
#define XT_TF_DEFAULTS       (XT_TF_KEEP_TARGET | XT_TF_MIXED)

/* --------------------------------------------------------- prioridades */
#define XT_PRIO_HIGH    0   /* navegación y foco: lo más reciente primero */
#define XT_PRIO_NORMAL  1   /* lectura continua: orden estricto */
#define XT_PRIO_LOW     2   /* tareas de fondo */

/* -------------------------------------------------------- tipos opacos */
typedef struct xt_instance xt_instance;
typedef xt_instance* xt_handle;

/* Opciones de creación. Inicializar con memset a cero y fijar struct_size. */
typedef struct xt_create_options {
	uint32_t struct_size;      /* sizeof(xt_create_options) */
	uint32_t abi_version;      /* XT_ABI_VERSION */
	const char* data_dir;      /* carpeta escribible de datos (UTF-8); obligatoria */
	const char* config_json;   /* configuración inicial opcional (JSON) o NULL */
	uint32_t flags;            /* reservado, 0 */
	uint32_t reserved;
} xt_create_options;

/* ----------------------------------------------------------- general */
XT_API uint32_t XT_CALL xt_abi_version(void);
/* Cadena estática de versión; no se libera. */
XT_API const char* XT_CALL xt_version_string(void);
XT_API xt_status XT_CALL xt_create(const xt_create_options* options, xt_handle* out_handle);
/* Primera fase del apagado: deja de aceptar trabajo y cancela lo pendiente.
   No bloquea. *out_idle = 1 cuando ya no queda ningún hilo trabajando. */
XT_API xt_status XT_CALL xt_shutdown(xt_handle h, int32_t* out_idle);
/* Segunda fase: espera a los hilos internos y libera la instancia. */
XT_API xt_status XT_CALL xt_destroy(xt_handle h);
XT_API xt_status XT_CALL xt_capabilities(xt_handle h, char** out_json);
XT_API xt_status XT_CALL xt_configure(xt_handle h, const char* config_json);
XT_API xt_status XT_CALL xt_get_config(xt_handle h, char** out_json);
/* Último error del hilo llamante como JSON {"code","op","message"}. */
XT_API xt_status XT_CALL xt_last_error(char** out_json);
XT_API void XT_CALL xt_free_buffer(void* buffer);
XT_API xt_status XT_CALL xt_stats(xt_handle h, char** out_json);

/* ---------------------------------------------- catálogo y modelos */
/* Actualiza el catálogo desde los proveedores (requiere red). Asíncrono:
   devuelve el identificador de tarea para consultar con xt_task_status. */
XT_API xt_status XT_CALL xt_catalog_refresh(xt_handle h, const char* options_json, int64_t* out_task);
/* Lista el catálogo local (última copia válida). filter_json opcional:
   {"provider":"opusmt","src":"en","tgt":"es","installed":true,"compatible":true}
   Documentación completa de todas las funciones y formatos JSON: docs/API.md. */
XT_API xt_status XT_CALL xt_catalog_list(xt_handle h, const char* filter_json, char** out_json);
XT_API xt_status XT_CALL xt_language_list(xt_handle h, char** out_json);
XT_API xt_status XT_CALL xt_pair_list(xt_handle h, char** out_json);
XT_API xt_status XT_CALL xt_model_info(xt_handle h, const char* model_id, char** out_json);
XT_API xt_status XT_CALL xt_installed_list(xt_handle h, char** out_json);
XT_API xt_status XT_CALL xt_list_engines(xt_handle h, char** out_json);
XT_API xt_status XT_CALL xt_list_variants(xt_handle h, const char* src, const char* tgt, char** out_json);

/* Descarga e instala uno o varios modelos (JSON: ["id1","id2"]).
   Crea una tarea por modelo dentro de un mismo grupo. Omite los repetidos y los que ya se están descargando;
   si alguno no está en el catálogo o no es compatible, devuelve error y no descarga ninguno. */
XT_API xt_status XT_CALL xt_download(xt_handle h, const char* model_ids_json, int64_t* out_group);
/* Instala desde un archivo local ya descargado del proveedor (sin red). */
XT_API xt_status XT_CALL xt_install(xt_handle h, const char* model_id, const char* file_path, int64_t* out_task);
/* Importa/exporta un paquete completo .xtmodel para equipos sin Internet. */
XT_API xt_status XT_CALL xt_import_package(xt_handle h, const char* file_path, int64_t* out_task);
XT_API xt_status XT_CALL xt_export_package(xt_handle h, const char* model_id, const char* file_path, int64_t* out_task);
/* Elimina modelos instalados (JSON: ["id1","id2"]). Resultado por modelo: el fallo de uno (sin instalar, con una tarea
   en curso o con archivos en uso) no afecta a los demás. */
XT_API xt_status XT_CALL xt_remove(xt_handle h, const char* model_ids_json, char** out_json);
/* Comprueba sumas e integridad de un modelo instalado. */
XT_API xt_status XT_CALL xt_verify(xt_handle h, const char* model_id, char** out_json);

/* ------------------------------------------------------------ tareas */
XT_API xt_status XT_CALL xt_task_list(xt_handle h, char** out_json);
XT_API xt_status XT_CALL xt_task_status(xt_handle h, int64_t task_id, char** out_json);
/* Cancela una tarea o, si el identificador es de grupo, todas las del grupo. */
XT_API xt_status XT_CALL xt_task_cancel(xt_handle h, int64_t task_or_group_id);
/* Olvida las tareas terminadas. */
XT_API xt_status XT_CALL xt_task_clear(xt_handle h);
/* Olvida tareas terminadas según filtro: "done", "failed" (fallidas y canceladas), "paused" o "all". */
XT_API xt_status XT_CALL xt_task_clear_filter(xt_handle h, const char* filter);
/* Pausa una descarga (o un grupo): se detiene conservando lo descargado. */
XT_API xt_status XT_CALL xt_task_pause(xt_handle h, int64_t task_or_group_id);
/* Reanuda una descarga pausada, fallida o cancelada continuando donde quedó (Range + ETag).
   Devuelve el identificador de la nueva tarea; XT_E_BUSY si el modelo ya se está descargando en otra. */
XT_API xt_status XT_CALL xt_task_resume(xt_handle h, int64_t task_id, int64_t* out_task);

/* --------------------------------------------------------- detección */
/* options_json opcional: {"hint":"en","candidates":["en","es"],"min_letters":2,"threshold":0.45} */
XT_API xt_status XT_CALL xt_detect(xt_handle h, const char* text, int32_t text_len, const char* options_json, char** out_json);
XT_API xt_status XT_CALL xt_detect_segments(xt_handle h, const char* text, int32_t text_len, const char* options_json, char** out_json);

/* ---------------------------------------------------------- traducción */
XT_API xt_status XT_CALL xt_resolve_route(xt_handle h, const char* src, const char* tgt, char** out_json);
/* Carga en memoria la ruta src->tgt (calentamiento). No usa red. */
XT_API xt_status XT_CALL xt_load(xt_handle h, const char* src, const char* tgt);
XT_API xt_status XT_CALL xt_unload(xt_handle h, const char* model_id_or_null);
XT_API xt_status XT_CALL xt_set_preferred_model(xt_handle h, const char* src, const char* tgt, const char* model_id_or_null);
XT_API xt_status XT_CALL xt_get_active_model(xt_handle h, const char* src, const char* tgt, char** out_json);

/* Traducción síncrona (camino rápido). src admite "auto". Devuelve el texto
   traducido en *out_text (liberar con xt_free_buffer). out_info_json opcional. */
XT_API xt_status XT_CALL xt_translate(xt_handle h, const char* text, int32_t text_len,
	const char* src, const char* tgt, uint32_t flags, char** out_text, char** out_info_json);
/* Igual que xt_translate pero fijando el modelo (sin sustituciones). Con un modelo
   multilingüe (NLLB-200, SMaLL-100, M2M-100 u OPUS-MT de grupo) el par se añade al
   identificador (desde la 1.1.3): "small100:330M@int8|en>es". */
XT_API xt_status XT_CALL xt_translate_with_model(xt_handle h, const char* model_id, const char* text,
	int32_t text_len, uint32_t flags, char** out_text, char** out_info_json);

/* Traducción asíncrona de varios textos. Las entradas se copian antes de volver.
   group: etiqueta del cliente para cancelar en bloque. */
XT_API xt_status XT_CALL xt_translate_async(xt_handle h, const char* const* texts, const int32_t* text_lens,
	int32_t count, const char* src, const char* tgt, uint32_t flags, int32_t priority, int64_t group,
	int64_t* out_job);
/* Consulta sin bloquear. *out_state recibe XT_JOB_*. */
XT_API xt_status XT_CALL xt_poll(xt_handle h, int64_t job, int32_t* out_state);
/* Espera hasta timeout_ms (0 = no esperar). */
XT_API xt_status XT_CALL xt_wait(xt_handle h, int64_t job, uint32_t timeout_ms, int32_t* out_state);
/* Resultado JSON de un trabajo terminado. */
XT_API xt_status XT_CALL xt_job_result(xt_handle h, int64_t job, char** out_json);
/* Lo ya traducido de un trabajo con XT_TF_PARTIAL, terminado o no: {"complete":n,"texts":[...]}. Los n primeros textos
   están completos; el siguiente, si está, es el principio exacto de su traducción final. */
XT_API xt_status XT_CALL xt_job_partial(xt_handle h, int64_t job, char** out_json);
XT_API xt_status XT_CALL xt_cancel(xt_handle h, int64_t job);
XT_API xt_status XT_CALL xt_cancel_group(xt_handle h, int64_t group);
/* Libera el trabajo. Obligatorio tras recoger el resultado o al abandonarlo. */
XT_API xt_status XT_CALL xt_release_job(xt_handle h, int64_t job);

/* ------------------------------------------------- glosario y caché */
/* JSON: [{"src":"en","tgt":"es","from":"Home","to":"Inicio","mode":"exact","whole":true,"case":false}]
   mode: "exact" (tramo completo), "output" (corrige la salida) o "term" (protege el término dentro de la frase). */
XT_API xt_status XT_CALL xt_glossary_set(xt_handle h, const char* entries_json);
XT_API xt_status XT_CALL xt_glossary_import(xt_handle h, const char* file_path, int32_t* out_count);
XT_API xt_status XT_CALL xt_glossary_remove(xt_handle h, const char* src, const char* tgt, const char* from_text);
XT_API xt_status XT_CALL xt_cache_clear(xt_handle h);
/* Guarda la caché de traducciones en un archivo (escritura atómica) y la vuelve a cargar. */
XT_API xt_status XT_CALL xt_cache_save(xt_handle h, const char* file_path, int32_t* out_count);
XT_API xt_status XT_CALL xt_cache_load(xt_handle h, const char* file_path, int32_t* out_count);

/* ------------------------------------------------- modelos en memoria y alternativas */
/* Descarga de memoria los modelos sin usar desde hace más de idle_seconds. */
XT_API xt_status XT_CALL xt_unload_idle(xt_handle h, uint32_t idle_seconds, int32_t* out_count);
/* Hasta n (1-8) traducciones alternativas de un texto corto:
   {"src":"en","tgt":"es","alternatives":[{"text":"...","score":-0.12}, ...]}.
   score es la log-probabilidad media por token: cuanto más cerca de 0, más segura. */
XT_API xt_status XT_CALL xt_translate_alternatives(xt_handle h, const char* text, int32_t text_len, const char* src,
	const char* tgt, int32_t n, char** out_json);

#ifdef __cplusplus
}
#endif

#endif /* XETRANSLATE_H */
