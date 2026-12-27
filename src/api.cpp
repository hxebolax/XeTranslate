// api.cpp - Funciones exportadas con ABI C. Ninguna excepción cruza esta frontera.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include <windows.h>

#include <cstdlib>
#include <cstring>
#include <new>
#include <string>

#include <nlohmann/json.hpp>

#include "XeTranslate.h"
#include "idiomas.h"
#include "instancia.h"
#include "util.h"

using namespace xt;

struct xt_instance {
	Instancia* impl = nullptr;
	uint32_t firma = 0x58544C31;  // "XTL1": detecta identificadores no válidos o ya destruidos
};

namespace {

struct UltimoError {
	xt_status codigo = XT_OK;
	std::string operacion;
	std::string mensaje;
};

thread_local UltimoError g_error;

xt_status fallar(const char* op, xt_status codigo, const std::string& mensaje) {
	g_error.codigo = codigo;
	g_error.operacion = op;
	g_error.mensaje = mensaje;
	return codigo;
}

/// Ejecuta f capturando cualquier excepción y convirtiéndola en un código de estado.
template <typename F>
xt_status proteger(const char* op, F&& f) {
	try {
		f();
		g_error.codigo = XT_OK;
		return XT_OK;
	} catch (const Error& e) {
		return fallar(op, e.codigo(), e.what());
	} catch (const nlohmann::json::exception& e) {
		return fallar(op, XT_E_INVALID_ARG, std::string("JSON no válido: ") + e.what());
	} catch (const std::bad_alloc&) {
		return fallar(op, XT_E_NOMEM, "Memoria insuficiente.");
	} catch (const std::filesystem::filesystem_error& e) {
		return fallar(op, XT_E_IO, e.what());
	} catch (const std::exception& e) {
		return fallar(op, XT_E_INTERNAL, e.what());
	} catch (...) {
		return fallar(op, XT_E_INTERNAL, "Error desconocido.");
	}
}

Instancia& inst(xt_handle h) {
	if (!h || h->firma != 0x58544C31 || !h->impl) {
		throw Error(XT_E_INVALID_ARG, "Identificador de instancia no válido.");
	}
	return *h->impl;
}

std::string texto_de(const char* t, int32_t lon) {
	if (!t) {
		if (lon == 0) {
			return {};
		}
		throw Error(XT_E_INVALID_ARG, "Texto nulo.");
	}
	if (lon < 0) {
		return std::string(t);
	}
	return std::string(t, static_cast<size_t>(lon));
}

std::string cadena(const char* s) {
	return s ? std::string(s) : std::string();
}

void salida(char** out, const std::string& s) {
	if (!out) {
		throw Error(XT_E_INVALID_ARG, "Puntero de salida nulo.");
	}
	*out = nullptr;
	*out = duplicar_bufer(s);
}

void salida_json(char** out, const nlohmann::json& j) {
	salida(out, j.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace));
}

std::vector<std::string> lista_ids(const char* json) {
	auto j = nlohmann::json::parse(cadena(json));
	if (!j.is_array()) {
		throw Error(XT_E_INVALID_ARG, "Se esperaba una lista JSON de identificadores.");
	}
	std::vector<std::string> v;
	for (const auto& x : j) {
		if (!x.is_string()) {
			throw Error(XT_E_INVALID_ARG, "Los identificadores deben ser cadenas.");
		}
		v.push_back(x.get<std::string>());
	}
	return v;
}

} // namespace

