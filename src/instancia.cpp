// instancia.cpp - Ciclo de vida, configuración, registro de modelos e instalación.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "instancia.h"

#include <windows.h>
#include <intrin.h>
#include <psapi.h>

#include <algorithm>
#include <fstream>
#include <sstream>

#include "conversor_marian.h"
#include "detector_eld.h"
#include "idiomas.h"
#include "red.h"
#include "zipseguro.h"

#include <zstd.h>

namespace xt {

// ================================================================ Config

nlohmann::json Config::a_json() const {
	nlohmann::json j;
	j["schema"] = 1;
	j["network_enabled"] = red;
	j["workers"] = trabajadores;
	j["inter_threads"] = hilos_inter;
	j["intra_threads"] = hilos_intra;
	j["sentence_threads"] = hilos_frases;
	j["max_loaded_models"] = max_modelos;
	j["beam_size"] = haz;
	j["max_decoding_length"] = max_longitud;
	j["cache_entries"] = cache_entradas;
	j["pivot_enabled"] = pivote;
	j["pivot_language"] = idioma_pivote;
	j["family_preference"] = familias;
	j["preferred_models"] = preferidos;
	j["blocked_models"] = bloqueados;
	j["detect_threshold"] = umbral_deteccion;
	j["fallback_source"] = origen_reserva;
	j["parallel_downloads"] = descargas_paralelas;
	j["smart_case"] = mayusculas;
	j["max_queued_jobs"] = max_cola;
	j["mixed_min_letters"] = min_letras_tramo;
	j["force_float32"] = forzar_float;
	return j;
}

void Config::aplicar(const nlohmann::json& j) {
	if (!j.is_object()) {
		throw Error(XT_E_INVALID_ARG, "La configuración debe ser un objeto JSON.");
	}
	Config n = *this;
	auto entero = [&](const char* k, size_t& dst, size_t min, size_t max) {
		if (!j.contains(k)) {
			return;
		}
		if (!j[k].is_number_integer() || j[k].get<long long>() < static_cast<long long>(min) ||
			j[k].get<long long>() > static_cast<long long>(max)) {
			throw Error(XT_E_INVALID_ARG, std::string("Valor fuera de rango para '") + k + "'.");
		}
		dst = j[k].get<size_t>();
	};
	auto logico = [&](const char* k, bool& dst) {
		if (j.contains(k)) {
			if (!j[k].is_boolean()) {
				throw Error(XT_E_INVALID_ARG, std::string("Se esperaba verdadero o falso en '") + k + "'.");
			}
			dst = j[k].get<bool>();
		}
	};
	logico("network_enabled", n.red);
	entero("workers", n.trabajadores, 1, 8);
	entero("inter_threads", n.hilos_inter, 1, 8);
	entero("intra_threads", n.hilos_intra, 1, 16);
	entero("sentence_threads", n.hilos_frases, 0, 8);
	entero("max_loaded_models", n.max_modelos, 1, 8);
	entero("beam_size", n.haz, 1, 8);
	entero("max_decoding_length", n.max_longitud, 16, 1024);
	entero("cache_entries", n.cache_entradas, 0, 200000);
	logico("pivot_enabled", n.pivote);
	if (j.contains("pivot_language")) {
		n.idioma_pivote = normalizar_idioma(j.value("pivot_language", "en"));
		if (n.idioma_pivote.empty()) {
			throw Error(XT_E_UNKNOWN_LANG, "Idioma pivote desconocido.");
		}
	}
	if (j.contains("family_preference") && j["family_preference"].is_array()) {
		n.familias.clear();
		for (const auto& f : j["family_preference"]) {
			if (f.is_string()) {
				n.familias.push_back(f.get<std::string>());
			}
		}
	}
	if (j.contains("preferred_models") && j["preferred_models"].is_object()) {
		n.preferidos.clear();
		for (auto it = j["preferred_models"].begin(); it != j["preferred_models"].end(); ++it) {
			if (it.value().is_string() && !it.value().get<std::string>().empty()) {
				// La clave puede llegar con códigos sin normalizar ("eng>spa"); se guarda como "en>es",
				// que es la forma con la que se busca al elegir la ruta.
				const std::string& clave = it.key();
				const size_t sep = clave.find('>');
				if (sep == std::string::npos) {
					continue;
				}
				const std::string o = normalizar_idioma_o_todos(clave.substr(0, sep));
				const std::string d = normalizar_idioma_o_todos(clave.substr(sep + 1));
				if (o.empty() || d.empty()) {
					continue;
				}
				n.preferidos[o + ">" + d] = it.value().get<std::string>();
			}
		}
	}
	if (j.contains("blocked_models") && j["blocked_models"].is_array()) {
		n.bloqueados.clear();
		for (const auto& b : j["blocked_models"]) {
			if (b.is_string()) {
				n.bloqueados.insert(b.get<std::string>());
			}
		}
	}
	if (j.contains("detect_threshold")) {
		const double u = j.value("detect_threshold", 0.45);
		if (u < 0.0 || u > 1.0) {
			throw Error(XT_E_INVALID_ARG, "detect_threshold debe estar entre 0 y 1.");
		}
		n.umbral_deteccion = u;
	}
	if (j.contains("fallback_source")) {
		const std::string f = j.value("fallback_source", "");
		n.origen_reserva = f.empty() ? "" : normalizar_idioma(f);
	}
	entero("parallel_downloads", n.descargas_paralelas, 1, 6);
	logico("smart_case", n.mayusculas);
	entero("max_queued_jobs", n.max_cola, 4, 4096);
	entero("mixed_min_letters", n.min_letras_tramo, 1, 1000);
	logico("force_float32", n.forzar_float);
	*this = n;
}

// ================================================================ caché

void CacheTraducciones::configurar(size_t max) {
	std::lock_guard<std::mutex> l(m_);
	max_ = max;
	while (lista_.size() > max_) {
		mapa_.erase(lista_.back().first);
		lista_.pop_back();
	}
}

bool CacheTraducciones::buscar(const std::string& clave, std::string& valor) {
	std::lock_guard<std::mutex> l(m_);
	auto it = mapa_.find(clave);
	if (it == mapa_.end()) {
		fallos_++;
		return false;
	}
	lista_.splice(lista_.begin(), lista_, it->second);
	valor = it->second->second;
	aciertos_++;
	return true;
}

void CacheTraducciones::guardar(const std::string& clave, const std::string& valor) {
	std::lock_guard<std::mutex> l(m_);
	if (max_ == 0) {
		return;
	}
	auto it = mapa_.find(clave);
	if (it != mapa_.end()) {
		it->second->second = valor;
		lista_.splice(lista_.begin(), lista_, it->second);
		return;
	}
	lista_.emplace_front(clave, valor);
	mapa_[clave] = lista_.begin();
	while (lista_.size() > max_) {
		mapa_.erase(lista_.back().first);
		lista_.pop_back();
	}
}

void CacheTraducciones::limpiar() {
	std::lock_guard<std::mutex> l(m_);
	lista_.clear();
	mapa_.clear();
}

std::vector<std::pair<std::string, std::string>> CacheTraducciones::exportar() {
	std::lock_guard<std::mutex> l(m_);
	return {lista_.begin(), lista_.end()};
}

size_t CacheTraducciones::tamano() {
	std::lock_guard<std::mutex> l(m_);
	return lista_.size();
}

// ================================================================ ciclo de vida

Instancia::Instancia(const fs::path& datos, const std::string& config_json)
	: datos_(datos), dir_modelos_(datos / L"modelos"), dir_tmp_(datos / L"tmp"), catalogo_(datos / L"catalogo") {
	t_creacion_ = reloj_ms();
	std::error_code ec;
	fs::create_directories(dir_modelos_, ec);
	fs::create_directories(dir_tmp_, ec);
	fs::create_directories(datos / L"catalogo", ec);
	if (!fs::is_directory(dir_modelos_, ec)) {
		throw Error(XT_E_IO, "No se puede crear la carpeta de datos: " + ruta_utf8(datos));
	}
	if (!config_json.empty()) {
		auto j = nlohmann::json::parse(config_json, nullptr, false);
		if (j.is_discarded()) {
			throw Error(XT_E_INVALID_ARG, "La configuración inicial no es JSON válido.");
		}
		cfg_.aplicar(j);
	}
	latencias_.assign(2048, -1.0);
	recuperar_tras_cierre();
	catalogo_.cargar();
	escanear_instalados();
	cargar_detector_instalado();
	modelos_.configurar(cfg_.max_modelos, {cfg_.hilos_inter, cfg_.hilos_intra, cfg_.forzar_float});
	tareas_.configurar(cfg_.descargas_paralelas);
	cache_.configurar(cfg_.cache_entradas);
	// Hilos de traducción: se crean aquí (nunca en DllMain).
	for (size_t i = 0; i < cfg_.trabajadores; ++i) {
		trabajadores_.emplace_back([this] { bucle_trabajos(); });
	}
}

Instancia::~Instancia() {
	apagar();
	esperar_apagado();
}

bool Instancia::apagar() {
	apagando_ = true;
	{
		std::lock_guard<std::mutex> l(trab_m_);
		for (auto& [id, t] : trabajos_) {
			if (t->estado.load() <= XT_JOB_RUNNING) {
				t->cancelacion = true;
			}
		}
		for (auto* cola : {&cola_alta_, &cola_normal_, &cola_baja_}) {
			for (auto& t : *cola) {
				t->estado = XT_JOB_CANCELLED;
				t->cv.notify_all();
			}
			cola->clear();
		}
	}
	trab_cv_.notify_all();
	const bool tareas_inactivas = tareas_.apagar();
	std::lock_guard<std::mutex> l(trab_m_);
	return tareas_inactivas && ejecutando_ == 0;
}

void Instancia::esperar_apagado() {
	apagando_ = true;
	trab_cv_.notify_all();
	std::vector<std::thread> hilos;
	{
		std::lock_guard<std::mutex> l(trab_m_);
		hilos.swap(trabajadores_);
	}
	for (auto& h : hilos) {
		if (h.joinable()) {
			h.join();
		}
	}
	tareas_.esperar_fin();
	modelos_.descargar_todo();
}

Config Instancia::cfg() {
	std::lock_guard<std::mutex> l(cfg_m_);
	return cfg_;
}

void Instancia::configurar(const std::string& json) {
	auto j = nlohmann::json::parse(json, nullptr, false);
	if (j.is_discarded()) {
		throw Error(XT_E_INVALID_ARG, "La configuración no es JSON válido.");
	}
	Config nueva;
	{
		std::lock_guard<std::mutex> l(cfg_m_);
		nueva = cfg_;
		nueva.aplicar(j); // si falla, la configuración anterior queda intacta
		cfg_ = nueva;
	}
	modelos_.configurar(nueva.max_modelos, {nueva.hilos_inter, nueva.hilos_intra, nueva.forzar_float});
	tareas_.configurar(nueva.descargas_paralelas);
	cache_.configurar(nueva.cache_entradas);
	// Ajusta el número de hilos de traducción (solo se añaden; reducir surte efecto al reiniciar).
	std::lock_guard<std::mutex> l(trab_m_);
	while (!apagando_ && trabajadores_.size() < nueva.trabajadores) {
		trabajadores_.emplace_back([this] { bucle_trabajos(); });
	}
}

nlohmann::json Instancia::config_json() {
	return cfg().a_json();
}

nlohmann::json Instancia::capacidades() {
	int info[4] = {0};
	__cpuid(info, 0);
	const int max_hoja = info[0];
	__cpuid(info, 1);
	const bool sse41 = (info[2] >> 19) & 1;
	const bool sse42 = (info[2] >> 20) & 1;
	const bool avx = (info[2] >> 28) & 1;
	const bool fma = (info[2] >> 12) & 1;
	bool avx2 = false;
	bool avx512f = false;
	bool avx512bw = false;
	bool vnni = false;
	bool avxvnni = false;
	if (max_hoja >= 7) {
		__cpuidex(info, 7, 0);
		avx2 = (info[1] >> 5) & 1;
		avx512f = (info[1] >> 16) & 1;
		avx512bw = (info[1] >> 30) & 1;
		vnni = (info[2] >> 11) & 1;
		int sub1[4] = {0};
		__cpuidex(sub1, 7, 1);
		avxvnni = (sub1[0] >> 4) & 1;
	}
	char marca[49] = {0};
	__cpuid(info, 0x80000000);
	if (static_cast<unsigned>(info[0]) >= 0x80000004u) {
		for (int k = 0; k < 3; ++k) {
			__cpuid(reinterpret_cast<int*>(marca + 16 * k), 0x80000002 + k);
		}
	}
	SYSTEM_INFO si{};
	GetNativeSystemInfo(&si);
	MEMORYSTATUSEX mem{};
	mem.dwLength = sizeof(mem);
	GlobalMemoryStatusEx(&mem);
	nlohmann::json j;
	j["schema"] = 1;
	j["abi_version"] = XT_ABI_VERSION;
	j["version"] = XT_VERSION_STRING;
	j["arch"] = "x64";
	j["engines"] = {"ctranslate2", "marian"};
	j["families"] = {"firefox", "softcatala", "opusmt", "argos", "hplt", "nllb", "small100", "m2m100"};
	j["providers"] = {"firefox", "softcatala", "opusmt", "argos", "hplt", "nllb", "small100", "m2m100", "fasttext", "eldc"};
	j["detector"] = {{"builtin", true}, {"fasttext_loaded", detector_.fasttext_disponible()}, {"eld_loaded", detector_.eld_disponible()}};
	j["cpu"] = {{"brand", recortar(marca)}, {"logical_processors", si.dwNumberOfProcessors}, {"sse4_1", sse41},
		{"sse4_2", sse42}, {"avx", avx}, {"fma", fma}, {"avx2", avx2}, {"avx512f", avx512f}, {"avx512bw", avx512bw},
		{"avx512_vnni", vnni}, {"avx_vnni", avxvnni}};
	j["cpu_supported"] = sse41;
	j["memory_total_mb"] = mem.ullTotalPhys / (1024 * 1024);
	j["memory_available_mb"] = mem.ullAvailPhys / (1024 * 1024);
	j["data_dir"] = ruta_utf8(datos_);
	j["network_enabled"] = cfg().red;
	j["thread_safe"] = true;
	j["async"] = true;
	return j;
}

nlohmann::json Instancia::estadisticas() {
	nlohmann::json j;
	j["schema"] = 1;
	j["translations"] = n_traducciones_.load();
	j["segments"] = n_tramos_.load();
	j["segments_kept"] = n_conservados_.load();
	j["errors"] = n_errores_.load();
	j["jobs_cancelled"] = n_cancelados_.load();
	j["jobs_dropped"] = n_descartados_.load();
	j["cache"] = {{"entries", cache_.tamano()}, {"hits", cache_.aciertos()}, {"misses", cache_.fallos()}};
	std::vector<double> v;
	{
		std::lock_guard<std::mutex> l(est_m_);
		for (double x : latencias_) {
			if (x >= 0) {
				v.push_back(x);
			}
		}
	}
	std::sort(v.begin(), v.end());
	auto pct = [&](double p) -> nlohmann::json {
		if (v.empty()) {
			return nullptr;
		}
		const size_t k = std::min(v.size() - 1, static_cast<size_t>(p * static_cast<double>(v.size() - 1) + 0.5));
		return std::round(v[k] * 100.0) / 100.0;
	};
	j["latency_ms"] = {{"samples", v.size()}, {"p50", pct(0.50)}, {"p95", pct(0.95)}, {"p99", pct(0.99)}};
	j["loaded_models"] = modelos_.estado();
	PROCESS_MEMORY_COUNTERS_EX pmc{};
	// Memoria privada del proceso (incluye la del cliente: NVDA o Python).
	using Fn = BOOL(WINAPI*)(HANDLE, PROCESS_MEMORY_COUNTERS*, DWORD);
	static Fn fn = reinterpret_cast<Fn>(GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "K32GetProcessMemoryInfo"));
	if (fn && fn(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc), sizeof(pmc))) {
		j["process_private_mb"] = std::round(pmc.PrivateUsage / 1048576.0 * 10) / 10;
		j["process_peak_working_set_mb"] = std::round(pmc.PeakWorkingSetSize / 1048576.0 * 10) / 10;
	}
	{
		std::lock_guard<std::mutex> l(trab_m_);
		j["jobs_pending"] = cola_alta_.size() + cola_normal_.size() + cola_baja_.size();
		j["jobs_running"] = ejecutando_;
		j["jobs_retained"] = trabajos_.size();
	}
	j["uptime_s"] = std::round((reloj_ms() - t_creacion_) / 1000.0);
	return j;
}

