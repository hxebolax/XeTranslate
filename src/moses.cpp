// moses.cpp - Port de sacremoses 0.1.1 (MIT) y apply_bpe de subword-nmt (MIT) sin expresiones regulares.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "moses.h"

#include <algorithm>
#include <functional>
#include <optional>
#include <sstream>

#include "util.h"

namespace xt {

namespace {

struct RangoCp {
	char32_t a;
	char32_t b;
};

#include "moses_datos.inc"

template <size_t N>
bool en(const RangoCp (&t)[N], char32_t c) {
	size_t lo = 0;
	size_t hi = N;
	while (lo < hi) {
		const size_t m = (lo + hi) / 2;
		if (c < t[m].a) {
			hi = m;
		} else if (c > t[m].b) {
			lo = m + 1;
		} else {
			return true;
		}
	}
	return false;
}

/// Espacios según \s de Python (Unicode).
bool espacio_py(char32_t c) {
	return c == ' ' || (c >= 0x09 && c <= 0x0D) || (c >= 0x1C && c <= 0x1F) || c == 0x85 || c == 0xA0 || c == 0x1680 ||
		(c >= 0x2000 && c <= 0x200A) || c == 0x2028 || c == 0x2029 || c == 0x202F || c == 0x205F || c == 0x3000;
}

/// \d de Python (dígitos decimales Unicode; aproximación de los bloques habituales).
bool digito_py(char32_t c) {
	static const RangoCp d[] = {{0x30, 0x39}, {0x660, 0x669}, {0x6F0, 0x6F9}, {0x7C0, 0x7C9}, {0x966, 0x96F}, {0x9E6, 0x9EF},
		{0xA66, 0xA6F}, {0xAE6, 0xAEF}, {0xB66, 0xB6F}, {0xBE6, 0xBEF}, {0xC66, 0xC6F}, {0xCE6, 0xCEF}, {0xD66, 0xD6F},
		{0xE50, 0xE59}, {0xED0, 0xED9}, {0xF20, 0xF29}, {0x1040, 0x1049}, {0xFF10, 0xFF19}};
	return en(d, c);
}

bool cjk(char32_t c) {
	// util.is_cjk: el primer rango con c < fin decide (c > inicio).
	for (const auto& r : kCJK) {
		if (c < r.b) {
			return c > r.a;
		}
	}
	return false;
}

using U = std::u32string;

/// Equivalente de re.sub con un reconocedor que prueba en cada posición (coincidencias sin solapamiento).
U sub(const U& t, const std::function<std::optional<std::pair<size_t, U>>(const U&, size_t)>& probar) {
	U o;
	o.reserve(t.size() + 16);
	size_t p = 0;
	while (p <= t.size()) {
		auto m = probar(t, p);
		if (m) {
			o += m->second;
			if (m->first == 0) {
				// Coincidencia vacía: se copia un carácter para avanzar (como re.sub).
				if (p < t.size()) {
					o.push_back(t[p]);
				}
				++p;
			} else {
				p += m->first;
			}
		} else {
			if (p < t.size()) {
				o.push_back(t[p]);
			}
			++p;
		}
	}
	return o;
}

U reemplazar(const U& t, const U& de, const U& a) {
	if (de.empty()) {
		return t;
	}
	U o;
	size_t p = 0;
	for (;;) {
		const size_t q = t.find(de, p);
		if (q == U::npos) {
			o.append(t, p, U::npos);
			return o;
		}
		o.append(t, p, q - p);
		o += a;
		p = q + de.size();
	}
}

U u(const char* s) {
	return a_u32(s);
}

U recortar_py(const U& t) {
	size_t a = 0;
	size_t b = t.size();
	while (a < b && espacio_py(t[a])) {
		++a;
	}
	while (b > a && espacio_py(t[b - 1])) {
		--b;
	}
	return t.substr(a, b - a);
}

U deduplicar_espacios(const U& t) {
	U o;
	bool esp = false;
	for (char32_t c : t) {
		if (espacio_py(c)) {
			if (!esp) {
				o.push_back(' ');
			}
			esp = true;
		} else {
			o.push_back(c);
			esp = false;
		}
	}
	return o;
}

std::vector<U> dividir_espacios(const U& t) {
	std::vector<U> v;
	U actual;
	for (char32_t c : t) {
		if (espacio_py(c)) {
			if (!actual.empty()) {
				v.push_back(actual);
				actual.clear();
			}
		} else {
			actual.push_back(c);
		}
	}
	if (!actual.empty()) {
		v.push_back(actual);
	}
	return v;
}

} // namespace

// ================================================================ tokenizador

MosesTokenizador::MosesTokenizador(const std::string& idioma) : idioma_(idioma) {
	// Idioma desconocido: prefijos ingleses (como sacremoses).
	const char* const* lista = nullptr;
	const char* const* ingles = nullptr;
	for (const auto& p : kPrefijos) {
		if (idioma_ == p.idioma) {
			lista = p.lista;
		}
		if (std::string(p.idioma) == "en") {
			ingles = p.lista;
		}
	}
	if (!lista) {
		lista = ingles;
	}
	for (const char* const* l = lista; l && *l; ++l) {
		U w = u(*l);
		prefijos_.push_back(w);
		const auto pos = w.find(U(U" #NUMERIC_ONLY#"));
		// has_numeric_only: espacios seguidos de #NUMERIC_ONLY#; se guarda la parte anterior al último espacio.
		if (w.find(U"#NUMERIC_ONLY#") != U::npos && pos != U::npos) {
			const auto ult = w.rfind(U' ');
			solo_numericos_.push_back(w.substr(0, ult));
		}
	}
	cjk_ = idioma_ == "zh" || idioma_ == "ja" || idioma_ == "ko";
}

std::string MosesTokenizador::normalizar(const std::string& texto) const {
	U t = a_u32(texto);
	const char32_t NB = 0xA0;
	auto lit = [&](const U& de, const U& a) { t = reemplazar(t, de, a); };
	auto espacios = [&] {
		t = sub(t, [](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
			if (p < s.size() && s[p] == ' ') {
				size_t q = p;
				while (q < s.size() && s[q] == ' ') {
					++q;
				}
				return std::make_pair(q - p, U(U" "));
			}
			return std::nullopt;
		});
	};
	// EXTRA_WHITESPACE
	lit(U"\r", U"");
	lit(U"(", U" (");
	lit(U")", U") ");
	espacios();
	t = sub(t, [](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
		static const U signos = U".!:?;,";
		if (p + 2 < s.size() && s[p] == ')' && s[p + 1] == ' ' && signos.find(s[p + 2]) != U::npos) {
			return std::make_pair(size_t(3), U(U")") + s[p + 2]);
		}
		return std::nullopt;
	});
	lit(U"( ", U"(");
	lit(U" )", U")");
	t = sub(t, [](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
		if (p + 2 < s.size() && digito_py(s[p]) && s[p + 1] == ' ' && s[p + 2] == '%') {
			return std::make_pair(size_t(3), U(1, s[p]) + U"%");
		}
		return std::nullopt;
	});
	lit(U" :", U":");
	lit(U" ;", U";");
	// NORMALIZE_UNICODE_IF_NOT_PENN (penn=True)
	lit(U"`", U"'");
	lit(U"''", U" \" ");
	// NORMALIZE_UNICODE
	lit(U"„", U"\"");
	lit(U"“", U"\"");
	lit(U"”", U"\"");
	lit(U"–", U"-");
	lit(U"—", U" - ");
	espacios();
	lit(U"´", U"'");
	auto latin = [](char32_t c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); };
	for (char32_t comilla : {U'‘', U'’'}) {
		t = sub(t, [&](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
			if (p + 2 < s.size() && latin(s[p]) && s[p + 1] == comilla && latin(s[p + 2])) {
				return std::make_pair(size_t(3), U(1, s[p]) + U"'" + U(1, s[p + 2]));
			}
			return std::nullopt;
		});
	}
	lit(U"‘", U"'");
	lit(U"‚", U"'");
	lit(U"’", U"'");
	lit(U"''", U"\"");
	lit(U"´´", U"\"");
	lit(U"…", U"...");
	// FRENCH_QUOTES
	lit(U(1, NB) + U"«" + U(1, NB), U"\"");
	lit(U"«" + U(1, NB), U"\"");
	lit(U"«", U"\"");
	lit(U(1, NB) + U"»" + U(1, NB), U"\"");
	lit(U(1, NB) + U"»", U"\"");
	lit(U"»", U"\"");
	// HANDLE_PSEUDO_SPACES
	lit(U(1, NB) + U"%", U"%");
	lit(U"nº" + U(1, NB), U"nº ");
	lit(U(1, NB) + U":", U":");
	lit(U(1, NB) + U"ºC", U" ºC");
	lit(U(1, NB) + U"cm", U" cm");
	lit(U(1, NB) + U"?", U"?");
	lit(U(1, NB) + U"!", U"!");
	lit(U(1, NB) + U";", U";");
	lit(U"," + U(1, NB), U", ");
	espacios();
	// Comillas seguidas de coma o punto.
	if (idioma_ == "en") {
		t = sub(t, [](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
			if (p + 1 < s.size() && s[p] == '"' && (s[p + 1] == ',' || s[p + 1] == '.')) {
				size_t q = p + 1;
				while (q < s.size() && (s[q] == ',' || s[q] == '.')) {
					++q;
				}
				return std::make_pair(q - p, s.substr(p + 1, q - p - 1) + U"\"");
			}
			return std::nullopt;
		});
	} else if (idioma_ == "de" || idioma_ == "es" || idioma_ == "fr") {
		lit(U",\"", U"\",");
		t = sub(t, [](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
			// (\.+)"(\s*[^<]) -> "\1\2
			if (p < s.size() && s[p] == '.') {
				size_t q = p;
				while (q < s.size() && s[q] == '.') {
					++q;
				}
				if (q < s.size() && s[q] == '"') {
					size_t r = q + 1;
					size_t e = r;
					while (e < s.size() && espacio_py(s[e])) {
						++e;
					}
					// \s* es voraz pero retrocede si hace falta para que [^<] coincida.
					for (size_t fin = e;; --fin) {
						if (fin < s.size() && s[fin] != '<') {
							return std::make_pair(fin + 1 - p, U(U"\"") + s.substr(p, q - p) + s.substr(r, fin + 1 - r));
						}
						if (fin == r) {
							break;
						}
					}
				}
			}
			return std::nullopt;
		});
	}
	// Números con espacio no separable.
	const bool coma = idioma_ == "de" || idioma_ == "es" || idioma_ == "cz" || idioma_ == "cs" || idioma_ == "fr";
	t = sub(t, [&](const U& s, size_t p) -> std::optional<std::pair<size_t, U>> {
		if (p + 2 < s.size() && digito_py(s[p]) && s[p + 1] == NB && digito_py(s[p + 2])) {
			return std::make_pair(size_t(3), U(1, s[p]) + (coma ? U"," : U".") + U(1, s[p + 2]));
		}
		return std::nullopt;
	});
	return desde_u32(recortar_py(t));
}

