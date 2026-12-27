// motor_marian.cpp - Inferencia de estudiantes Marian (Transformer + SSRU, int8): Firefox y OPUS-MT tiny.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "motor_marian.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <exception>
#include <map>
#include <mutex>
#include <thread>
#include <unordered_map>

#include <dnnl.h>
#include <sentencepiece_processor.h>

namespace xt {

namespace {

constexpr uint64_t kTipoFloat32 = 0x0404;   // marian::Type::float32
constexpr uint64_t kTipoIntgemm8 = 0x4101;  // marian::Type::intgemm8 (int8 con multiplicador al final)
constexpr uint64_t kMagiaShortlist = 0xF11A48D5013417F5ull;
constexpr float kEpsLayerNorm = 1e-6f;      // layers/generic.h: layerNorm(..., 1e-6f)

/// Matriz cuantizada int8 en disposición [salida][entrada] (lo que guarda intgemm: W traspuesta).
struct MatrizQ {
	std::vector<int8_t> w;
	int64_t n = 0;   // filas (salida)
	int64_t k = 0;   // columnas (entrada)
	float escala = 1.0f;  // valor_int = round(w_real * escala)
};

struct Elemento {
	uint64_t tipo = 0;
	std::vector<int> forma;
	std::string datos;
};

/// Memoria de trabajo por llamada (los hilos no comparten nada mutable).
struct Trabajo {
	std::vector<int8_t> xq;
	std::vector<float> escalas;
	std::vector<int32_t> c;
};

/// y[M x N] = x[M x K] · W^T + b con activaciones cuantizadas por fila (int8 dinámico).
void lineal(const float* x, int64_t m, const MatrizQ& w, const float* b, float* y, Trabajo& t) {
	const int64_t k = w.k;
	const int64_t n = w.n;
	t.xq.resize(static_cast<size_t>(m * k));
	t.escalas.resize(static_cast<size_t>(m));
	t.c.resize(static_cast<size_t>(m * n));
	for (int64_t i = 0; i < m; ++i) {
		const float* fila = x + i * k;
		float amax = 0.0f;
		for (int64_t j = 0; j < k; ++j) {
			amax = std::max(amax, std::fabs(fila[j]));
		}
		const float s = amax > 0.0f ? 127.0f / amax : 1.0f;
		t.escalas[static_cast<size_t>(i)] = s;
		int8_t* q = t.xq.data() + i * k;
		for (int64_t j = 0; j < k; ++j) {
			q[j] = static_cast<int8_t>(std::lrintf(fila[j] * s));
		}
	}
	const int32_t co = 0;
	const dnnl_status_t st = dnnl_gemm_s8s8s32('N', 'T', 'F', m, n, k, 1.0f, t.xq.data(), k, 0, w.w.data(), k, 0, 0.0f,
		t.c.data(), n, &co);
	if (st != dnnl_success) {
		throw Error(XT_E_INTERNAL, "Fallo en la multiplicación int8 de oneDNN.");
	}
	for (int64_t i = 0; i < m; ++i) {
		const float f = 1.0f / (t.escalas[static_cast<size_t>(i)] * w.escala);
		const int32_t* ci = t.c.data() + i * n;
		float* yi = y + i * n;
		for (int64_t j = 0; j < n; ++j) {
			yi[j] = static_cast<float>(ci[j]) * f + (b ? b[j] : 0.0f);
		}
	}
}

void norma_capa(float* x, int64_t filas, int64_t d, const std::vector<float>& gamma, const std::vector<float>& beta) {
	for (int64_t i = 0; i < filas; ++i) {
		float* f = x + i * d;
		double media = 0.0;
		for (int64_t j = 0; j < d; ++j) {
			media += f[j];
		}
		media /= static_cast<double>(d);
		double var = 0.0;
		for (int64_t j = 0; j < d; ++j) {
			const double z = f[j] - media;
			var += z * z;
		}
		const float inv = 1.0f / std::sqrt(static_cast<float>(var / static_cast<double>(d)) + kEpsLayerNorm);
		for (int64_t j = 0; j < d; ++j) {
			f[j] = gamma[static_cast<size_t>(j)] * (static_cast<float>(f[j] - media) * inv) + beta[static_cast<size_t>(j)];
		}
	}
}

/// Atención multicabeza: q [tq x d], k y v [s x d] -> salida [tq x d] (antes de Wo).
void atencion(const float* q, int64_t tq, const float* k, const float* v, int64_t s, int64_t d, int cabezas, float* salida) {
	const int64_t dh = d / cabezas;
	const float escala = 1.0f / std::sqrt(static_cast<float>(dh));
	std::vector<float> p(static_cast<size_t>(s));
	for (int h = 0; h < cabezas; ++h) {
		for (int64_t i = 0; i < tq; ++i) {
			const float* qi = q + i * d + h * dh;
			float maximo = -1e30f;
			for (int64_t j = 0; j < s; ++j) {
				const float* kj = k + j * d + h * dh;
				float z = 0.0f;
				for (int64_t e = 0; e < dh; ++e) {
					z += qi[e] * kj[e];
				}
				z *= escala;
				p[static_cast<size_t>(j)] = z;
				maximo = std::max(maximo, z);
			}
			float suma = 0.0f;
			for (int64_t j = 0; j < s; ++j) {
				p[static_cast<size_t>(j)] = std::exp(p[static_cast<size_t>(j)] - maximo);
				suma += p[static_cast<size_t>(j)];
			}
			float* oi = salida + i * d + h * dh;
			std::fill(oi, oi + dh, 0.0f);
			for (int64_t j = 0; j < s; ++j) {
				const float w = p[static_cast<size_t>(j)] / suma;
				const float* vj = v + j * d + h * dh;
				for (int64_t e = 0; e < dh; ++e) {
					oi[e] += w * vj[e];
				}
			}
		}
	}
}

float sigmoide(float x) {
	return 1.0f / (1.0f + std::exp(-x));
}

} // namespace

struct MotorMarian::Impl {
	int64_t d = 0;
	int cabezas = 8;
	int capas_enc = 0;
	int capas_dec = 0;
	int64_t vocab = 0;              // vocabulario de destino
	MatrizQ wemb;                   // [vocab x d], también capa de salida (tied-embeddings o tied-embeddings-all)
	MatrizQ wemb_origen;            // embeddings del codificador si son distintos (vacía si se comparten)
	bool swish = false;             // activación de las FFN: relu (Firefox) o swish (OPUS-MT tiny)
	std::vector<float> logit_b;     // [vocab]
	struct Atencion {
		MatrizQ wq, wk, wv, wo;
		std::vector<float> bq, bk, bv, bo, ln_g, ln_b;
	};
	struct Ffn {
		MatrizQ w1, w2;
		std::vector<float> b1, b2, ln_g, ln_b;
	};
	struct Ssru {
		MatrizQ w, wf;
		std::vector<float> bf, ln_g, ln_b;
	};
	struct CapaEnc {
		Atencion self;
		Ffn ffn;
	};
	struct CapaDec {
		Ssru rnn;
		Atencion ctx;
		Ffn ffn;
	};
	std::vector<CapaEnc> enc;
	std::vector<CapaDec> dec;
	sentencepiece::SentencePieceProcessor sp_origen;
	sentencepiece::SentencePieceProcessor sp_destino;
	bool mismo_vocab = true;
	int eos_origen = 0;
	int eos_destino = 0;
	// Shortlist léxica.
	bool con_lista = false;
	uint64_t primeros = 0;
	std::vector<uint64_t> desplazamientos;
	std::vector<uint32_t> listas;
	std::string arquitectura;