// ================================================================ registro de instalados

// Archivo que marca una carpeta que no se pudo borrar del todo porque algún archivo estaba en uso.
static constexpr const wchar_t* kMarcaEliminar = L".eliminar";

static bool marcar_para_eliminar(const fs::path& carpeta) {
	try {
		escribir_atomico(carpeta / kMarcaEliminar, "");
		return true;
	} catch (...) {
		return false;
	}
}

fs::path Instancia::carpeta_modelo(const std::string& id) const {
	return dir_modelos_ / a_wide(nombre_seguro(id));
}

void Instancia::recuperar_tras_cierre() {
	// Tras un cierre abrupto pueden quedar carpetas temporales o versiones anteriores sin restaurar.
	std::error_code ec;
	std::vector<fs::path> anteriores;
	for (fs::directory_iterator it(dir_modelos_, ec), fin; it != fin; it.increment(ec)) {
		const std::wstring n = it->path().filename().wstring();
		if (fs::exists(it->path() / kMarcaEliminar, ec)) {
			if (!borrar_carpeta(it->path())) {
				marcar_para_eliminar(it->path());  // sigue en uso: el borrado parcial pudo llevarse la marca
			}
		} else if (n.find(L".staging-") != std::wstring::npos || n.find(L".borrando-") != std::wstring::npos) {
			fs::remove_all(it->path(), ec);
		} else if (n.find(L".anterior-") != std::wstring::npos) {
			anteriores.push_back(it->path());
		}
	}
	for (const auto& a : anteriores) {
		const std::wstring n = a.filename().wstring();
		const fs::path original = a.parent_path() / n.substr(0, n.find(L".anterior-"));
		if (!fs::exists(original / L"manifest.json", ec)) {
			fs::remove_all(original, ec);
			fs::rename(a, original, ec);  // la activación no terminó: se restaura la versión anterior
		} else {
			fs::remove_all(a, ec);
		}
	}
	// Descargas parciales de más de 14 días: se eliminan.
	for (fs::directory_iterator it(dir_tmp_, ec), fin; it != fin; it.increment(ec)) {
		auto t = fs::last_write_time(it->path(), ec);
		if (!ec && std::chrono::duration_cast<std::chrono::hours>(fs::file_time_type::clock::now() - t).count() > 24 * 14) {
			fs::remove_all(it->path(), ec);
		}
	}
}

void Instancia::escanear_instalados() {
	std::map<std::string, ManifiestoModelo> m;
	std::error_code ec;
	for (fs::directory_iterator it(dir_modelos_, ec), fin; it != fin; it.increment(ec)) {
		if (!it->is_directory(ec)) {
			continue;
		}
		const fs::path man = it->path() / L"manifest.json";
		if (!fs::exists(man, ec) || fs::exists(it->path() / kMarcaEliminar, ec)) {
			continue;
		}
		try {
			auto j = nlohmann::json::parse(leer_archivo(man, 4ull << 20));
			ManifiestoModelo mm = manifiesto_desde_json(j, it->path());
			if (!mm.id.empty()) {
				m[mm.id] = mm;
			}
		} catch (...) {
			// Manifiesto dañado: el modelo no se usa hasta repararlo o reinstalarlo.
		}
	}
	std::unique_lock<std::shared_mutex> l(reg_m_);
	instalados_ = std::move(m);
}

std::vector<ManifiestoModelo> Instancia::instalados() {
	std::shared_lock<std::shared_mutex> l(reg_m_);
	std::vector<ManifiestoModelo> v;
	for (const auto& [id, m] : instalados_) {
		v.push_back(m);
	}
	return v;
}

bool Instancia::instalado(const std::string& id, ManifiestoModelo* m) {
	std::shared_lock<std::shared_mutex> l(reg_m_);
	auto it = instalados_.find(id);
	if (it == instalados_.end()) {
		return false;
	}
	if (m) {
		*m = it->second;
	}
	return true;
}

void Instancia::registrar(const ManifiestoModelo& m) {
	std::unique_lock<std::shared_mutex> l(reg_m_);
	instalados_[m.id] = m;
}

void Instancia::desregistrar(const std::string& id) {
	std::unique_lock<std::shared_mutex> l(reg_m_);
	instalados_.erase(id);
}

void Instancia::cargar_detector_instalado() {
	bool ft = false;
	bool eld = false;
	for (const auto& m : instalados()) {
		if (m.motor == "fasttext") {
			const std::string archivo = m.bruto.value("file", "lid.176.ftz");
			ft = detector_.cargar_fasttext(m.carpeta / a_wide(archivo)) || ft;
		} else if (m.motor == "eldc") {
			eld = detector_.cargar_eld(m.carpeta / L"eld.bin", m.carpeta / L"lid.176.ftz") || eld;
		}
	}
	if (!ft) {
		detector_.descargar_fasttext();
	}
	if (!eld) {
		detector_.descargar_eld();
	}
}

// ================================================================ catálogo

int64_t Instancia::actualizar_catalogo(const std::string& opciones) {
	if (!cfg().red) {
		throw Error(XT_E_NETWORK_DISABLED, "La red está deshabilitada en la configuración.");
	}
	bool sondear = true;
	if (!opciones.empty()) {
		auto j = nlohmann::json::parse(opciones, nullptr, false);
		if (j.is_object()) {
			sondear = j.value("probe", true);
		}
	}
	return tareas_.lanzar("catalog", "catalog", 0, [this, sondear](Tarea& t) {
		t.etapa("descargando", "Actualizando catálogo...");
		catalogo_.actualizar(&t.cancelacion, [&t](double f, const std::string& m) { t.fraccion(f, m); }, sondear);
		t.dato("entries", catalogo_.entradas().size());
	});
}

nlohmann::json Instancia::listar_catalogo(const std::string& filtro) {
	nlohmann::json f = filtro.empty() ? nlohmann::json::object() : nlohmann::json::parse(filtro, nullptr, false);
	if (!f.is_object()) {
		throw Error(XT_E_INVALID_ARG, "Filtro no válido.");
	}
	const std::string prov = f.value("provider", "");
	const std::string o = f.contains("src") ? normalizar_idioma(f.value("src", "")) : "";
	const std::string d = f.contains("tgt") ? normalizar_idioma(f.value("tgt", "")) : "";
	nlohmann::json r;
	r["schema"] = 1;
	r["updated"] = catalogo_.fecha_actualizacion();
	r["entries"] = nlohmann::json::array();
	for (const auto& e : catalogo_.entradas()) {
		if (!prov.empty() && e.proveedor != prov) {
			continue;
		}
		if (!o.empty() && e.origen != o) {
			continue;
		}
		if (!d.empty() && e.destino != d) {
			continue;
		}
		const bool inst = instalado(e.id);
		if (f.contains("installed") && f["installed"].is_boolean() && f["installed"].get<bool>() != inst) {
			continue;
		}
		if (f.value("compatible", false) && e.compatibilidad == "incompatible") {
			continue;
		}
		nlohmann::json j = a_json(e);
		j["installed"] = inst;
		j["downloading"] = tareas_.objetivo_en_curso(e.id);
		ManifiestoModelo mi;
		if (inst && instalado(e.id, &mi)) {
			// Multilingües instalados: sus idiomas reales (leídos del vocabulario al instalar).
			if (mi.origen == "*") {
				j["src_langs"] = mi.idiomas_origen;
			}
			if (mi.destino == "*") {
				j["tgt_langs"] = mi.idiomas_destino;
			}
		}
		r["entries"].push_back(std::move(j));
	}
	// Modelos importados que no figuran en el catálogo.
	for (const auto& m : instalados()) {
		EntradaCatalogo e;
		if (!catalogo_.buscar(m.id, e) && (prov.empty() || prov == m.proveedor)) {
			if ((!o.empty() && m.origen != o) || (!d.empty() && m.destino != d)) {
				continue;
			}
			nlohmann::json j = m.bruto;
			j["installed"] = true;
			j["downloading"] = false;
			j["compatibility"] = "compatible";
			j["src_name"] = nombre_idioma(m.origen);
			j["tgt_name"] = nombre_idioma(m.destino);
			r["entries"].push_back(j);
		}
	}
	return r;
}