extern "C" {

XT_API uint32_t XT_CALL xt_abi_version(void) {
	return XT_ABI_VERSION;
}

XT_API const char* XT_CALL xt_version_string(void) {
	return "XeTranslate " XT_VERSION_STRING " (CTranslate2 4.9.4 + oneDNN 3.7.3, SentencePiece 0.2.1, fastText) x64";
}

XT_API xt_status XT_CALL xt_create(const xt_create_options* o, xt_handle* out) {
	return proteger("xt_create", [&] {
		if (!out) {
			throw Error(XT_E_INVALID_ARG, "Puntero de salida nulo.");
		}
		*out = nullptr;
		if (!o || o->struct_size < sizeof(xt_create_options)) {
			throw Error(XT_E_ABI, "Estructura xt_create_options no válida (struct_size).");
		}
		if (o->abi_version != XT_ABI_VERSION) {
			throw Error(XT_E_ABI, "Versión de ABI no compatible: se esperaba " + std::to_string(XT_ABI_VERSION) + ".");
		}
		if (!o->data_dir || !*o->data_dir) {
			throw Error(XT_E_INVALID_ARG, "Falta data_dir.");
		}
		const fs::path datos = ruta(o->data_dir);
		if (!datos.is_absolute()) {
			throw Error(XT_E_INVALID_ARG, "data_dir debe ser una ruta absoluta.");
		}
		auto* h = new xt_instance();
		try {
			h->impl = new Instancia(datos, cadena(o->config_json));
		} catch (...) {
			delete h;
			throw;
		}
		*out = h;
	});
}

XT_API xt_status XT_CALL xt_shutdown(xt_handle h, int32_t* out_idle) {
	return proteger("xt_shutdown", [&] {
		const bool inactiva = inst(h).apagar();
		if (out_idle) {
			*out_idle = inactiva ? 1 : 0;
		}
	});
}

XT_API xt_status XT_CALL xt_destroy(xt_handle h) {
	return proteger("xt_destroy", [&] {
		Instancia& i = inst(h);
		i.apagar();
		i.esperar_apagado();
		h->firma = 0;
		delete h->impl;
		h->impl = nullptr;
		delete h;
	});
}

XT_API xt_status XT_CALL xt_capabilities(xt_handle h, char** out) {
	return proteger("xt_capabilities", [&] { salida_json(out, inst(h).capacidades()); });
}

XT_API xt_status XT_CALL xt_configure(xt_handle h, const char* json) {
	return proteger("xt_configure", [&] { inst(h).configurar(cadena(json)); });
}

XT_API xt_status XT_CALL xt_get_config(xt_handle h, char** out) {
	return proteger("xt_get_config", [&] { salida_json(out, inst(h).config_json()); });
}

XT_API xt_status XT_CALL xt_last_error(char** out) {
	if (!out) {
		return XT_E_INVALID_ARG;
	}
	try {
		nlohmann::json j = {{"schema", 1}, {"code", g_error.codigo}, {"op", g_error.operacion}, {"message", g_error.mensaje}};
		*out = duplicar_bufer(j.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace));
		return XT_OK;
	} catch (...) {
		*out = nullptr;
		return XT_E_NOMEM;
	}
}

XT_API void XT_CALL xt_free_buffer(void* p) {
	std::free(p);
}

XT_API xt_status XT_CALL xt_stats(xt_handle h, char** out) {
	return proteger("xt_stats", [&] { salida_json(out, inst(h).estadisticas()); });
}

// ------------------------------------------------------------ catálogo

XT_API xt_status XT_CALL xt_catalog_refresh(xt_handle h, const char* opciones, int64_t* out_task) {
	return proteger("xt_catalog_refresh", [&] {
		const int64_t id = inst(h).actualizar_catalogo(cadena(opciones));
		if (out_task) {
			*out_task = id;
		}
	});
}

XT_API xt_status XT_CALL xt_catalog_list(xt_handle h, const char* filtro, char** out) {
	return proteger("xt_catalog_list", [&] { salida_json(out, inst(h).listar_catalogo(cadena(filtro))); });
}

XT_API xt_status XT_CALL xt_language_list(xt_handle h, char** out) {
	return proteger("xt_language_list", [&] { salida_json(out, inst(h).listar_idiomas()); });
}

XT_API xt_status XT_CALL xt_pair_list(xt_handle h, char** out) {
	return proteger("xt_pair_list", [&] { salida_json(out, inst(h).listar_pares()); });
}

XT_API xt_status XT_CALL xt_model_info(xt_handle h, const char* id, char** out) {
	return proteger("xt_model_info", [&] { salida_json(out, inst(h).info_modelo(cadena(id))); });
}

XT_API xt_status XT_CALL xt_installed_list(xt_handle h, char** out) {
	return proteger("xt_installed_list", [&] { salida_json(out, inst(h).listar_instalados()); });
}

XT_API xt_status XT_CALL xt_list_engines(xt_handle h, char** out) {
	return proteger("xt_list_engines", [&] { salida_json(out, inst(h).listar_motores()); });
}

XT_API xt_status XT_CALL xt_list_variants(xt_handle h, const char* src, const char* tgt, char** out) {
	return proteger("xt_list_variants", [&] { salida_json(out, inst(h).listar_variantes(cadena(src), cadena(tgt))); });
}

XT_API xt_status XT_CALL xt_download(xt_handle h, const char* ids, int64_t* out_group) {
	return proteger("xt_download", [&] {
		const int64_t g = inst(h).descargar(lista_ids(ids));
		if (out_group) {
			*out_group = g;
		}
	});
}

XT_API xt_status XT_CALL xt_install(xt_handle h, const char* id, const char* archivo, int64_t* out_task) {
	return proteger("xt_install", [&] {
		if (!archivo) {
			throw Error(XT_E_INVALID_ARG, "Falta la ruta del archivo.");
		}
		const int64_t t = inst(h).instalar_archivo(cadena(id), ruta(archivo));
		if (out_task) {
			*out_task = t;
		}
	});
}

