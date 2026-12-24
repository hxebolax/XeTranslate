// detector_eld.cpp - Implementación del detector ELD.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
// Algoritmo de ELD-C 0.4.0, Copyright Nito T.M., Apache-2.0 (ver src/terceros/eldc/LICENSE).
#include "detector_eld.h"

#include <algorithm>
#include <cstring>
#include <fstream>

#include <miniz.h>

#include "terceros/eldc/eld_tolower.h"
#include "terceros/eldc/eld_unicode_bits.h"

namespace xt {

namespace {

constexpr char kMagia[8] = {'X', 'T', 'E', 'L', 'D', '0', '0', '1'};
constexpr size_t kMaxNgramas = 500;
constexpr size_t kMaxBytes = 1000;

[[noreturn]] void danado(const std::string& que) {
	throw Error(XT_E_CORRUPT, "La base de datos del detector ELD no es válida: " + que);
}

uint64_t hash64(uint64_t v) {
	v ^= v >> 30;
	v *= 0xbf58476d1ce4e5b9ULL;
	v ^= v >> 27;
	return v;
}

bool en_mapa(const uint8_t* mapa, uint32_t cp) {
	return cp <= 0xFFFF && ((mapa[cp >> 3] >> (cp & 7)) & 1);
}

/// Descomprime un .gz completo en memoria.
std::string descomprimir_gzip(const std::string& gz, size_t limite) {
	const auto* p = reinterpret_cast<const unsigned char*>(gz.data());
	const size_t n = gz.size();
	if (n < 18 || p[0] != 0x1F || p[1] != 0x8B || p[2] != 8) {
		danado("no es un archivo gzip");
	}
	const unsigned char banderas = p[3];
	size_t i = 10;
	if (banderas & 4) {
		i += 2 + static_cast<size_t>(p[10] | (p[11] << 8));
	}
	for (const unsigned char b : {static_cast<unsigned char>(8), static_cast<unsigned char>(16)}) {  // nombre y comentario
		if (banderas & b) {
			while (i < n && p[i]) {
				++i;
			}
			++i;
		}
	}
	if (banderas & 2) {
		i += 2;
	}
	if (i + 8 >= n) {
		danado("cabecera gzip incompleta");
	}
	const size_t tam = p[n - 4] | (p[n - 3] << 8) | (p[n - 2] << 16) | (static_cast<size_t>(p[n - 1]) << 24);
	if (!tam || tam > limite) {
		danado("tamaño descomprimido no admitido");
	}
	std::string r(tam, '\0');
	if (tinfl_decompress_mem_to_mem(r.data(), tam, p + i, n - 8 - i, 0) != tam) {
		danado("gzip dañado");
	}
	const uint32_t crc = p[n - 8] | (p[n - 7] << 8) | (p[n - 6] << 16) | (static_cast<uint32_t>(p[n - 5]) << 24);
	if (static_cast<uint32_t>(mz_crc32(MZ_CRC32_INIT, reinterpret_cast<const unsigned char*>(r.data()), tam)) != crc) {
		danado("la suma del gzip no coincide");
	}
	return r;
}

/// Contenido del primer archivo del tar cuya ruta termina en el sufijo.
std::string_view buscar_en_tar(std::string_view tar, std::string_view sufijo) {
	size_t p = 0;
	while (p + 512 <= tar.size() && tar[p]) {
		const std::string_view cab = tar.substr(p, 512);
		std::string_view nombre = cab.substr(0, 100);
		nombre = nombre.substr(0, std::min(nombre.size(), nombre.find('\0')));
		uint64_t tam = 0;
		for (const char c : cab.substr(124, 12)) {
			if (c >= '0' && c <= '7') {
				tam = tam * 8 + static_cast<uint64_t>(c - '0');
			}
		}
		if (tam > tar.size() - p - 512) {
			danado("tar incompleto");
		}
		if (nombre.size() >= sufijo.size() && nombre.substr(nombre.size() - sufijo.size()) == sufijo) {
			return tar.substr(p + 512, static_cast<size_t>(tam));
		}
		p += 512 + static_cast<size_t>((tam + 511) / 512 * 512);
	}
	return {};
}

/// Cuerpo (entre llaves) de la tabla de C declarada con ese nombre.
std::string_view cuerpo_tabla(std::string_view fuente, const std::string& nombre) {
	size_t p = fuente.find(nombre + "[");
	const size_t ini = p == std::string_view::npos ? p : fuente.find("= {", p);
	const size_t fin = ini == std::string_view::npos ? ini : fuente.find("};", ini);
	if (fin == std::string_view::npos) {
		danado("falta la tabla " + nombre);
	}
	return fuente.substr(ini + 3, fin - ini - 3);
}

/// Lee el siguiente entero de C (decimal o hexadecimal, con o sin sufijo u).
bool leer_entero(std::string_view s, size_t& i, uint32_t& v) {
	while (i < s.size() && (s[i] < '0' || s[i] > '9')) {
		++i;
	}
	if (i >= s.size()) {
		return false;
	}
	uint64_t n = 0;
	const bool hexa = s[i] == '0' && i + 1 < s.size() && (s[i + 1] == 'x' || s[i + 1] == 'X');
	if (hexa) {
		i += 2;
	}
	for (; i < s.size(); ++i) {
		const char c = s[i];
		int d;
		if (c >= '0' && c <= '9') {
			d = c - '0';
		} else if (hexa && c >= 'a' && c <= 'f') {
			d = c - 'a' + 10;
		} else if (hexa && c >= 'A' && c <= 'F') {
			d = c - 'A' + 10;
		} else {
			break;
		}
		n = n * (hexa ? 16 : 10) + static_cast<uint64_t>(d);
		if (n > 0xFFFFFFFFull) {
			danado("número fuera de rango");
		}
	}
	while (i < s.size() && (s[i] == 'u' || s[i] == 'U')) {
		++i;
	}
	v = static_cast<uint32_t>(n);
	return true;
}

/// Minúsculas conservando la longitud en bytes (igual que ELD-C: la base se entrenó así).
void a_minusculas(std::string& s) {
	auto* u = reinterpret_cast<unsigned char*>(s.data());
	const size_t n = s.size();
	size_t i = 0;
	while (i < n) {
		const unsigned char b = u[i];
		if (b < 0x80) {
			if (b >= 'A' && b <= 'Z') {
				u[i] = b + 32;
			}
			++i;
		} else if (b < 0xC2 || i + 1 >= n) {
			++i;
		} else if (b < 0xE0) {
			const uint32_t cp = ((b & 0x1Fu) << 6) | (u[i + 1] & 0x3Fu);
			if (const uint32_t m = cp >= 0x80 ? TOLOWER_BMP2[cp - 0x80] : 0) {
				u[i] = static_cast<unsigned char>(0xC0 | (m >> 6));
				u[i + 1] = static_cast<unsigned char>(0x80 | (m & 0x3F));
			}
			i += 2;
		} else if (b < 0xF0) {
			if (i + 2 >= n) {
				++i;
				continue;
			}
			unsigned char& b1 = u[i + 1];
			unsigned char& b2 = u[i + 2];
			if (b == 0xE1) {
				if (b1 == 0x82 && b2 >= 0xA0) {
					u[i] = 0xE2; b1 = 0xB4; b2 -= 0x20;
				} else if (b1 == 0x83 && b2 >= 0x80 && b2 <= 0x85) {
					u[i] = 0xE2; b1 = 0xB4; b2 += 0x20;
				} else if (b1 >= 0xB8 && b1 <= 0xBB && !(b2 & 1) && !(b1 == 0xBA && b2 == 0x9E)) {
					b2 += 1;
				}
			} else if (b == 0xEF && b1 == 0xBC && b2 >= 0xA1 && b2 <= 0xBA) {
				b1 = 0xBD;
				b2 -= 0x20;
			}
			i += 3;
		} else {
			i += std::min<size_t>(4, n - i);
		}
	}
}

enum class Clase { otro, letra, cjk, apostrofo };

/// Clasifica el carácter que empieza en p y devuelve su longitud en bytes.
size_t siguiente(const unsigned char* p, size_t quedan, Clase& clase) {
	const unsigned char b = *p;
	clase = Clase::otro;
	if (b < 0x80) {
		if ((b >= 'a' && b <= 'z') || (b >= 'A' && b <= 'Z')) {
			clase = Clase::letra;
		} else if (b == '\'' || b == '`') {
			clase = Clase::apostrofo;
		}
		return 1;
	}
	if (b < 0xC2 || quedan < 2) {
		return 1;
	}
	if (b < 0xE0) {
		if (en_mapa(LETTER_BITS, ((b & 0x1Fu) << 6) | (p[1] & 0x3Fu))) {
			clase = Clase::letra;
		}
		return 2;
	}
	if (b < 0xF0) {
		if (quedan < 3) {
			return 1;
		}
		const uint32_t cp = ((b & 0x0Fu) << 12) | ((p[1] & 0x3Fu) << 6) | (p[2] & 0x3Fu);
		if (cp == 0x2019) {
			clase = Clase::apostrofo;
		} else if (cp >= 0x1100 && cp <= 0xFFDC && en_mapa(CJK_BITS, cp)) {
			clase = Clase::cjk;
		} else if (en_mapa(LETTER_BITS, cp)) {
			clase = Clase::letra;
		}
		return 3;
	}
	if (quedan < 4) {
		return quedan;
	}
	const uint32_t cp = ((b & 0x07u) << 18) | ((p[1] & 0x3Fu) << 12) | ((p[2] & 0x3Fu) << 6) | (p[3] & 0x3Fu);
	if ((cp >= 0x20000 && cp <= 0x2A6DF) || (cp >= 0x2A700 && cp <= 0x2EBEF) || (cp >= 0x2F800 && cp <= 0x2FA1F)) {
		clase = Clase::cjk;
	}
	return 4;
}

template <typename T>
void escribir(std::ofstream& f, const T* datos, size_t n) {
	f.write(reinterpret_cast<const char*>(datos), static_cast<std::streamsize>(n * sizeof(T)));
}

template <typename T>
void leer(std::ifstream& f, T* datos, size_t n) {
	f.read(reinterpret_cast<char*>(datos), static_cast<std::streamsize>(n * sizeof(T)));
	if (!f) {
		danado("archivo incompleto");
	}
}

} // namespace

void DetectorEld::convertir(const fs::path& tar_gz, const fs::path& destino, const fs::path& licencia, const Cancelacion* c) {
	const std::string tar = descomprimir_gzip(leer_archivo(tar_gz, 64ull << 20), 256u << 20);
	comprobar_cancelacion(c);
	const std::string_view db = buscar_en_tar(tar, "/src/eldc/large_db.h");
	if (db.empty()) {
		danado("el paquete no contiene large_db.h");
	}
	std::vector<std::string> idiomas;
	const std::string_view codigos = cuerpo_tabla(db, "ELD_langCodes");
	for (size_t i = codigos.find('"'); i != std::string_view::npos;) {
		const size_t f = codigos.find('"', i + 1);
		if (f == std::string_view::npos || f - i - 1 < 2 || f - i - 1 > 3) {
			danado("código de idioma no válido");
		}
		idiomas.emplace_back(codigos.substr(i + 1, f - i - 1));
		i = codigos.find('"', f + 1);
	}
	// Cada hueco de la tabla es {huella,meta} o, si está libre, {0}.
	std::vector<Hueco> tabla;
	tabla.reserve(1u << 21);
	const std::string_view huecos = cuerpo_tabla(db, "ELD_hashtable");
	for (size_t i = huecos.find('{'); i != std::string_view::npos; i = huecos.find('{', i)) {
		const size_t f = huecos.find('}', i);
		if (f == std::string_view::npos) {
			danado("tabla incompleta");
		}
		const std::string_view h = huecos.substr(i, f - i);
		Hueco x{0, 0};
		size_t j = 0;
		if (!leer_entero(h, j, x.huella)) {
			danado("hueco vacío");
		}
		leer_entero(h, j, x.meta);
		tabla.push_back(x);
		i = f;
	}
	comprobar_cancelacion(c);
	std::vector<uint32_t> puntos;
	const std::string_view blob = cuerpo_tabla(db, "ELD_blob");
	puntos.reserve(blob.size() / 11);
	uint32_t v = 0;
	for (size_t i = 0; leer_entero(blob, i, v);) {
		puntos.push_back(v);
	}
	std::ofstream f(destino, std::ios::binary | std::ios::trunc);
	const uint32_t cab[3] = {static_cast<uint32_t>(idiomas.size()), static_cast<uint32_t>(tabla.size()), static_cast<uint32_t>(puntos.size())};
	escribir(f, kMagia, 8);
	escribir(f, cab, 3);
	for (const auto& l : idiomas) {
		char cod[4] = {};
		std::memcpy(cod, l.data(), std::min<size_t>(3, l.size()));
		escribir(f, cod, 4);
	}
	escribir(f, tabla.data(), tabla.size());
	escribir(f, puntos.data(), puntos.size());
	f.close();
	if (!f) {
		throw Error(XT_E_IO, "No se pudo guardar la base de datos del detector ELD.");
	}
	if (!licencia.empty()) {
		const std::string_view texto = buscar_en_tar(tar, "/LICENSE");
		std::ofstream l(licencia, std::ios::binary | std::ios::trunc);
		l.write(texto.data(), static_cast<std::streamsize>(texto.size()));
	}
}

DetectorEld::DetectorEld(const fs::path& archivo) {
	std::ifstream f(archivo, std::ios::binary);
	if (!f) {
		throw Error(XT_E_IO, "No se puede abrir la base de datos del detector ELD.");
	}
	char magia[8];
	uint32_t cab[3];
	leer(f, magia, 8);
	leer(f, cab, 3);
	// El número de huecos es potencia de 2; las posiciones de los puntos ocupan 24 bits.
	if (std::memcmp(magia, kMagia, 8) != 0 || cab[0] < 2 || cab[0] > kMaxIdiomas || cab[1] < 1024 || cab[1] > (1u << 24) ||
		(cab[1] & (cab[1] - 1)) != 0 || !cab[2] || cab[2] > (1u << 24)) {
		danado("cabecera desconocida");
	}
	for (uint32_t i = 0; i < cab[0]; ++i) {
		char cod[5] = {};
		leer(f, cod, 4);
		idiomas_.emplace_back(cod);
	}
	tabla_.resize(cab[1]);
	leer(f, tabla_.data(), tabla_.size());
	puntos_.resize(cab[2]);
	leer(f, puntos_.data(), puntos_.size());
	// Con esto puntuar() no necesita comprobar límites, y la búsqueda siempre encuentra un hueco libre.
	bool hay_libre = false;
	for (const auto& h : tabla_) {
		hay_libre = hay_libre || !h.huella;
		if (h.huella && static_cast<size_t>(h.meta & 0xFFFFFF) + (h.meta >> 24) > puntos_.size()) {
			danado("posición fuera de la tabla");
		}
	}
	if (!hay_libre || std::any_of(puntos_.begin(), puntos_.end(), [&](uint32_t p) { return (p & 0xFF) >= cab[0]; })) {
		danado("contenido incoherente");
	}
}

bool DetectorEld::puntuar(std::string_view texto, Puntos& puntos) const {
	puntos.fill(0.0f);
	// Como el original, solo se miran los primeros 1000 bytes (sin cortar un carácter).
	size_t n = std::min(texto.size(), kMaxBytes);
	while (n > 0 && n < texto.size() && (static_cast<unsigned char>(texto[n]) & 0xC0) == 0x80) {
		--n;
	}
	std::string s(texto.substr(0, n));
	a_minusculas(s);

	uint64_t claves[kMaxNgramas];
	size_t total = 0;
	auto anadir = [&](bool inicio, const unsigned char* p, size_t largo, bool fin) {
		if (total >= kMaxNgramas) {
			return;
		}
		char k[8] = {};
		size_t i = 0;
		if (inicio) {
			k[i++] = ' ';
		}
		std::memcpy(k + i, p, largo);
		i += largo;
		if (fin) {
			k[i] = ' ';
		}
		std::memcpy(&claves[total++], k, 8);
	};
	// Deshace las repeticiones cada vez que se llena, para que cuenten 500 n-gramas distintos.
	auto compactar = [&] {
		std::sort(claves, claves + total);
		total = static_cast<size_t>(std::unique(claves, claves + total) - claves);
	};

	const auto* p = reinterpret_cast<const unsigned char*>(s.data());
	const auto* fin = p + s.size();
	while (p < fin) {
		if (total >= kMaxNgramas) {
			compactar();
			if (total >= kMaxNgramas) {
				break;
			}
		}
		Clase clase;
		size_t w = siguiente(p, static_cast<size_t>(fin - p), clase);
		if (clase == Clase::cjk) {
			anadir(true, p, w, true);
			p += w;
			continue;
		}
		if (clase != Clase::letra) {
			p += w;
			continue;
		}
		const unsigned char* palabra = p;
		p += w;
		while (p < fin) {
			w = siguiente(p, static_cast<size_t>(fin - p), clase);
			if (clase == Clase::apostrofo) {
				// El apóstrofo solo forma parte de la palabra si detrás hay otra letra.
				const unsigned char* q = p + w;
				Clase tras = Clase::otro;
				if (q < fin) {
					siguiente(q, static_cast<size_t>(fin - q), tras);
				}
				if (tras != Clase::letra) {
					break;
				}
			} else if (clase != Clase::letra) {
				break;
			}
			p += w;
		}
		const size_t largo = static_cast<size_t>(p - palabra);
		if (largo <= 6) {
			anadir(true, palabra, largo, true);
			continue;
		}
		anadir(true, palabra, 6, false);
		for (size_t j = 6; j + 6 < largo; j += 6) {
			anadir(false, palabra + j, 6, false);
		}
		anadir(false, palabra + largo - 6, 6, true);
	}
	compactar();
	if (!total) {
		return false;
	}
	const uint32_t mascara = static_cast<uint32_t>(tabla_.size() - 1);
	for (size_t i = 0; i < total; ++i) {
		const uint64_t h = hash64(claves[i]);
		const uint32_t huella = std::max<uint32_t>(1, static_cast<uint32_t>(h >> 32));
		for (uint32_t x = static_cast<uint32_t>(h) & mascara; tabla_[x].huella; x = (x + 1) & mascara) {
			if (tabla_[x].huella != huella) {
				continue;
			}
			const uint32_t desde = tabla_[x].meta & 0xFFFFFF;
			const uint32_t cuantos = tabla_[x].meta >> 24;
			for (uint32_t j = desde; j < desde + cuantos; ++j) {
				const uint32_t bits = puntos_[j] & 0xFFFFFF00u;
				float v;
				std::memcpy(&v, &bits, 4);
				puntos[puntos_[j] & 0xFF] += v;
			}
			break;
		}
	}
	// 0,0001 es la escala con la que ELD normaliza sus puntuaciones (1 - e^-x).
	for (auto& v : puntos) {
		v = v * 0.0001f / static_cast<float>(total);
	}
	return true;
}

} // namespace xt