nlohmann::json Instancia::listar_idiomas() {
	std::map<std::string, std::pair<int, int>> uso;  // código -> (como origen, como destino) disponibles
	std::set<std::string> instalados_o;
	std::set<std::string> instalados_d;
	for (const auto& e : catalogo_.entradas()) {
		if (e.compatibilidad == "incompatible") {
			continue;
		}
		// «*» no es un idioma: lo usan los modelos multilingües y los OPUS-MT de grupo (por ejemplo
		// inglés → *). Sus idiomas reales se cuentan al instalarlos, con su lista de idiomas.
		if (e.origen != "*") {
			uso[e.origen].first++;
		}
		if (e.destino != "*") {
			uso[e.destino].second++;
		}
	}
	for (const auto& m : instalados()) {
		if (m.familia == "detector") {
			continue;
		}
		const std::vector<std::string> os = m.origen == "*" ? m.idiomas_origen : std::vector<std::string>{m.origen};
		const std::vector<std::string> ds = m.destino == "*" ? m.idiomas_destino : std::vector<std::string>{m.destino};
		for (const auto& o : os) {
			instalados_o.insert(o);
			uso[o];
		}
		for (const auto& d : ds) {
			instalados_d.insert(d);
			uso[d];
		}
	}
	nlohmann::json r;
	r["schema"] = 1;
	r["languages"] = nlohmann::json::array();
	for (const auto& [c, u] : uso) {
		const InfoIdioma* i = buscar_idioma(c);
		r["languages"].push_back({{"code", c}, {"name", i ? i->nombre_es : c}, {"name_en", i ? i->nombre_en : c},
			{"iso3", i ? i->iso3 : ""}, {"script", i ? i->escritura : ""}, {"available_as_source", u.first},
			{"available_as_target", u.second}, {"installed_as_source", instalados_o.count(c) > 0},
			{"installed_as_target", instalados_d.count(c) > 0}});
	}
	return r;
}

nlohmann::json Instancia::listar_pares() {
	struct Par {
		int disponibles = 0;
		int instalados = 0;
		std::set<std::string> familias;
	};
	std::map<std::pair<std::string, std::string>, Par> pares;
	// Solo pares de modelos bilingües: los multilingües y los OPUS-MT de grupo tienen «*» en un lado y
	// sus idiomas se ven en xt_language_list (installed_as_source / installed_as_target).
	for (const auto& e : catalogo_.entradas()) {
		if (e.origen == "*" || e.destino == "*" || e.compatibilidad == "incompatible") {
			continue;
		}
		auto& p = pares[{e.origen, e.destino}];
		p.disponibles++;
		p.familias.insert(e.familia);
	}
	for (const auto& m : instalados()) {
		if (m.familia == "detector" || m.origen == "*" || m.destino == "*") {
			continue;
		}
		auto& p = pares[{m.origen, m.destino}];
		p.instalados++;
		p.familias.insert(m.familia);
	}
	nlohmann::json r;
	r["schema"] = 1;
	r["pairs"] = nlohmann::json::array();
	for (const auto& [k, p] : pares) {
		r["pairs"].push_back({{"src", k.first}, {"tgt", k.second}, {"src_name", nombre_idioma(k.first)},
			{"tgt_name", nombre_idioma(k.second)}, {"available", p.disponibles}, {"installed", p.instalados},
			{"families", p.familias}});
	}
	return r;
}

nlohmann::json Instancia::info_modelo(const std::string& id) {
	ManifiestoModelo m;
	EntradaCatalogo e;
	const bool inst = instalado(id, &m);
	const bool cat = catalogo_.buscar(id, e);
	if (!inst && !cat) {
		throw Error(XT_E_NOT_FOUND, "Modelo desconocido: " + id);
	}
	nlohmann::json j;
	j["schema"] = 1;
	j["id"] = id;
	j["installed"] = inst;
	j["catalog"] = cat ? a_json(e) : nlohmann::json(nullptr);
	j["manifest"] = inst ? m.bruto : nlohmann::json(nullptr);
	j["loaded"] = modelos_.cargado(id);
	if (inst) {
		j["path"] = ruta_utf8(m.carpeta);
		j["size_on_disk"] = tamano_carpeta(m.carpeta);
		// Licencia y atribución incluidas en el paquete.
		for (const wchar_t* n : {L"LICENSE", L"README.md"}) {
			std::error_code ec;
			const fs::path p = m.carpeta / n;
			if (fs::exists(p, ec)) {
				try {
					j[n == std::wstring(L"LICENSE") ? "license_text" : "readme"] = sanear_utf8(leer_archivo(p, 256 * 1024));
				} catch (...) {
				}
			}
		}
	}
	return j;
}

nlohmann::json Instancia::listar_instalados() {
	nlohmann::json r;
	r["schema"] = 1;
	r["models"] = nlohmann::json::array();
	for (const auto& m : instalados()) {
		nlohmann::json j = m.bruto;
		j["path"] = ruta_utf8(m.carpeta);
		j["loaded"] = modelos_.cargado(m.id);
		j["blocked"] = cfg().bloqueados.count(m.id) > 0;
		j["src_name"] = m.origen == "*" ? "todos" : nombre_idioma(m.origen);
		j["tgt_name"] = m.destino == "*" ? "todos" : nombre_idioma(m.destino);
		r["models"].push_back(j);
	}
	const uint64_t libre = espacio_libre(dir_modelos_);
	r["disk_free"] = libre;
	r["models_dir"] = ruta_utf8(dir_modelos_);
	r["total_size"] = tamano_carpeta(dir_modelos_);
	return r;
}

namespace {

/// Instrucciones de la CPU que aceleran la inferencia int8 (oneDNN las usa automáticamente si existen).
nlohmann::json cpu_isa() {
	int r[4] = {0, 0, 0, 0};
	__cpuid(r, 0);
	const int max_hoja = r[0];
	nlohmann::json j;
	bool avx2 = false, avx512f = false, avx512vnni = false, avxvnni = false, os_avx = false, os_avx512 = false;
	__cpuid(r, 1);
	const bool osxsave = (r[2] & (1 << 27)) != 0;
	if (osxsave) {
		const unsigned long long xcr0 = _xgetbv(0);
		os_avx = (xcr0 & 0x6) == 0x6;
		os_avx512 = (xcr0 & 0xE6) == 0xE6;
	}
	if (max_hoja >= 7) {
		__cpuidex(r, 7, 0);
		avx2 = os_avx && (r[1] & (1 << 5));
		avx512f = os_avx512 && (r[1] & (1 << 16));
		avx512vnni = os_avx512 && (r[2] & (1 << 11));
		__cpuidex(r, 7, 1);
		avxvnni = os_avx && (r[0] & (1 << 4));
	}
	j["avx2"] = avx2;
	j["avx512f"] = avx512f;
	j["avx512_vnni"] = avx512vnni;
	j["avx_vnni"] = avxvnni;
	j["int8_acelerado"] = avx512vnni || avxvnni;
	return j;
}

} // namespace

nlohmann::json Instancia::listar_motores() {
	nlohmann::json r;
	r["schema"] = 1;
	r["cpu"] = cpu_isa();
	r["engines"] = nlohmann::json::array();
	r["engines"].push_back({{"id", "ctranslate2"}, {"version", "4.9.4"}, {"backend", "oneDNN 3.7 (estático)"},
		{"families", {"softcatala", "opusmt", "argos", "hplt", "nllb", "small100", "m2m100"}}, {"quantization", {"int8", "float32"}}});
	r["engines"].push_back({{"id", "marian"}, {"version", "nativo XeTranslate"}, {"backend", "oneDNN int8"},
		{"families", {"firefox", "opusmt"}}, {"quantization", {"intgemm8"}}, {"architectures", {"transformer + SSRU"}}});
	r["engines"].push_back({{"id", "fasttext"}, {"version", "0.9.2+"}, {"families", {"detector"}}});
	r["engines"].push_back({{"id", "eldc"}, {"version", "0.4.0"}, {"families", {"detector"}}});
	r["families"] = nlohmann::json::array();
	r["families"].push_back({{"id", "firefox"}, {"name", "Firefox Translations (Mozilla)"}, {"engine", "marian"},
		{"provider", "firefox"}, {"format", "Marian intgemm8 + shortlist + SentencePiece, adjuntos zstd"}});
	r["families"].push_back({{"id", "opusmt"}, {"name", "OPUS-MT (Helsinki-NLP)"}, {"engine", "ctranslate2"},
		{"provider", "opusmt"}, {"format", "Marian .npz convertido a CTranslate2 int8 en la instalación; los tiny con SSRU, cuantizados para el motor Marian"}});
	r["families"].push_back({{"id", "argos"}, {"name", "Argos Translate"}, {"engine", "ctranslate2"},
		{"provider", "argos"}, {"format", "Paquete CTranslate2 + SentencePiece"}});
	r["families"].push_back({{"id", "hplt"}, {"name", "HPLT (High Performance Language Technologies)"}, {"engine", "ctranslate2"},
		{"provider", "hplt"}, {"format", "Marian .npz de Hugging Face convertido a CTranslate2 int8 en la instalación"}});
	r["families"].push_back({{"id", "nllb"}, {"name", "NLLB-200 (Meta)"}, {"engine", "ctranslate2"},
		{"provider", "nllb"}, {"format", "CTranslate2 int8 multilingüe + SentencePiece, revisión de Hugging Face fijada"}});
	r["families"].push_back({{"id", "softcatala"}, {"name", "Softcatalà"}, {"engine", "ctranslate2"},
		{"provider", "softcatala"}, {"format", "CTranslate2 + SentencePiece, del catalán y al catalán"}});
	r["families"].push_back({{"id", "small100"}, {"name", "SMaLL-100"}, {"engine", "ctranslate2"},
		{"provider", "small100"}, {"format", "CTranslate2 int8 multilingüe + SentencePiece, revisión de Hugging Face fijada"}});
	r["families"].push_back({{"id", "m2m100"}, {"name", "M2M-100 (Meta)"}, {"engine", "ctranslate2"},
		{"provider", "m2m100"}, {"format", "CTranslate2 int8 multilingüe + SentencePiece, revisión de Hugging Face fijada"}});
	return r;
}

nlohmann::json Instancia::listar_variantes(const std::string& o0, const std::string& d0) {
	const std::string o = normalizar_idioma(o0);
	const std::string d = normalizar_idioma(d0);
	if (o.empty() || d.empty()) {
		throw Error(XT_E_UNKNOWN_LANG, "Idioma desconocido.");
	}
	nlohmann::json r = listar_catalogo(nlohmann::json({{"src", o}, {"tgt", d}}).dump());
	nlohmann::json v;
	v["schema"] = 1;
	v["src"] = o;
	v["tgt"] = d;
	v["variants"] = r["entries"];
	// También los modelos multilingües y de grupo instalados que tienen los dos idiomas (en el catálogo
	// llevan «*» y el filtro por par exacto no los encuentra).
	for (const auto& m : instalados()) {
		if (m.familia == "detector" || (m.origen != "*" && m.destino != "*") || !m.admite_origen(o) || !m.admite_destino(d)) {
			continue;
		}
		nlohmann::json e = info_modelo(m.id)["catalog"];
		if (e.is_null() || e.empty()) {
			e = {{"id", m.id}, {"provider", m.proveedor}, {"family", m.familia}, {"engine", m.motor}};
		}
		e["installed"] = true;
		e["multilingual"] = true;
		v["variants"].push_back(e);
	}
	try {
		v["active"] = modelo_activo(o, d);
	} catch (const Error&) {
		v["active"] = nullptr;
	}
	return v;
}

// ================================================================ instalación

int64_t Instancia::descargar(const std::vector<std::string>& ids) {
	if (!cfg().red) {
		throw Error(XT_E_NETWORK_DISABLED, "La red está deshabilitada en la configuración.");
	}
	if (ids.empty()) {
		throw Error(XT_E_INVALID_ARG, "No se indicó ningún modelo.");
	}
	std::vector<EntradaCatalogo> entradas;
	std::set<std::string> vistos;
	for (const auto& id : ids) {
		if (!vistos.insert(id).second) {
			continue; // repetido en la lista
		}
		EntradaCatalogo e;
		if (!catalogo_.buscar(id, e)) {
			throw Error(XT_E_NOT_FOUND, "El modelo no está en el catálogo: " + id);
		}
		if (e.compatibilidad == "incompatible") {
			throw Error(XT_E_INCOMPATIBLE, "Modelo no compatible (" + id + "): " + e.motivo);
		}
		entradas.push_back(e);
	}
	std::lock_guard<std::mutex> l(cambios_m_);
	const int64_t grupo = tareas_.nuevo_grupo();
	for (const auto& e : entradas) {
		if (tareas_.objetivo_en_curso(e.id)) {
			continue; // ya se está descargando
		}
		tareas_.olvidar_descargas(e.id); // la nueva continúa lo que dejaron a medias
		tareas_.lanzar("download", e.id, grupo, [this, e](Tarea& t) { tarea_descarga(t, e); });
	}
	return grupo;
}