XT_API xt_status XT_CALL xt_import_package(xt_handle h, const char* archivo, int64_t* out_task) {
	return proteger("xt_import_package", [&] {
		if (!archivo) {
			throw Error(XT_E_INVALID_ARG, "Falta la ruta del archivo.");
		}
		const int64_t t = inst(h).importar(ruta(archivo));
		if (out_task) {
			*out_task = t;
		}
	});
}

XT_API xt_status XT_CALL xt_export_package(xt_handle h, const char* id, const char* archivo, int64_t* out_task) {
	return proteger("xt_export_package", [&] {
		if (!archivo) {
			throw Error(XT_E_INVALID_ARG, "Falta la ruta del archivo.");
		}
		const int64_t t = inst(h).exportar(cadena(id), ruta(archivo));
		if (out_task) {
			*out_task = t;
		}
	});
}

XT_API xt_status XT_CALL xt_remove(xt_handle h, const char* ids, char** out) {
	return proteger("xt_remove", [&] {
		auto r = inst(h).eliminar(lista_ids(ids));
		if (out) {
			salida_json(out, r);
		}
	});
}

XT_API xt_status XT_CALL xt_verify(xt_handle h, const char* id, char** out) {
	return proteger("xt_verify", [&] { salida_json(out, inst(h).verificar(cadena(id))); });
}

// ------------------------------------------------------------ tareas

XT_API xt_status XT_CALL xt_task_list(xt_handle h, char** out) {
	return proteger("xt_task_list", [&] { salida_json(out, inst(h).tareas().listar()); });
}

XT_API xt_status XT_CALL xt_task_status(xt_handle h, int64_t id, char** out) {
	return proteger("xt_task_status", [&] {
		nlohmann::json j;
		if (!inst(h).tareas().estado(id, j)) {
			throw Error(XT_E_NOT_FOUND, "Tarea desconocida.");
		}
		salida_json(out, j);
	});
}

XT_API xt_status XT_CALL xt_task_cancel(xt_handle h, int64_t id) {
	return proteger("xt_task_cancel", [&] {
		if (inst(h).tareas().cancelar(id) == 0) {
			throw Error(XT_E_NOT_FOUND, "No hay tareas activas con ese identificador.");
		}
	});
}

XT_API xt_status XT_CALL xt_task_clear(xt_handle h) {
	return proteger("xt_task_clear", [&] { inst(h).tareas().limpiar_terminadas(); });
}

XT_API xt_status XT_CALL xt_task_clear_filter(xt_handle h, const char* filtro) {
	return proteger("xt_task_clear_filter", [&] {
		const std::string f = cadena(filtro);
		if (f != "done" && f != "failed" && f != "paused" && f != "all") {
			throw Error(XT_E_INVALID_ARG, "Filtro no válido: use done, failed, paused o all.");
		}
		inst(h).tareas().limpiar(f);
	});
}

XT_API xt_status XT_CALL xt_task_pause(xt_handle h, int64_t id) {
	return proteger("xt_task_pause", [&] {
		if (inst(h).tareas().pausar(id) == 0) {
			throw Error(XT_E_NOT_FOUND, "No hay descargas activas con ese identificador.");
		}
	});
}

XT_API xt_status XT_CALL xt_task_resume(xt_handle h, int64_t id, int64_t* out_task) {
	return proteger("xt_task_resume", [&] {
		const int64_t t = inst(h).reanudar(id);
		if (out_task) {
			*out_task = t;
		}
	});
}

// ------------------------------------------------------------ detección

XT_API xt_status XT_CALL xt_detect(xt_handle h, const char* texto, int32_t lon, const char* opciones, char** out) {
	return proteger("xt_detect", [&] {
		const std::string t = sanear_utf8(texto_de(texto, lon));
		auto r = inst(h).detectar(t, OpcionesDeteccion::desde_json(cadena(opciones)));
		salida_json(out, r.a_json());
	});
}

XT_API xt_status XT_CALL xt_detect_segments(xt_handle h, const char* texto, int32_t lon, const char* opciones, char** out) {
	return proteger("xt_detect_segments", [&] {
		const std::string t = sanear_utf8(texto_de(texto, lon));
		salida_json(out, inst(h).detectar_tramos(t, OpcionesDeteccion::desde_json(cadena(opciones))));
	});
}

// ------------------------------------------------------------ traducción

