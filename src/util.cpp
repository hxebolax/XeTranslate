// util.cpp - Implementación de utilidades comunes.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "util.h"

#include <windows.h>
#include <bcrypt.h>

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <random>

namespace xt {

void comprobar_cancelacion(const Cancelacion* c) {
	if (c && c->load(std::memory_order_relaxed)) {
		throw Error(XT_E_CANCELLED, "Operación cancelada.");
	}
}

// ---------------------------------------------------------------- UTF-8

std::wstring a_wide(std::string_view utf8) {
	if (utf8.empty()) {
		return {};
	}
	int n = MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), nullptr, 0);
	if (n <= 0) {
		// Texto no válido: se sanea antes de convertir.
		std::string limpio = sanear_utf8(utf8);
		n = MultiByteToWideChar(CP_UTF8, 0, limpio.data(), static_cast<int>(limpio.size()), nullptr, 0);
		std::wstring w(static_cast<size_t>(n), L'\0');
		MultiByteToWideChar(CP_UTF8, 0, limpio.data(), static_cast<int>(limpio.size()), w.data(), n);
		return w;
	}
	std::wstring w(static_cast<size_t>(n), L'\0');
	MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), w.data(), n);
	return w;
}

std::string a_utf8(std::wstring_view wide) {
	if (wide.empty()) {
		return {};
	}
	int n = WideCharToMultiByte(CP_UTF8, 0, wide.data(), static_cast<int>(wide.size()), nullptr, 0, nullptr, nullptr);
	std::string s(static_cast<size_t>(n), '\0');
	WideCharToMultiByte(CP_UTF8, 0, wide.data(), static_cast<int>(wide.size()), s.data(), n, nullptr, nullptr);
	return s;
}

char32_t leer_cp(std::string_view s, size_t& i) {
	const unsigned char c = static_cast<unsigned char>(s[i]);
	if (c < 0x80) {
		i += 1;
		return c;
	}
	int extra = 0;
	char32_t cp = 0;
	if ((c & 0xE0) == 0xC0) {
		extra = 1;
		cp = c & 0x1F;
	} else if ((c & 0xF0) == 0xE0) {
		extra = 2;
		cp = c & 0x0F;
	} else if ((c & 0xF8) == 0xF0) {
		extra = 3;
		cp = c & 0x07;
	} else {
		i += 1;
		return 0xFFFD;
	}
	for (int k = 1; k <= extra; ++k) {
		if (i + k >= s.size()) {
			i += 1;
			return 0xFFFD;
		}
		const unsigned char cc = static_cast<unsigned char>(s[i + k]);
		if ((cc & 0xC0) != 0x80) {
			i += 1;
			return 0xFFFD;
		}
		cp = (cp << 6) | (cc & 0x3F);
	}
	// Rechaza formas sobrelargas, sustitutos y valores fuera de rango.
	if ((extra == 1 && cp < 0x80) || (extra == 2 && cp < 0x800) || (extra == 3 && cp < 0x10000) ||
		(cp >= 0xD800 && cp <= 0xDFFF) || cp > 0x10FFFF) {
		i += 1;
		return 0xFFFD;
	}
	i += static_cast<size_t>(extra) + 1;
	return cp;
}

void escribir_cp(std::string& o, char32_t cp) {
	if (cp < 0x80) {
		o.push_back(static_cast<char>(cp));
	} else if (cp < 0x800) {
		o.push_back(static_cast<char>(0xC0 | (cp >> 6)));
		o.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
	} else if (cp < 0x10000) {
		o.push_back(static_cast<char>(0xE0 | (cp >> 12)));
		o.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
		o.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
	} else {
		o.push_back(static_cast<char>(0xF0 | (cp >> 18)));
		o.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
		o.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
		o.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
	}
}

std::string sanear_utf8(std::string_view entrada) {
	std::string o;
	o.reserve(entrada.size());
	size_t i = 0;
	while (i < entrada.size()) {
		char32_t cp = leer_cp(entrada, i);
		if (cp == 0) {
			continue; // los ceros incrustados se descartan
		}
		escribir_cp(o, cp);
	}
	return o;
}

std::u32string a_u32(std::string_view s) {
	std::u32string r;
	r.reserve(s.size());
	size_t i = 0;
	while (i < s.size()) {
		r.push_back(leer_cp(s, i));
	}
	return r;
}

std::string desde_u32(std::u32string_view s) {
	std::string r;
	r.reserve(s.size());
	for (char32_t c : s) {
		escribir_cp(r, c);
	}
	return r;
}

std::string minusculas_ascii(std::string s) {
	for (char& c : s) {
		if (c >= 'A' && c <= 'Z') {
			c = static_cast<char>(c - 'A' + 'a');
		}
	}
	return s;
}