int64_t Instancia::reanudar(int64_t id) {
	if (!cfg().red) {
		throw Error(XT_E_NETWORK_DISABLED, "La red está deshabilitada en la configuración.");
	}
	std::lock_guard<std::mutex> l(cambios_m_);
	nlohmann::json previa;
	if (!tareas_.estado(id, previa)) {
		throw Error(XT_E_NOT_FOUND, "No hay ninguna descarga pausada, fallida o cancelada con ese identificador.");
	}
	std::string tipo = previa.value("kind", "");
	std::string objetivo = previa.value("target", "");
	if (tipo != "download") {
		throw Error(XT_E_INVALID_ARG, "Solo se pueden reanudar descargas.");
	}
	// Se comprueba todo antes de retirar la tarea: si no se puede reanudar, sigue en la lista.
	EntradaCatalogo e;
	if (!catalogo_.buscar(objetivo, e)) {
		throw Error(XT_E_NOT_FOUND, "El modelo ya no está en el catálogo: " + objetivo);
	}
	if (previa.value("resumable", false) && tareas_.objetivo_en_curso(objetivo)) {
		throw Error(XT_E_BUSY, "Este modelo ya se está descargando.");
	}
	int64_t grupo = 0;
	if (!tareas_.retirar(id, tipo, objetivo, grupo)) {
		throw Error(XT_E_NOT_FOUND, "No hay ninguna descarga pausada, fallida o cancelada con ese identificador.");
	}
	// La descarga continúa desde el archivo .part (Range + If-Range con ETag).
	return tareas_.lanzar("download", e.id, grupo, [this, e](Tarea& t) { tarea_descarga(t, e); });
}

void Instancia::tarea_descarga(Tarea& t, const EntradaCatalogo& e) {
	if (!cfg().red) {
		throw Error(XT_E_NETWORK_DISABLED, "La red está deshabilitada en la configuración.");
	}
	if (e.proveedor == "firefox") {
		instalar_firefox(t, e);
		return;
	}
	if (e.proveedor == "nllb" || e.proveedor == "m2m100" || e.proveedor == "small100") {
		instalar_multilingue(t, e);
		return;
	}
	if (e.proveedor == "eldc") {
		instalar_eld(t, e);
		return;
	}
	if (e.proveedor == "softcatala") {
		instalar_softcatala(t, e);
		return;
	}
	if (e.proveedor == "hplt" || (e.proveedor == "opusmt" && empieza_por(e.url, "https://huggingface.co/"))) {
		instalar_hf_marian(t, e);
		return;
	}
	std::string ext = ".zip";
	if (e.proveedor == "argos") {
		ext = ".argosmodel";
	} else if (e.proveedor == "fasttext") {
		ext = ".ftz";
	}
	const fs::path destino = dir_tmp_ / a_wide(nombre_seguro(e.id) + ext);
	t.etapa("descargando", "Descargando " + e.id);
	OpcionesDescarga op;
	op.cancelacion = &t.cancelacion;
	op.tamano_esperado = 0; // los índices no publican tamaño fiable; se exige el Content-Length del servidor
	op.max_bytes = 3ull << 30;
	op.progreso = [&t](const ProgresoDescarga& p) { t.bytes(p.recibidos, p.total, p.velocidad); };
	ResultadoDescarga res = http_descargar(e.url, destino, op);
	t.dato("download_size", res.tamano);
	t.dato("resumed", res.reanudada);
	catalogo_.anotar(e.id, res.tamano, "", "");
	try {
		instalar_desde(t, e, destino);
	} catch (const Error& err) {
		std::error_code ec;
		if (err.codigo() == XT_E_INCOMPATIBLE) {
			catalogo_.anotar(e.id, 0, "incompatible", err.what());
		}
		// Un archivo dañado no se conserva para no reanudar sobre datos malos.
		if (err.codigo() == XT_E_CORRUPT || err.codigo() == XT_E_INCOMPATIBLE) {
			fs::remove(destino, ec);
		}
		throw;
	}
	std::error_code ec;
	fs::remove(destino, ec);
}

namespace {
/// Descompresión zstd por bloques con límite de tamaño y cancelación.
void descomprimir_zstd(const fs::path& origen, const fs::path& destino, uint64_t limite, const Cancelacion* c) {
	std::ifstream in(origen, std::ios::binary);
	std::ofstream out(destino, std::ios::binary | std::ios::trunc);
	if (!in || !out) {
		throw Error(XT_E_IO, "No se puede descomprimir " + ruta_utf8(origen));
	}
	ZSTD_DStream* ds = ZSTD_createDStream();
	if (!ds) {
		throw Error(XT_E_NOMEM, "Memoria insuficiente para descomprimir.");
	}
	struct Liberar {
		ZSTD_DStream* d;
		~Liberar() { ZSTD_freeDStream(d); }
	} liberar{ds};
	ZSTD_initDStream(ds);
	std::vector<char> bin(ZSTD_DStreamInSize());
	std::vector<char> bout(ZSTD_DStreamOutSize());
	uint64_t escritos = 0;
	size_t ultimo = 1;
	while (in) {
		comprobar_cancelacion(c);
		in.read(bin.data(), static_cast<std::streamsize>(bin.size()));
		const size_t n = static_cast<size_t>(in.gcount());
		if (n == 0) {
			break;
		}
		ZSTD_inBuffer ib{bin.data(), n, 0};
		while (ib.pos < ib.size) {
			ZSTD_outBuffer ob{bout.data(), bout.size(), 0};
			ultimo = ZSTD_decompressStream(ds, &ob, &ib);
			if (ZSTD_isError(ultimo)) {
				throw Error(XT_E_CORRUPT, std::string("Archivo zstd dañado: ") + ZSTD_getErrorName(ultimo));
			}
			escritos += ob.pos;
			if (escritos > limite) {
				throw Error(XT_E_CORRUPT, "El archivo descomprimido supera el tamaño anunciado.");
			}
			out.write(bout.data(), static_cast<std::streamsize>(ob.pos));
			if (!out) {
				throw Error(XT_E_DISK_FULL, "Error al escribir (¿disco lleno?).");
			}
		}
	}
	if (ultimo != 0) {
		throw Error(XT_E_CORRUPT, "Archivo zstd incompleto: " + ruta_utf8(origen.filename()));
	}
}
} // namespace

void Instancia::instalar_firefox(Tarea& t, const EntradaCatalogo& e) {
	if (e.archivos.empty()) {
		throw Error(XT_E_CORRUPT, "La entrada de Firefox no indica sus archivos; actualice el catálogo.");
	}
	const std::string base = nombre_seguro(e.id);
	const fs::path tmp = dir_tmp_ / a_wide(base);
	const fs::path staging = dir_modelos_ / a_wide(base + ".staging-" + std::to_string(GetTickCount64()));
	std::error_code ec;
	fs::create_directories(tmp, ec);
	fs::create_directories(staging, ec);
	uint64_t total = 0;
	for (const auto& f : e.archivos) {
		total += f.value("size", uint64_t{0});
	}
	nlohmann::json man = {{"schema", 1}, {"id", e.id}, {"provider", "firefox"}, {"family", "firefox"}, {"engine", "marian"},
		{"src", e.origen}, {"tgt", e.destino}, {"version", e.version}, {"variant", e.variante}, {"license", e.licencia},
		{"installed_at", fecha_utc_iso()}, {"source", "Mozilla Remote Settings translations-models-v2"}, {"download_size", total}};
	std::string vocab;
	std::string vocab_o;
	std::string vocab_d;
	try {
		uint64_t acumulado = 0;
		for (const auto& f : e.archivos) {
			const std::string nombre = f.value("name", "");
			const std::string tipo = f.value("type", "");
			if (nombre.empty() || !nombre_zip_seguro(nombre) || nombre.find('/') != std::string::npos) {
				throw Error(XT_E_CORRUPT, "Nombre de archivo no válido en el catálogo de Firefox: " + nombre);
			}
			const bool zst = f.value("zstd", true);
			const fs::path descarga = tmp / a_wide(nombre + (zst ? ".zst" : ""));
			// Tras una pausa, los archivos ya completos y verificados no se vuelven a descargar.
			bool ya_descargado = false;
			if (fs::exists(descarga, ec) && fs::file_size(descarga, ec) == f.value("size", uint64_t{0}) && !f.value("sha256", "").empty()) {
				ya_descargado = sha256_archivo(descarga, &t.cancelacion) == f.value("sha256", "");
			}
			t.etapa("descargando", "Descargando " + nombre);
			OpcionesDescarga op;
			op.cancelacion = &t.cancelacion;
			op.tamano_esperado = f.value("size", uint64_t{0});
			op.max_bytes = 1ull << 30;
			op.progreso = [&t, acumulado, total](const ProgresoDescarga& p) { t.bytes(acumulado + p.recibidos, total, p.velocidad); };
			if (!ya_descargado) {
				http_descargar(f.value("url", ""), descarga, op);
			} else {
				t.bytes(acumulado + f.value("size", uint64_t{0}), total, 0);
			}
			acumulado += f.value("size", uint64_t{0});
			t.etapa("verificando", "Comprobando " + nombre);
			// Integridad con los hashes publicados por Mozilla (archivo comprimido y descomprimido).
			if (!f.value("sha256", "").empty() && sha256_archivo(descarga, &t.cancelacion) != f.value("sha256", "")) {
				fs::remove(descarga, ec);
				throw Error(XT_E_CORRUPT, "La suma SHA-256 de " + nombre + " no coincide con la de Mozilla.");
			}
			const fs::path final = staging / a_wide(nombre);
			if (zst) {
				t.etapa("extrayendo", "Descomprimiendo " + nombre);
				const uint64_t limite = f.value("decompressed_size", uint64_t{0});
				descomprimir_zstd(descarga, final, limite ? limite : (1ull << 30), &t.cancelacion);
			} else {
				fs::copy_file(descarga, final, fs::copy_options::overwrite_existing, ec);
			}
			if (!f.value("decompressed_sha256", "").empty() && sha256_archivo(final, &t.cancelacion) != f.value("decompressed_sha256", "")) {
				throw Error(XT_E_CORRUPT, "El contenido descomprimido de " + nombre + " no coincide con el hash de Mozilla.");
			}
			if (tipo == "model") {
				man["model_file"] = nombre;
			} else if (tipo == "lex") {
				man["shortlist"] = nombre;
			} else if (tipo == "vocab") {
				vocab = nombre;
			} else if (tipo == "srcvocab") {
				vocab_o = nombre;
			} else if (tipo == "trgvocab") {
				vocab_d = nombre;
			}
		}
		if (!vocab.empty()) {
			man["tokenizer"] = {{"type", "spm"}, {"source", vocab}, {"target", vocab}};
		} else {
			man["tokenizer"] = {{"type", "spm"}, {"source", vocab_o}, {"target", vocab_d}};
		}
		man["downloaded_files"] = e.archivos;
		probar_y_activar(t, staging, man);
	} catch (...) {
		fs::remove_all(staging, ec);
		throw;
	}
	fs::remove_all(tmp, ec);
}

