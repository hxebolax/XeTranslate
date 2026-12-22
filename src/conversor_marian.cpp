// conversor_marian.cpp - Conversión Marian .npz -> CTranslate2 model.bin (int8).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "conversor_marian.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <optional>
#include <sstream>

#include <nlohmann/json.hpp>
#include <sentencepiece_processor.h>

#include "zipseguro.h"

namespace xt {

namespace {

constexpr uint32_t kVersionBinaria = 6;   // CURRENT_BINARY_VERSION de CTranslate2 4.x
constexpr uint32_t kRevisionTransformer = 7;

enum TipoDato : uint8_t { kF32 = 0, kI8 = 1, kI16 = 2, kI32 = 3, kF16 = 4 };

/// Matriz float32 leída de un .npy.
struct Npy {
	std::vector<uint32_t> forma;
	std::vector<float> datos;
	size_t filas() const { return forma.empty() ? 1 : forma[0]; }
	size_t columnas() const {
		size_t c = 1;
		for (size_t i = 1; i < forma.size(); ++i) {
			c *= forma[i];
		}
		return c;
	}
};

/// Interpreta la cabecera de un archivo .npy (versiones 1, 2 y 3).
std::string_view cuerpo_npy(const std::string& b, std::string& descr, bool& fortran, std::vector<uint32_t>& forma) {
	if (b.size() < 10 || std::memcmp(b.data(), "\x93NUMPY", 6) != 0) {
		throw Error(XT_E_CORRUPT, "Tensor .npy no válido dentro del modelo.");
	}
	const uint8_t mayor = static_cast<uint8_t>(b[6]);
	size_t lon = 0;
	size_t ini = 0;
	if (mayor == 1) {
		lon = static_cast<uint8_t>(b[8]) | (static_cast<uint8_t>(b[9]) << 8);
		ini = 10;
	} else {
		if (b.size() < 12) {
			throw Error(XT_E_CORRUPT, "Cabecera .npy truncada.");
		}
		lon = static_cast<uint8_t>(b[8]) | (static_cast<uint8_t>(b[9]) << 8) | (static_cast<uint8_t>(b[10]) << 16) |
			(static_cast<size_t>(static_cast<uint8_t>(b[11])) << 24);
		ini = 12;
	}
	if (ini + lon > b.size()) {
		throw Error(XT_E_CORRUPT, "Cabecera .npy truncada.");
	}
	const std::string h = b.substr(ini, lon);
	auto valor = [&](const std::string& clave) -> std::string {
		auto p = h.find("'" + clave + "'");
		if (p == std::string::npos) {
			return {};
		}
		p = h.find(':', p);
		if (p == std::string::npos) {
			return {};
		}
		++p;
		while (p < h.size() && h[p] == ' ') {
			++p;
		}
		if (p < h.size() && h[p] == '(') {
			return h.substr(p, h.find(')', p) - p + 1);
		}
		auto fin = h.find_first_of(",}", p);
		return h.substr(p, fin - p);
	};
	descr = valor("descr");
	descr.erase(std::remove(descr.begin(), descr.end(), '\''), descr.end());
	fortran = valor("fortran_order").find("True") != std::string::npos;
	const std::string f = valor("shape");
	forma.clear();
	size_t i = 0;
	while (i < f.size()) {
		if (f[i] >= '0' && f[i] <= '9') {
			uint64_t v = 0;
			while (i < f.size() && f[i] >= '0' && f[i] <= '9') {
				v = v * 10 + static_cast<uint64_t>(f[i] - '0');
				++i;
			}
			if (v > 0xFFFFFFFFull) {
				throw Error(XT_E_CORRUPT, "Dimensión de tensor fuera de rango.");
			}
			forma.push_back(static_cast<uint32_t>(v));
		} else {
			++i;
		}
	}
	return std::string_view(b).substr(ini + lon);
}

/// Acceso a los tensores del .npz (que es un ZIP de archivos .npy).
class ArchivoNpz {
public:
	explicit ArchivoNpz(const fs::path& p) : zip_(p, LimitesZip{1u << 16, 4ull << 30, 16ull << 30}) {}

	bool contiene(const std::string& clave) const { return zip_.buscar(clave + ".npy") != nullptr; }

	std::string bruto(const std::string& clave) {
		const EntradaZip* e = zip_.buscar(clave + ".npy");
		if (!e) {
			throw Error(XT_E_CORRUPT, "Falta el tensor '" + clave + "' en el modelo Marian.");
		}
		return zip_.leer(*e, 4ull << 30);
	}

	Npy tensor(const std::string& clave) {
		const std::string b = bruto(clave);
		std::string descr;
		bool fortran = false;
		Npy r;
		std::string_view cuerpo = cuerpo_npy(b, descr, fortran, r.forma);
		if (descr != "<f4" || fortran) {
			throw Error(XT_E_INCOMPATIBLE, "Tipo de tensor no soportado en '" + clave + "' (" + descr + ").");
		}
		size_t n = 1;
		for (uint32_t d : r.forma) {
			n *= d;
		}
		if (cuerpo.size() != n * 4) {
			throw Error(XT_E_CORRUPT, "Tamaño del tensor '" + clave + "' incoherente.");
		}
		r.datos.resize(n);
		std::memcpy(r.datos.data(), cuerpo.data(), n * 4);
		return r;
	}

