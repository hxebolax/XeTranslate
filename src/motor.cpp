// motor.cpp - Implementación del motor CTranslate2 + SentencePiece.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "motor.h"

#include <algorithm>
#include <fstream>
#include <set>
#include <sstream>

#include <ctranslate2/logging.h>
#include <ctranslate2/models/model_reader.h>
#include <ctranslate2/translator.h>
#include <sentencepiece_processor.h>

#include "detector.h"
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
		m.multilingue = j.value("multilingual", "");
		if (j.contains("src_langs") && j["src_langs"].is_array()) {
			for (const auto& x : j["src_langs"]) {
				if (x.is_string()) {
					m.idiomas_origen.push_back(x.get<std::string>());
				}
			}
		}
		if (j.contains("tgt_langs") && j["tgt_langs"].is_array()) {
			for (const auto& x : j["tgt_langs"]) {
				if (x.is_string()) {
					m.idiomas_destino.push_back(x.get<std::string>());
				}
			}
		}
		if (j.contains("lang_tokens") && j["lang_tokens"].is_object()) {
			for (auto it = j["lang_tokens"].begin(); it != j["lang_tokens"].end(); ++it) {
				if (it.value().is_string()) {
					m.simbolos[it.key()] = it.value().get<std::string>();
				}
			}
		}
		return m;
	}

	bool ManifiestoModelo::admite_origen(const std::string& codigo) const {
		if (origen != "*") {
			return coincide_idioma(origen, codigo);
		}
		return std::any_of(idiomas_origen.begin(), idiomas_origen.end(), [&](const std::string& x) { return coincide_idioma(x, codigo); });
	}

	bool ManifiestoModelo::admite_destino(const std::string& codigo) const {
		if (destino != "*") {
			return coincide_idioma(destino, codigo);
		}
		return std::any_of(idiomas_destino.begin(), idiomas_destino.end(), [&](const std::string& x) { return coincide_idioma(x, codigo); });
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

namespace {

/// Modelos multilingües con símbolos de idioma en el vocabulario (los OPUS-MT de grupo van aparte).
bool es_multilingue_ct2(const std::string& tipo) {
	return tipo == "nllb" || tipo == "m2m100" || tipo == "small100";
}

/// Cierto si la pieza no tiene letras de escrituras distintas de la latina.
bool pieza_latina(const std::string& pieza) {
	const std::string e = escritura_dominante(pieza);
	if (!e.empty() && e != "Latn") {
		return false;
	}
	// escritura_dominante mira la mayoría: una sola letra de otra escritura también excluye la pieza.
	for (size_t i = 0; i < pieza.size();) {
		const char32_t c = leer_cp(pieza, i);
		if (c >= 0x370 && !(c >= 0x1E00 && c <= 0x1EFF) && !(c >= 0x2000 && c <= 0x2BFF)) {
			return false;
		}
	}
	return true;
}

/// Cierto si el idioma se escribe sin duda en letra latina en los modelos multilingües.
bool idioma_latino(const std::string& codigo) {
	static const std::set<std::string> dudosos = {"az", "bs", "ku", "sr", "tk", "uz", "tt", "kk", "mn", "ha", "ff", "ms"};
	const InfoIdioma* info = buscar_idioma(codigo);
	return info && info->escritura && std::string(info->escritura) == "Latn" && !dudosos.count(idioma_base(codigo));
}

} // namespace

void escribir_mapa_vocabulario(const fs::path& dir) {
	try {
		std::error_code ec;
		std::vector<std::string> tokens;
		const fs::path json = dir / L"shared_vocabulary.json";
		if (fs::exists(json, ec)) {
			tokens = nlohmann::json::parse(leer_archivo(json, 64ull << 20)).get<std::vector<std::string>>();
		} else {
			std::istringstream in(leer_archivo(dir / L"shared_vocabulary.txt", 64ull << 20));
			std::string l;
			while (std::getline(in, l)) {
				if (!l.empty() && l.back() == '\r') {
					l.pop_back();
				}
				tokens.push_back(l);
			}
		}
		// Una sola regla, con clave vacía: esas piezas son siempre candidatas.
		std::string mapa = "\t";
		size_t n = 0;
		for (const auto& tk : tokens) {
			if (tk.empty() || tk.find_first_of(" \t\r\n") != std::string::npos || !pieza_latina(tk)) {
				continue;
			}
			if (n++) {
				mapa.push_back(' ');
			}
			mapa += tk;
		}
		if (n < 1000 || n + 1000 > tokens.size()) {
			return;  // vocabulario inesperado o sin nada que ahorrar
		}
		mapa.push_back('\n');
		escribir_atomico(dir / L"vmap.txt", mapa);
	} catch (const std::exception&) {
		// Es solo una mejora de velocidad: sin el archivo el modelo funciona igual.
	}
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
	bool con_mapa = false;  // hay vmap.txt: vocabulario de salida reducido para escrituras latinas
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
	if (es_multilingue_ct2(man_.multilingue)) {
		std::error_code ec;
		if (!fs::exists(dir / L"vmap.txt", ec)) {
			escribir_mapa_vocabulario(dir);  // instalado con una versión anterior
		}
		impl_->con_mapa = fs::exists(dir / L"vmap.txt", ec);
	}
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

std::string ModeloCargado::simbolo(const std::string& codigo) const {
	auto it = man_.simbolos.find(codigo);
	if (it != man_.simbolos.end()) {
		return it->second;
	}
	for (const auto& [c, s] : man_.simbolos) {
		if (coincide_idioma(c, codigo)) {
			return s;
		}
	}
	throw Error(XT_E_NO_PAIR, "El modelo " + man_.id + " no admite el idioma " + nombre_idioma(codigo) + ".");
}

std::vector<std::string> ModeloCargado::tokenizar(const std::string& texto, const OpcionesDecodificacion& op) const {
	std::vector<std::string> piezas;
	if (impl_->bpe) {
		piezas = impl_->bpe->segmentar(impl_->moses_origen->tokenizar(impl_->moses_origen->normalizar(texto)));
	} else {
		impl_->sp_origen.Encode(texto, &piezas);
	}
	if (man_.multilingue == "nllb" || man_.multilingue == "m2m100") {
		// [símbolo del idioma de origen] + texto + </s> (estos modelos no añaden el fin de frase solos).
		if (piezas.size() > 500) {
			piezas.resize(500);
		}
		piezas.insert(piezas.begin(), simbolo(op.origen));
		piezas.push_back("</s>");
		return piezas;
	}
	if (man_.multilingue == "small100") {
		// SMaLL-100: el símbolo del idioma de DESTINO va en la entrada; la salida no lleva prefijo.
		if (piezas.size() > 500) {
			piezas.resize(500);
		}
		piezas.insert(piezas.begin(), simbolo(op.destino));
		piezas.push_back("</s>");
		return piezas;
	}
	if (man_.multilingue == "marian" && !man_.idiomas_destino.empty()) {
		// OPUS-MT de grupo: el idioma de destino se indica con >>xxx<< al principio. (Se mira la lista de
		// idiomas, no destino == "*": el modelo se carga con la copia de la ruta, que ya tiene el destino concreto.)
		piezas.insert(piezas.begin(), simbolo(op.destino));
		return piezas;
	}
	if (!man_.prefijo_origen.empty()) {
		piezas.insert(piezas.begin(), man_.prefijo_origen);
	}
	return piezas;
}

std::vector<std::string> ModeloCargado::prefijo_destino(const OpcionesDecodificacion& op) const {
	if (man_.multilingue == "nllb" || man_.multilingue == "m2m100") {
		return {simbolo(op.destino)};
	}
	return {};
}

std::vector<std::string> ModeloCargado::traducir(const std::vector<std::string>& frases, const OpcionesDecodificacion& op,
	const Cancelacion* c, std::vector<float>* puntuaciones) {
	if (impl_->marian) {
		if (man_.preproceso == "opusmt") {
			std::vector<std::string> limpias;
			limpias.reserve(frases.size());
			for (const auto& f : frases) {
				limpias.push_back(preprocesar_opusmt(f));
			}
			return impl_->marian->traducir(limpias, op.max_longitud, c, puntuaciones, op.rango_inicial, op.hilos_frases,
				op.fondo, op.al_terminar);
		}
		return impl_->marian->traducir(frases, op.max_longitud, c, puntuaciones, op.rango_inicial, op.hilos_frases,
			op.fondo, op.al_terminar);
	}
	if (op.al_terminar && frases.size() > 1) {
		// CTranslate2 entrega el lote entero de una vez: la primera frase va sola para tenerla cuanto antes.
		OpcionesDecodificacion simple = op;
		simple.al_terminar = {};
		std::vector<float> p1, p2;
		auto salida = traducir({frases.front()}, simple, c, puntuaciones ? &p1 : nullptr);
		op.al_terminar(0, salida.front());
		auto resto = traducir({frases.begin() + 1, frases.end()}, simple, c, puntuaciones ? &p2 : nullptr);
		salida.insert(salida.end(), std::make_move_iterator(resto.begin()), std::make_move_iterator(resto.end()));
		if (puntuaciones) {
			*puntuaciones = std::move(p1);
			puntuaciones->insert(puntuaciones->end(), p2.begin(), p2.end());
		}
		return salida;
	}
	if (puntuaciones) {
		puntuaciones->assign(frases.size(), 0.0f);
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
		auto t = tokenizar(entrada, op);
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
	// Con origen y destino en letra latina no hace falta puntuar las piezas de otras escrituras.
	to.use_vmap = impl_->con_mapa && idioma_latino(op.destino) &&
		std::all_of(lote.begin(), lote.end(), [](const std::vector<std::string>& l) {
			return std::all_of(l.begin(), l.end(), [](const std::string& p) { return pieza_latina(p); });
		});
	// La puntuación (log-probabilidad media) cuesta casi nada y da la confianza de cada traducción.
	to.return_scores = puntuaciones != nullptr;
	if (c && to.beam_size == 1) {
		// Con búsqueda voraz, CTranslate2 detiene la decodificación si el callback devuelve true.
		to.callback = [c](ctranslate2::GenerationStepResult) { return c->load(std::memory_order_relaxed); };
	}
	std::vector<ctranslate2::TranslationResult> res;
	const auto prefijo = prefijo_destino(op);
	try {
		if (prefijo.empty()) {
			res = impl_->traductor->translate_batch(lote, to);
		} else {
			res = impl_->traductor->translate_batch(lote, std::vector<std::vector<std::string>>(lote.size(), prefijo), to);
		}
	} catch (const std::bad_alloc&) {
		throw Error(XT_E_NOMEM, "Memoria insuficiente durante la traducción.");
	} catch (const std::exception& e) {
		throw Error(XT_E_INTERNAL, std::string("Error del motor de traducción: ") + e.what());
	}
	comprobar_cancelacion(c);
	for (size_t k = 0; k < res.size() && k < indices.size(); ++k) {
		auto hip = res[k].output();
		if (!prefijo.empty() && !hip.empty() && hip.front() == prefijo.front()) {
			hip.erase(hip.begin());  // la salida empieza por el símbolo del idioma de destino
		}
		std::string texto;
		if (impl_->bpe) {
			texto = destokenizar_bpe(*impl_->moses_destino, hip);
		} else {
			auto& sp = impl_->mismo_spm ? impl_->sp_origen : impl_->sp_destino;
			sp.Decode(hip, &texto);
		}
				salida[indices[k]] = recortar(texto);
				if (puntuaciones && res[k].has_scores()) {
					(*puntuaciones)[indices[k]] = res[k].score();
				}
			}
			return salida;
		}

		std::vector<Alternativa> ModeloCargado::alternativas(const std::string& frase, size_t n, const OpcionesDecodificacion& op0,
			const Cancelacion* c) {
			n = std::clamp<size_t>(n, 1, 8);
			std::vector<Alternativa> r;
			auto anadir = [&](const std::string& t, float p) {
				if (t.empty()) {
					return;
				}
				for (const auto& a : r) {
					if (a.texto == t) {
						return;
					}
				}
				r.push_back({t, p});
			};
			if (impl_->marian) {
				// Motor voraz: cada alternativa empieza por uno de los primeros tokens más probables.
				for (size_t k = 0; k < n + 3 && r.size() < n; ++k) {
					std::vector<float> p;
					auto t = impl_->marian->traducir({man_.preproceso == "opusmt" ? preprocesar_opusmt(frase) : frase}, op0.max_longitud, c, &p, k);
					const float pu = p.empty() ? 0.0f : p[0];
					// Forzar un primer token poco probable puede dar frases sin sentido: solo se aceptan las
					// alternativas cercanas en probabilidad a la mejor.
					if (!r.empty() && pu < r.front().puntuacion - 0.6f) {
						continue;
					}
					anadir(t.empty() ? "" : t[0], pu);
				}
				return r;
			}
			const std::string entrada = man_.preproceso == "opusmt" ? preprocesar_opusmt(frase) : recortar(frase);
			auto toks = tokenizar(entrada, op0);
			if (toks.empty()) {
				return r;
			}
			const auto prefijo = prefijo_destino(op0);
			ctranslate2::TranslationOptions to;
			to.beam_size = std::max<size_t>(n + 1, 4);
			to.num_hypotheses = n + 1;
			to.max_input_length = 512;
			to.max_decoding_length = std::min<size_t>(op0.max_longitud, toks.size() * 3 + 16);
			to.disable_unk = true;
			to.return_scores = true;
			std::vector<ctranslate2::TranslationResult> res;
			try {
				res = prefijo.empty() ? impl_->traductor->translate_batch({toks}, to)
					: impl_->traductor->translate_batch({toks}, {prefijo}, to);
			} catch (const std::bad_alloc&) {
				throw Error(XT_E_NOMEM, "Memoria insuficiente durante la traducción.");
			} catch (const std::exception& e) {
				throw Error(XT_E_INTERNAL, std::string("Error del motor de traducción: ") + e.what());
			}
			comprobar_cancelacion(c);
			if (res.empty()) {
				return r;
			}
			for (size_t h = 0; h < res[0].hypotheses.size(); ++h) {
				std::string texto;
				auto hip = res[0].hypotheses[h];
				if (!prefijo.empty() && !hip.empty() && hip.front() == prefijo.front()) {
					hip.erase(hip.begin());
				}
				if (impl_->bpe) {
					texto = destokenizar_bpe(*impl_->moses_destino, hip);
				} else {
					auto& sp = impl_->mismo_spm ? impl_->sp_origen : impl_->sp_destino;
					sp.Decode(hip, &texto);
				}
				anadir(recortar(texto), h < res[0].scores.size() ? res[0].scores[h] : 0.0f);
				if (r.size() >= n) {
					break;
				}
			}
			return r;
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
			ultimo_uso_[m.id] = reloj_ms();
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
			ultimo_uso_[m.id] = reloj_ms();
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
	ultimo_uso_.clear();
}

size_t GestorModelos::descargar_inactivos(double ms) {
	std::lock_guard<std::mutex> l(m_);
	const double ahora = reloj_ms();
	std::vector<std::string> viejos;
	for (const auto& [id, t] : ultimo_uso_) {
		if (ahora - t > ms && cargados_.count(id)) {
			viejos.push_back(id);
		}
	}
	for (const auto& id : viejos) {
		// Un trabajo en curso conserva su shared_ptr: el modelo se libera cuando termina.
		cargados_.erase(id);
		orden_.remove(id);
		ultimo_uso_.erase(id);
	}
	return viejos.size();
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