void Instancia::descargar_archivos(Tarea& t, const nlohmann::json& archivos, const fs::path& tmp, const fs::path& destino) {
	std::error_code ec;
	fs::create_directories(tmp, ec);
	fs::create_directories(destino, ec);
	uint64_t total = 0;
	for (const auto& f : archivos) {
		total += f.value("size", uint64_t{0});
	}
	uint64_t acumulado = 0;
	for (const auto& f : archivos) {
		const std::string nombre = f.value("name", "");
		const std::string sha = f.value("sha256", "");
		const uint64_t tam = f.value("size", uint64_t{0});
		if (nombre.empty() || !nombre_zip_seguro(nombre) || nombre.find('/') != std::string::npos || nombre.find('\\') != std::string::npos) {
			throw Error(XT_E_CORRUPT, "Nombre de archivo no válido en el catálogo: " + nombre);
		}
		const fs::path descarga = tmp / a_wide(nombre);
		// Tras una pausa, los archivos ya completos y verificados no se vuelven a descargar.
		bool listo = false;
		if (!sha.empty() && fs::exists(descarga, ec) && fs::file_size(descarga, ec) == tam) {
			listo = sha256_archivo(descarga, &t.cancelacion) == sha;
		}
		t.etapa("descargando", "Descargando " + nombre);
		if (!listo) {
			OpcionesDescarga op;
			op.cancelacion = &t.cancelacion;
			op.tamano_esperado = tam;
			op.max_bytes = 4ull << 30;
			op.progreso = [&t, acumulado, total](const ProgresoDescarga& p) { t.bytes(acumulado + p.recibidos, total, p.velocidad); };
			http_descargar(f.value("url", ""), descarga, op);
		}
		acumulado += tam;
		t.bytes(acumulado, total, 0);
		t.etapa("verificando", "Comprobando " + nombre);
		if (tam && fs::file_size(descarga, ec) != tam) {
			fs::remove(descarga, ec);
			throw Error(XT_E_CORRUPT, "El tamaño de " + nombre + " no coincide con el publicado.");
		}
		if (!sha.empty() && sha256_archivo(descarga, &t.cancelacion) != sha) {
			fs::remove(descarga, ec);
			throw Error(XT_E_CORRUPT, "La suma SHA-256 de " + nombre + " no coincide con la publicada.");
		}
		fs::copy_file(descarga, destino / a_wide(nombre), fs::copy_options::overwrite_existing, ec);
		if (ec) {
			throw Error(XT_E_IO, "No se pudo copiar " + nombre + ": " + ec.message());
		}
	}
}

namespace {

/// Código canónico de un símbolo de idioma de NLLB ("spa_Latn", "zho_Hant") o vacío si no se conoce.
std::string canonico_nllb(const std::string& simbolo) {
	const auto g = simbolo.find('_');
	if (g == std::string::npos) {
		return {};
	}
	const std::string iso3 = simbolo.substr(0, g);
	const std::string escritura = simbolo.substr(g + 1);
	const std::string base = normalizar_idioma(iso3);
	if (base.empty()) {
		return {};
	}
	const InfoIdioma* info = buscar_idioma(base);
	if (info && info->escritura && escritura == info->escritura) {
		return base;
	}
	// Otra escritura del mismo idioma: «zh-Hant», «sr-Latn»... solo si la tabla la conoce.
	const std::string con_escritura = normalizar_idioma(base + "-" + escritura);
	if (!con_escritura.empty() && con_escritura != base) {
		return con_escritura;
	}
	return info && info->escritura && std::string(info->escritura).empty() ? base : std::string{};
}

/// Líneas de un archivo de texto UTF-8, sin la última si está vacía.
std::vector<std::string> leer_lineas(const fs::path& p) {
	std::vector<std::string> r;
	std::istringstream in(leer_archivo(p, 64ull << 20));
	std::string l;
	while (std::getline(in, l)) {
		if (!l.empty() && l.back() == '\r') {
			l.pop_back();
		}
		r.push_back(l);
	}
	return r;
}

/// Idiomas que admite un modelo multilingüe, leídos de su vocabulario: código canónico -> símbolo.
std::map<std::string, std::string> idiomas_de_vocabulario(const fs::path& vocab, const std::string& tipo, size_t* desconocidos) {
	std::map<std::string, std::string> r;
	*desconocidos = 0;
	std::vector<std::string> tokens;
	const std::string texto = leer_archivo(vocab, 64ull << 20);
	if (termina_en(ruta_utf8(vocab), ".json")) {
		const auto j = nlohmann::json::parse(texto, nullptr, false);
		if (j.is_array()) {
			for (const auto& x : j) {
				if (x.is_string()) {
					tokens.push_back(x.get<std::string>());
				}
			}
		}
	} else {
		size_t a = 0;
		while (a < texto.size()) {
			size_t b = texto.find('\n', a);
			if (b == std::string::npos) {
				b = texto.size();
			}
			std::string l = texto.substr(a, b - a);
			if (!l.empty() && l.back() == '\r') {
				l.pop_back();
			}
			tokens.push_back(l);
			a = b + 1;
		}
	}
	auto es_minuscula = [](char c) { return c >= 'a' && c <= 'z'; };
	for (const auto& tk : tokens) {
		std::string canon;
		if (tipo == "nllb") {
			// aaa_Bbbb
			if (tk.size() != 8 || tk[3] != '_' || !es_minuscula(tk[0]) || !es_minuscula(tk[1]) || !es_minuscula(tk[2]) ||
				!(tk[4] >= 'A' && tk[4] <= 'Z') || !es_minuscula(tk[5]) || !es_minuscula(tk[6]) || !es_minuscula(tk[7])) {
				continue;
			}
			canon = canonico_nllb(tk);
		} else if (tipo == "m2m100" || tipo == "small100") {
			// __xx__ o __xxx__
			if (tk.size() < 6 || tk.size() > 7 || tk.compare(0, 2, "__") != 0 || tk.compare(tk.size() - 2, 2, "__") != 0) {
				continue;
			}
			const std::string c = tk.substr(2, tk.size() - 4);
			if (!std::all_of(c.begin(), c.end(), es_minuscula)) {
				continue;
			}
			canon = normalizar_idioma(c);
		} else {
			continue;
		}
		if (canon.empty()) {
			++*desconocidos;
			continue;
		}
		if (!r.count(canon)) {
			r[canon] = tk;
		}
	}
	return r;
}

} // namespace

void Instancia::instalar_multilingue(Tarea& t, const EntradaCatalogo& e) {
	if (e.archivos.empty()) {
		throw Error(XT_E_CORRUPT, "La entrada no indica sus archivos; actualice el catálogo.");
	}
	const std::string base = nombre_seguro(e.id);
	const fs::path tmp = dir_tmp_ / a_wide(base);
	const fs::path staging = dir_modelos_ / a_wide(base + ".staging-" + std::to_string(GetTickCount64()));
	std::error_code ec;
	try {
		descargar_archivos(t, e.archivos, tmp, staging);
		t.etapa("verificando", "Leyendo los idiomas del modelo...");
		const fs::path vocab = fs::exists(staging / L"shared_vocabulary.txt", ec) ? staging / L"shared_vocabulary.txt"
			: staging / L"shared_vocabulary.json";
		size_t desconocidos = 0;
		const auto simbolos = idiomas_de_vocabulario(vocab, e.proveedor, &desconocidos);
		if (simbolos.size() < 2) {
			throw Error(XT_E_CORRUPT, "No se encontraron los idiomas del modelo en su vocabulario.");
		}
		nlohmann::json idiomas = nlohmann::json::array();
		nlohmann::json tokens = nlohmann::json::object();
		for (const auto& [c, tk] : simbolos) {
			idiomas.push_back(c);
			tokens[c] = tk;
		}
		uint64_t total = 0;
		for (const auto& f : e.archivos) {
			total += f.value("size", uint64_t{0});
		}
		nlohmann::json man = {{"schema", 1}, {"id", e.id}, {"provider", e.proveedor}, {"family", e.familia}, {"engine", "ctranslate2"},
			{"src", "*"}, {"tgt", "*"}, {"version", e.version}, {"variant", e.variante}, {"license", e.licencia},
			{"installed_at", fecha_utc_iso()}, {"source_url", e.url}, {"download_size", total}, {"name", e.nombre},
			{"multilingual", e.proveedor}, {"src_langs", idiomas}, {"tgt_langs", idiomas}, {"lang_tokens", tokens},
			{"unknown_languages", desconocidos}, {"tokenizer", {{"type", "spm"}, {"source", "sentencepiece.bpe.model"}}},
			{"ct2_dir", "."}, {"downloaded_files", e.archivos}};
		escribir_mapa_vocabulario(staging);
		probar_y_activar(t, staging, man);
	} catch (...) {
		fs::remove_all(staging, ec);
		throw;
	}
	fs::remove_all(tmp, ec);
}

namespace {
const std::string kHuggingFace = "https://huggingface.co/";

/// Datos de un repositorio de modelos de Hugging Face: revisión actual y archivos con tamaño y SHA-256 (LFS).
nlohmann::json consultar_hugging(Tarea& t, const std::string& repo, std::string& rev) {
	t.etapa("descargando", "Consultando los archivos del modelo en Hugging Face...");
	auto info = nlohmann::json::parse(http_get_texto(kHuggingFace + "api/models/" + repo + "?blobs=true", 4ull << 20, &t.cancelacion));
	rev = info.value("sha", "");
	if (rev.size() != 40) {
		throw Error(XT_E_CORRUPT, "Hugging Face no indicó la revisión del modelo.");
	}
	return info;
}
} // namespace

void Instancia::instalar_softcatala(Tarea& t, const EntradaCatalogo& e) {
	if (!empieza_por(e.url, kHuggingFace + "softcatala/")) {
		throw Error(XT_E_CORRUPT, "Dirección de modelo de Softcatalà no válida.");
	}
	const std::string repo = e.url.substr(kHuggingFace.size());
	std::string rev;
	const auto info = consultar_hugging(t, repo, rev);
	nlohmann::json archivos = nlohmann::json::array();
	bool modelo = false;
	bool spm = false;
	bool vocab = false;
	uint64_t total = 0;
	for (const auto& f : info.value("siblings", nlohmann::json::array())) {
		const std::string n = f.value("rfilename", "");
		const bool es_vocab = n == "shared_vocabulary.txt" || n == "shared_vocabulary.json";
		if (n != "model.bin" && n != "sp_m.model" && n != "config.json" && n != "README.md" && n != "model_description.txt" && !es_vocab) {
			continue;
		}
		const std::string sha = f.value("lfs", nlohmann::json::object()).value("sha256", "");
		if ((n == "model.bin" || n == "sp_m.model") && sha.empty()) {
			throw Error(XT_E_CORRUPT, "Hugging Face no publicó la suma SHA-256 de " + n + ".");
		}
		modelo = modelo || n == "model.bin";
		spm = spm || n == "sp_m.model";
		vocab = vocab || es_vocab;
		total += f.value("size", uint64_t{0});
		archivos.push_back({{"name", n}, {"url", kHuggingFace + repo + "/resolve/" + rev + "/" + n},
			{"size", f.value("size", uint64_t{0})}, {"sha256", sha}});
	}
	if (!modelo || !spm || !vocab) {
		throw Error(XT_E_INCOMPATIBLE, "El modelo de Softcatalà no tiene todos sus archivos.");
	}
	const std::string base = nombre_seguro(e.id);
	const fs::path tmp = dir_tmp_ / a_wide(base);
	const fs::path staging = dir_modelos_ / a_wide(base + ".staging-" + std::to_string(GetTickCount64()));
	std::error_code ec;
	try {
		descargar_archivos(t, archivos, tmp, staging);
		nlohmann::json man = {{"schema", 1}, {"id", e.id}, {"provider", "softcatala"}, {"family", "softcatala"}, {"engine", "ctranslate2"},
			{"src", e.origen}, {"tgt", e.destino}, {"version", e.version}, {"variant", e.variante}, {"license", e.licencia},
			{"installed_at", fecha_utc_iso()}, {"source_url", e.url}, {"revision", rev}, {"download_size", total},
			{"tokenizer", {{"type", "spm"}, {"source", "sp_m.model"}, {"target", "sp_m.model"}}}, {"ct2_dir", "."},
			{"preprocess", "opusmt"}, {"downloaded_files", archivos}};
		probar_y_activar(t, staging, man);
	} catch (...) {
		fs::remove_all(staging, ec);
		throw;
	}
	fs::remove_all(tmp, ec);
}