	std::optional<Npy> opcional(const std::string& clave) {
		if (!contiene(clave)) {
			return std::nullopt;
		}
		return tensor(clave);
	}

	std::string texto_config() {
		const std::string b = bruto("special:model.yml");
		std::string descr;
		bool fortran = false;
		std::vector<uint32_t> forma;
		std::string_view cuerpo = cuerpo_npy(b, descr, fortran, forma);
		std::string t(cuerpo);
		// La referencia descarta el último byte (terminador nulo).
		if (!t.empty()) {
			t.pop_back();
		}
		return t;
	}

private:
	LectorZip zip_;
};

std::vector<std::pair<std::string, std::string>> parsear_yaml_plano(const std::string& t) {
	std::vector<std::pair<std::string, std::string>> r;
	std::istringstream in(t);
	std::string linea;
	std::string clave_lista;
	while (std::getline(in, linea)) {
		if (!linea.empty() && linea.back() == '\r') {
			linea.pop_back();
		}
		if (linea.empty()) {
			continue;
		}
		if (linea[0] == ' ' || linea[0] == '-') {
			// Elemento de una lista: se acumula en la última clave como "a,b".
			std::string v = recortar(linea);
			if (!v.empty() && v[0] == '-') {
				v = recortar(v.substr(1));
			}
			if (!r.empty() && r.back().first == clave_lista && v != "[]") {
				r.back().second += (r.back().second.empty() ? "" : ",") + v;
			}
			continue;
		}
		const auto p = linea.find(':');
		if (p == std::string::npos) {
			continue;
		}
		std::string clave = recortar(linea.substr(0, p));
		std::string valor = recortar(linea.substr(p + 1));
		if (valor.size() >= 2 && valor.front() == '"' && valor.back() == '"') {
			valor = valor.substr(1, valor.size() - 2);
		}
		clave_lista = clave;
		r.emplace_back(clave, valor);
	}
	return r;
}

/// Variable del modelo de salida con su generador de datos.
struct Variable {
	std::string nombre;
	std::vector<uint32_t> forma;
	TipoDato tipo = kF32;
	std::function<std::string()> generar;   // bytes en el formato final
};

std::string bytes_de(const std::vector<float>& v) {
	return std::string(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(float));
}

template <typename T>
std::string escalar(T v) {
	return std::string(reinterpret_cast<const char*>(&v), sizeof(T));
}

/// Transpone una matriz [filas x columnas] (float32).
std::vector<float> transponer(const Npy& m) {
	const size_t f = m.filas();
	const size_t c = m.columnas();
	std::vector<float> t(f * c);
	for (size_t i = 0; i < f; ++i) {
		const float* src = &m.datos[i * c];
		for (size_t j = 0; j < c; ++j) {
			t[j * f + i] = src[j];
		}
	}
	return t;
}

/// Cuantización int8 por filas idéntica a CTranslate2 (_quantize con "int8").
void cuantizar(const std::vector<float>& w, size_t filas, size_t cols, std::string& pesos, std::string& escalas) {
	pesos.assign(filas * cols, '\0');
	std::vector<float> esc(filas);
	for (size_t i = 0; i < filas; ++i) {
		const float* fila = &w[i * cols];
		float amax = 0.0f;
		for (size_t j = 0; j < cols; ++j) {
			amax = std::max(amax, std::fabs(fila[j]));
		}
		if (amax == 0.0f) {
			amax = 127.0f;
		}
		const float s = 127.0f / amax;
		esc[i] = s;
		for (size_t j = 0; j < cols; ++j) {
			const float v = fila[j] * s;
			// np.rint: redondeo al par más cercano (modo por defecto de nearbyint).
			const float r = std::nearbyintf(v);
			pesos[i * cols + j] = static_cast<char>(static_cast<int8_t>(r));
		}
	}
	escalas = bytes_de(esc);
}

std::vector<float> posiciones_sinusoidales(size_t dim, size_t n = 2048) {
	std::vector<float> t(n * dim);
	const size_t mitad = dim / 2;
	for (size_t p = 0; p < n; ++p) {
		for (size_t k = 0; k < mitad; ++k) {
			// Columnas pares (0::2) para el seno y su escala; impares (1::2) para el coseno.
			const size_t i_sen = 2 * k;
			const size_t i_cos = 2 * k + 1;
			const double esc_sen = std::pow(10000.0, 2.0 * static_cast<double>(i_sen / 2) / static_cast<double>(dim));
			const double esc_cos = std::pow(10000.0, 2.0 * static_cast<double>(i_cos / 2) / static_cast<double>(dim));
			t[p * dim + k] = static_cast<float>(std::sin(static_cast<double>(p) / esc_sen));
			t[p * dim + mitad + k] = static_cast<float>(std::cos(static_cast<double>(p) / esc_cos));
		}
	}
	return t;
}

void escribir_cadena(std::ofstream& f, const std::string& s) {
	const uint16_t n = static_cast<uint16_t>(s.size() + 1);
	f.write(reinterpret_cast<const char*>(&n), 2);
	f.write(s.data(), static_cast<std::streamsize>(s.size()));
	f.put('\0');
}

std::string json_vocabulario(const std::vector<std::string>& v) {
	nlohmann::json j = v;
	return j.dump(2, ' ', true);
}

} // namespace

std::vector<std::string> cargar_vocab_marian(const fs::path& yml) {
	const std::string ruta = minusculas_ascii(ruta_utf8(yml));
	if (termina_en(ruta, ".spm") || termina_en(ruta, ".model")) {
		// Marian con SentencePiece como vocabulario (HPLT): los identificadores son los del propio modelo .spm.
		sentencepiece::SentencePieceProcessor sp;
		const auto st = sp.LoadFromSerializedProto(leer_archivo(yml, 64ull << 20));
		if (!st.ok()) {
			throw Error(XT_E_CORRUPT, "Vocabulario SentencePiece no válido: " + ruta_utf8(yml));
		}
		std::vector<std::string> v(static_cast<size_t>(sp.GetPieceSize()));
		for (int i = 0; i < sp.GetPieceSize(); ++i) {
			v[static_cast<size_t>(i)] = sp.IdToPiece(i);
		}
		return v;
	}
	if (termina_en(ruta, ".json")) {
		// vocab.json de Hugging Face: {"token": id, ...}
		const auto j = nlohmann::json::parse(leer_archivo(yml, 256ull << 20), nullptr, false);
		if (!j.is_object()) {
			throw Error(XT_E_CORRUPT, "vocab.json no válido: " + ruta_utf8(yml));
		}
		std::vector<std::string> v(j.size());
		for (auto it = j.begin(); it != j.end(); ++it) {
			const long long id = it.value().is_number_integer() ? it.value().get<long long>() : -1;
			if (id < 0 || static_cast<size_t>(id) >= v.size()) {
				throw Error(XT_E_CORRUPT, "Índice no válido en vocab.json: " + it.key());
			}
			v[static_cast<size_t>(id)] = it.key();
		}
		return v;
	}
	const std::string t = leer_archivo(yml, 256ull << 20);
	std::vector<std::pair<long long, std::string>> tokens;
	std::optional<std::string> token;
	std::optional<std::string> idx;
	size_t ini = 0;
	size_t num = 0;
	while (ini < t.size()) {
		size_t fin = t.find('\n', ini);
		if (fin == std::string::npos) {
			fin = t.size();
		}
		std::string linea = t.substr(ini, fin - ini);
		ini = fin + 1;
		++num;
		while (!linea.empty() && (linea.back() == '\r' || linea.back() == '\n')) {
			linea.pop_back();
		}
		if (linea.empty()) {
			continue;
		}
		if (empieza_por(linea, "? ")) {
			token = linea.substr(2);
		} else if (token.has_value()) {
			idx = linea.size() >= 2 ? linea.substr(2) : std::string();
		} else {
			const auto p = linea.rfind(':');
			if (p == std::string::npos) {
				throw Error(XT_E_CORRUPT, "Formato inesperado en el vocabulario, línea " + std::to_string(num));
			}
			token = linea.substr(0, p);
			idx = linea.substr(p + 1);
		}
		if (token.has_value()) {
			std::string& tk = *token;
			if (tk.size() >= 2 && tk.front() == '"' && tk.back() == '"') {
				// re.sub(r"\\([^x])", r"\1", token): quita la barra de escapes que no sean \x.
				std::string u;
				for (size_t i = 0; i < tk.size(); ++i) {
					if (tk[i] == '\\' && i + 1 < tk.size() && tk[i + 1] != 'x') {
						u.push_back(tk[i + 1]);
						++i;
					} else {
						u.push_back(tk[i]);
					}
				}
				tk = u.substr(1, u.size() - 2);
				if (empieza_por(tk, "\\x")) {
					const unsigned long cp = std::strtoul(tk.c_str() + 2, nullptr, 16);
					std::string c;
					escribir_cp(c, static_cast<char32_t>(cp));
					tk = c;
				}
			} else if (tk.size() >= 2 && tk.front() == '\'' && tk.back() == '\'') {
				tk = tk.substr(1, tk.size() - 2);
				std::string u;
				for (size_t i = 0; i < tk.size(); ++i) {
					u.push_back(tk[i]);
					if (tk[i] == '\'' && i + 1 < tk.size() && tk[i + 1] == '\'') {
						++i;
					}
				}
				tk = u;
			}
		}
		if (idx.has_value()) {
			const std::string v = recortar(*idx);
			char* finp = nullptr;
			const long long n = std::strtoll(v.c_str(), &finp, 10);
			if (v.empty() || (finp && *finp != '\0')) {
				throw Error(XT_E_CORRUPT, "Índice no válido en el vocabulario, línea " + std::to_string(num));
			}
			tokens.emplace_back(n, token.value_or(""));
			token.reset();
			idx.reset();
		}
	}
	std::stable_sort(tokens.begin(), tokens.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
	std::vector<std::string> r;
	r.reserve(tokens.size());
	for (auto& p : tokens) {
		r.push_back(std::move(p.second));
	}
	return r;
}

std::vector<std::pair<std::string, std::string>> leer_config_marian(const fs::path& npz) {
	ArchivoNpz a(npz);
	return parsear_yaml_plano(a.texto_config());
}

bool es_marian_ssru(const fs::path& npz) {
	for (const auto& [k, v] : leer_config_marian(npz)) {
		if (k == "transformer-decoder-autoreg") {
			return v == "rnn";
		}
	}
	return false;
}

ResultadoConversion cuantizar_marian_ssru(const fs::path& npz_ruta, const fs::path& salida, const Cancelacion* c) {
	constexpr uint64_t kFloat32 = 0x0404;   // marian::Type::float32
	constexpr uint64_t kIntgemm8 = 0x4101;  // marian::Type::intgemm8
	constexpr uint64_t kInt8 = 0x0101;      // marian::Type::int8 (configuración embebida)
	ArchivoNpz npz(npz_ruta);
	const std::string yml = npz.texto_config();
	std::map<std::string, std::string> cfg;
	for (auto& [k, v] : parsear_yaml_plano(yml)) {
		cfg[k] = v;
	}
	if (cfg["type"] != "transformer" || cfg["transformer-decoder-autoreg"] != "rnn" || cfg["dec-cell"] != "ssru") {
		throw Error(XT_E_INCOMPATIBLE, "El modelo no es un estudiante Marian con decodificador SSRU.");
	}
	const int capas_enc = std::atoi(cfg["enc-depth"].c_str());
	const int capas_dec = std::atoi(cfg["dec-depth"].c_str());
	if (capas_enc <= 0 || capas_enc > 32 || capas_dec <= 0 || capas_dec > 32) {
		throw Error(XT_E_CORRUPT, "Configuración del modelo fuera de rango.");
	}
	struct Tensor {
		std::string nombre;
		uint64_t tipo;
		std::vector<int32_t> forma;
		std::string datos;
	};
	std::vector<Tensor> tensores;
	ResultadoConversion r;
	{
		std::string b = yml;
		b.push_back('\0');
		const auto n = static_cast<int32_t>(b.size());
		tensores.push_back({"special:model.yml", kInt8, {n}, std::move(b)});
	}
	auto matriz = [&](const std::string& nombre, bool trasponer) {
		comprobar_cancelacion(c);
		const Npy m = npz.tensor(nombre);
		if (m.forma.size() != 2) {
			throw Error(XT_E_CORRUPT, "El tensor '" + nombre + "' no es una matriz.");
		}
		const std::vector<float> w = trasponer ? transponer(m) : m.datos;
		float amax = 0.0f;
		for (float x : w) {
			amax = std::max(amax, std::fabs(x));
		}
		if (!std::isfinite(amax)) {
			throw Error(XT_E_CORRUPT, "El tensor '" + nombre + "' tiene valores no válidos.");
		}
		const float escala = amax > 0.0f ? 127.0f / amax : 1.0f;
		std::string datos(w.size() + sizeof(float), '\0');
		for (size_t i = 0; i < w.size(); ++i) {
			datos[i] = static_cast<char>(static_cast<int8_t>(std::nearbyintf(w[i] * escala)));
		}
		std::memcpy(&datos[w.size()], &escala, sizeof(float));
		r.parametros += w.size();
		tensores.push_back({nombre, kIntgemm8, {static_cast<int32_t>(m.forma[0]), static_cast<int32_t>(m.forma[1])}, std::move(datos)});
		return m.forma[0];
	};
	auto vector = [&](const std::string& nombre) {
		const Npy m = npz.tensor(nombre);
		std::vector<int32_t> forma(m.forma.begin(), m.forma.end());
		r.parametros += m.datos.size();
		tensores.push_back({nombre, kFloat32, std::move(forma), bytes_de(m.datos)});
	};
	r.vocabulario_compartido = npz.contiene("Wemb");
	if (r.vocabulario_compartido) {
		r.vocab_origen = r.vocab_destino = matriz("Wemb", false);
	} else {
		r.vocab_origen = matriz("encoder_Wemb", false);
		r.vocab_destino = matriz("decoder_Wemb", false);
	}
	vector("decoder_ff_logit_out_b");
	auto atencion = [&](const std::string& p) {
		for (const char* x : {"_Wq", "_Wk", "_Wv", "_Wo"}) {
			matriz(p + x, true);
		}
		for (const char* x : {"_bq", "_bk", "_bv", "_bo", "_Wo_ln_scale", "_Wo_ln_bias"}) {
			vector(p + x);
		}
	};
	auto ffn = [&](const std::string& p) {
		matriz(p + "_W1", true);
		matriz(p + "_W2", true);
		for (const char* x : {"_b1", "_b2", "_ffn_ln_scale", "_ffn_ln_bias"}) {
			vector(p + x);
		}
	};
	for (int i = 1; i <= capas_enc; ++i) {
		const std::string p = "encoder_l" + std::to_string(i);
		atencion(p + "_self");
		ffn(p + "_ffn");
	}
	for (int i = 1; i <= capas_dec; ++i) {
		const std::string p = "decoder_l" + std::to_string(i);
		matriz(p + "_rnn_W", true);
		matriz(p + "_rnn_Wf", true);
		vector(p + "_rnn_bf");
		vector(p + "_rnn_ffn_ln_scale");
		vector(p + "_rnn_ffn_ln_bias");
		atencion(p + "_context");
		ffn(p + "_ffn");
	}
	// Formato binario de Marian (common/binary.cpp): versión, cabeceras, nombres, formas, relleno a 256 y datos.
	std::string cab;
	cab += escalar<uint64_t>(1);
	cab += escalar<uint64_t>(tensores.size());
	for (const auto& t : tensores) {
		cab += escalar<uint64_t>(t.nombre.size() + 1);
		cab += escalar<uint64_t>(t.tipo);
		cab += escalar<uint64_t>(t.forma.size());
		cab += escalar<uint64_t>(t.datos.size());
	}
	for (const auto& t : tensores) {
		cab += t.nombre;
		cab.push_back('\0');
	}
	for (const auto& t : tensores) {
		for (int32_t x : t.forma) {
			cab += escalar<int32_t>(x);
		}
	}
	const uint64_t relleno = (256 - (cab.size() + 8) % 256) % 256;
	cab += escalar<uint64_t>(relleno);
	cab.append(static_cast<size_t>(relleno), '\0');
	std::ofstream f(salida, std::ios::binary | std::ios::trunc);
	f.write(cab.data(), static_cast<std::streamsize>(cab.size()));
	for (const auto& t : tensores) {
		f.write(t.datos.data(), static_cast<std::streamsize>(t.datos.size()));
	}
	f.close();
	if (!f) {
		throw Error(XT_E_DISK_FULL, "Error al escribir el modelo cuantizado (¿disco lleno?).");
	}
	r.arquitectura = "Marian transformer " + std::to_string(capas_enc) + " capas + SSRU " + std::to_string(capas_dec) + " capas, int8";
	return r;
}

ResultadoConversion convertir_marian(const fs::path& npz_ruta, const std::vector<fs::path>& vocabularios,
	const fs::path& salida, const Cancelacion* c) {
	if (vocabularios.empty() || vocabularios.size() > 2) {
		throw Error(XT_E_INVALID_ARG, "Se esperan uno o dos vocabularios Marian.");
	}
	ArchivoNpz npz(npz_ruta);
	std::map<std::string, std::string> cfg;
	for (auto& [k, v] : parsear_yaml_plano(npz.texto_config())) {
		cfg[k] = v;
	}
	auto obtener = [&](const std::string& k, const std::string& def = "") {
		auto it = cfg.find(k);
		return it == cfg.end() ? def : it->second;
	};

	// ---- comprobaciones equivalentes a las de la referencia
	if (obtener("type") != "transformer") {
		throw Error(XT_E_INCOMPATIBLE, "Arquitectura Marian no soportada: type=" + obtener("type"));
	}
	if (obtener("transformer-decoder-autoreg", "self-attention") != "self-attention") {
		throw Error(XT_E_INCOMPATIBLE,
			"Decodificador '" + obtener("transformer-decoder-autoreg") + "' no soportado (los modelos tiny con SSRU no son compatibles con CTranslate2).");
	}
	if (obtener("transformer-no-projection", "false") == "true") {
		throw Error(XT_E_INCOMPATIBLE, "Opción transformer-no-projection no soportada.");
	}
	if (obtener("transformer-train-position-embeddings", "false") == "true" || npz.contiene("Wpos")) {
		throw Error(XT_E_INCOMPATIBLE, "Embeddings de posición entrenados no soportados.");
	}
	if (obtener("transformer-ffn-depth", "2") != "2") {
		throw Error(XT_E_INCOMPATIBLE, "Profundidad FFN distinta de 2 no soportada.");
	}
	if (!obtener("transformer-tied-layers").empty() && obtener("transformer-tied-layers") != "[]") {
		throw Error(XT_E_INCOMPATIBLE, "Capas atadas (transformer-tied-layers) no soportadas.");
	}
	const std::string activacion = obtener("transformer-ffn-activation", "swish");
	int8_t act = 0;
	if (activacion == "relu") {
		act = 0;
	} else if (activacion == "swish") {
		act = 2;
	} else if (activacion == "gelu") {
		act = 4; // GELUSigmoid
	} else {
		throw Error(XT_E_INCOMPATIBLE, "Activación no soportada: " + activacion);
	}
	const std::string pre = obtener("transformer-preprocess");
	const std::string post = obtener("transformer-postprocess", "dan");
	const std::string post_top = obtener("transformer-postprocess-top");
	const std::string post_emb = obtener("transformer-postprocess-emb", "d");
	if (post_emb != "" && post_emb != "d" && post_emb != "n" && post_emb != "nd") {
		throw Error(XT_E_INCOMPATIBLE, "transformer-postprocess-emb no soportado: " + post_emb);
	}
	const bool pre_norm = pre.find('n') != std::string::npos;
	if (pre_norm) {
		if (!(pre == "n" && post == "da" && post_top == "n")) {
			throw Error(XT_E_INCOMPATIBLE, "Combinación pre-norm no soportada.");
		}
	} else if (!(pre.empty() && post == "dan" && post_top.empty())) {
		throw Error(XT_E_INCOMPATIBLE, "Combinación post-norm no soportada.");
	}
	const bool ln_emb = post_emb.find('n') != std::string::npos;
	const int capas_enc = std::atoi(obtener("enc-depth", "6").c_str());
	const int capas_dec = std::atoi(obtener("dec-depth", "6").c_str());
	const int cabezas = std::atoi(obtener("transformer-heads", "8").c_str());
	if (capas_enc <= 0 || capas_dec <= 0 || capas_enc > 64 || capas_dec > 64 || cabezas <= 0 || cabezas > 128) {
		throw Error(XT_E_CORRUPT, "Configuración del modelo fuera de rango.");
	}
	const std::string capa_alin = obtener("transformer-guided-alignment-layer", "last");
	const int16_t alineacion = capa_alin == "last" ? int16_t(-1) : static_cast<int16_t>(std::atoi(capa_alin.c_str()) - 1);

	// ---- vocabularios
	std::vector<std::string> v_origen = cargar_vocab_marian(vocabularios.front());
	std::vector<std::string> v_destino = vocabularios.size() == 2 ? cargar_vocab_marian(vocabularios.back()) : v_origen;
	comprobar_cancelacion(c);

	// ---- nombres de tensores de embeddings
	const std::string emb_enc = npz.contiene("encoder_Wemb") ? "encoder_Wemb" : "Wemb";
	const std::string emb_dec = npz.contiene("decoder_Wemb") ? "decoder_Wemb" : "Wemb";
	const bool proyeccion_propia = npz.contiene("decoder_ff_logit_out_W") || npz.contiene("decoder_ff_logit_out_Wt");

	// Dimensión del modelo a partir de los embeddings.
	uint32_t dim = 0;
	uint32_t vocab_enc = 0;
	uint32_t vocab_dec = 0;
	{
		std::string descr;
		bool fortran = false;
		std::vector<uint32_t> forma;
		const std::string b = npz.bruto(emb_dec);
		cuerpo_npy(b, descr, fortran, forma);
		if (forma.size() != 2) {
			throw Error(XT_E_CORRUPT, "Embeddings con forma inesperada.");
		}
		vocab_dec = forma[0];
		dim = forma[1];
		if (emb_enc != emb_dec) {
			const std::string b2 = npz.bruto(emb_enc);
			cuerpo_npy(b2, descr, fortran, forma);
			vocab_enc = forma[0];
		} else {
			vocab_enc = vocab_dec;
		}
	}
	if (v_origen.size() != vocab_enc || v_destino.size() != vocab_dec) {
		throw Error(XT_E_CORRUPT, "El tamaño del vocabulario no coincide con el modelo (" + std::to_string(v_origen.size()) +
			"/" + std::to_string(v_destino.size()) + " frente a " + std::to_string(vocab_enc) + "/" + std::to_string(vocab_dec) + ").");
	}

	// ---- construcción de la lista de variables (equivalente a TransformerSpec)
	std::vector<Variable> vars;
	std::vector<std::pair<std::string, std::string>> alias;
	uint64_t parametros = 0;

	// Caché de la última matriz cuantizada: "X/weight" y "X/weight_scale" se escriben seguidas.
	struct Cuantizada {
		std::string clave;
		std::string pesos;
		std::string escalas;
	};
	auto cache = std::make_shared<Cuantizada>();

	auto agregar_escalar_i8 = [&](const std::string& n, int8_t v) {
		vars.push_back({n, {}, kI8, [v] { return escalar<int8_t>(v); }});
	};
	auto agregar_escalar_i16 = [&](const std::string& n, int16_t v) {
		vars.push_back({n, {}, kI16, [v] { return escalar<int16_t>(v); }});
	};
	auto agregar_vector = [&](const std::string& n, const std::string& clave, uint32_t tam) {
		parametros += tam;
		vars.push_back({n, {tam}, kF32, [&npz, clave, tam] {
			Npy t = npz.tensor(clave);
			if (t.datos.size() != tam) {
				throw Error(XT_E_CORRUPT, "Tamaño inesperado en " + clave);
			}
			return bytes_de(t.datos);
		}});
	};
	// Matriz lineal cuantizada. productor devuelve la matriz ya en forma [salida x entrada].
	auto agregar_lineal = [&](const std::string& base, uint32_t filas, uint32_t cols,
		std::function<std::vector<float>()> productor) {
		parametros += static_cast<uint64_t>(filas) * cols;
		auto generar_par = [cache, base, filas, cols, productor]() {
			if (cache->clave != base) {
				std::vector<float> w = productor();
				if (w.size() != static_cast<size_t>(filas) * cols) {
					throw Error(XT_E_CORRUPT, "Forma inesperada al convertir " + base);
				}
				cache->clave = base;
				cuantizar(w, filas, cols, cache->pesos, cache->escalas);
			}
		};
		vars.push_back({base + "/weight", {filas, cols}, kI8, [cache, generar_par] {
			generar_par();
			return cache->pesos;
		}});
		vars.push_back({base + "/weight_scale", {filas}, kF32, [cache, generar_par] {
			generar_par();
			return cache->escalas;
		}});
	};
	auto lineal_marian = [&](const std::string& base, const std::string& w_clave, uint32_t filas, uint32_t cols) {
		agregar_lineal(base, filas, cols, [&npz, w_clave] { return transponer(npz.tensor(w_clave)); });
	};
	auto lineal_fusion = [&](const std::string& base, std::vector<std::string> claves, uint32_t filas_cada, uint32_t cols) {
		const uint32_t filas = filas_cada * static_cast<uint32_t>(claves.size());
		agregar_lineal(base, filas, cols, [&npz, claves] {
			std::vector<float> r;
			for (const auto& k : claves) {
				std::vector<float> t = transponer(npz.tensor(k));
				r.insert(r.end(), t.begin(), t.end());
			}
			return r;
		});
	};
	auto sesgo_fusion = [&](const std::string& n, std::vector<std::string> claves, uint32_t cada) {
		const uint32_t tam = cada * static_cast<uint32_t>(claves.size());
		parametros += tam;
		vars.push_back({n, {tam}, kF32, [&npz, claves, cada] {
			std::vector<float> r;
			for (const auto& k : claves) {
				Npy t = npz.tensor(k);
				if (t.datos.size() != cada) {
					throw Error(XT_E_CORRUPT, "Sesgo con tamaño inesperado: " + k);
				}
				r.insert(r.end(), t.datos.begin(), t.datos.end());
			}
			return bytes_de(r);
		}});
	};
	auto norma = [&](const std::string& base, const std::string& clave_marian, bool preferir_pre) {
		// set_layer_norm_auto: intenta primero la variante "_pre".
		std::string escala = clave_marian + "_ln_scale";
		std::string sesgo = clave_marian + "_ln_bias";
		if (preferir_pre && npz.contiene(clave_marian + "_ln_scale_pre")) {
			escala += "_pre";
			sesgo += "_pre";
		}
		agregar_vector(base + "/beta", sesgo, dim);
		agregar_vector(base + "/gamma", escala, dim);
	};
	auto atencion = [&](const std::string& base, const std::string& m, bool propia) {
		if (propia) {
			lineal_fusion(base + "/linear_0", {m + "_Wq", m + "_Wk", m + "_Wv"}, dim, dim);
			sesgo_fusion(base + "/linear_0/bias", {m + "_bq", m + "_bk", m + "_bv"}, dim);
			lineal_marian(base + "/linear_1", m + "_Wo", dim, dim);
			agregar_vector(base + "/linear_1/bias", m + "_bo", dim);
		} else {
			lineal_marian(base + "/linear_0", m + "_Wq", dim, dim);
			agregar_vector(base + "/linear_0/bias", m + "_bq", dim);
			lineal_fusion(base + "/linear_1", {m + "_Wk", m + "_Wv"}, dim, dim);
			sesgo_fusion(base + "/linear_1/bias", {m + "_bk", m + "_bv"}, dim);
			lineal_marian(base + "/linear_2", m + "_Wo", dim, dim);
			agregar_vector(base + "/linear_2/bias", m + "_bo", dim);
		}
		norma(base + "/layer_norm", m + "_Wo", true);
	};
	auto ffn = [&](const std::string& base, const std::string& m) {
		Npy w1 = npz.tensor(m + "_W1");   // solo para conocer la dimensión interna
		const uint32_t interna = w1.forma.size() == 2 ? w1.forma[1] : 0;
		if (interna == 0) {
			throw Error(XT_E_CORRUPT, "FFN con forma inesperada en " + m);
		}
		norma(base + "/layer_norm", m + "_ffn", true);
		lineal_marian(base + "/linear_0", m + "_W1", interna, dim);
		agregar_vector(base + "/linear_0/bias", m + "_b1", interna);
		lineal_marian(base + "/linear_1", m + "_W2", dim, interna);
		agregar_vector(base + "/linear_1/bias", m + "_b2", dim);
	};
	auto embeddings = [&](const std::string& base, const std::string& clave, uint32_t vocab) {
		agregar_lineal(base, vocab, dim, [&npz, clave] { return npz.tensor(clave).datos; });
	};

	// Decodificador
	agregar_escalar_i8("decoder/activation", act);
	agregar_escalar_i8("decoder/alibi", 0);
	agregar_escalar_i8("decoder/alibi_use_positive_positions", 0);
	agregar_escalar_i16("decoder/alignment_heads", 1);
	agregar_escalar_i16("decoder/alignment_layer", alineacion);
	embeddings("decoder/embeddings", emb_dec, vocab_dec);
	for (int i = 0; i < capas_dec; ++i) {
		const std::string b = "decoder/layer_" + std::to_string(i);
		const std::string m = "decoder_l" + std::to_string(i + 1);
		atencion(b + "/attention", m + "_context", false);
		ffn(b + "/ffn", m + "_ffn");
		atencion(b + "/self_attention", m + "_self", true);
	}
	if (pre_norm) {
		norma("decoder/layer_norm", "decoder_top", false);
	}
	if (ln_emb) {
		agregar_vector("decoder/layernorm_embedding/beta", "decoder_emb_ln_bias_pre", dim);
		agregar_vector("decoder/layernorm_embedding/gamma", "decoder_emb_ln_scale_pre", dim);
	}
	agregar_escalar_i16("decoder/num_heads", static_cast<int16_t>(cabezas));
	{
		const size_t d = dim;
		vars.push_back({"decoder/position_encodings/encodings", {2048u, dim}, kF32, [d] {
			return bytes_de(posiciones_sinusoidales(d));
		}});
	}
	agregar_escalar_i8("decoder/pre_norm", pre_norm ? 1 : 0);
	agregar_vector("decoder/projection/bias", "decoder_ff_logit_out_b", vocab_dec);
	if (proyeccion_propia) {
		if (npz.contiene("decoder_ff_logit_out_W")) {
			lineal_marian("decoder/projection", "decoder_ff_logit_out_W", vocab_dec, dim);
		} else {
			agregar_lineal("decoder/projection", vocab_dec, dim, [&npz] { return npz.tensor("decoder_ff_logit_out_Wt").datos; });
		}
	} else {
		alias.emplace_back("decoder/projection/weight", "decoder/embeddings/weight");
	}
	agregar_escalar_i8("decoder/scale_alibi", 0);
	agregar_escalar_i8("decoder/scale_embeddings", 1);
	agregar_escalar_i8("decoder/start_from_zero_embedding", 1);

	// Codificador
	agregar_escalar_i8("encoder/activation", act);
	if (emb_enc == emb_dec) {
		alias.emplace_back("encoder/embeddings_0/weight", "decoder/embeddings/weight");
	} else {
		embeddings("encoder/embeddings_0", emb_enc, vocab_enc);
	}
	agregar_escalar_i8("encoder/embeddings_merge", 0);
	for (int i = 0; i < capas_enc; ++i) {
		const std::string b = "encoder/layer_" + std::to_string(i);
		const std::string m = "encoder_l" + std::to_string(i + 1);
		ffn(b + "/ffn", m + "_ffn");
		atencion(b + "/self_attention", m + "_self", true);
	}
	if (pre_norm) {
		norma("encoder/layer_norm", "encoder_top", false);
	}
	if (ln_emb) {
		agregar_vector("encoder/layernorm_embedding/beta", "encoder_emb_ln_bias_pre", dim);
		agregar_vector("encoder/layernorm_embedding/gamma", "encoder_emb_ln_scale_pre", dim);
	}
	agregar_escalar_i8("encoder/multi_query_attention", 0);
	agregar_escalar_i16("encoder/num_heads", static_cast<int16_t>(cabezas));
	alias.emplace_back("encoder/position_encodings/encodings", "decoder/position_encodings/encodings");
	agregar_escalar_i8("encoder/pre_norm", pre_norm ? 1 : 0);
	agregar_escalar_i8("encoder/scale_embeddings", 1);

	std::sort(vars.begin(), vars.end(), [](const Variable& a, const Variable& b) { return a.nombre < b.nombre; });
	std::sort(alias.begin(), alias.end());

	// ---- escritura
	std::error_code ec;
	fs::create_directories(salida, ec);
	const fs::path bin = salida / L"model.bin";
	const fs::path tmp = salida / L"model.bin.tmp";
	{
		std::ofstream f(tmp, std::ios::binary | std::ios::trunc);
		if (!f) {
			throw Error(XT_E_IO, "No se puede crear " + ruta_utf8(tmp));
		}
		const uint32_t version = kVersionBinaria;
		f.write(reinterpret_cast<const char*>(&version), 4);
		escribir_cadena(f, "TransformerSpec");
		const uint32_t revision = kRevisionTransformer;
		f.write(reinterpret_cast<const char*>(&revision), 4);
		const uint32_t nvars = static_cast<uint32_t>(vars.size());
		f.write(reinterpret_cast<const char*>(&nvars), 4);
		for (const auto& v : vars) {
			comprobar_cancelacion(c);
			const std::string datos = v.generar();
			escribir_cadena(f, v.nombre);
			const uint8_t rango = static_cast<uint8_t>(v.forma.size());
			f.write(reinterpret_cast<const char*>(&rango), 1);
			for (uint32_t d : v.forma) {
				f.write(reinterpret_cast<const char*>(&d), 4);
			}
			const uint8_t tipo = v.tipo;
			f.write(reinterpret_cast<const char*>(&tipo), 1);
			const uint32_t n = static_cast<uint32_t>(datos.size());
			f.write(reinterpret_cast<const char*>(&n), 4);
			f.write(datos.data(), static_cast<std::streamsize>(datos.size()));
			if (!f) {
				throw Error(XT_E_DISK_FULL, "Error al escribir el modelo convertido (¿disco lleno?).");
			}
		}
		const uint32_t nalias = static_cast<uint32_t>(alias.size());
		f.write(reinterpret_cast<const char*>(&nalias), 4);
		for (const auto& [a, b] : alias) {
			escribir_cadena(f, a);
			escribir_cadena(f, b);
		}
		f.flush();
		if (!f) {
			throw Error(XT_E_DISK_FULL, "Error al escribir el modelo convertido (¿disco lleno?).");
		}
	}
	fs::remove(bin, ec);
	fs::rename(tmp, bin, ec);
	if (ec) {
		throw Error(XT_E_IO, "No se pudo completar model.bin: " + ec.message());
	}

	// config.json idéntico al de la referencia (claves ordenadas, sangría 2).
	nlohmann::ordered_json config;
	config["add_source_bos"] = false;
	config["add_source_eos"] = true;
	config["bos_token"] = "<s>";
	config["decoder_start_token"] = "<s>";
	config["eos_token"] = "</s>";
	config["layer_norm_epsilon"] = nullptr;
	config["multi_query_attention"] = false;
	config["unk_token"] = "<unk>";
	escribir_atomico(salida / L"config.json", config.dump(2) + "\n");

	ResultadoConversion r;
	r.vocabulario_compartido = v_origen == v_destino;
	if (r.vocabulario_compartido) {
		escribir_atomico(salida / L"shared_vocabulary.json", json_vocabulario(v_origen));
	} else {
		escribir_atomico(salida / L"source_vocabulary.json", json_vocabulario(v_origen));
		escribir_atomico(salida / L"target_vocabulary.json", json_vocabulario(v_destino));
	}
	r.vocab_origen = static_cast<uint32_t>(v_origen.size());
	r.vocab_destino = static_cast<uint32_t>(v_destino.size());
	r.parametros = parametros;
	r.arquitectura = "transformer " + std::to_string(capas_enc) + "-" + std::to_string(capas_dec) + ", " +
		std::to_string(cabezas) + " cabezas, dim " + std::to_string(dim) + (pre_norm ? ", pre-norm" : ", post-norm") +
		", " + activacion;
	return r;
}

} // namespace xt