std::vector<std::string> MosesTokenizador::tokenizar(const std::string& texto) const {
	auto alnum = [&](char32_t c) {
		return en(kIsAlnum, c) || (cjk_ && (en(kHangul, c) || en(kHan, c) || en(kHiragana, c) || en(kKatakana, c)));
	};
	auto alpha = [&](char32_t c) {
		return en(kIsAlpha, c) || (cjk_ && (en(kHangul, c) || en(kHan, c) || en(kHiragana, c) || en(kKatakana, c)));
	};
	auto num = [](char32_t c) { return en(kIsN, c); };
	using M = std::optional<std::pair<size_t, U>>;

	U t = a_u32(texto);
	t = deduplicar_espacios(t);
	// ASCII_JUNK
	t.erase(std::remove_if(t.begin(), t.end(), [](char32_t c) { return c <= 0x1F; }), t.end());
	t = recortar_py(t);
	// PAD_NOT_ISALNUM: ([^IsAlnum\s\.'\`\,\-]) -> " \1 "
	{
		U o;
		for (char32_t c : t) {
			if (!alnum(c) && !espacio_py(c) && c != '.' && c != '\'' && c != '`' && c != ',' && c != '-') {
				o += U" ";
				o.push_back(c);
				o += U" ";
			} else {
				o.push_back(c);
			}
		}
		t = o;
	}
	// replace_multidots
	t = sub(t, [](const U& s, size_t p) -> M {
		if (p + 1 < s.size() && s[p] == '.' && s[p + 1] == '.') {
			size_t q = p + 1;
			while (q < s.size() && s[q] == '.') {
				++q;
			}
			return std::make_pair(q - p, U(U" DOTMULTI") + s.substr(p + 1, q - p - 1));
		}
		return std::nullopt;
	});
	while (t.find(U"DOTMULTI.") != U::npos) {
		t = sub(t, [](const U& s, size_t p) -> M {
			static const U pat = U"DOTMULTI.";
			if (s.compare(p, pat.size(), pat) == 0 && p + pat.size() < s.size() && s[p + pat.size()] != '.') {
				return std::make_pair(pat.size() + 1, U(U"DOTDOTMULTI ") + s[p + pat.size()]);
			}
			return std::nullopt;
		});
		t = reemplazar(t, U"DOTMULTI.", U"DOTDOTMULTI");
	}
	// COMMA_SEPARATE_1..3
	t = sub(t, [&](const U& s, size_t p) -> M {
		if (p + 1 < s.size() && !num(s[p]) && s[p + 1] == ',') {
			return std::make_pair(size_t(2), U(1, s[p]) + U" , ");
		}
		return std::nullopt;
	});
	t = sub(t, [&](const U& s, size_t p) -> M {
		if (p + 1 < s.size() && s[p] == ',' && !num(s[p + 1])) {
			return std::make_pair(size_t(2), U(U" , ") + s[p + 1]);
		}
		return std::nullopt;
	});
	if (t.size() >= 2 && num(t[t.size() - 2]) && t.back() == ',') {
		t = t.substr(0, t.size() - 1) + U" , ";
	}
	// Apóstrofos según idioma.
	auto regla_apos = [&](std::function<bool(char32_t)> izq, std::function<bool(char32_t)> der, const U& medio) {
		t = sub(t, [&](const U& s, size_t p) -> M {
			if (p + 2 < s.size() && s[p + 1] == '\'' && izq(s[p]) && der(s[p + 2])) {
				return std::make_pair(size_t(3), U(1, s[p]) + medio + U(1, s[p + 2]));
			}
			return std::nullopt;
		});
	};
	auto no_alpha = [&](char32_t c) { return !alpha(c); };
	auto si_alpha = [&](char32_t c) { return alpha(c); };
	if (idioma_ == "en") {
		regla_apos(no_alpha, no_alpha, U" ' ");
		regla_apos([&](char32_t c) { return !alpha(c) && !num(c); }, si_alpha, U" ' ");
		regla_apos(si_alpha, no_alpha, U" ' ");
		regla_apos(si_alpha, si_alpha, U" '");
		regla_apos(num, [](char32_t c) { return c == 's'; }, U" '");
	} else if (idioma_ == "fr" || idioma_ == "it") {
		regla_apos(no_alpha, no_alpha, U" ' ");
		regla_apos(no_alpha, si_alpha, U" ' ");
		regla_apos(si_alpha, no_alpha, U" ' ");
		regla_apos(si_alpha, si_alpha, U"' ");
	} else {
		t = reemplazar(t, U"'", U" ' ");
	}
	// handles_nonbreaking_prefixes
	{
		auto tokens = dividir_espacios(t);
		const size_t n = tokens.size();
		auto en_lista = [](const std::vector<U>& l, const U& w) { return std::find(l.begin(), l.end(), w) != l.end(); };
		for (size_t i = 0; i < n; ++i) {
			U& tok = tokens[i];
			if (tok.size() >= 2 && tok.back() == '.') {
				const U prefijo = tok.substr(0, tok.size() - 1);
				const bool punto_y_letra = prefijo.find(U'.') != U::npos &&
					std::any_of(prefijo.begin(), prefijo.end(), [&](char32_t c) { return alpha(c); });
				const bool en_prefijos = en_lista(prefijos_, prefijo) && !en_lista(solo_numericos_, prefijo);
				const bool sig_minuscula = i != n - 1 && !tokens[i + 1].empty() && en(kIsLower, tokens[i + 1][0]);
				if (punto_y_letra || en_prefijos || sig_minuscula) {
					continue;
				}
				if (en_lista(solo_numericos_, prefijo) && i + 1 < n && !tokens[i + 1].empty() && tokens[i + 1][0] >= '0' &&
					tokens[i + 1][0] <= '9') {
					continue;
				}
				tok = prefijo + U" .";
			}
		}
		U j;
		for (size_t i = 0; i < n; ++i) {
			if (i) {
				j += U" ";
			}
			j += tokens[i];
		}
		t = j;
	}
	t = recortar_py(deduplicar_espacios(t));
	// TRAILING_DOT_APOSTROPHE: \.' ?$ -> " . ' "
	{
		size_t fin = t.size();
		if (fin >= 1 && t[fin - 1] == ' ') {
			--fin;
		}
		if (fin >= 2 && t[fin - 1] == '\'' && t[fin - 2] == '.') {
			t = t.substr(0, fin - 2) + U" . ' ";
		}
	}
	// restore_multidots
	while (t.find(U"DOTDOTMULTI") != U::npos) {
		t = reemplazar(t, U"DOTDOTMULTI", U"DOTMULTI.");
	}
	t = reemplazar(t, U"DOTMULTI", U".");
	// escape_xml
	t = reemplazar(t, U"&", U"&amp;");
	t = reemplazar(t, U"|", U"&#124;");
	t = reemplazar(t, U"<", U"&lt;");
	t = reemplazar(t, U">", U"&gt;");
	t = reemplazar(t, U"'", U"&apos;");
	t = reemplazar(t, U"\"", U"&quot;");
	t = reemplazar(t, U"[", U"&#91;");
	t = reemplazar(t, U"]", U"&#93;");
	std::vector<std::string> r;
	for (const auto& w : dividir_espacios(t)) {
		r.push_back(desde_u32(w));
	}
	return r;
}