void Instancia::instalar_hf_marian(Tarea& t, const EntradaCatalogo& e) {
	const std::string& prefijo = kHuggingFace;
	if (!empieza_por(e.url, prefijo + (e.proveedor == "hplt" ? "HPLT/" : "Helsinki-NLP/"))) {
		throw Error(XT_E_CORRUPT, "Dirección de modelo de Hugging Face no válida.");
	}
	const std::string repo = e.url.substr(prefijo.size());
	std::string rev;
	const auto info = consultar_hugging(t, repo, rev);
	std::string npz;
	std::string spm_o;
	std::string spm_d;
	nlohmann::json archivos = nlohmann::json::array();
	auto agregar = [&](const nlohmann::json& f) {
		const auto lfs = f.value("lfs", nlohmann::json::object());
		archivos.push_back({{"name", f.value("rfilename", "")}, {"url", prefijo + repo + "/resolve/" + rev + "/" + f.value("rfilename", "")},
			{"size", f.value("size", uint64_t{0})}, {"sha256", lfs.value("sha256", "")}});
	};
	for (const auto& f : info.value("siblings", nlohmann::json::array())) {
		const std::string n = f.value("rfilename", "");
		if (termina_en(n, ".npz") && (npz.empty() || n.find("best-chrf") != std::string::npos)) {
			npz = n;
		}
	}
	bool vocab_unico = false;  // OPUS-MT tiny: vocab.spm es el vocabulario compartido de Marian
	for (const auto& f : info.value("siblings", nlohmann::json::array())) {
		vocab_unico = vocab_unico || f.value("rfilename", "") == "vocab.spm";
	}
	for (const auto& f : info.value("siblings", nlohmann::json::array())) {
		const std::string n = f.value("rfilename", "");
		if (n == npz) {
			agregar(f);
		} else if (vocab_unico) {
			if (n == "vocab.spm") {
				spm_o = n;
				agregar(f);
			}
		} else if (n == "source.spm") {
			spm_o = n;
			agregar(f);
		} else if (n == "target.spm") {
			spm_d = n;
			agregar(f);
		}
	}
	if (spm_o.empty()) {  // v2.0: un único model.xx-yy.spm compartido
		for (const auto& f : info.value("siblings", nlohmann::json::array())) {
			const std::string n = f.value("rfilename", "");
			if (empieza_por(n, "model.") && termina_en(n, ".spm")) {
				spm_o = n;
				agregar(f);
				break;
			}
		}
	}
	if (npz.empty() || spm_o.empty()) {
		throw Error(XT_E_INCOMPATIBLE, "El modelo no tiene pesos Marian (.npz) o SentencePiece (.spm).");
	}
	for (const auto& f : archivos) {
		if (f.value("sha256", "").empty()) {
			throw Error(XT_E_CORRUPT, "Hugging Face no publicó la suma SHA-256 de " + f.value("name", "") + ".");
		}
	}
	const std::string base = nombre_seguro(e.id);
	const fs::path tmp = dir_tmp_ / a_wide(base);
	const fs::path staging = dir_modelos_ / a_wide(base + ".staging-" + std::to_string(GetTickCount64()));
	std::error_code ec;
	try {
		const fs::path trabajo = staging / L"_marian";
		descargar_archivos(t, archivos, tmp, trabajo);
		const fs::path ruta_o = trabajo / a_wide(spm_o);
		const fs::path ruta_d = trabajo / a_wide(spm_d.empty() ? spm_o : spm_d);
		fs::copy_file(ruta_o, staging / L"source.spm", fs::copy_options::overwrite_existing, ec);
		fs::copy_file(ruta_d, staging / L"target.spm", fs::copy_options::overwrite_existing, ec);
		t.etapa("convirtiendo", "Convirtiendo el modelo Marian a CTranslate2 (int8)...");
		std::vector<fs::path> vocabs = {ruta_o};
		if (!spm_d.empty() && spm_d != spm_o) {
			vocabs.push_back(ruta_d);
		}
		ResultadoConversion rc = convertir_marian(trabajo / a_wide(npz), vocabs, staging / L"model", &t.cancelacion);
		fs::remove_all(trabajo, ec);
		uint64_t total = 0;
		for (const auto& f : archivos) {
			total += f.value("size", uint64_t{0});
		}
		nlohmann::json man = {{"schema", 1}, {"id", e.id}, {"provider", e.proveedor}, {"family", e.familia}, {"engine", "ctranslate2"},
			{"src", e.origen}, {"tgt", e.destino}, {"version", e.version}, {"variant", e.variante}, {"license", e.licencia},
			{"installed_at", fecha_utc_iso()}, {"source_url", e.url}, {"revision", rev}, {"download_size", total},
			{"tokenizer", {{"type", "spm"}, {"source", "source.spm"}, {"target", "target.spm"}}}, {"ct2_dir", "model"},
			{"preprocess", "opusmt"}, {"architecture", rc.arquitectura}, {"parameters", rc.parametros},
			{"shared_vocabulary", rc.vocabulario_compartido}, {"downloaded_files", archivos},
			{"converted_by", std::string("XeTranslate ") + XT_VERSION_STRING + " (conversor Marian nativo, int8)"}};
		if (e.grupo == "caenes") {
			// Tiny del esperanto: tres idiomas (catalán, inglés y español) en un lado, como dice su README.
			man["multilingual"] = "marian";
			man["name"] = e.nombre;
			const nlohmann::json tres = {"ca", "en", "es"};
			if (e.destino == "*") {
				man["tgt_langs"] = tres;
				man["lang_tokens"] = {{"ca", ">>cat<<"}, {"en", ">>eng<<"}, {"es", ">>spa<<"}};
			} else {
				man["src_langs"] = tres;
			}
		}
		probar_y_activar(t, staging, man);
	} catch (...) {
		fs::remove_all(staging, ec);
		throw;
	}
	fs::remove_all(tmp, ec);
}

int64_t Instancia::instalar_archivo(const std::string& id, const fs::path& archivo) {
	EntradaCatalogo e;
	if (!catalogo_.buscar(id, e)) {
		throw Error(XT_E_NOT_FOUND, "El modelo no está en el catálogo: " + id);
	}
	std::error_code ec;
	if (!fs::exists(archivo, ec)) {
		throw Error(XT_E_NOT_FOUND, "No existe el archivo: " + ruta_utf8(archivo));
	}
	return tareas_.lanzar("install", id, 0, [this, e, archivo](Tarea& t) { instalar_desde(t, e, archivo); });
}

void Instancia::instalar_desde(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo) {
	const fs::path staging = dir_modelos_ / a_wide(nombre_seguro(e.id) + ".staging-" + std::to_string(GetTickCount64()));
	std::error_code ec;
	fs::create_directories(staging, ec);
	nlohmann::json man;
	man["schema"] = 1;
	man["id"] = e.id;
	man["provider"] = e.proveedor;
	man["family"] = e.familia;
	man["engine"] = e.motor;
	man["src"] = e.origen;
	man["tgt"] = e.destino;
	man["version"] = e.version;
	man["variant"] = e.variante;
	man["source_url"] = e.url;
	man["license"] = e.licencia;
	man["chrf"] = e.chrf;
	man["bleu"] = e.bleu;
	man["installed_at"] = fecha_utc_iso();
	try {
		t.etapa("verificando", "Calculando suma SHA-256 de la descarga...");
		man["download_sha256"] = sha256_archivo(archivo, &t.cancelacion);
		man["download_size"] = fs::file_size(archivo, ec);
		if (!e.sha256.empty() && e.sha256 != man["download_sha256"].get<std::string>()) {
			throw Error(XT_E_CORRUPT, "La suma SHA-256 no coincide con la publicada por el proveedor.");
		}
		if (e.proveedor == "argos") {
			preparar_argos(t, e, archivo, staging, man);
		} else if (e.proveedor == "opusmt") {
			preparar_opusmt(t, e, archivo, staging, man);
		} else if (e.proveedor == "fasttext") {
			preparar_fasttext(t, e, archivo, staging, man);
		} else {
			throw Error(XT_E_INCOMPATIBLE, "Proveedor desconocido: " + e.proveedor);
		}
		probar_y_activar(t, staging, man);
	} catch (...) {
		fs::remove_all(staging, ec);
		throw;
	}
}

void Instancia::preparar_argos(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo, const fs::path& staging,
	nlohmann::json& man) {
	t.etapa("extrayendo", "Comprobando el paquete Argos...");
	LectorZip zip(archivo);
	const EntradaZip* bin = zip.buscar_sufijo("model/model.bin");
	if (!bin) {
		throw Error(XT_E_INCOMPATIBLE, "El paquete no contiene model/model.bin.");
	}
	const std::string raiz = bin->nombre.substr(0, bin->nombre.size() - std::string("model/model.bin").size());
	const EntradaZip* spm = zip.buscar(raiz + "sentencepiece.model");
	const EntradaZip* bpe = spm ? nullptr : zip.buscar(raiz + "bpe.model");
	if (!spm && !bpe) {
		throw Error(XT_E_INCOMPATIBLE, "El paquete no contiene sentencepiece.model ni bpe.model.");
	}
	const fs::path dir = staging / L"model";
	// Solo se extraen los archivos necesarios: nunca los modelos Stanza (.pt, deserialización ejecutable).
	const char* permitidos[] = {"model.bin", "config.json", "shared_vocabulary.txt", "shared_vocabulary.json",
		"source_vocabulary.txt", "source_vocabulary.json", "target_vocabulary.txt", "target_vocabulary.json"};
	int n = 0;
	for (const char* nombre : permitidos) {
		if (const EntradaZip* z = zip.buscar(raiz + "model/" + nombre)) {
			t.etapa("extrayendo", std::string("Extrayendo ") + nombre);
			zip.extraer(*z, dir / a_wide(nombre), &t.cancelacion);
			++n;
		}
	}
	if (n < 2) {
		throw Error(XT_E_CORRUPT, "Faltan archivos del modelo en el paquete Argos.");
	}
	if (spm) {
		zip.extraer(*spm, staging / L"sentencepiece.model", &t.cancelacion);
	} else {
		zip.extraer(*bpe, staging / L"bpe.model", &t.cancelacion);
	}
	for (const char* extra : {"README.md", "metadata.json", "LICENSE"}) {
		if (const EntradaZip* z = zip.buscar(raiz + extra)) {
			zip.extraer(*z, staging / a_wide(extra), &t.cancelacion);
		}
	}
	if (spm) {
		man["tokenizer"] = {{"type", "spm"}, {"source", "sentencepiece.model"}, {"target", "sentencepiece.model"}};
	} else {
		// Tubería de argostranslate.BPETokenizer: normalizador y tokenizador Moses + BPE de subword-nmt.
		man["tokenizer"] = {{"type", "bpe"}, {"source", "bpe.model"}, {"target", "bpe.model"}, {"moses", true}};
	}
	man["ct2_dir"] = "model";
	man["preprocess"] = "ninguno";
	(void)e;
}

namespace {
/// Busca en el README de OPUS-MT si se exige un token inicial >>id<< y cuál corresponde al destino.
/// Todos los símbolos >>xxx<< que nombra el README de un modelo OPUS-MT.
std::vector<std::string> etiquetas_opus(const std::string& readme) {
	std::vector<std::string> etiquetas;
	size_t p = 0;
	while ((p = readme.find(">>", p)) != std::string::npos) {
		const size_t f = readme.find("<<", p + 2);
		if (f == std::string::npos || f - p > 24) {
			p += 2;
			continue;
		}
		const std::string id = readme.substr(p + 2, f - p - 2);
		if (id != "id" && !id.empty() && id.find(' ') == std::string::npos &&
			std::find(etiquetas.begin(), etiquetas.end(), id) == etiquetas.end()) {
			etiquetas.push_back(id);
		}
		p = f + 2;
	}
	return etiquetas;
}

std::string token_destino_opus(const std::string& readme, const std::string& destino, bool* exigido) {
	*exigido = readme.find("sentence initial language token is required") != std::string::npos;
	if (!*exigido) {
		return {};
	}
	std::vector<std::string> etiquetas;
	size_t p = 0;
	while ((p = readme.find(">>", p)) != std::string::npos) {
		const size_t f = readme.find("<<", p + 2);
		if (f == std::string::npos || f - p > 24) {
			p += 2;
			continue;
		}
		const std::string id = readme.substr(p + 2, f - p - 2);
		if (id != "id" && !id.empty() && id.find(' ') == std::string::npos) {
			etiquetas.push_back(id);
		}
		p = f + 2;
	}
	for (const auto& id : etiquetas) {
		std::string base = id;
		const auto g = base.find('_');
		if (g != std::string::npos) {
			base = base.substr(0, g);
		}
		if (normalizar_idioma(base) == destino || normalizar_idioma(id) == destino) {
			return ">>" + id + "<<";
		}
	}
	return {};
}
} // namespace

