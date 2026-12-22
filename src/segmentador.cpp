// segmentador.cpp - Implementación de la segmentación en frases.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "segmentador.h"

#include <algorithm>
#include <cstring>
#include <set>

#include "util.h"

namespace xt {

namespace {

bool es_fin_frase(char32_t c) {
	return c == '.' || c == '!' || c == '?' || c == U'…' || c == U'。' || c == U'！' || c == U'？' || c == U'؟' ||
		c == U'।' || c == U'॥';
}

bool es_cierre(char32_t c) {
	return c == '"' || c == '\'' || c == ')' || c == ']' || c == '}' || c == U'»' || c == U'”' || c == U'’' || c == U'」' ||
		c == U'』' || c == U'）';
}

bool es_apertura(char32_t c) {
	return c == '"' || c == '\'' || c == '(' || c == '[' || c == U'«' || c == U'“' || c == U'‘' || c == U'¿' || c == U'¡' ||
		c == U'「' || c == U'（' || c == '-' || c == U'—' || c == U'•';
}

/// Abreviaturas frecuentes tras las que un punto no cierra frase.
const std::set<std::string>& abreviaturas() {
	static const std::set<std::string> s = {
		"mr", "mrs", "ms", "dr", "prof", "sr", "sra", "srta", "dra", "etc", "e.g", "i.e", "vs", "fig", "no", "nº",
		"p.ej", "ud", "uds", "st", "jr", "inc", "ltd", "co", "corp", "approx", "aprox", "pág", "pag", "p", "pp",
		"vol", "cap", "art", "núm", "num", "tel", "ej", "av", "avda", "mt", "mme", "mlle", "bzw", "usw", "z.b", "ca",
		// Español (solo abreviaturas que no son palabras corrientes)
		"sres", "srs", "dña", "dª", "lic", "ing", "arq", "admón", "dpto", "depto", "ibid", "vd", "vds", "atte",
		"pza", "tfno", "máx", "mín",
		// Inglés
		"jan", "feb", "apr", "aug", "sept", "oct", "nov", "dec", "gov", "sgt", "capt", "lt", "dept", "univ", "a.m", "p.m",
		// Francés, italiano, portugués y alemán
		"cf", "boul", "dott", "ecc", "exmo", "ilmo", "nr", "bspw", "evtl", "ggf", "inkl", "vgl", "zzgl",
	};
	return s;
}

struct Cp {
	char32_t c;
	size_t ini;
	size_t fin;
};

std::vector<Cp> decodificar(std::string_view t) {
	std::vector<Cp> v;
	v.reserve(t.size());
	size_t i = 0;
	while (i < t.size()) {
		const size_t a = i;
		const char32_t c = leer_cp(t, i);
		v.push_back({c, a, i});
	}
	return v;
}

bool tiene_letra(std::string_view s) {
	size_t i = 0;
	while (i < s.size()) {
		if (es_letra(leer_cp(s, i))) {
			return true;
		}
	}
	return false;
}

/// Parte una frase demasiado larga por comas, punto y coma o espacios.
void partir_larga(std::string_view t, size_t base, size_t max_bytes, std::vector<std::pair<size_t, size_t>>& out) {
	size_t ini = 0;
	while (t.size() - ini > max_bytes) {
		size_t limite = ini + max_bytes;
		size_t corte = std::string::npos;
		for (size_t k = limite; k > ini + max_bytes / 3; --k) {
			const char ch = t[k];
			if ((ch == ',' || ch == ';' || ch == ':') && k + 1 < t.size() && t[k + 1] == ' ') {
				corte = k + 1;
				break;
			}
		}
		if (corte == std::string::npos) {
			for (size_t k = limite; k > ini + max_bytes / 3; --k) {
				if (t[k] == ' ') {
					corte = k;
					break;
				}
			}
		}
		if (corte == std::string::npos) {
			// Sin espacios: se corta en un límite de carácter UTF-8.
			corte = limite;
			while (corte > ini && (static_cast<unsigned char>(t[corte]) & 0xC0) == 0x80) {
				--corte;
			}
		}
		out.emplace_back(base + ini, base + corte);
		ini = corte;
	}
	out.emplace_back(base + ini, base + t.size());
}

} // namespace

bool todo_mayusculas(std::string_view s) {
	size_t i = 0;
	size_t mayus = 0;
	while (i < s.size()) {
		const char32_t c = leer_cp(s, i);
		if (es_mayuscula(c)) {
			++mayus;
			continue;
		}
		// Cualquier minúscula de los alfabetos con caso descarta el texto.
		if ((c >= 'a' && c <= 'z') || (c >= 0xDF && c <= 0xFF && c != 0xF7) || (c >= 0x100 && c <= 0x24F) ||
			(c >= 0x3AC && c <= 0x3CE) || (c >= 0x430 && c <= 0x45F)) {
			return false;
		}
	}
	return mayus >= 2;
}

bool es_protegido(std::string_view s0) {
	const std::string s = recortar(s0);
	if (s.empty()) {
		return true;
	}
	if (s.find(' ') == std::string::npos) {
		const std::string b = minusculas_ascii(s);
		if (b.find("://") != std::string::npos || empieza_por(b, "www.")) {
			return true; // URL
		}
		const auto arroba = s.find('@');
		if (arroba != std::string::npos && arroba > 0 && s.find('.', arroba) != std::string::npos) {
			return true; // correo
		}
		if ((s.size() > 2 && s[1] == ':' && (s[2] == '\\' || s[2] == '/')) || empieza_por(s, "\\\\") || empieza_por(s, "%")) {
			return true; // ruta de Windows, UNC o variable de entorno
		}
		if (s.find('\\') != std::string::npos || (s.find('/') != std::string::npos && s.find('.') != std::string::npos)) {
			return true; // ruta relativa
		}
		// Versiones y números: v1.2.3, 2026.1, 10:30, 3,5%.
		bool solo = true;
		size_t i = 0;
		while (i < s.size()) {
			const char32_t c = leer_cp(s, i);
			if (!(es_digito(c) || c == '.' || c == ',' || c == ':' || c == '-' || c == '%' || c == 'v' || c == 'V' || c == '+' ||
				c == '/' || c == '#' || c == '(' || c == ')')) {
				solo = false;
				break;
			}
		}
		if (solo) {
			return true;
		}
	}
	return !tiene_letra(s);
}

namespace {

bool es_alfa_ascii(char c) {
	return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

bool es_dig_ascii(char c) {
	return c >= '0' && c <= '9';
}

/// Longitud del marcador de programación que empieza en s[i] (0 si no hay ninguno):
/// printf (%s, %d, %5.2f, %1$s, %%), Python (%(nombre)s), llaves ({0}, {nombre}, {0:.2f}, {{, }}),
/// etiquetas (<b>, </a>, <br/>), entidades (&amp;, &#39;) y variables (${nombre}, $1).
size_t marcador_programacion(std::string_view s, size_t i) {
	const size_t n = s.size();
	const char c = s[i];
	if (c == '%') {
		if (i + 1 < n && s[i + 1] == '%') {
			return 2;
		}
		size_t k = i + 1;
		if (k < n && s[k] == '(') {
			const size_t cierre = s.find(')', k);
			if (cierre == std::string_view::npos || cierre - k > 40) {
				return 0;
			}
			// Python admite cualquier nombre de clave, también con espacios («%(number of participants)s»,
			// visto en Gajim): letras, cifras, «_», «-», «.» y espacios, sin empezar por espacio. Detrás
			// tiene que venir un tipo de conversión, así que un paréntesis normal no se toma por marcador.
			if (cierre == k + 1 || s[k + 1] == ' ') {
				return 0;
			}
			for (size_t z = k + 1; z < cierre; ++z) {
				if (!(es_alfa_ascii(s[z]) || es_dig_ascii(s[z]) || s[z] == '_' || s[z] == '-' || s[z] == '.' || s[z] == ' ')) {
					return 0;
				}
			}
			k = cierre + 1;
		} else {
			size_t d = k;
			while (d < n && es_dig_ascii(s[d])) {
				++d;
			}
			if (d > k && d < n && s[d] == '$') {
				k = d + 1;  // posicional %1$s
			}
		}
		// Sin el indicador «espacio» de printf: «50% complete» o «50 % de» no son marcadores.
		while (k < n && (s[k] == '-' || s[k] == '+' || s[k] == '#' || s[k] == '0' || s[k] == '\'')) {
			++k;
		}
		while (k < n && (es_dig_ascii(s[k]) || s[k] == '*')) {
			++k;
		}
		if (k < n && s[k] == '.') {
			++k;
			while (k < n && (es_dig_ascii(s[k]) || s[k] == '*')) {
				++k;
			}
		}
		while (k < n && std::strchr("hlLqjzt", s[k]) && s[k] != '\0') {
			++k;
		}
		if (k < n && std::strchr("diouxXeEfFgGaAcsprn", s[k]) && s[k] != '\0') {
			return k + 1 - i;
		}
		return 0;
	}
	if (c == '{' || c == '}') {
		if (i + 1 < n && s[i + 1] == c) {
			return 2;  // {{ o }} escapadas
		}
		if (c == '}') {
			return 0;
		}
		const size_t cierre = s.find('}', i + 1);
		if (cierre == std::string_view::npos || cierre - i > 48) {
			return 0;
		}
		for (size_t z = i + 1; z < cierre; ++z) {
			const char x = s[z];
			if (!(es_alfa_ascii(x) || es_dig_ascii(x) || std::strchr("_.:!<>^=+-#,%[]", x)) || x == '\0') {
				return 0;
			}
		}
		return cierre + 1 - i;
	}
	if (c == '<') {
		size_t k = i + 1;
		if (k < n && s[k] == '/') {
			++k;
		}
		if (k >= n || !es_alfa_ascii(s[k])) {
			return 0;
		}
		const size_t cierre = s.find('>', k);
		if (cierre == std::string_view::npos || cierre - i > 300 || s.substr(i + 1, cierre - i - 1).find('<') != std::string_view::npos) {
			return 0;
		}
		return cierre + 1 - i;
	}
	if (c == '&') {
		size_t k = i + 1;
		if (k < n && s[k] == '#') {
			++k;
			if (k < n && (s[k] == 'x' || s[k] == 'X')) {
				++k;
			}
		}
		const size_t ini = k;
		while (k < n && k - i < 12 && (es_alfa_ascii(s[k]) || es_dig_ascii(s[k]))) {
			++k;
		}
		return (k > ini && k < n && s[k] == ';') ? k + 1 - i : 0;
	}
	if (c == '$') {
		if (i + 1 < n && s[i + 1] == '{') {
			const size_t cierre = s.find('}', i + 2);
			return (cierre != std::string_view::npos && cierre - i <= 40) ? cierre + 1 - i : 0;
		}
		size_t k = i + 1;
		while (k < n && es_dig_ascii(s[k])) {
			++k;
		}
		return k > i + 1 && (k >= n || !es_dig_ascii(s[k])) && !(k < n && (s[k] == '.' || s[k] == ',')) ? k - i : 0;
	}
	return 0;
}

} // namespace

std::vector<std::string> marcadores(std::string_view s) {
	std::vector<std::pair<size_t, std::string>> encontrados;
	// 1. Direcciones, correos y rutas (por palabras).
	size_t i = 0;
	while (i < s.size()) {
		while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) {
			++i;
		}
		size_t j = i;
		while (j < s.size() && !(s[j] == ' ' || s[j] == '\t' || s[j] == '\n' || s[j] == '\r')) {
			++j;
		}
		if (j > i) {
			std::string w(s.substr(i, j - i));
			size_t desplazamiento = 0;
			// Se quita la puntuación final de frase pegada al marcador.
			while (!w.empty() && (w.back() == '.' || w.back() == ',' || w.back() == ';' || w.back() == ':' || w.back() == ')' ||
				w.back() == '!' || w.back() == '?' || w.back() == '"')) {
				w.pop_back();
			}
			while (!w.empty() && (w.front() == '(' || w.front() == '"')) {
				w.erase(w.begin());
				++desplazamiento;
			}
			const std::string b = minusculas_ascii(w);
			const bool url = b.find("://") != std::string::npos || empieza_por(b, "www.");
			const auto arroba = w.find('@');
			const bool correo = arroba != std::string::npos && arroba > 0 && w.find('.', arroba) != std::string::npos;
			const bool ruta_w = w.size() > 2 && w[1] == ':' && (w[2] == '\\' || w[2] == '/');
			const bool unc = empieza_por(w, "\\\\");
			if (w.size() >= 4 && (url || correo || ruta_w || unc)) {
				encontrados.emplace_back(i + desplazamiento, w);
			}
		}
		i = j;
	}
	// 2. Marcadores de programación en cualquier posición (fuera de las direcciones ya encontradas).
	for (size_t k = 0; k < s.size(); ++k) {
		bool dentro = false;
		for (const auto& [p, w] : encontrados) {
			dentro = dentro || (k >= p && k < p + w.size());
		}
		if (dentro) {
			continue;
		}
		const size_t lon = marcador_programacion(s, k);
		if (lon > 0) {
			encontrados.emplace_back(k, std::string(s.substr(k, lon)));
			k += lon - 1;
		}
	}
	std::sort(encontrados.begin(), encontrados.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
	std::vector<std::string> r;
	for (auto& [p, w] : encontrados) {
		r.push_back(std::move(w));
	}
	return r;
}

std::vector<Tramo> segmentar(std::string_view t, size_t max_bytes) {
	std::vector<Tramo> res;
	if (t.empty()) {
		return res;
	}
	const auto cps = decodificar(t);
	// 1. Puntos de corte de frase.
	std::vector<std::pair<size_t, size_t>> frases;
	size_t ini = 0;
	for (size_t k = 0; k < cps.size(); ++k) {
		const char32_t c = cps[k].c;
		bool cortar = false;
		size_t fin_frase = cps[k].fin;
		if (c == '\n' || c == 0x2029) {
			cortar = true;
		} else if (es_fin_frase(c)) {
			size_t m = k + 1;
			// Puntuación repetida ("?!", "...") y cierres de comillas o paréntesis.
			while (m < cps.size() && (es_fin_frase(cps[m].c) || es_cierre(cps[m].c))) {
				++m;
			}
			const bool cjk = c == U'。' || c == U'！' || c == U'？';
			if (m >= cps.size()) {
				cortar = false; // el final del texto cierra la última frase de todos modos
			} else if (cjk) {
				cortar = true;
				fin_frase = cps[m - 1].fin;
			} else if (es_espacio(cps[m].c)) {
				size_t n = m;
				while (n < cps.size() && es_espacio(cps[n].c) && cps[n].c != '\n') {
					++n;
				}
				if (n >= cps.size() || cps[n].c == '\n') {
					cortar = true;
				} else {
					const char32_t sig = cps[n].c;
					const bool inicio_valido = es_mayuscula(sig) || es_digito(sig) || es_apertura(sig) ||
						(es_letra(sig) && !(sig >= 'a' && sig <= 'z') && !es_mayuscula(sig) && sig > 0x2FF);
					if (inicio_valido && c == '.') {
						// Abreviatura o inicial: la palabra anterior al punto.
						size_t p = k;
						while (p > ini && !es_espacio(cps[p - 1].c)) {
							--p;
						}
						std::string palabra = minusculas(t.substr(cps[p].ini, cps[k].ini - cps[p].ini));
						while (!palabra.empty() && (palabra.front() == '(' || palabra.front() == '"')) {
							palabra.erase(palabra.begin());
						}
						const auto u = a_u32(palabra);
						const bool inicial = u.size() == 1 && es_letra(u[0]);
						cortar = !(inicial || abreviaturas().count(palabra));
					} else {
						cortar = inicio_valido;
					}
				}
				fin_frase = cps[m - 1].fin;
			}
		}
		if (cortar) {
			frases.emplace_back(ini, fin_frase);
			ini = fin_frase;
		}
	}
	if (ini < t.size()) {
		frases.emplace_back(ini, t.size());
	}
	// 2. Separar espacios iniciales y finales de cada frase y partir las largas.
	for (const auto& [a, b] : frases) {
		size_t x = a;
		size_t y = b;
		while (x < y && static_cast<unsigned char>(t[x]) <= 0x20) {
			++x;
		}
		while (y > x && static_cast<unsigned char>(t[y - 1]) <= 0x20) {
			--y;
		}
		// Espacio no separable U+00A0 al principio o al final.
		while (y - x >= 2 && static_cast<unsigned char>(t[x]) == 0xC2 && static_cast<unsigned char>(t[x + 1]) == 0xA0) {
			x += 2;
		}
		while (y - x >= 2 && static_cast<unsigned char>(t[y - 2]) == 0xC2 && static_cast<unsigned char>(t[y - 1]) == 0xA0) {
			y -= 2;
		}
		if (x > a) {
			res.push_back({a, x, std::string(t.substr(a, x - a)), false});
		}
		if (y > x) {
			std::vector<std::pair<size_t, size_t>> piezas;
			partir_larga(t.substr(x, y - x), x, max_bytes, piezas);
			for (size_t p = 0; p < piezas.size(); ++p) {
				size_t pa = piezas[p].first;
				size_t pb = piezas[p].second;
				// Los espacios de los cortes internos quedan como tramos no traducibles.
				size_t qa = pa;
				while (qa < pb && t[qa] == ' ') {
					++qa;
				}
				if (qa > pa) {
					res.push_back({pa, qa, std::string(t.substr(pa, qa - pa)), false});
				}
				if (pb > qa) {
					std::string txt(t.substr(qa, pb - qa));
					const bool trad = !es_protegido(txt);
					res.push_back({qa, pb, std::move(txt), trad});
				}
			}
		}
		if (b > y) {
			res.push_back({y, b, std::string(t.substr(y, b - y)), false});
		}
	}
	return res;
}

} // namespace xt