XT_API xt_status XT_CALL xt_resolve_route(xt_handle h, const char* src, const char* tgt, char** out) {
	return proteger("xt_resolve_route", [&] { salida_json(out, inst(h).resolver_ruta(cadena(src), cadena(tgt), 0).a_json()); });
}

XT_API xt_status XT_CALL xt_load(xt_handle h, const char* src, const char* tgt) {
	return proteger("xt_load", [&] { inst(h).cargar_ruta(cadena(src), cadena(tgt)); });
}

XT_API xt_status XT_CALL xt_unload(xt_handle h, const char* id) {
	return proteger("xt_unload", [&] { inst(h).descargar_modelo(cadena(id)); });
}

XT_API xt_status XT_CALL xt_set_preferred_model(xt_handle h, const char* src, const char* tgt, const char* id) {
	return proteger("xt_set_preferred_model", [&] { inst(h).fijar_preferido(cadena(src), cadena(tgt), cadena(id)); });
}

XT_API xt_status XT_CALL xt_get_active_model(xt_handle h, const char* src, const char* tgt, char** out) {
	return proteger("xt_get_active_model", [&] { salida_json(out, inst(h).modelo_activo(cadena(src), cadena(tgt))); });
}

XT_API xt_status XT_CALL xt_translate(xt_handle h, const char* texto, int32_t lon, const char* src, const char* tgt,
	uint32_t banderas, char** out_text, char** out_info) {
	if (out_text) {
		*out_text = nullptr;
	}
	if (out_info) {
		*out_info = nullptr;
	}
	return proteger("xt_translate", [&] {
		if (!out_text) {
			throw Error(XT_E_INVALID_ARG, "Puntero de salida nulo.");
		}
		auto r = inst(h).traducir({texto_de(texto, lon)}, cadena(src), cadena(tgt), banderas, nullptr);
		const auto& item = r["items"][0];
		char* t = duplicar_bufer(item.value("text", ""));
		if (out_info) {
			try {
				r["items"][0].erase("text");
				*out_info = duplicar_bufer(r.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace));
			} catch (...) {
				std::free(t);
				throw;
			}
		}
		*out_text = t;
	});
}

XT_API xt_status XT_CALL xt_translate_with_model(xt_handle h, const char* id, const char* texto, int32_t lon, uint32_t banderas,
	char** out_text, char** out_info) {
	if (out_text) {
		*out_text = nullptr;
	}
	if (out_info) {
		*out_info = nullptr;
	}
	return proteger("xt_translate_with_model", [&] {
		if (!out_text || !id) {
			throw Error(XT_E_INVALID_ARG, "Argumentos nulos.");
		}
		// «id|origen>destino»: los multilingües necesitan saber los idiomas; los demás usan los suyos.
		std::string modelo = id, o, d;
		const size_t barra = modelo.find('|');
		if (barra != std::string::npos) {
			const std::string par = modelo.substr(barra + 1);
			const size_t mayor = par.find('>');
			if (mayor == std::string::npos) {
				throw Error(XT_E_INVALID_ARG, "Par de idiomas no válido: se espera «modelo|origen>destino».");
			}
			o = par.substr(0, mayor);
			d = par.substr(mayor + 1);
			modelo.resize(barra);
		}
		auto r = inst(h).traducir({texto_de(texto, lon)}, o, d, banderas, nullptr, modelo);
		char* t = duplicar_bufer(r["items"][0].value("text", ""));
		if (out_info) {
			try {
				r["items"][0].erase("text");
				*out_info = duplicar_bufer(r.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace));
			} catch (...) {
				std::free(t);
				throw;
			}
		}
		*out_text = t;
	});
}

XT_API xt_status XT_CALL xt_translate_async(xt_handle h, const char* const* textos, const int32_t* lons, int32_t n,
	const char* src, const char* tgt, uint32_t banderas, int32_t prioridad, int64_t grupo, int64_t* out_job) {
	return proteger("xt_translate_async", [&] {
		if (!out_job || n < 0 || n > 4096 || (n > 0 && !textos)) {
			throw Error(XT_E_INVALID_ARG, "Argumentos no válidos.");
		}
		// Las entradas se copian antes de volver: el cliente puede liberar sus búferes.
		std::vector<std::string> v;
		v.reserve(static_cast<size_t>(n));
		for (int32_t i = 0; i < n; ++i) {
			v.push_back(texto_de(textos[i], lons ? lons[i] : -1));
		}
		*out_job = inst(h).traducir_async(std::move(v), cadena(src), cadena(tgt), banderas, prioridad, grupo);
	});
}