std::string MosesTokenizador::destokenizar(const std::vector<std::string>& entrada) const {
	U t = U" ";
	for (size_t i = 0; i < entrada.size(); ++i) {
		if (i) {
			t += U" ";
		}
		t += a_u32(entrada[i]);
	}
	t += U" ";
	t = reemplazar(t, U" @-@ ", U"-");
	// unescape_xml (mismo orden que sacremoses)
	t = reemplazar(t, U"&bar;", U"|");
	t = reemplazar(t, U"&#124;", U"|");
	t = reemplazar(t, U"&lt;", U"<");
	t = reemplazar(t, U"&gt;", U">");
	t = reemplazar(t, U"&bra;", U"[");
	t = reemplazar(t, U"&ket;", U"]");
	t = reemplazar(t, U"&quot;", U"\"");
	t = reemplazar(t, U"&apos;", U"'");
	t = reemplazar(t, U"&#91;", U"[");
	t = reemplazar(t, U"&#93;", U"]");
	t = reemplazar(t, U"&amp;", U"&");
	const auto tokens = dividir_espacios(t);
	auto alpha = [](char32_t c) { return en(kIsAlphaDetok, c); };
	auto todos = [](const U& w, const std::function<bool(char32_t)>& f) { return !w.empty() && std::all_of(w.begin(), w.end(), f); };
	auto es_moneda = [&](const U& w) {
		return todos(w, [](char32_t c) { return en(kIsSc, c) || c == '(' || c == '[' || c == '{' || c == U'¿' || c == U'¡'; });
	};
	auto es_puntuacion = [&](const U& w) {
		return todos(w, [](char32_t c) { return U(U",.?!:;\\%}])").find(c) != U::npos; });
	};
	auto es_comilla_abierta = [&](const U& w) {
		return todos(w, [](char32_t c) { return c == '\'' || c == '"' || c == U'„' || c == U'“' || c == '`'; });
	};
	auto solo_digitos = [&](const U& w) { return todos(w, [](char32_t c) { return c >= '0' && c <= '9'; }); };
	std::unordered_map<std::u32string, int> comillas;
	U prepend = U" ";
	U out;
	const size_t n = tokens.size();
	for (size_t i = 0; i < n; ++i) {
		const U& tok = tokens[i];
		if (cjk(tok[0]) && idioma_ != "ko") {
			if (i > 0 && cjk(tokens[i - 1].back())) {
				out += tok;
			} else {
				out += prepend + tok;
			}
			prepend = U" ";
		} else if (es_moneda(tok)) {
			out += prepend + tok;
			prepend = U"";
		} else if (es_puntuacion(tok)) {
			if (idioma_ == "fr" && tok.size() == 1 && U(U"?!:;\\%").find(tok[0]) != U::npos) {
				out += U" ";
			}
			out += tok;
			prepend = U" ";
		} else if (idioma_ == "en" && i > 0 && tok.size() >= 2 && tok[0] == '\'' && alpha(tok[1])) {
			out += tok;
			prepend = U" ";
		} else if (idioma_ == "cs" && i > 1 && n >= 2 && solo_digitos(tokens[n - 2]) &&
			(tokens[n - 1] == U"." || tokens[n - 1] == U",") && solo_digitos(tok)) {
			// Réplica exacta de sacremoses (compara con los dos últimos tokens de la lista).
			out += tok;
			prepend = U" ";
		} else if ((idioma_ == "fr" || idioma_ == "it" || idioma_ == "ga") && i + 2 <= n && tok.size() >= 2 &&
			tok.back() == '\'' && alpha(tok[tok.size() - 2]) && i + 1 < n && alpha(tokens[i + 1][0])) {
			out += prepend + tok;
			prepend = U"";
		} else if (es_comilla_abierta(tok)) {
			U normal = tok;
			if (todos(tok, [](char32_t c) { return c == U'„' || c == U'“' || c == U'”'; })) {
				normal = U"\"";
			}
			int& cuenta = comillas[normal];
			if (idioma_ == "cs" && tok == U"„") {
				cuenta = 0;
			}
			if (idioma_ == "cs" && tok == U"“") {
				cuenta = 1;
			}
			if (cuenta % 2 == 0) {
				if (idioma_ == "en" && tok == U"'" && i > 0 && tokens[i - 1].back() == 's') {
					out += tok;
					prepend = U" ";
				} else {
					out += prepend + tok;
					prepend = U"";
					cuenta += 1;
				}
			} else {
				out += tok;
				prepend = U" ";
				cuenta += 1;
			}
		} else {
			out += prepend + tok;
			prepend = U" ";
		}
	}
	// ONE_SPACE y recorte.
	U r;
	bool esp = false;
	for (char32_t c : out) {
		if (c == ' ') {
			if (!esp) {
				r.push_back(c);
			}
			esp = true;
		} else {
			r.push_back(c);
			esp = false;
		}
	}
	return desde_u32(recortar_py(r));
}