std::string recortar(std::string_view s) {
	size_t a = 0;
	size_t b = s.size();
	while (a < b && static_cast<unsigned char>(s[a]) <= 0x20) {
		++a;
	}
	while (b > a && static_cast<unsigned char>(s[b - 1]) <= 0x20) {
		--b;
	}
	return std::string(s.substr(a, b - a));
}

bool empieza_por(std::string_view s, std::string_view p) {
	return s.size() >= p.size() && s.compare(0, p.size(), p) == 0;
}

bool termina_en(std::string_view s, std::string_view p) {
	return s.size() >= p.size() && s.compare(s.size() - p.size(), p.size(), p) == 0;
}

static char32_t cp_minuscula(char32_t c) {
	if (c >= 'A' && c <= 'Z') {
		return c + 32;
	}
	if ((c >= 0xC0 && c <= 0xDE && c != 0xD7)) {
		return c + 32;
	}
	if (c >= 0x100 && c <= 0x17F) {
		// Latín extendido A: pares mayúscula/minúscula alternos (aproximación válida casi siempre).
		if ((c >= 0x139 && c <= 0x148) || (c >= 0x179 && c <= 0x17E)) {
			return (c % 2 == 1) ? c + 1 : c;
		}
		return (c % 2 == 0) ? c + 1 : c;
	}
	if (c >= 0x391 && c <= 0x3AB && c != 0x3A2) {
		return c + 32; // griego
	}
	if (c >= 0x410 && c <= 0x42F) {
		return c + 32; // cirílico básico
	}
	if (c >= 0x400 && c <= 0x40F) {
		return c + 80;
	}
	return c;
}

std::string minusculas(std::string_view s) {
	std::string r;
	r.reserve(s.size());
	size_t i = 0;
	while (i < s.size()) {
		escribir_cp(r, cp_minuscula(leer_cp(s, i)));
	}
	return r;
}

bool es_letra(char32_t c) {
	if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) {
		return true;
	}
	if (c < 0xC0) {
		return c == 0xAA || c == 0xB5 || c == 0xBA;
	}
	if (c == 0xD7 || c == 0xF7) {
		return false;
	}
	// Bloques de puntuación, símbolos y espacios conocidos.
	if ((c >= 0x2000 && c <= 0x2BFF) || (c >= 0x3000 && c <= 0x303F) || (c >= 0xFF00 && c <= 0xFF20) ||
		(c >= 0xFE30 && c <= 0xFE4F) || (c >= 0x1F000 && c <= 0x1FAFF) || (c >= 0xE000 && c <= 0xF8FF) ||
		c == 0xFFFD) {
		return false;
	}
	return true;
}

bool es_digito(char32_t c) {
	return (c >= '0' && c <= '9') || (c >= 0x660 && c <= 0x669) || (c >= 0xFF10 && c <= 0xFF19);
}

bool es_espacio(char32_t c) {
	return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == 0x0B || c == 0x0C || c == 0xA0 ||
		c == 0x2028 || c == 0x2029 || (c >= 0x2000 && c <= 0x200A) || c == 0x202F || c == 0x205F || c == 0x3000;
}

bool es_mayuscula(char32_t c) {
	return cp_minuscula(c) != c;
}

bool es_puntuacion(char32_t c) {
	return !es_letra(c) && !es_digito(c) && !es_espacio(c);
}

// ---------------------------------------------------------------- rutas y archivos

fs::path ruta(std::string_view utf8) {
	return fs::path(a_wide(utf8));
}

std::string ruta_utf8(const fs::path& p) {
	return a_utf8(p.native());
}

std::string leer_archivo(const fs::path& p, uint64_t limite) {
	std::ifstream f(p, std::ios::binary);
	if (!f) {
		throw Error(XT_E_IO, "No se puede abrir el archivo: " + ruta_utf8(p));
	}
	f.seekg(0, std::ios::end);
	const auto tam = static_cast<uint64_t>(f.tellg());
	if (tam > limite) {
		throw Error(XT_E_CORRUPT, "El archivo supera el tamaño máximo permitido: " + ruta_utf8(p));
	}
	f.seekg(0, std::ios::beg);
	std::string datos(static_cast<size_t>(tam), '\0');
	if (tam && !f.read(datos.data(), static_cast<std::streamsize>(tam))) {
		throw Error(XT_E_IO, "Error al leer el archivo: " + ruta_utf8(p));
	}
	return datos;
}

