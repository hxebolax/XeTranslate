// motor.cpp - Implementación del motor CTranslate2 + SentencePiece.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "motor.h"

#include <algorithm>
#include <fstream>

#include <ctranslate2/logging.h>
#include <ctranslate2/models/model_reader.h>
#include <ctranslate2/translator.h>
#include <sentencepiece_processor.h>

#include "idiomas.h"
#include "moses.h"
#include "motor_marian.h"

namespace xt {

namespace {

/// Lector de archivos del modelo con rutas Unicode (CTranslate2 abre rutas ANSI por defecto).
class LectorUnicode : public ctranslate2::models::ModelReader {
public:
	explicit LectorUnicode(fs::path dir) : dir_(std::move(dir)) {}
	std::string get_model_id() const override { return ruta_utf8(dir_); }
	std::unique_ptr<std::istream> get_file(const std::string& nombre, const bool binario) override {
		const fs::path p = dir_ / a_wide(nombre);
		auto f = std::make_unique<std::ifstream>(p, binario ? std::ios::in | std::ios::binary : std::ios::in);
		if (!f->is_open()) {
			return nullptr;
		}
		return f;
	}
private:
	fs::path dir_;
};

void iniciar_ct2_una_vez() {
	static std::once_flag f;
	std::call_once(f, [] {
		// Silencia el registro de CTranslate2: nunca se escriben textos del usuario.
		ctranslate2::set_log_level(ctranslate2::LogLevel::Off);
	});
}

bool es_control(char32_t c) {
	return c < 0x20 || (c >= 0x7F && c <= 0x9F) || c == 0xAD || (c >= 0x200B && c <= 0x200F) ||
		(c >= 0x202A && c <= 0x202E) || (c >= 0x2060 && c <= 0x2064) || c == 0xFEFF || (c >= 0xE000 && c <= 0xF8FF);
}

} // namespace

ManifiestoModelo manifiesto_desde_json(const nlohmann::json& j, const fs::path& carpeta) {
	ManifiestoModelo m;
	m.bruto = j;
	m.id = j.value("id", "");
	m.proveedor = j.value("provider", "");
	m.familia = j.value("family", m.proveedor);
	m.motor = j.value("engine", "ctranslate2");
	m.origen = j.value("src", "");
	m.destino = j.value("tgt", "");
	m.version = j.value("version", "");
	m.variante = j.value("variant", "");
	m.carpeta = carpeta;
	if (j.contains("tokenizer")) {
		const auto& t = j["tokenizer"];
		m.spm_origen = t.value("source", "");
		m.spm_destino = t.value("target", m.spm_origen);
		m.tipo_tokenizador = t.value("type", "spm");
	}
	m.carpeta_ct2 = j.value("ct2_dir", "model");
	m.prefijo_origen = j.value("source_prefix", "");
	m.preproceso = j.value("preprocess", "ninguno");
	m.tamano_disco = j.value("size_on_disk", uint64_t{0});
	return m;
}

std::string preprocesar_opusmt(std::string_view texto) {
	// Sustituciones de preprocess.sh (puntuación de ancho completo y comillas tipográficas).
	static const std::pair<char32_t, const char*> mapa[] = {
		{U'，', ","}, {U'、', ","}, {U'”', "\""}, {U'“', "\""}, {U'∶', ":"}, {U'：', ":"}, {U'？', "?"},
		{U'《', "\""}, {U'》', "\""}, {U'）', ")"}, {U'！', "!"}, {U'（', "("}, {U'；', ";"}, {U'１', "\""},
		{U'」', "\""}, {U'「', "\""}, {U'０', "0"}, {U'３', "3"}, {U'２', "2"}, {U'５', "5"}, {U'６', "6"},
		{U'９', "9"}, {U'７', "7"}, {U'８', "8"}, {U'４', "4"}, {U'～', "~"}, {U'’', "'"}, {U'…', "..."},
		{U'━', "-"}, {U'〈', "<"}, {U'〉', ">"}, {U'【', "["}, {U'】', "]"}, {U'％', "%"},
	};
	std::string o;
	o.reserve(texto.size());
	size_t i = 0;
	while (i < texto.size()) {
		const char32_t c = leer_cp(texto, i);
		if (c == U'。' || c == U'．') {
			o += ". ";
			// "s/。 */. /g": se consumen los espacios siguientes.
			while (i < texto.size() && texto[i] == ' ') {
				++i;
			}
			continue;
		}
		bool hecho = false;
		for (const auto& [k, v] : mapa) {
			if (c == k) {
				o += v;
				hecho = true;
				break;
			}
		}
		if (hecho) {
			continue;
		}
		if (es_control(c)) {
			o.push_back(' ');
			continue;
		}
		escribir_cp(o, c);
	}
	// Colapsa espacios y recorta (sed 's/  */ /g;s/^ *//g;s/ *$//g').
	std::string r;
	r.reserve(o.size());
	bool esp = false;
	for (char ch : o) {
		if (ch == ' ') {
			if (!esp) {
				r.push_back(' ');
			}
			esp = true;
		} else {
			r.push_back(ch);
			esp = false;
		}
	}
	return recortar(r);
}

struct ModeloCargado::Impl {
	std::unique_ptr<ctranslate2::Translator> traductor;
	sentencepiece::SentencePieceProcessor sp_origen;
	sentencepiece::SentencePieceProcessor sp_destino;
	bool mismo_spm = false;
	// Paquetes Argos con tokenización Moses + BPE (subword-nmt).
	std::unique_ptr<MosesTokenizador> moses_origen;
	std::unique_ptr<MosesTokenizador> moses_destino;
	std::unique_ptr<Bpe> bpe;
	// Modelos de Firefox (Marian + SSRU), con motor propio.
	std::unique_ptr<MotorMarian> marian;
};

static void cargar_spm(sentencepiece::SentencePieceProcessor& sp, const fs::path& p) {
	const std::string datos = leer_archivo(p, 64ull << 20);
	const auto st = sp.LoadFromSerializedProto(datos);
	if (!st.ok()) {
		throw Error(XT_E_CORRUPT, "Modelo SentencePiece no válido: " + ruta_utf8(p) + " (" + std::string(st.message()) + ")");
	}
}

ModeloCargado::ModeloCargado(const ManifiestoModelo& m, const OpcionesMotor& op) : impl_(std::make_unique<Impl>()), man_(m) {
	iniciar_ct2_una_vez();
	const double t0 = reloj_ms();
	if (man_.motor == "marian") {
		const std::string lex = man_.bruto.value("shortlist", "");
		const std::string modelo = man_.bruto.value("model_file", "");
		if (modelo.empty() || man_.spm_origen.empty()) {
			throw Error(XT_E_CORRUPT, "Manifiesto de modelo Firefox incompleto.");
		}
		try {
			impl_->marian = std::make_unique<MotorMarian>(man_.carpeta / a_wide(modelo), man_.carpeta / a_wide(man_.spm_origen),
				man_.carpeta / a_wide(man_.spm_destino.empty() ? man_.spm_origen : man_.spm_destino),
				lex.empty() ? fs::path() : man_.carpeta / a_wide(lex));
		} catch (const std::bad_alloc&) {
			throw Error(XT_E_NOMEM, "Memoria insuficiente para cargar el modelo " + man_.id);
		}
		tipo_calculo_ = "int8 (intgemm8 nativo)";
		ms_carga_ = reloj_ms() - t0;
		return;
	}
	if (man_.motor != "ctranslate2") {
		throw Error(XT_E_INCOMPATIBLE, "Motor no soportado: " + man_.motor);
	}
	if (man_.spm_origen.empty()) {
		throw Error(XT_E_CORRUPT, "El manifiesto no indica el tokenizador del modelo.");
	}
	if (man_.tipo_tokenizador == "bpe") {
		impl_->bpe = std::make_unique<Bpe>(leer_archivo(man_.carpeta / a_wide(man_.spm_origen), 64ull << 20));
		impl_->moses_origen = std::make_unique<MosesTokenizador>(idioma_base(man_.origen));
		impl_->moses_destino = std::make_unique<MosesTokenizador>(idioma_base(man_.destino));
	} else {
		cargar_spm(impl_->sp_origen, man_.carpeta / a_wide(man_.spm_origen));
		impl_->mismo_spm = man_.spm_destino.empty() || man_.spm_destino == man_.spm_origen;
		if (!impl_->mismo_spm) {
			cargar_spm(impl_->sp_destino, man_.carpeta / a_wide(man_.spm_destino));
		}
	}
	const fs::path dir = man_.carpeta / a_wide(man_.carpeta_ct2);
	auto crear = [&](ctranslate2::ComputeType tipo) {
		ctranslate2::models::ModelLoader cargador(std::make_shared<LectorUnicode>(dir));
		cargador.device = ctranslate2::Device::CPU;
		cargador.compute_type = tipo;
		cargador.num_replicas_per_device = std::max<size_t>(1, op.hilos_inter);
		ctranslate2::ReplicaPoolConfig cfg;
		cfg.num_threads_per_replica = std::max<size_t>(1, op.hilos_intra);
		cfg.max_queued_batches = 0;
		return std::make_unique<ctranslate2::Translator>(cargador, cfg);
	};
	try {
		if (op.forzar_float) {
			throw std::runtime_error("float forzado");
		}
		impl_->traductor = crear(ctranslate2::ComputeType::INT8);
		tipo_calculo_ = "int8";
	} catch (const std::bad_alloc&) {
		throw Error(XT_E_NOMEM, "Memoria insuficiente para cargar el modelo " + man_.id);
	} catch (const std::exception&) {
		// CPU sin soporte int8 eficiente o fallo concreto: se intenta en float32.
		try {
			impl_->traductor = crear(ctranslate2::ComputeType::FLOAT32);
			tipo_calculo_ = "float32";
		} catch (const std::bad_alloc&) {
			throw Error(XT_E_NOMEM, "Memoria insuficiente para cargar el modelo " + man_.id);
		} catch (const std::exception& e) {
			throw Error(XT_E_CORRUPT, "No se pudo cargar el modelo " + man_.id + ": " + e.what());
		}
	}
	ms_carga_ = reloj_ms() - t0;
}

ModeloCargado::~ModeloCargado() = default;

std::vector<std::string> ModeloCargado::tokenizar(const std::string& texto) const {
	std::vector<std::string> piezas;
	if (impl_->bpe) {
		piezas = impl_->bpe->segmentar(impl_->moses_origen->tokenizar(impl_->moses_origen->normalizar(texto)));
	} else {
		impl_->sp_origen.Encode(texto, &piezas);
	}
	if (!man_.prefijo_origen.empty()) {
		piezas.insert(piezas.begin(), man_.prefijo_origen);
	}
	return piezas;
}

std::vector<std::string> ModeloCargado::traducir(const std::vector<std::string>& frases, const OpcionesDecodificacion& op,
	const Cancelacion* c) {
	if (impl_->marian) {
		return impl_->marian->traducir(frases, op.max_longitud, c);
	}
	std::vector<std::string> salida(frases.size());
	std::vector<std::vector<std::string>> lote;
	std::vector<size_t> indices;
	size_t max_tokens = 0;
	for (size_t i = 0; i < frases.size(); ++i) {
		const std::string entrada = man_.preproceso == "opusmt" ? preprocesar_opusmt(frases[i]) : recortar(frases[i]);
		if (entrada.empty()) {
			continue;
		}
		auto t = tokenizar(entrada);
		if (t.empty()) {
			continue;
		}
		max_tokens = std::max(max_tokens, t.size());
		lote.push_back(std::move(t));
		indices.push_back(i);
	}
	if (lote.empty()) {
		return salida;
	}
	comprobar_cancelacion(c);
	ctranslate2::TranslationOptions to;
	to.beam_size = std::clamp<size_t>(op.haz, 1, 8);
	to.max_input_length = 512;
	// Límite proporcional a la entrada: evita bucles de repetición sin cortar frases legítimas.
	to.max_decoding_length = std::min<size_t>(op.max_longitud, max_tokens * 3 + 16);
	to.repetition_penalty = op.penalizacion_repeticion;
	to.no_repeat_ngram_size = op.sin_repetir_ngramas;
	to.disable_unk = true;
	to.return_scores = false;
	if (c && to.beam_size == 1) {
		// Con búsqueda voraz, CTranslate2 detiene la decodificación si el callback devuelve true.
		to.callback = [c](ctranslate2::GenerationStepResult) { return c->load(std::memory_order_relaxed); };
	}
	std::vector<ctranslate2::TranslationResult> res;
	try {
		res = impl_->traductor->translate_batch(lote, to);
	} catch (const std::bad_alloc&) {
		throw Error(XT_E_NOMEM, "Memoria insuficiente durante la traducción.");
	} catch (const std::exception& e) {
		throw Error(XT_E_INTERNAL, std::string("Error del motor de traducción: ") + e.what());
	}
	comprobar_cancelacion(c);
	for (size_t k = 0; k < res.size() && k < indices.size(); ++k) {
		const auto& hip = res[k].output();
		std::string texto;
		if (impl_->bpe) {
			texto = destokenizar_bpe(*impl_->moses_destino, hip);
		} else {
			auto& sp = impl_->mismo_spm ? impl_->sp_origen : impl_->sp_destino;
			sp.Decode(hip, &texto);
		}
		salida[indices[k]] = recortar(texto);
	}
	return salida;
}

// ---------------------------------------------------------------- GestorModelos

void GestorModelos::configurar(size_t max_cargados, const OpcionesMotor& op) {
	std::lock_guard<std::mutex> l(m_);
	const bool cambio_hilos = op.hilos_inter != op_.hilos_inter || op.hilos_intra != op_.hilos_intra || op.forzar_float != op_.forzar_float;
	max_cargados_ = std::max<size_t>(1, max_cargados);
	op_ = op;
	if (cambio_hilos) {
		// Los modelos en uso siguen vivos mientras haya trabajos que los referencien (shared_ptr).
		cargados_.clear();
		orden_.clear();
	}
	recortar_locked();
}

std::shared_ptr<ModeloCargado> GestorModelos::obtener(const ManifiestoModelo& m) {
	std::shared_future<std::shared_ptr<ModeloCargado>> futuro;
	std::shared_ptr<std::promise<std::shared_ptr<ModeloCargado>>> promesa;
	OpcionesMotor op;
	{
		std::lock_guard<std::mutex> l(m_);
		auto it = cargados_.find(m.id);
		if (it != cargados_.end()) {
			orden_.remove(m.id);
			orden_.push_front(m.id);
			return it->second;
		}
		auto ic = cargando_.find(m.id);
		if (ic != cargando_.end()) {
			futuro = ic->second;
		} else {
			promesa = std::make_shared<std::promise<std::shared_ptr<ModeloCargado>>>();
			futuro = promesa->get_future().share();
			cargando_[m.id] = futuro;
			op = op_;
		}
	}
	if (!promesa) {
		return futuro.get(); // otro hilo lo está cargando: se espera su resultado
	}
	try {
		auto modelo = std::make_shared<ModeloCargado>(m, op);
		{
			std::lock_guard<std::mutex> l(m_);
			cargando_.erase(m.id);
			cargados_[m.id] = modelo;
			orden_.remove(m.id);
			orden_.push_front(m.id);
			recortar_locked();
		}
		promesa->set_value(modelo);
		return modelo;
	} catch (...) {
		{
			std::lock_guard<std::mutex> l(m_);
			cargando_.erase(m.id);
		}
		promesa->set_exception(std::current_exception());
		throw;
	}
}

bool GestorModelos::cargado(const std::string& id) {
	std::lock_guard<std::mutex> l(m_);
	return cargados_.count(id) > 0;
}

void GestorModelos::recortar_locked() {
	while (cargados_.size() > max_cargados_ && !orden_.empty()) {
		const std::string viejo = orden_.back();
		orden_.pop_back();
		cargados_.erase(viejo);
	}
}

void GestorModelos::descargar(const std::string& id) {
	std::lock_guard<std::mutex> l(m_);
	cargados_.erase(id);
	orden_.remove(id);
}

void GestorModelos::descargar_todo() {
	std::lock_guard<std::mutex> l(m_);
	cargados_.clear();
	orden_.clear();
}

nlohmann::json GestorModelos::estado() {
	std::lock_guard<std::mutex> l(m_);
	nlohmann::json j = nlohmann::json::array();
	for (const auto& id : orden_) {
		auto& mod = cargados_[id];
		j.push_back({{"id", id}, {"compute_type", mod->tipo_calculo()}, {"load_ms", mod->ms_carga()}});
	}
	return j;
}

} // namespace xt