	std::vector<float> posicion(int64_t p) const {
		// node_initializers.cpp: sinusoidalPositionEmbeddings (fórmula propia de Marian).
		std::vector<float> v(static_cast<size_t>(d));
		const float escalas = static_cast<float>(d) / 2.0f;
		const float incremento = std::log(10000.0f) / (escalas - 1.0f);
		for (int i = 0; i < static_cast<int>(escalas); ++i) {
			const float a = static_cast<float>(p) * std::exp(static_cast<float>(i) * -incremento);
			v[static_cast<size_t>(i)] = std::sin(a);
			v[static_cast<size_t>(static_cast<int>(escalas) + i)] = std::cos(a);
		}
		return v;
	}

	const MatrizQ& tabla_origen() const { return wemb_origen.w.empty() ? wemb : wemb_origen; }

	void activar(std::vector<float>& h) const {
		if (swish) {
			for (float& z : h) {
				z *= sigmoide(z);
			}
		} else {
			for (float& z : h) {
				z = std::max(z, 0.0f);
			}
		}
	}

	void embedding(const MatrizQ& tabla, int id, float* salida) const {
		const float f = 1.0f / tabla.escala;
		const int8_t* fila = tabla.w.data() + static_cast<int64_t>(id) * d;
		for (int64_t j = 0; j < d; ++j) {
			salida[j] = static_cast<float>(fila[j]) * f;
		}
	}
};

namespace {

std::map<std::string, Elemento> leer_binario_marian(const fs::path& p) {
	const std::string b = leer_archivo(p, 2ull << 30);
	size_t pos = 0;
	auto u64 = [&]() {
		if (pos + 8 > b.size()) {
			throw Error(XT_E_CORRUPT, "Modelo Marian truncado.");
		}
		uint64_t v;
		std::memcpy(&v, b.data() + pos, 8);
		pos += 8;
		return v;
	};
	if (u64() != 1) {
		throw Error(XT_E_INCOMPATIBLE, "Versión de archivo binario Marian no soportada.");
	}
	const uint64_t n = u64();
	if (n == 0 || n > 100000) {
		throw Error(XT_E_CORRUPT, "Número de tensores del modelo fuera de rango.");
	}
	struct Cab {
		uint64_t nombre, tipo, forma, datos;
	};
	std::vector<Cab> cab(static_cast<size_t>(n));
	for (auto& c : cab) {
		c.nombre = u64();
		c.tipo = u64();
		c.forma = u64();
		c.datos = u64();
	}
	std::vector<std::string> nombres;
	for (const auto& c : cab) {
		if (c.nombre == 0 || pos + c.nombre > b.size()) {
			throw Error(XT_E_CORRUPT, "Nombre de tensor no válido.");
		}
		nombres.emplace_back(b.data() + pos, static_cast<size_t>(c.nombre - 1));
		pos += static_cast<size_t>(c.nombre);
	}
	std::vector<std::vector<int>> formas;
	for (const auto& c : cab) {
		if (c.forma > 8 || pos + c.forma * 4 > b.size()) {
			throw Error(XT_E_CORRUPT, "Forma de tensor no válida.");
		}
		std::vector<int> f(static_cast<size_t>(c.forma));
		std::memcpy(f.data(), b.data() + pos, static_cast<size_t>(c.forma * 4));
		pos += static_cast<size_t>(c.forma * 4);
		formas.push_back(std::move(f));
	}
	const uint64_t relleno = u64();
	pos += static_cast<size_t>(relleno);
	std::map<std::string, Elemento> r;
	for (size_t i = 0; i < cab.size(); ++i) {
		if (pos + cab[i].datos > b.size()) {
			throw Error(XT_E_CORRUPT, "Datos de tensor truncados.");
		}
		Elemento e;
		e.tipo = cab[i].tipo;
		e.forma = formas[i];
		e.datos.assign(b.data() + pos, static_cast<size_t>(cab[i].datos));
		pos += static_cast<size_t>(cab[i].datos);
		r[nombres[i]] = std::move(e);
	}
	return r;
}

int64_t elementos(const Elemento& e) {
	int64_t n = 1;
	for (int x : e.forma) {
		if (x <= 0) {
			throw Error(XT_E_CORRUPT, "Dimensión de tensor no válida.");
		}
		n *= x;
	}
	return n;
}

} // namespace

MotorMarian::MotorMarian(const fs::path& modelo, const fs::path& spm_o, const fs::path& spm_d, const fs::path& lex)
	: impl_(std::make_unique<Impl>()) {
	auto& m = *impl_;
	auto items = leer_binario_marian(modelo);
	auto obtener = [&](const std::string& n) -> const Elemento& {
		auto it = items.find(n);
		if (it == items.end()) {
			throw Error(XT_E_INCOMPATIBLE, "Falta el tensor '" + n + "' en el modelo Marian.");
		}
		return it->second;
	};
	// Configuración embebida.
	std::map<std::string, std::string> cfg;
	{
		const auto& e = obtener("special:model.yml");
		std::string y = e.datos;
		size_t ini = 0;
		while (ini < y.size()) {
			size_t fin = y.find('\n', ini);
			if (fin == std::string::npos) {
				fin = y.size();
			}
			const std::string l = y.substr(ini, fin - ini);
			ini = fin + 1;
			const auto p = l.find(':');
			if (p != std::string::npos && !l.empty() && l[0] != ' ' && l[0] != '-') {
				cfg[recortar(l.substr(0, p))] = recortar(l.substr(p + 1));
			}
		}
	}
	auto exigir = [&](const std::string& k, const std::string& v) {
		if (cfg[k] != v) {
			throw Error(XT_E_INCOMPATIBLE, "Configuración Marian no soportada: " + k + "=" + cfg[k] + " (se esperaba " + v + ").");
		}
	};
	exigir("type", "transformer");
	exigir("transformer-decoder-autoreg", "rnn");
	exigir("dec-cell", "ssru");
	m.swish = cfg["transformer-ffn-activation"] == "swish";
	if (!m.swish) {
		exigir("transformer-ffn-activation", "relu");
	}
	exigir("transformer-preprocess", "\"\"");
	exigir("transformer-postprocess", "dan");
	// Embeddings compartidos por los dos lados o, si no, los de destino compartidos con la capa de salida.
	const bool separados = cfg["tied-embeddings-all"] != "true";
	if (separados) {
		exigir("tied-embeddings", "true");
	}
	if (cfg["transformer-postprocess-emb"] != "d" || (cfg.count("layer-normalization") && cfg["layer-normalization"] != "false")) {
		throw Error(XT_E_INCOMPATIBLE, "Variante de modelo Marian no soportada.");
	}
	m.capas_enc = std::atoi(cfg["enc-depth"].c_str());
	m.capas_dec = std::atoi(cfg["dec-depth"].c_str());
	m.cabezas = std::atoi(cfg["transformer-heads"].c_str());
	m.d = std::atoi(cfg["dim-emb"].c_str());
	if (m.capas_enc <= 0 || m.capas_enc > 32 || m.capas_dec <= 0 || m.capas_dec > 32 || m.cabezas <= 0 || m.d <= 0 || m.d % m.cabezas) {
		throw Error(XT_E_CORRUPT, "Dimensiones del modelo de Firefox fuera de rango.");
	}

	auto matriz = [&](const std::string& n, int64_t entrada, int64_t salida) {
		const auto& e = obtener(n);
		if (e.tipo != kTipoIntgemm8 || e.forma.size() != 2 || e.forma[0] != entrada || e.forma[1] != salida) {
			throw Error(XT_E_INCOMPATIBLE, "Tensor '" + n + "' con tipo o forma inesperados.");
		}
		const int64_t total = elementos(e);
		if (static_cast<int64_t>(e.datos.size()) < total + 4) {
			throw Error(XT_E_CORRUPT, "Tensor '" + n + "' truncado.");
		}
		MatrizQ q;
		q.n = salida;   // intgemm guarda la matriz traspuesta: [salida][entrada]
		q.k = entrada;
		q.w.resize(static_cast<size_t>(total));
		std::memcpy(q.w.data(), e.datos.data(), static_cast<size_t>(total));
		std::memcpy(&q.escala, e.datos.data() + total, 4);
		if (!(q.escala > 0.0f) || !std::isfinite(q.escala)) {
			throw Error(XT_E_CORRUPT, "Multiplicador de cuantización no válido en '" + n + "'.");
		}
		return q;
	};
	auto vector = [&](const std::string& n, int64_t tam) {
		const auto& e = obtener(n);
		if (e.tipo != kTipoFloat32 || elementos(e) != tam || static_cast<int64_t>(e.datos.size()) < tam * 4) {
			throw Error(XT_E_INCOMPATIBLE, "Vector '" + n + "' con tipo o tamaño inesperados.");
		}
		std::vector<float> v(static_cast<size_t>(tam));
		std::memcpy(v.data(), e.datos.data(), static_cast<size_t>(tam * 4));
		return v;
	};
	auto embeddings_de = [&](const std::string& nombre) {
		const auto& e = obtener(nombre);
		if (e.forma.size() != 2 || e.forma[1] != m.d) {
			throw Error(XT_E_CORRUPT, "Embeddings con forma inesperada.");
		}
		// Wemb se guarda en orden [vocab][d] (no traspuesta), con el multiplicador al final.
		MatrizQ q;
		q.n = e.forma[0];
		q.k = m.d;
		const int64_t total = elementos(e);
		if (e.tipo != kTipoIntgemm8 || static_cast<int64_t>(e.datos.size()) < total + 4) {
			throw Error(XT_E_INCOMPATIBLE, "Embeddings no cuantizados intgemm8.");
		}
		q.w.assign(reinterpret_cast<const int8_t*>(e.datos.data()), reinterpret_cast<const int8_t*>(e.datos.data()) + total);
		std::memcpy(&q.escala, e.datos.data() + total, 4);
		if (!(q.escala > 0.0f) || !std::isfinite(q.escala)) {
			throw Error(XT_E_CORRUPT, "Multiplicador de cuantización no válido en '" + nombre + "'.");
		}
		return q;
	};
	m.wemb = embeddings_de(separados ? "decoder_Wemb" : "Wemb");
	m.vocab = m.wemb.n;
	if (separados) {
		m.wemb_origen = embeddings_de("encoder_Wemb");
	}
	m.logit_b = vector("decoder_ff_logit_out_b", m.vocab);
	auto atencion_de = [&](const std::string& p) {
		Impl::Atencion a;
		a.wq = matriz(p + "_Wq", m.d, m.d);
		a.wk = matriz(p + "_Wk", m.d, m.d);
		a.wv = matriz(p + "_Wv", m.d, m.d);
		a.wo = matriz(p + "_Wo", m.d, m.d);
		a.bq = vector(p + "_bq", m.d);
		a.bk = vector(p + "_bk", m.d);
		a.bv = vector(p + "_bv", m.d);
		a.bo = vector(p + "_bo", m.d);
		a.ln_g = vector(p + "_Wo_ln_scale", m.d);
		a.ln_b = vector(p + "_Wo_ln_bias", m.d);
		return a;
	};
	auto ffn_de = [&](const std::string& p) {
		Impl::Ffn f;
		const auto& w1 = obtener(p + "_W1");
		if (w1.forma.size() != 2) {
			throw Error(XT_E_CORRUPT, "FFN con forma inesperada.");
		}
		const int64_t interna = w1.forma[1];
		f.w1 = matriz(p + "_W1", m.d, interna);
		f.w2 = matriz(p + "_W2", interna, m.d);
		f.b1 = vector(p + "_b1", interna);
		f.b2 = vector(p + "_b2", m.d);
		f.ln_g = vector(p + "_ffn_ln_scale", m.d);
		f.ln_b = vector(p + "_ffn_ln_bias", m.d);
		return f;
	};
	for (int i = 1; i <= m.capas_enc; ++i) {
		const std::string p = "encoder_l" + std::to_string(i);
		m.enc.push_back({atencion_de(p + "_self"), ffn_de(p + "_ffn")});
	}
	for (int i = 1; i <= m.capas_dec; ++i) {
		const std::string p = "decoder_l" + std::to_string(i);
		Impl::CapaDec c;
		c.rnn.w = matriz(p + "_rnn_W", m.d, m.d);
		c.rnn.wf = matriz(p + "_rnn_Wf", m.d, m.d);
		c.rnn.bf = vector(p + "_rnn_bf", m.d);
		c.rnn.ln_g = vector(p + "_rnn_ffn_ln_scale", m.d);
		c.rnn.ln_b = vector(p + "_rnn_ffn_ln_bias", m.d);
		c.ctx = atencion_de(p + "_context");
		c.ffn = ffn_de(p + "_ffn");
		m.dec.push_back(std::move(c));
	}

	// Vocabularios SentencePiece: Marian usa directamente los identificadores del modelo spm.
	auto cargar = [](sentencepiece::SentencePieceProcessor& sp, const fs::path& p) {
		const std::string datos = leer_archivo(p, 64ull << 20);
		const auto st = sp.LoadFromSerializedProto(datos);
		if (!st.ok()) {
			throw Error(XT_E_CORRUPT, "Vocabulario SentencePiece no válido: " + ruta_utf8(p));
		}
	};
	cargar(m.sp_origen, spm_o);
	m.mismo_vocab = spm_d.empty() || spm_d == spm_o;
	if (!m.mismo_vocab) {
		cargar(m.sp_destino, spm_d);
	}
	auto& spd = m.mismo_vocab ? m.sp_origen : m.sp_destino;
	m.eos_origen = m.sp_origen.PieceToId("</s>");
	m.eos_destino = spd.PieceToId("</s>");
	if (m.sp_origen.GetPieceSize() != m.tabla_origen().n) {
		throw Error(XT_E_CORRUPT, "El vocabulario de origen no coincide con el modelo (" + std::to_string(m.sp_origen.GetPieceSize()) +
			" frente a " + std::to_string(m.tabla_origen().n) + ").");
	}
	if (spd.GetPieceSize() != m.vocab) {
		throw Error(XT_E_CORRUPT, "El vocabulario no coincide con el modelo (" + std::to_string(spd.GetPieceSize()) + " frente a " +
			std::to_string(m.vocab) + ").");
	}

	// Shortlist binaria (opcional).
	std::error_code ec;
	if (!lex.empty() && fs::exists(lex, ec)) {
		const std::string b = leer_archivo(lex, 512ull << 20);
		if (b.size() >= 48) {
			uint64_t cab[6];
			std::memcpy(cab, b.data(), 48);
			const uint64_t esperado = 48 + cab[4] * 8 + cab[5] * 4;
			if (cab[0] == kMagiaShortlist && esperado == b.size() && cab[4] >= 2) {
				m.primeros = cab[2];
				m.desplazamientos.resize(static_cast<size_t>(cab[4]));
				std::memcpy(m.desplazamientos.data(), b.data() + 48, static_cast<size_t>(cab[4] * 8));
				m.listas.resize(static_cast<size_t>(cab[5]));
				std::memcpy(m.listas.data(), b.data() + 48 + cab[4] * 8, static_cast<size_t>(cab[5] * 4));
				bool ok = m.desplazamientos.back() <= m.listas.size();
				for (uint32_t w : m.listas) {
					ok = ok && w < static_cast<uint64_t>(m.vocab);
				}
				m.con_lista = ok;
			}
		}
		if (!m.con_lista) {
			throw Error(XT_E_CORRUPT, "La lista léxica (shortlist) del modelo de Firefox no es válida.");
		}
	}
	m.arquitectura = "Marian transformer " + std::to_string(m.capas_enc) + " capas + SSRU " + std::to_string(m.capas_dec) +
		" capas, dim " + std::to_string(m.d) + ", int8" + (m.con_lista ? ", shortlist" : "");
}

MotorMarian::~MotorMarian() = default;

std::string MotorMarian::descripcion() const {
	return impl_->arquitectura;
}

namespace {

/// Hilos de más en uso en todo el proceso: [0] la voz y lo pedido directamente, [1] tareas de fondo.
std::atomic<size_t> hilos_extra[2];

/// Toma hasta n hilos del cupo (como mucho «limite» a la vez) y los devuelve al destruirse.
class Cupo {
public:
	Cupo(size_t n, size_t limite, bool fondo) : contador_(hilos_extra[fondo ? 1 : 0]) {
		size_t usados = contador_.load();
		do {
			tomados_ = usados >= limite ? 0 : std::min(n, limite - usados);
		} while (tomados_ > 0 && !contador_.compare_exchange_weak(usados, usados + tomados_));
	}
	~Cupo() { contador_ -= tomados_; }
	Cupo(const Cupo&) = delete;
	Cupo& operator=(const Cupo&) = delete;
	size_t tomados() const { return tomados_; }
private:
	std::atomic<size_t>& contador_;
	size_t tomados_ = 0;
};

} // namespace

std::vector<std::string> MotorMarian::traducir(const std::vector<std::string>& frases, size_t max_longitud,
	const Cancelacion* cancel, std::vector<float>* puntuaciones, size_t rango_inicial, size_t hilos, bool fondo,
	const std::function<void(size_t, const std::string&)>& al_terminar) const {
	std::vector<std::string> salida(frases.size());
	if (puntuaciones) {
		puntuaciones->assign(frases.size(), 0.0f);
	}
	std::atomic<size_t> siguiente{0};
	std::atomic<bool> parar{false};
	std::mutex m_error;
	std::exception_ptr error;
	// Las frases se toman por orden: las primeras de un párrafo son las primeras en estar listas.
	auto trabajar = [&]() noexcept {
		try {
			while (!parar.load()) {
				const size_t i = siguiente++;
				if (i >= frases.size()) {
					return;
				}
				salida[i] = traducir_frase(frases[i], max_longitud, cancel, puntuaciones ? &(*puntuaciones)[i] : nullptr,
					rango_inicial);
				if (al_terminar) {
					al_terminar(i, salida[i]);
				}
			}
		} catch (...) {
			parar = true;
			std::lock_guard<std::mutex> l(m_error);
			if (!error) {
				error = std::current_exception();
			}
		}
	};
	{
		const size_t limite = hilos > 1 ? hilos - 1 : 0;
		const Cupo cupo(frases.size() > 1 ? std::min(limite, frases.size() - 1) : 0, limite, fondo);
		std::vector<std::thread> extra;
		try {
			extra.reserve(cupo.tomados());
			for (size_t i = 0; i < cupo.tomados(); ++i) {
				extra.emplace_back(trabajar);
			}
		} catch (const std::exception&) {
			// Sin recursos para más hilos: se sigue con los que haya.
		}
		trabajar();
		for (auto& h : extra) {
			h.join();
		}
	}
	if (error) {
		std::rethrow_exception(error);
	}
	return salida;
}

std::string MotorMarian::traducir_frase(const std::string& frase, size_t max_longitud, const Cancelacion* cancel,
	float* puntuacion, size_t rango_inicial) const {
	const auto& m = *impl_;
	const int64_t d = m.d;
	const float raiz = std::sqrt(static_cast<float>(d));
	Trabajo t;
	auto& spd = m.mismo_vocab ? m.sp_origen : m.sp_destino;
	comprobar_cancelacion(cancel);
	const std::string texto = recortar(frase);
	if (texto.empty()) {
		return {};
	}
	std::vector<int> ids;
	m.sp_origen.Encode(texto, &ids);
	if (ids.size() > 400) {
		ids.resize(400);
	}
	ids.push_back(m.eos_origen);
	const int64_t s = static_cast<int64_t>(ids.size());

	// ---- codificador
	std::vector<float> x(static_cast<size_t>(s * d));
	for (int64_t i = 0; i < s; ++i) {
		m.embedding(m.tabla_origen(), ids[static_cast<size_t>(i)], &x[static_cast<size_t>(i * d)]);
		const auto pos = m.posicion(i);
		for (int64_t j = 0; j < d; ++j) {
			x[static_cast<size_t>(i * d + j)] = x[static_cast<size_t>(i * d + j)] * raiz + pos[static_cast<size_t>(j)];
		}
	}
	std::vector<float> q(static_cast<size_t>(s * d));
	std::vector<float> k(static_cast<size_t>(s * d));
	std::vector<float> v(static_cast<size_t>(s * d));
	std::vector<float> a(static_cast<size_t>(s * d));
	std::vector<float> o(static_cast<size_t>(s * d));
	for (const auto& capa : m.enc) {
		const auto& at = capa.self;
		lineal(x.data(), s, at.wq, at.bq.data(), q.data(), t);
		lineal(x.data(), s, at.wk, at.bk.data(), k.data(), t);
		lineal(x.data(), s, at.wv, at.bv.data(), v.data(), t);
		atencion(q.data(), s, k.data(), v.data(), s, d, m.cabezas, a.data());
		lineal(a.data(), s, at.wo, at.bo.data(), o.data(), t);
		for (size_t i = 0; i < x.size(); ++i) {
			x[i] += o[i];
		}
		norma_capa(x.data(), s, d, at.ln_g, at.ln_b);
		const auto& f = capa.ffn;
		std::vector<float> h(static_cast<size_t>(s * f.w1.n));
		lineal(x.data(), s, f.w1, f.b1.data(), h.data(), t);
		m.activar(h);
		lineal(h.data(), s, f.w2, f.b2.data(), o.data(), t);
		for (size_t i = 0; i < x.size(); ++i) {
			x[i] += o[i];
		}
		norma_capa(x.data(), s, d, f.ln_g, f.ln_b);
	}
	comprobar_cancelacion(cancel);

	// ---- claves y valores de la atención cruzada (una vez por frase)
	std::vector<std::vector<float>> kc(m.dec.size()), vc(m.dec.size());
	for (size_t l = 0; l < m.dec.size(); ++l) {
		kc[l].resize(static_cast<size_t>(s * d));
		vc[l].resize(static_cast<size_t>(s * d));
		lineal(x.data(), s, m.dec[l].ctx.wk, m.dec[l].ctx.bk.data(), kc[l].data(), t);
		lineal(x.data(), s, m.dec[l].ctx.wv, m.dec[l].ctx.bv.data(), vc[l].data(), t);
	}

	// ---- vocabulario candidato (shortlist): frecuentes + alineados + fuente (vocabulario compartido)
	std::vector<int> candidatos;
	if (m.con_lista) {
		std::vector<char> marca(static_cast<size_t>(m.vocab), 0);
		for (uint64_t i = 0; i < m.primeros && i < static_cast<uint64_t>(m.vocab); ++i) {
			marca[static_cast<size_t>(i)] = 1;
		}
		for (int id : ids) {
			if (m.mismo_vocab) {
				marca[static_cast<size_t>(id)] = 1;
			}
			if (static_cast<uint64_t>(id) + 1 < m.desplazamientos.size()) {
				for (uint64_t j = m.desplazamientos[static_cast<size_t>(id)]; j < m.desplazamientos[static_cast<size_t>(id) + 1]; ++j) {
					marca[m.listas[static_cast<size_t>(j)]] = 1;
				}
			}
		}
		marca[static_cast<size_t>(m.eos_destino)] = 1;
		for (int64_t i = 0; i < m.vocab; ++i) {
			if (marca[static_cast<size_t>(i)]) {
				candidatos.push_back(static_cast<int>(i));
			}
		}
	}
	MatrizQ salida_w;
	std::vector<float> salida_b;
	const MatrizQ* wsal = &m.wemb;
	const float* bsal = m.logit_b.data();
	if (!candidatos.empty()) {
		salida_w.n = static_cast<int64_t>(candidatos.size());
		salida_w.k = d;
		salida_w.escala = m.wemb.escala;
		salida_w.w.resize(static_cast<size_t>(salida_w.n * d));
		salida_b.resize(candidatos.size());
		for (size_t c = 0; c < candidatos.size(); ++c) {
			std::memcpy(&salida_w.w[c * static_cast<size_t>(d)], m.wemb.w.data() + static_cast<int64_t>(candidatos[c]) * d,
				static_cast<size_t>(d));
			salida_b[c] = m.logit_b[static_cast<size_t>(candidatos[c])];
		}
		wsal = &salida_w;
		bsal = salida_b.data();
	}

	// ---- decodificador voraz con SSRU
	std::vector<std::vector<float>> estado(m.dec.size(), std::vector<float>(static_cast<size_t>(d), 0.0f));
	std::vector<float> y(static_cast<size_t>(d));
	std::vector<float> rx(static_cast<size_t>(d)), rf(static_cast<size_t>(d)), qq(static_cast<size_t>(d)),
		aa(static_cast<size_t>(d)), oo(static_cast<size_t>(d));
	std::vector<float> logits(static_cast<size_t>(wsal->n));
	std::vector<int> resultado;
	int anterior = -1;
	double logp_total = 0.0;
	size_t n_pasos = 0;
	const size_t maximo = std::min<size_t>(max_longitud, static_cast<size_t>(s) * 2 + 10);
	for (size_t paso = 0; paso < maximo; ++paso) {
		comprobar_cancelacion(cancel);
		// Embedding del token anterior (ceros en el primer paso) escalado y con posición.
		if (anterior < 0) {
			std::fill(y.begin(), y.end(), 0.0f);
		} else {
			m.embedding(m.wemb, anterior, y.data());
		}
		const auto pos = m.posicion(static_cast<int64_t>(paso));
		for (int64_t j = 0; j < d; ++j) {
			y[static_cast<size_t>(j)] = y[static_cast<size_t>(j)] * raiz + pos[static_cast<size_t>(j)];
		}
		for (size_t l = 0; l < m.dec.size(); ++l) {
			const auto& capa = m.dec[l];
			// SSRU: c = sig(f)·c + (1 - sig(f))·x ; salida = relu(c)
			lineal(y.data(), 1, capa.rnn.w, nullptr, rx.data(), t);
			lineal(y.data(), 1, capa.rnn.wf, capa.rnn.bf.data(), rf.data(), t);
			auto& c = estado[l];
			for (int64_t j = 0; j < d; ++j) {
				const float g = sigmoide(rf[static_cast<size_t>(j)]);
				c[static_cast<size_t>(j)] = g * c[static_cast<size_t>(j)] + (1.0f - g) * rx[static_cast<size_t>(j)];
				y[static_cast<size_t>(j)] += std::max(c[static_cast<size_t>(j)], 0.0f);
			}
			norma_capa(y.data(), 1, d, capa.rnn.ln_g, capa.rnn.ln_b);
			// Atención cruzada.
			lineal(y.data(), 1, capa.ctx.wq, capa.ctx.bq.data(), qq.data(), t);
			atencion(qq.data(), 1, kc[l].data(), vc[l].data(), s, d, m.cabezas, aa.data());
			lineal(aa.data(), 1, capa.ctx.wo, capa.ctx.bo.data(), oo.data(), t);
			for (int64_t j = 0; j < d; ++j) {
				y[static_cast<size_t>(j)] += oo[static_cast<size_t>(j)];
			}
			norma_capa(y.data(), 1, d, capa.ctx.ln_g, capa.ctx.ln_b);
			// FFN.
			std::vector<float> h(static_cast<size_t>(capa.ffn.w1.n));
			lineal(y.data(), 1, capa.ffn.w1, capa.ffn.b1.data(), h.data(), t);
			m.activar(h);
			lineal(h.data(), 1, capa.ffn.w2, capa.ffn.b2.data(), oo.data(), t);
			for (int64_t j = 0; j < d; ++j) {
				y[static_cast<size_t>(j)] += oo[static_cast<size_t>(j)];
			}
			norma_capa(y.data(), 1, d, capa.ffn.ln_g, capa.ffn.ln_b);
		}
		lineal(y.data(), 1, *wsal, bsal, logits.data(), t);
		auto mejor = std::max_element(logits.begin(), logits.end()) - logits.begin();
		if (paso == 0 && rango_inicial > 0 && static_cast<size_t>(logits.size()) > rango_inicial) {
			// Alternativa: el primer token es el (rango_inicial+1)-ésimo más probable.
			std::vector<int64_t> orden(logits.size());
			for (size_t z = 0; z < orden.size(); ++z) {
				orden[z] = static_cast<int64_t>(z);
			}
			std::partial_sort(orden.begin(), orden.begin() + static_cast<int64_t>(rango_inicial) + 1, orden.end(),
				[&](int64_t a1, int64_t b1) { return logits[static_cast<size_t>(a1)] > logits[static_cast<size_t>(b1)]; });
			mejor = orden[rango_inicial];
		}
		if (puntuacion) {
			// log-softmax del token elegido (log-suma-exp estable) para la confianza.
			const float maxl = *std::max_element(logits.begin(), logits.end());
			double suma = 0.0;
			for (float z : logits) {
				suma += std::exp(static_cast<double>(z - maxl));
			}
			logp_total += static_cast<double>(logits[static_cast<size_t>(mejor)] - maxl) - std::log(suma);
			++n_pasos;
		}
		const int id = candidatos.empty() ? static_cast<int>(mejor) : candidatos[static_cast<size_t>(mejor)];
		if (id == m.eos_destino) {
			break;
		}
		resultado.push_back(id);
		anterior = id;
	}
	std::string texto_salida;
	spd.Decode(resultado, &texto_salida);
	if (puntuacion && n_pasos > 0) {
		*puntuacion = static_cast<float>(logp_total / static_cast<double>(n_pasos));
	}
	return recortar(texto_salida);
}

} // namespace xt