// ================================================================ BPE

size_t Bpe::HashPar::operator()(const std::pair<std::u32string, std::u32string>& p) const noexcept {
	const size_t a = std::hash<std::u32string>()(p.first);
	const size_t b = std::hash<std::u32string>()(p.second);
	return a ^ (b + 0x9e3779b97f4a7c15ull + (a << 6) + (a >> 2));
}

Bpe::Bpe(const std::string& contenido) {
	std::istringstream in(contenido);
	std::string linea;
	bool primera = true;
	size_t rango = 0;
	version_ = 1;
	while (std::getline(in, linea)) {
		while (!linea.empty() && (linea.back() == '\r' || linea.back() == '\n' || linea.back() == ' ')) {
			linea.pop_back();
		}
		size_t ini = 0;
		while (ini < linea.size() && linea[ini] == ' ') {
			++ini;
		}
		linea = linea.substr(ini);
		if (primera) {
			primera = false;
			if (empieza_por(linea, "#version:")) {
				version_ = linea.find("0.2") != std::string::npos ? 2 : 1;
				continue;
			}
		}
		const auto esp = linea.find(' ');
		if (esp == std::string::npos || linea.find(' ', esp + 1) != std::string::npos) {
			throw Error(XT_E_CORRUPT, "Línea no válida en el archivo de códigos BPE.");
		}
		auto par = std::make_pair(a_u32(linea.substr(0, esp)), a_u32(linea.substr(esp + 1)));
		// Con pares repetidos gana el de menor rango (el primero).
		codigos_.emplace(std::move(par), rango);
		++rango;
	}
	if (codigos_.empty()) {
		throw Error(XT_E_CORRUPT, "El archivo de códigos BPE está vacío.");
	}
}