void Instancia::preparar_opusmt(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo, const fs::path& staging,
	nlohmann::json& man) {
	t.etapa("extrayendo", "Comprobando el paquete OPUS-MT...");
	LectorZip zip(archivo);
	// decoder.yml indica el modelo y los vocabularios oficiales del paquete.
	std::string npz_nombre;
	std::vector<std::string> vocabs;
	if (const EntradaZip* dec = zip.buscar_sufijo("decoder.yml")) {
		const std::string y = zip.leer(*dec, 64 * 1024);
		std::istringstream in(y);
		std::string linea;
		std::string seccion;
		while (std::getline(in, linea)) {
			if (!linea.empty() && linea.back() == '\r') {
				linea.pop_back();
			}
			if (!linea.empty() && linea[0] != ' ' && linea[0] != '-') {
				seccion = linea.substr(0, linea.find(':'));
				continue;
			}
			std::string v = recortar(linea);
			if (!v.empty() && v[0] == '-') {
				v = recortar(v.substr(1));
				if (seccion == "models" && npz_nombre.empty()) {
					npz_nombre = v;
				} else if (seccion == "vocabs") {
					vocabs.push_back(v);
				}
			}
		}
	}
	const std::string raiz = [&] {
		if (const EntradaZip* d = zip.buscar_sufijo("decoder.yml")) {
			return d->nombre.substr(0, d->nombre.size() - std::string("decoder.yml").size());
		}
		return std::string();
	}();
	const EntradaZip* npz = npz_nombre.empty() ? nullptr : zip.buscar(raiz + npz_nombre);
	if (!npz) {
		for (const auto& en : zip.entradas()) {
			if (termina_en(en.nombre, ".npz") && (!npz || en.nombre.find("best-perplexity") != std::string::npos)) {
				npz = &en;
			}
		}
	}
	if (!npz) {
		throw Error(XT_E_INCOMPATIBLE, "El paquete OPUS-MT no contiene pesos Marian (.npz).");
	}
	if (vocabs.empty()) {
		for (const auto& en : zip.entradas()) {
			if (termina_en(en.nombre, ".vocab.yml")) {
				vocabs.push_back(en.nombre.substr(raiz.size()));
			}
		}
	}
	// Vocabularios únicos en orden (origen, destino).
	if (vocabs.size() == 2 && vocabs[0] == vocabs[1]) {
		vocabs.pop_back();
	}
	if (vocabs.empty() || vocabs.size() > 2) {
		throw Error(XT_E_INCOMPATIBLE, "No se encontraron vocabularios Marian válidos.");
	}
	const EntradaZip* spm_o = zip.buscar(raiz + "source.spm");
	const EntradaZip* spm_d = zip.buscar(raiz + "target.spm");
	if (!spm_o || !spm_d) {
		throw Error(XT_E_INCOMPATIBLE, "El paquete no usa SentencePiece (faltan source.spm/target.spm); los modelos BPE antiguos no son compatibles.");
	}
	std::string readme;
	if (const EntradaZip* r = zip.buscar(raiz + "README.md")) {
		readme = zip.leer(*r, 1 << 20);
	}
	bool exigido = false;
	std::string token;
	nlohmann::json grupo_tokens = nlohmann::json::object();
	nlohmann::json grupo_origenes = nlohmann::json::array();
	if (e.destino == "*") {
		// Los símbolos >>xxx<< de los destinos se leen del vocabulario tras extraerlo (más abajo).
	} else {
		token = token_destino_opus(readme, e.destino, &exigido);
		if (exigido && token.empty()) {
			throw Error(XT_E_INCOMPATIBLE, "El modelo exige un token de idioma destino que no corresponde a " + e.destino + ".");
		}
	}
	if (e.origen == "*") {
		// Modelo de grupo con varios orígenes: la línea «source language(s): ...» del README.
		const auto p = readme.find("source language(s):");
		if (p != std::string::npos) {
			const auto f = readme.find('\n', p);
			std::istringstream in(readme.substr(p + 19, f == std::string::npos ? std::string::npos : f - p - 19));
			std::string id;
			std::set<std::string> vistos;
			while (in >> id) {
				std::string base = id;
				const auto g = base.find('_');
				std::string canon = normalizar_idioma(id);
				if (canon.empty()) {
					canon = normalizar_idioma(g == std::string::npos ? base : base.substr(0, g));
				}
				if (!canon.empty() && vistos.insert(canon).second) {
					grupo_origenes.push_back(canon);
				}
			}
		}
		if (grupo_origenes.empty()) {
			throw Error(XT_E_INCOMPATIBLE, "El modelo de grupo no indica sus idiomas de origen.");
		}
	}
	const fs::path trabajo = staging / L"_marian";
	t.etapa("extrayendo", "Extrayendo pesos Marian (" + std::to_string(npz->tamano / (1024 * 1024)) + " MB)...");
	zip.extraer(*npz, trabajo / L"model.npz", &t.cancelacion);
	std::vector<fs::path> rutas_vocab;
	for (size_t i = 0; i < vocabs.size(); ++i) {
		const EntradaZip* v = zip.buscar(raiz + vocabs[i]);
		if (!v) {
			throw Error(XT_E_CORRUPT, "Falta el vocabulario " + vocabs[i]);
		}
		const fs::path p = trabajo / a_wide("vocab" + std::to_string(i) + ".yml");
		zip.extraer(*v, p, &t.cancelacion);
		rutas_vocab.push_back(p);
	}
	zip.extraer(*spm_o, staging / L"source.spm", &t.cancelacion);
	zip.extraer(*spm_d, staging / L"target.spm", &t.cancelacion);
	if (e.destino == "*") {
		// Modelo de grupo con varios destinos: los símbolos >>xxx<< del vocabulario de destino (o, si el
		// vocabulario no los tiene, los del README y su línea «target language(s)»).
		std::vector<std::string> ids;
		for (const auto& tk : cargar_vocab_marian(rutas_vocab.back())) {
			if (tk.size() > 4 && tk.compare(0, 2, ">>") == 0 && tk.compare(tk.size() - 2, 2, "<<") == 0) {
				ids.push_back(tk.substr(2, tk.size() - 4));
			}
		}
		if (ids.empty()) {
			ids = etiquetas_opus(readme);
		}
		if (ids.empty()) {
			const auto p = readme.find("target language(s):");
			if (p != std::string::npos) {
				const auto f = readme.find('\n', p);
				std::istringstream in(readme.substr(p + 19, f == std::string::npos ? std::string::npos : f - p - 19));
				std::string id;
				while (in >> id) {
					ids.push_back(id);
				}
			}
		}
		for (const auto& id : ids) {
			const auto g = id.find('_');
			std::string canon = normalizar_idioma(id);
			if (canon.empty()) {
				canon = normalizar_idioma(g == std::string::npos ? id : id.substr(0, g));
			}
			if (!canon.empty() && !grupo_tokens.contains(canon)) {
				grupo_tokens[canon] = ">>" + id + "<<";
			}
		}
		if (grupo_tokens.empty()) {
			throw Error(XT_E_INCOMPATIBLE, "El modelo de grupo no indica sus idiomas de destino.");
		}
	}
	for (const char* extra : {"README.md", "LICENSE"}) {
		if (const EntradaZip* z = zip.buscar(raiz + extra)) {
			zip.extraer(*z, staging / a_wide(extra), &t.cancelacion);
		}
	}
	const bool ssru = es_marian_ssru(trabajo / L"model.npz");
	ResultadoConversion rc;
	std::error_code ec;
	if (ssru) {
		// Estudiante tiny con decodificador SSRU: lo ejecuta el motor Marian propio, que usa los identificadores
		// de SentencePiece. Se comprueba que el vocabulario de Marian sigue exactamente ese orden.
		t.etapa("convirtiendo", "Cuantizando el modelo Marian tiny (int8)...");
		const fs::path spms[] = {staging / L"source.spm", staging / L"target.spm"};
		for (size_t i = 0; i < rutas_vocab.size(); ++i) {
			auto lineas = leer_lineas(rutas_vocab[i]);
			for (auto& l : lineas) {
				l = l.substr(0, l.find('\t'));
			}
			if (lineas != cargar_vocab_marian(spms[i])) {
				throw Error(XT_E_INCOMPATIBLE, "El vocabulario del modelo tiny no coincide con su SentencePiece.");
			}
		}
		if (e.origen == "*" || e.destino == "*" || !token.empty()) {
			throw Error(XT_E_INCOMPATIBLE, "Los modelos tiny con SSRU de varios idiomas no son compatibles.");
		}
		rc = cuantizar_marian_ssru(trabajo / L"model.npz", staging / L"model.intgemm.bin", &t.cancelacion);
		man["engine"] = "marian";
		man["model_file"] = "model.intgemm.bin";
	} else {
		t.etapa("convirtiendo", "Convirtiendo el modelo Marian a CTranslate2 (int8)...");
		rc = convertir_marian(trabajo / L"model.npz", rutas_vocab, staging / L"model", &t.cancelacion);
		man["ct2_dir"] = "model";
	}
	fs::remove_all(trabajo, ec);
	man["tokenizer"] = {{"type", "spm"}, {"source", "source.spm"}, {"target", "target.spm"}};
	man["preprocess"] = "opusmt";
	man["source_prefix"] = token;
	if (e.destino == "*" || e.origen == "*") {
		man["multilingual"] = "marian";
		if (e.destino == "*") {
			nlohmann::json destinos = nlohmann::json::array();
			for (auto it = grupo_tokens.begin(); it != grupo_tokens.end(); ++it) {
				destinos.push_back(it.key());
			}
			man["tgt_langs"] = destinos;
			man["lang_tokens"] = grupo_tokens;
		}
		if (e.origen == "*") {
			man["src_langs"] = grupo_origenes;
		}
		man["name"] = e.nombre;
	}
	man["architecture"] = rc.arquitectura;
	man["parameters"] = rc.parametros;
	man["shared_vocabulary"] = rc.vocabulario_compartido;
	man["converted_by"] = std::string("XeTranslate ") + XT_VERSION_STRING + (ssru ? " (cuantizador Marian SSRU nativo, int8)" : " (conversor Marian nativo, equivalente a CTranslate2 4.6.0, int8)");
}

void Instancia::preparar_fasttext(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo, const fs::path& staging,
	nlohmann::json& man) {
	(void)e;
	t.etapa("probando", "Comprobando el detector fastText...");
	std::error_code ec;
	fs::copy_file(archivo, staging / L"lid.176.ftz", fs::copy_options::overwrite_existing, ec);
	if (ec) {
		throw Error(XT_E_IO, "No se pudo copiar el detector: " + ec.message());
	}
	Detector prueba;
	std::string err;
	if (!prueba.cargar_fasttext(staging / L"lid.176.ftz", &err)) {
		throw Error(XT_E_CORRUPT, "El detector descargado no es válido: " + err);
	}
	man["file"] = "lid.176.ftz";
	man["src"] = "*";
	man["tgt"] = "*";
}

void Instancia::instalar_eld(Tarea& t, const EntradaCatalogo& e) {
	const std::string base = nombre_seguro(e.id);
	const fs::path tmp = dir_tmp_ / a_wide(base);
	const fs::path staging = dir_modelos_ / a_wide(base + ".staging-" + std::to_string(GetTickCount64()));
	std::error_code ec;
	try {
		descargar_archivos(t, e.archivos, tmp, staging);
		t.etapa("convirtiendo", "Preparando la base de datos del detector...");
		const fs::path paquete = staging / a_wide(e.archivos.at(0).value("name", ""));
		DetectorEld::convertir(paquete, staging / L"eld.bin", staging / L"LICENSE", &t.cancelacion);
		fs::remove(paquete, ec);
		t.etapa("probando", "Comprobando el detector...");
		Detector prueba;
		std::string err;
		if (!prueba.cargar_eld(staging / L"eld.bin", staging / L"lid.176.ftz", &err)) {
			throw Error(XT_E_CORRUPT, "El detector descargado no es válido: " + err);
		}
		if (prueba.detectar("El archivo no se pudo abrir", {}).idioma != "es") {
			throw Error(XT_E_CORRUPT, "El detector se cargó, pero no reconoce una frase de prueba.");
		}
		nlohmann::json man = {{"schema", 1}, {"id", e.id}, {"provider", e.proveedor}, {"family", e.familia}, {"engine", e.motor},
			{"src", "*"}, {"tgt", "*"}, {"version", e.version}, {"variant", e.variante}, {"license", e.licencia},
			{"installed_at", fecha_utc_iso()}, {"source_url", e.url}, {"download_size", e.tamano}, {"downloaded_files", e.archivos}};
		probar_y_activar(t, staging, man);
	} catch (...) {
		fs::remove_all(staging, ec);
		throw;
	}
	fs::remove_all(tmp, ec);
}