XT_API xt_status XT_CALL xt_poll(xt_handle h, int64_t job, int32_t* estado) {
	return proteger("xt_poll", [&] {
		if (!estado) {
			throw Error(XT_E_INVALID_ARG, "Puntero de salida nulo.");
		}
		*estado = inst(h).consultar(job);
	});
}

XT_API xt_status XT_CALL xt_wait(xt_handle h, int64_t job, uint32_t ms, int32_t* estado) {
	return proteger("xt_wait", [&] {
		const int e = inst(h).esperar(job, ms);
		if (estado) {
			*estado = e;
		}
		if (e < XT_JOB_DONE) {
			throw Error(XT_E_TIMEOUT, "El trabajo no terminó en el tiempo indicado.");
		}
	});
}

XT_API xt_status XT_CALL xt_job_result(xt_handle h, int64_t job, char** out) {
	return proteger("xt_job_result", [&] { salida(out, inst(h).resultado_trabajo(job)); });
}

XT_API xt_status XT_CALL xt_job_partial(xt_handle h, int64_t job, char** out) {
	return proteger("xt_job_partial", [&] { salida(out, inst(h).resultado_parcial(job)); });
}

XT_API xt_status XT_CALL xt_cancel(xt_handle h, int64_t job) {
	return proteger("xt_cancel", [&] { inst(h).cancelar(job); });
}

XT_API xt_status XT_CALL xt_cancel_group(xt_handle h, int64_t grupo) {
	return proteger("xt_cancel_group", [&] { inst(h).cancelar_grupo(grupo); });
}

XT_API xt_status XT_CALL xt_release_job(xt_handle h, int64_t job) {
	return proteger("xt_release_job", [&] { inst(h).liberar(job); });
}

// ------------------------------------------------------------ glosario y caché

XT_API xt_status XT_CALL xt_glossary_set(xt_handle h, const char* json) {
	return proteger("xt_glossary_set", [&] { inst(h).fijar_glosario(cadena(json)); });
}

XT_API xt_status XT_CALL xt_glossary_import(xt_handle h, const char* archivo, int32_t* out_n) {
	return proteger("xt_glossary_import", [&] {
		if (!archivo) {
			throw Error(XT_E_INVALID_ARG, "Falta la ruta del archivo.");
		}
		const int n = inst(h).importar_glosario(ruta(archivo));
		if (out_n) {
			*out_n = n;
		}
	});
}

XT_API xt_status XT_CALL xt_glossary_remove(xt_handle h, const char* src, const char* tgt, const char* de) {
	return proteger("xt_glossary_remove", [&] { inst(h).quitar_glosario(cadena(src), cadena(tgt), cadena(de)); });
}

XT_API xt_status XT_CALL xt_cache_clear(xt_handle h) {
	return proteger("xt_cache_clear", [&] { inst(h).limpiar_cache(); });
}

XT_API xt_status XT_CALL xt_cache_save(xt_handle h, const char* archivo, int32_t* out_n) {
	return proteger("xt_cache_save", [&] {
		if (!archivo) {
			throw Error(XT_E_INVALID_ARG, "Falta la ruta del archivo.");
		}
		const size_t n = inst(h).guardar_cache(ruta(archivo));
		if (out_n) {
			*out_n = static_cast<int32_t>(n);
		}
	});
}

XT_API xt_status XT_CALL xt_cache_load(xt_handle h, const char* archivo, int32_t* out_n) {
	return proteger("xt_cache_load", [&] {
		if (!archivo) {
			throw Error(XT_E_INVALID_ARG, "Falta la ruta del archivo.");
		}
		const size_t n = inst(h).cargar_cache(ruta(archivo));
		if (out_n) {
			*out_n = static_cast<int32_t>(n);
		}
	});
}

XT_API xt_status XT_CALL xt_unload_idle(xt_handle h, uint32_t segundos, int32_t* out_n) {
	return proteger("xt_unload_idle", [&] {
		const size_t n = inst(h).descargar_inactivos(segundos);
		if (out_n) {
			*out_n = static_cast<int32_t>(n);
		}
	});
}

XT_API xt_status XT_CALL xt_translate_alternatives(xt_handle h, const char* texto, int32_t lon, const char* src, const char* tgt,
	int32_t n, char** out) {
	return proteger("xt_translate_alternatives", [&] {
		salida_json(out, inst(h).alternativas(texto_de(texto, lon), cadena(src), cadena(tgt), static_cast<size_t>(std::max(1, n))));
	});
}

} // extern "C"

// DllMain no hace nada: ni red, ni carga de pesos, ni creación de hilos.
BOOL WINAPI DllMain(HINSTANCE, DWORD motivo, LPVOID) {
	(void)motivo;
	return TRUE;
}