std::vector<std::string> Bpe::codificar(const std::u32string& orig) const {
	std::vector<U> palabra;
	if (version_ == 1) {
		for (char32_t c : orig) {
			palabra.push_back(U(1, c));
		}
		palabra.push_back(U"</w>");
	} else {
		for (size_t i = 0; i + 1 < orig.size(); ++i) {
			palabra.push_back(U(1, orig[i]));
		}
		palabra.push_back(U(1, orig.back()) + U"</w>");
	}
	if (palabra.size() < 2) {
		return {desde_u32(orig)};
	}
	for (;;) {
		size_t mejor = SIZE_MAX;
		std::pair<U, U> elegido;
		for (size_t i = 0; i + 1 < palabra.size(); ++i) {
			auto it = codigos_.find({palabra[i], palabra[i + 1]});
			if (it != codigos_.end() && it->second < mejor) {
				mejor = it->second;
				elegido = it->first;
			}
		}
		if (mejor == SIZE_MAX) {
			break;
		}
		std::vector<U> nueva;
		size_t i = 0;
		while (i < palabra.size()) {
			if (i + 1 < palabra.size() && palabra[i] == elegido.first && palabra[i + 1] == elegido.second) {
				nueva.push_back(elegido.first + elegido.second);
				i += 2;
			} else {
				nueva.push_back(palabra[i]);
				i += 1;
			}
		}
		palabra.swap(nueva);
		if (palabra.size() == 1) {
			break;
		}
	}
	if (palabra.back() == U"</w>") {
		palabra.pop_back();
	} else if (palabra.back().size() >= 4 && palabra.back().compare(palabra.back().size() - 4, 4, U"</w>") == 0) {
		palabra.back() = reemplazar(palabra.back(), U"</w>", U"");
	}
	std::vector<std::string> r;
	for (const auto& p : palabra) {
		r.push_back(desde_u32(p));
	}
	return r;
}

std::vector<std::string> Bpe::segmentar(const std::vector<std::string>& tokens) const {
	std::vector<std::string> salida;
	for (const auto& w : tokens) {
		if (w.empty()) {
			continue;
		}
		auto piezas = codificar(a_u32(w));
		for (size_t i = 0; i + 1 < piezas.size(); ++i) {
			salida.push_back(piezas[i] + "@@");
		}
		salida.push_back(piezas.back());
	}
	return salida;
}

std::string destokenizar_bpe(const MosesTokenizador& destino, const std::vector<std::string>& piezas) {
	std::string unido;
	for (size_t i = 0; i < piezas.size(); ++i) {
		if (i) {
			unido += " ";
		}
		unido += piezas[i];
	}
	unido = desde_u32(reemplazar(a_u32(unido), U"@@ ", U""));
	std::vector<std::string> tokens;
	size_t p = 0;
	for (;;) {
		const size_t q = unido.find(' ', p);
		tokens.push_back(unido.substr(p, q == std::string::npos ? std::string::npos : q - p));
		if (q == std::string::npos) {
			break;
		}
		p = q + 1;
	}
	return destino.destokenizar(tokens);
}

} // namespace xt