void escribir_atomico(const fs::path& p, std::string_view datos) {
	std::error_code ec;
	fs::create_directories(p.parent_path(), ec);
	fs::path tmp = p;
	tmp += L".tmp";
	{
		std::ofstream f(tmp, std::ios::binary | std::ios::trunc);
		if (!f) {
			throw Error(XT_E_IO, "No se puede escribir: " + ruta_utf8(tmp));
		}
		f.write(datos.data(), static_cast<std::streamsize>(datos.size()));
		f.flush();
		if (!f) {
			throw Error(XT_E_DISK_FULL, "Error al escribir (¿disco lleno?): " + ruta_utf8(tmp));
		}
	}
	if (!MoveFileExW(tmp.c_str(), p.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
		throw Error(XT_E_IO, "No se puede reemplazar el archivo: " + ruta_utf8(p));
	}
}

uint64_t tamano_carpeta(const fs::path& p) {
	uint64_t total = 0;
	std::error_code ec;
	for (fs::recursive_directory_iterator it(p, ec), fin; it != fin; it.increment(ec)) {
		if (ec) {
			break;
		}
		if (it->is_regular_file(ec)) {
			total += it->file_size(ec);
		}
	}
	return total;
}

uint64_t espacio_libre(const fs::path& p) {
	ULARGE_INTEGER libre{};
	if (GetDiskFreeSpaceExW(p.c_str(), &libre, nullptr, nullptr)) {
		return libre.QuadPart;
	}
	return UINT64_MAX;
}

bool borrar_carpeta(const fs::path& p) {
	std::error_code ec;
	if (!fs::exists(p, ec)) {
		return true;
	}
	fs::path papelera = p;
	papelera += L".borrando-" + std::to_wstring(GetTickCount64());
	if (MoveFileExW(p.c_str(), papelera.c_str(), 0)) {
		fs::remove_all(papelera, ec);
		return true;
	}
	fs::remove_all(p, ec);
	return !fs::exists(p, ec);
}

std::string nombre_seguro(std::string_view id) {
	std::string r;
	for (char c : id) {
		const bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-' || c == '.';
		r.push_back(ok ? c : '_');
	}
	if (r.size() > 120) {
		r = r.substr(0, 100) + "_" + sha256_datos(id).substr(0, 16);
	}
	return r;
}

// ---------------------------------------------------------------- hash

namespace {
class Sha256 {
public:
	Sha256() {
		if (BCryptOpenAlgorithmProvider(&alg_, BCRYPT_SHA256_ALGORITHM, nullptr, 0) != 0) {
			throw Error(XT_E_INTERNAL, "BCrypt SHA-256 no disponible.");
		}
		if (BCryptCreateHash(alg_, &hash_, nullptr, 0, nullptr, 0, 0) != 0) {
			BCryptCloseAlgorithmProvider(alg_, 0);
			throw Error(XT_E_INTERNAL, "No se pudo crear el hash SHA-256.");
		}
	}
	~Sha256() {
		if (hash_) {
			BCryptDestroyHash(hash_);
		}
		if (alg_) {
			BCryptCloseAlgorithmProvider(alg_, 0);
		}
	}
	void actualizar(const void* d, size_t n) {
		BCryptHashData(hash_, static_cast<PUCHAR>(const_cast<void*>(d)), static_cast<ULONG>(n), 0);
	}
	std::string fin() {
		unsigned char r[32];
		BCryptFinishHash(hash_, r, 32, 0);
		static const char* hex = "0123456789abcdef";
		std::string s;
		for (unsigned char b : r) {
			s.push_back(hex[b >> 4]);
			s.push_back(hex[b & 15]);
		}
		return s;
	}
private:
	BCRYPT_ALG_HANDLE alg_ = nullptr;
	BCRYPT_HASH_HANDLE hash_ = nullptr;
};
} // namespace

std::string sha256_archivo(const fs::path& p, const Cancelacion* c) {
	std::ifstream f(p, std::ios::binary);
	if (!f) {
		throw Error(XT_E_IO, "No se puede abrir para calcular el hash: " + ruta_utf8(p));
	}
	Sha256 h;
	std::vector<char> buf(1 << 20);
	while (f) {
		comprobar_cancelacion(c);
		f.read(buf.data(), static_cast<std::streamsize>(buf.size()));
		const auto n = f.gcount();
		if (n > 0) {
			h.actualizar(buf.data(), static_cast<size_t>(n));
		}
	}
	return h.fin();
}

std::string sha256_datos(std::string_view datos) {
	Sha256 h;
	h.actualizar(datos.data(), datos.size());
	return h.fin();
}

// ---------------------------------------------------------------- tiempo

double reloj_ms() {
	using namespace std::chrono;
	return duration<double, std::milli>(steady_clock::now().time_since_epoch()).count();
}

std::string fecha_utc_iso() {
	std::time_t t = std::time(nullptr);
	std::tm tm{};
	gmtime_s(&tm, &t);
	char b[32];
	std::strftime(b, sizeof(b), "%Y-%m-%dT%H:%M:%SZ", &tm);
	return b;
}

char* duplicar_bufer(std::string_view s) {
	char* p = static_cast<char*>(std::malloc(s.size() + 1));
	if (!p) {
		throw Error(XT_E_NOMEM, "Memoria insuficiente.");
	}
	if (!s.empty()) {
		std::memcpy(p, s.data(), s.size());
	}
	p[s.size()] = '\0';
	return p;
}

} // namespace xt