void Instancia::probar_y_activar(Tarea& t, const fs::path& staging, nlohmann::json& man) {
	comprobar_cancelacion(&t.cancelacion);
	// Inventario con sumas de cada archivo (para verificar y reparar después).
	nlohmann::json archivos = nlohmann::json::object();
	uint64_t total = 0;
	std::error_code ec;
	for (fs::recursive_directory_iterator it(staging, ec), fin; it != fin; it.increment(ec)) {
		if (!it->is_regular_file(ec)) {
			continue;
		}
		std::string rel = ruta_utf8(fs::relative(it->path(), staging, ec));
		std::replace(rel.begin(), rel.end(), '\\', '/');
		if (rel == "manifest.json") {
			continue;
		}
		t.etapa("verificando", "Calculando sumas: " + rel);
		const uint64_t tam = it->file_size(ec);
		archivos[rel] = {{"size", tam}, {"sha256", sha256_archivo(it->path(), &t.cancelacion)}};
		total += tam;
	}
	man["files"] = archivos;
	man["size_on_disk"] = total;
	escribir_atomico(staging / L"manifest.json", man.dump(2));

	const std::string id = man.value("id", "");
	ManifiestoModelo m = manifiesto_desde_json(man, staging);
	if (m.motor == "ctranslate2" || m.motor == "marian") {
		// Prueba de carga y traducción en una instancia temporal del motor.
		t.etapa("probando", "Probando el modelo...");
		ModeloCargado prueba(m, OpcionesMotor{1, 1, false});
		OpcionesDecodificacion op_prueba;
		op_prueba.haz = 1;
		op_prueba.max_longitud = 32;
		// Multilingües: inglés -> español si los admite; si no, el primer par que admita.
		const auto& os = m.origen == "*" ? m.idiomas_origen : std::vector<std::string>{m.origen};
		const auto& ds = m.destino == "*" ? m.idiomas_destino : std::vector<std::string>{m.destino};
		if (os.empty() || ds.empty()) {
			throw Error(XT_E_CORRUPT, "El modelo no indica qué idiomas admite.");
		}
		op_prueba.origen = m.admite_origen("en") ? "en" : os.front();
		op_prueba.destino = m.admite_destino("es") && op_prueba.origen != "es" ? "es" : ds.front();
		if (op_prueba.destino == op_prueba.origen && ds.size() > 1) {
			op_prueba.destino = ds[1];
		}
		auto r = prueba.traducir({"Hello world."}, op_prueba, &t.cancelacion);
		if (r.empty() || r[0].empty()) {
			throw Error(XT_E_CORRUPT, "El modelo se cargó pero no produjo ninguna traducción.");
		}
		man["test_load_ms"] = std::round(prueba.ms_carga());
		man["compute_type"] = prueba.tipo_calculo();
		escribir_atomico(staging / L"manifest.json", man.dump(2));
	}
	comprobar_cancelacion(&t.cancelacion);

	// Activación atómica: la versión anterior se conserva hasta que la nueva queda en su sitio.
	t.etapa("activando", "Activando el modelo...");
	const fs::path final = carpeta_modelo(id);
	fs::path anterior;
	modelos_.descargar(id);
	if (fs::exists(final, ec)) {
		anterior = final;
		anterior += a_wide(".anterior-" + std::to_string(GetTickCount64()));
		if (!MoveFileExW(final.c_str(), anterior.c_str(), 0)) {
			throw Error(XT_E_BUSY, "El modelo anterior está en uso; vuelva a intentarlo.");
		}
	}
	if (!MoveFileExW(staging.c_str(), final.c_str(), 0)) {
		if (!anterior.empty()) {
			MoveFileExW(anterior.c_str(), final.c_str(), 0);
		}
		throw Error(XT_E_IO, "No se pudo activar el modelo instalado.");
	}
	if (!anterior.empty()) {
		borrar_carpeta(anterior);
	}
	ManifiestoModelo activo = manifiesto_desde_json(man, final);
	registrar(activo);
	if (activo.motor == "fasttext" || activo.motor == "eldc") {
		cargar_detector_instalado();
	}
	t.dato("installed", id);
	t.dato("size_on_disk", total);
}

nlohmann::json Instancia::eliminar(const std::vector<std::string>& ids) {
	nlohmann::json r;
	r["schema"] = 1;
	r["results"] = nlohmann::json::array();
	std::lock_guard<std::mutex> l(cambios_m_);
	std::set<std::string> vistos;
	for (const auto& id : ids) {
		if (!vistos.insert(id).second) {
			continue; // repetido en la lista
		}
		ManifiestoModelo m;
		nlohmann::json e = {{"id", id}};
		if (!instalado(id, &m)) {
			e["ok"] = false;
			e["error_code"] = XT_E_MODEL_MISSING;
			e["error"] = "No está instalado.";
		} else if (tareas_.objetivo_en_curso(id)) {
			e["ok"] = false;
			e["error_code"] = XT_E_BUSY;
			e["error"] = "Hay una tarea en curso para este modelo.";
		} else {
			desregistrar(id);
			modelos_.descargar(id); // los trabajos en curso conservan su referencia hasta terminar
			if (m.motor == "fasttext") {
				detector_.descargar_fasttext();
			} else if (m.motor == "eldc") {
				detector_.descargar_eld();
			}
			const uint64_t tam = tamano_carpeta(m.carpeta);
			const bool ok = borrar_carpeta(m.carpeta);
			e["ok"] = ok;
			e["freed"] = ok ? tam : 0;
			if (!ok) {
				e["error_code"] = XT_E_IO;
				// Otro programa tiene abierto algún archivo: se marca para terminar de borrarlo al abrir la DLL otra vez.
				const bool marcado = marcar_para_eliminar(m.carpeta);
				e["pending"] = marcado;
				e["error"] = marcado ? "Hay archivos en uso; se terminará de borrar al reiniciar." : "No se pudo borrar la carpeta.";
				if (!marcado) {
					registrar(m);
					cargar_detector_instalado();
				}
			}
		}
		r["results"].push_back(e);
	}
	return r;
}

nlohmann::json Instancia::verificar(const std::string& id) {
	ManifiestoModelo m;
	if (!instalado(id, &m)) {
		throw Error(XT_E_MODEL_MISSING, "El modelo no está instalado: " + id);
	}
	nlohmann::json r;
	r["schema"] = 1;
	r["id"] = id;
	r["files"] = nlohmann::json::array();
	bool ok = true;
	const auto archivos = m.bruto.value("files", nlohmann::json::object());
	for (auto it = archivos.begin(); it != archivos.end(); ++it) {
		const fs::path p = m.carpeta / a_wide(it.key());
		nlohmann::json f = {{"file", it.key()}};
		std::error_code ec;
		if (!fs::exists(p, ec)) {
			f["ok"] = false;
			f["problem"] = "falta";
		} else if (fs::file_size(p, ec) != it.value().value("size", uint64_t{0})) {
			f["ok"] = false;
			f["problem"] = "tamaño distinto";
		} else if (sha256_archivo(p) != it.value().value("sha256", "")) {
			f["ok"] = false;
			f["problem"] = "suma SHA-256 distinta";
		} else {
			f["ok"] = true;
		}
		ok = ok && f["ok"].get<bool>();
		r["files"].push_back(f);
	}
	r["ok"] = ok && !archivos.empty();
	r["message"] = r["ok"].get<bool>() ? "El modelo está íntegro." : "El modelo está dañado; reinstálelo desde el catálogo o un paquete.";
	return r;
}

int64_t Instancia::exportar(const std::string& id, const fs::path& archivo) {
	ManifiestoModelo m;
	if (!instalado(id, &m)) {
		throw Error(XT_E_MODEL_MISSING, "El modelo no está instalado: " + id);
	}
	return tareas_.lanzar("export", id, 0, [m, archivo](Tarea& t) {
		t.etapa("exportando", "Creando paquete " + ruta_utf8(archivo.filename()));
		fs::path tmp = archivo;
		tmp += L".tmp";
		{
			EscritorZip zip(tmp);
			nlohmann::json pkg = {{"schema", 1}, {"format", "xtmodel"}, {"id", m.id}, {"created", fecha_utc_iso()},
				{"producer", std::string("XeTranslate ") + XT_VERSION_STRING}};
			zip.agregar_texto("xtpackage.json", pkg.dump(2));
			std::error_code ec;
			std::vector<fs::path> lista;
			for (fs::recursive_directory_iterator it(m.carpeta, ec), fin; it != fin; it.increment(ec)) {
				if (it->is_regular_file(ec)) {
					lista.push_back(it->path());
				}
			}
			size_t k = 0;
			for (const auto& p : lista) {
				comprobar_cancelacion(&t.cancelacion);
				std::string rel = ruta_utf8(fs::relative(p, m.carpeta, ec));
				std::replace(rel.begin(), rel.end(), '\\', '/');
				zip.agregar_archivo("model/" + rel, p);
				t.fraccion(static_cast<double>(++k) / static_cast<double>(lista.size()), rel);
			}
			zip.cerrar();
		}
		std::error_code ec;
		fs::remove(archivo, ec);
		fs::rename(tmp, archivo, ec);
		if (ec) {
			throw Error(XT_E_IO, "No se pudo escribir el paquete: " + ec.message());
		}
		t.dato("file", ruta_utf8(archivo));
	});
}

int64_t Instancia::importar(const fs::path& archivo) {
	std::error_code ec;
	if (!fs::exists(archivo, ec)) {
		throw Error(XT_E_NOT_FOUND, "No existe el archivo: " + ruta_utf8(archivo));
	}
	return tareas_.lanzar("import", ruta_utf8(archivo), 0, [this, archivo](Tarea& t) {
		t.etapa("verificando", "Comprobando el paquete...");
		LectorZip zip(archivo);
		const EntradaZip* pkg = zip.buscar("xtpackage.json");
		const EntradaZip* man = zip.buscar("model/manifest.json");
		if (!pkg || !man) {
			throw Error(XT_E_CORRUPT, "No es un paquete de XeTranslate (.xtmodel).");
		}
		auto jm = nlohmann::json::parse(zip.leer(*man, 4 << 20), nullptr, false);
		if (!jm.is_object() || jm.value("schema", 0) != 1 || jm.value("id", "").empty()) {
			throw Error(XT_E_CORRUPT, "Manifiesto del paquete no válido.");
		}
		const std::string motor = jm.value("engine", "");
		if (motor != "ctranslate2" && motor != "fasttext" && motor != "eldc" && motor != "marian") {
			throw Error(XT_E_INCOMPATIBLE, "Motor no soportado en el paquete: " + motor);
		}
		// Extensiones permitidas: datos de modelo, nunca código.
		const char* permitidas[] = {".bin", ".json", ".txt", ".spm", ".model", ".md", ".ftz", "LICENSE"};  // incluye modelos Firefox (.bin, .spm)
		const std::string id = jm["id"].get<std::string>();
		const fs::path staging = dir_modelos_ / a_wide(nombre_seguro(id) + ".staging-" + std::to_string(GetTickCount64()));
		try {
			for (const auto& e : zip.entradas()) {
				if (e.carpeta || e.nombre == "xtpackage.json") {
					continue;
				}
				if (!empieza_por(e.nombre, "model/") || !nombre_zip_seguro(e.nombre)) {
					throw Error(XT_E_CORRUPT, "Entrada no permitida en el paquete: " + e.nombre);
				}
				bool ok = false;
				for (const char* ext : permitidas) {
					ok = ok || termina_en(e.nombre, ext);
				}
				if (!ok) {
					throw Error(XT_E_CORRUPT, "Tipo de archivo no permitido en el paquete: " + e.nombre);
				}
				t.etapa("extrayendo", e.nombre);
				zip.extraer(e, staging / a_wide(e.nombre.substr(6)), &t.cancelacion);
			}
			// Comprueba las sumas declaradas antes de activar.
			for (auto it = jm["files"].begin(); it != jm["files"].end(); ++it) {
				const fs::path p = staging / a_wide(it.key());
				if (sha256_archivo(p, &t.cancelacion) != it.value().value("sha256", "")) {
					throw Error(XT_E_CORRUPT, "Suma SHA-256 incorrecta en el paquete: " + it.key());
				}
			}
			jm["imported_at"] = fecha_utc_iso();
			jm["imported_from"] = ruta_utf8(archivo.filename());
			probar_y_activar(t, staging, jm);
		} catch (...) {
			std::error_code ec2;
			fs::remove_all(staging, ec2);
			throw;
		}
	});
}

} // namespace xt
