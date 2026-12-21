// traductor.cpp - Tubería de traducción: rutas, detección por tramo, glosario, caché y trabajos.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include <algorithm>
#include <cmath>
#include <map>
#include <set>

#include "idiomas.h"
#include "instancia.h"
#include "segmentador.h"

namespace xt {

namespace {

bool coincide_idioma(const std::string& modelo, const std::string& pedido) {
	return modelo == pedido || idioma_base(modelo) == idioma_base(pedido);
}

std::string clave_par(const std::string& o, const std::string& d) {
	return o + ">" + d;
}

/// Convierte a mayúsculas los caracteres latinos, griegos y cirílicos básicos.
std::string a_mayusculas(const std::string& s) {
	std::string r;
	size_t i = 0;
	while (i < s.size()) {
		char32_t c = leer_cp(s, i);
		if (c >= 'a' && c <= 'z') {
			c -= 32;
		} else if (c >= 0xE0 && c <= 0xFE && c != 0xF7) {
			c -= 32;
		} else if (c >= 0x3B1 && c <= 0x3C9 && c != 0x3C2) {
			c -= 32;
		} else if (c >= 0x430 && c <= 0x44F) {
			c -= 32;
		} else if (c >= 0x450 && c <= 0x45F) {
			c -= 80;
		} else if (c >= 0x100 && c <= 0x17F && !((c >= 0x139 && c <= 0x148) || (c >= 0x179 && c <= 0x17E)) && c % 2 == 1) {
			c -= 1;
		}
		escribir_cp(r, c);
	}
	return r;
}

/// Primera letra en mayúscula y el resto en minúsculas (para traducir textos en mayúsculas).
std::string capitalizar(const std::string& s) {
	std::string m = minusculas(s);
	size_t i = 0;
	std::string r;
	bool hecho = false;
	while (i < m.size()) {
		const size_t a = i;
		const char32_t c = leer_cp(m, i);
		if (!hecho && es_letra(c)) {
			r += a_mayusculas(m.substr(a, i - a));
			hecho = true;
		} else {
			r.append(m, a, i - a);
		}
	}
	return r;
}

} // namespace

nlohmann::json Ruta::a_json() const {
	nlohmann::json j;
	j["schema"] = 1;
	j["languages"] = idiomas;
	j["direct"] = directa;
	j["cost"] = coste;
	j["stages"] = nlohmann::json::array();
	for (const auto& e : etapas) {
		j["stages"].push_back({{"model", e.id}, {"family", e.familia}, {"engine", e.motor}, {"src", e.origen}, {"tgt", e.destino},
			{"variant", e.variante}, {"version", e.version}});
	}
	j["potential_loss"] = directa ? "ninguna" : "posible pérdida de matices por traducción encadenada";
	return j;
}

// ================================================================ rutas

Ruta Instancia::resolver_ruta(const std::string& o0, const std::string& d0, uint32_t banderas, const std::string& modelo_fijo) {
	const Config c = cfg();
	Ruta r;
	if (!modelo_fijo.empty()) {
		ManifiestoModelo m;
		if (!instalado(modelo_fijo, &m) || !(m.motor == "ctranslate2" || m.motor == "marian")) {
			throw Error(XT_E_MODEL_MISSING, "El modelo indicado no está instalado: " + modelo_fijo);
		}
		r.idiomas = {m.origen, m.destino};
		r.etapas = {m};
		r.coste = 1;
		return r;
	}
	const std::string o = normalizar_idioma(o0);
	const std::string d = normalizar_idioma(d0);
	if (o.empty() || d.empty()) {
		throw Error(XT_E_UNKNOWN_LANG, "Idioma desconocido: " + (o.empty() ? o0 : d0));
	}
	const auto todos = instalados();
	auto elegir = [&](const std::string& a, const std::string& b, ManifiestoModelo& salida) -> bool {
		std::vector<const ManifiestoModelo*> cand;
		for (const auto& m : todos) {
			if (!(m.motor == "ctranslate2" || m.motor == "marian") || c.bloqueados.count(m.id)) {
				continue;
			}
			if (coincide_idioma(m.origen, a) && coincide_idioma(m.destino, b)) {
				cand.push_back(&m);
			}
		}
		if (cand.empty()) {
			return false;
		}
		// 1. Modelo preferido por el usuario para el par (sin sustituciones si está instalado).
		auto pref = c.preferidos.find(clave_par(a, b));
		if (pref != c.preferidos.end()) {
			for (const auto* m : cand) {
				if (m->id == pref->second) {
					salida = *m;
					return true;
				}
			}
		}
		// 2. Orden: coincidencia exacta del código, preferencia de familia, variante base (más rápida), chrF.
		auto rango_familia = [&](const std::string& f) {
			auto it = std::find(c.familias.begin(), c.familias.end(), f);
			return it == c.familias.end() ? 99 : static_cast<int>(it - c.familias.begin());
		};
		std::sort(cand.begin(), cand.end(), [&](const ManifiestoModelo* x, const ManifiestoModelo* y) {
			const int ex = (x->origen == a) + (x->destino == b);
			const int ey = (y->origen == a) + (y->destino == b);
			if (ex != ey) {
				return ex > ey;
			}
			if (rango_familia(x->familia) != rango_familia(y->familia)) {
				return rango_familia(x->familia) < rango_familia(y->familia);
			}
			const bool bx = x->variante == "big";
			const bool by = y->variante == "big";
			if (bx != by) {
				return !bx;
			}
			return x->bruto.value("chrf", 0.0) > y->bruto.value("chrf", 0.0);
		});
		salida = *cand.front();
		return true;
	};
	ManifiestoModelo m1;
	if (elegir(o, d, m1)) {
		r.idiomas = {o, d};
		r.etapas = {m1};
		r.coste = 1;
		return r;
	}
	if (c.pivote && !(banderas & XT_TF_NO_PIVOT)) {
		std::vector<std::string> pivotes = {c.idioma_pivote};
		for (const auto& m : todos) {
			if ((m.motor == "ctranslate2" || m.motor == "marian") && coincide_idioma(m.origen, o) &&
				std::find(pivotes.begin(), pivotes.end(), m.destino) == pivotes.end()) {
				pivotes.push_back(m.destino);
			}
		}
		for (const auto& p : pivotes) {
			if (coincide_idioma(p, o) || coincide_idioma(p, d)) {
				continue; // evita ciclos
			}
			ManifiestoModelo a;
			ManifiestoModelo b;
			if (elegir(o, p, a) && elegir(p, d, b)) {
				r.idiomas = {o, p, d};
				r.etapas = {a, b};
				r.directa = false;
				r.coste = 2.2;
				return r;
			}
		}
	}
	throw Error(XT_E_NO_PAIR, "No hay ningún modelo instalado para traducir de " + nombre_idioma(o) + " a " + nombre_idioma(d) + ".");
}

void Instancia::cargar_ruta(const std::string& o, const std::string& d) {
	const Ruta r = resolver_ruta(o, d, 0);
	for (const auto& e : r.etapas) {
		modelos_.obtener(e);
	}
}

void Instancia::descargar_modelo(const std::string& id) {
	if (id.empty()) {
		modelos_.descargar_todo();
	} else {
		modelos_.descargar(id);
	}
}

void Instancia::fijar_preferido(const std::string& o0, const std::string& d0, const std::string& id) {
	const std::string o = normalizar_idioma(o0);
	const std::string d = normalizar_idioma(d0);
	if (o.empty() || d.empty()) {
		throw Error(XT_E_UNKNOWN_LANG, "Idioma desconocido.");
	}
	if (!id.empty()) {
		ManifiestoModelo m;
		if (!instalado(id, &m)) {
			throw Error(XT_E_MODEL_MISSING, "El modelo no está instalado: " + id);
		}
		if (!coincide_idioma(m.origen, o) || !coincide_idioma(m.destino, d)) {
			throw Error(XT_E_INVALID_ARG, "El modelo no traduce de " + o + " a " + d + ".");
		}
	}
	std::lock_guard<std::mutex> l(cfg_m_);
	if (id.empty()) {
		cfg_.preferidos.erase(clave_par(o, d));
	} else {
		cfg_.preferidos[clave_par(o, d)] = id;
	}
}

nlohmann::json Instancia::modelo_activo(const std::string& o, const std::string& d) {
	Ruta r = resolver_ruta(o, d, 0);
	nlohmann::json j = r.a_json();
	j["loaded"] = std::all_of(r.etapas.begin(), r.etapas.end(), [&](const ManifiestoModelo& m) { return modelos_.cargado(m.id); });
	return j;
}

// ================================================================ detección

ResultadoDeteccion Instancia::detectar(std::string_view texto, const OpcionesDeteccion& op0) {
	OpcionesDeteccion op = op0;
	if (op.umbral <= 0) {
		op.umbral = cfg().umbral_deteccion;
	}
	return detector_.detectar(texto, op);
}

nlohmann::json Instancia::detectar_tramos(std::string_view texto, const OpcionesDeteccion& op) {
	const auto global = detectar(texto, op);
	nlohmann::json r;
	r["schema"] = 1;
	r["global"] = global.a_json();
	r["segments"] = nlohmann::json::array();
	const size_t min_letras = cfg().min_letras_tramo;
	for (const auto& t : segmentar(texto)) {
		nlohmann::json s = {{"start", t.inicio}, {"end", t.fin}, {"text", t.texto}, {"translatable", t.traducible}};
		if (t.traducible) {
			size_t letras = 0;
			escritura_dominante(t.texto, &letras);
			OpcionesDeteccion o2 = op;
			if (o2.pista.empty()) {
				o2.pista = global.idioma;
			}
			auto d = letras >= min_letras ? detectar(t.texto, o2) : global;
			s["detection"] = d.a_json();
		}
		r["segments"].push_back(s);
	}
	return r;
}

// ================================================================ glosario

void Instancia::fijar_glosario(const std::string& json) {
	auto j = nlohmann::json::parse(json, nullptr, false);
	if (!j.is_array()) {
		throw Error(XT_E_INVALID_ARG, "El glosario debe ser una lista JSON.");
	}
	std::vector<EntradaGlosario> v;
	for (const auto& x : j) {
		if (!x.is_object()) {
			continue;
		}
		EntradaGlosario e;
		e.origen = x.value("src", "") == "*" ? "*" : normalizar_idioma(x.value("src", "*"));
		e.destino = normalizar_idioma(x.value("tgt", ""));
		e.de = x.value("from", "");
		e.a = x.value("to", "");
		e.app = x.value("app", "");
		e.modo = x.value("mode", "exact");
		e.palabra_completa = x.value("whole", true);
		e.mayusculas = x.value("case", false);
		if (e.origen.empty()) {
			e.origen = "*";
		}
		if (e.destino.empty() || e.de.empty()) {
			throw Error(XT_E_INVALID_ARG, "Entrada de glosario incompleta (se requieren tgt y from).");
		}
		v.push_back(std::move(e));
	}
	std::lock_guard<std::mutex> l(glos_m_);
	glosario_ = std::move(v);
	cache_.limpiar(); // un glosario nuevo invalida traducciones guardadas
}

int Instancia::importar_glosario(const fs::path& archivo) {
	const std::string t = leer_archivo(archivo, 16ull << 20);
	auto j = nlohmann::json::parse(t, nullptr, false);
	if (j.is_array()) {
		fijar_glosario(t);
		return static_cast<int>(j.size());
	}
	// Formato de texto tabulado: origen<TAB>destino<TAB>de<TAB>a
	nlohmann::json lista = nlohmann::json::array();
	size_t ini = 0;
	while (ini < t.size()) {
		size_t fin = t.find('\n', ini);
		if (fin == std::string::npos) {
			fin = t.size();
		}
		std::string linea = t.substr(ini, fin - ini);
		ini = fin + 1;
		if (!linea.empty() && linea.back() == '\r') {
			linea.pop_back();
		}
		if (linea.empty() || linea[0] == '#') {
			continue;
		}
		std::vector<std::string> c;
		size_t a = 0;
		while (true) {
			const size_t p = linea.find('\t', a);
			c.push_back(linea.substr(a, p == std::string::npos ? std::string::npos : p - a));
			if (p == std::string::npos) {
				break;
			}
			a = p + 1;
		}
		if (c.size() >= 4) {
			lista.push_back({{"src", c[0]}, {"tgt", c[1]}, {"from", c[2]}, {"to", c[3]}});
		}
	}
	std::vector<EntradaGlosario> previas;
	{
		std::lock_guard<std::mutex> l(glos_m_);
		previas = glosario_;
	}
	for (const auto& e : previas) {
		lista.push_back({{"src", e.origen}, {"tgt", e.destino}, {"from", e.de}, {"to", e.a}, {"app", e.app}, {"mode", e.modo},
			{"whole", e.palabra_completa}, {"case", e.mayusculas}});
	}
	fijar_glosario(lista.dump());
	return static_cast<int>(lista.size() - previas.size());
}

void Instancia::quitar_glosario(const std::string& o, const std::string& d, const std::string& de) {
	const std::string on = o == "*" || o.empty() ? "*" : normalizar_idioma(o);
	const std::string dn = normalizar_idioma(d);
	std::lock_guard<std::mutex> l(glos_m_);
	glosario_.erase(std::remove_if(glosario_.begin(), glosario_.end(), [&](const EntradaGlosario& e) {
		return e.origen == on && e.destino == dn && e.de == de;
	}), glosario_.end());
	cache_.limpiar();
}

bool Instancia::buscar_glosario(const std::string& o, const std::string& d, const std::string& texto, std::string& salida) {
	std::lock_guard<std::mutex> l(glos_m_);
	const std::string t = recortar(texto);
	const std::string tb = minusculas(t);
	for (const auto& e : glosario_) {
		if (e.modo != "exact" || !e.app.empty()) {
			continue;
		}
		if (!coincide_idioma(e.destino, d) || (e.origen != "*" && !coincide_idioma(e.origen, o))) {
			continue;
		}
		if (e.mayusculas ? (t == e.de) : (tb == minusculas(e.de))) {
			salida = e.a;
			return true;
		}
	}
	return false;
}

std::string Instancia::corregir_salida(const std::string& o, const std::string& d, std::string texto) {
	std::lock_guard<std::mutex> l(glos_m_);
	for (const auto& e : glosario_) {
		if (e.modo != "output" || !e.app.empty() || !coincide_idioma(e.destino, d) ||
			(e.origen != "*" && !coincide_idioma(e.origen, o))) {
			continue;
		}
		const std::string base = e.mayusculas ? texto : minusculas(texto);
		const std::string buscado = e.mayusculas ? e.de : minusculas(e.de);
		if (buscado.empty() || base.size() != texto.size()) {
			continue; // si el cambio de caso alteró longitudes no se arriesgan desplazamientos
		}
		std::string r;
		size_t pos = 0;
		size_t p;
		while ((p = base.find(buscado, pos)) != std::string::npos) {
			bool limite = true;
			if (e.palabra_completa) {
				if (p > 0) {
					size_t q = p - 1;
					while (q > 0 && (static_cast<unsigned char>(texto[q]) & 0xC0) == 0x80) {
						--q;
					}
					const char32_t ant = leer_cp(texto, q);
					limite = !es_letra(ant) && !es_digito(ant);
				}
				size_t f = p + buscado.size();
				if (limite && f < texto.size()) {
					size_t ff = f;
					const char32_t c = leer_cp(texto, ff);
					limite = !es_letra(c) && !es_digito(c);
				}
			}
			r.append(texto, pos, p - pos);
			if (limite) {
				r += e.a;
			} else {
				r.append(texto, p, buscado.size());
			}
			pos = p + buscado.size();
		}
		r.append(texto, pos, std::string::npos);
		texto = r;
	}
	return texto;
}

// ================================================================ traducción

std::vector<std::string> Instancia::ejecutar_ruta(const Ruta& r, const std::vector<std::string>& frases, const Config& c,
	const Cancelacion* cancel) {
	std::vector<std::string> actual = frases;
	OpcionesDecodificacion op;
	op.haz = c.haz;
	op.max_longitud = c.max_longitud;
	for (const auto& etapa : r.etapas) {
		comprobar_cancelacion(cancel);
		auto modelo = modelos_.obtener(etapa);
		actual = modelo->traducir(actual, op, cancel);
	}
	return actual;
}

std::string Instancia::traducir_uno(const std::string& texto0, const std::string& origen, const std::string& destino0,
	uint32_t banderas, const Cancelacion* cancel, const std::string& modelo_fijo, nlohmann::json& info) {
	const Config c = cfg();
	const std::string texto = sanear_utf8(texto0);
	info = nlohmann::json::object();
	info["segments"] = nlohmann::json::array();
	info["warnings"] = nlohmann::json::array();
	info["status"] = "ok";
	if (recortar(texto).empty()) {
		info["status"] = "kept";
		return texto;
	}
	std::string destino = normalizar_idioma(destino0);
	ManifiestoModelo fijo;
	if (!modelo_fijo.empty()) {
		if (!instalado(modelo_fijo, &fijo)) {
			throw Error(XT_E_MODEL_MISSING, "El modelo indicado no está instalado: " + modelo_fijo);
		}
		destino = fijo.destino;
	}
	if (destino.empty()) {
		throw Error(XT_E_UNKNOWN_LANG, "Idioma destino desconocido: " + destino0);
	}

	// Origen: fijo, automático o lista priorizada "auto:en,fr".
	std::string origen_fijo;
	OpcionesDeteccion od;
	od.umbral = c.umbral_deteccion;
	const std::string ob = minusculas_ascii(recortar(origen));
	const bool automatico = ob.empty() || empieza_por(ob, "auto");
	if (!modelo_fijo.empty()) {
		origen_fijo = fijo.origen;
	} else if (!automatico) {
		origen_fijo = normalizar_idioma(ob);
		if (origen_fijo.empty()) {
			throw Error(XT_E_UNKNOWN_LANG, "Idioma origen desconocido: " + origen);
		}
	} else {
		if (ob.size() > 5 && ob[4] == ':') {
			size_t a = 5;
			while (a < ob.size()) {
				size_t p = ob.find(',', a);
				const std::string l = normalizar_idioma(ob.substr(a, p == std::string::npos ? std::string::npos : p - a));
				if (!l.empty()) {
					od.candidatos.push_back(l);
				}
				if (p == std::string::npos) {
					break;
				}
				a = p + 1;
			}
			if (!od.candidatos.empty()) {
				od.pista = od.candidatos.front();
			}
		}
		// Sin lista explícita no se restringen los candidatos: así un tramo en un idioma sin
		// modelo se reconoce como tal y se conserva con un aviso en lugar de malinterpretarse.
	}

	std::vector<Tramo> tramos;
	if (banderas & XT_TF_NO_SEGMENT) {
		Tramo t{0, texto.size(), texto, !es_protegido(texto)};
		tramos.push_back(t);
	} else {
		tramos = segmentar(texto);
	}

	ResultadoDeteccion global;
	if (origen_fijo.empty()) {
		global = detectar(texto, od);
		info["detected"] = global.a_json();
	}

	struct Pendiente {
		size_t tramo;
		std::string entrada;      // texto que entra al modelo (puede ir en minúsculas)
		bool mayus = false;
		std::string idioma;
	};
	std::vector<std::string> salida(tramos.size());
	std::vector<nlohmann::json> detalle(tramos.size());
	std::map<std::string, std::pair<Ruta, std::vector<Pendiente>>> por_ruta;
	std::set<std::string> avisados;

	for (size_t i = 0; i < tramos.size(); ++i) {
		const Tramo& t = tramos[i];
		salida[i] = t.texto;
		detalle[i] = {{"start", t.inicio}, {"end", t.fin}};
		if (!t.traducible) {
			detalle[i]["status"] = "kept";
			detalle[i]["reason"] = "no_traducible";
			continue;
		}
		n_tramos_++;
		std::string idioma = origen_fijo;
		const double minimo = std::max(0.25, c.umbral_deteccion * 0.6);
		if (idioma.empty()) {
			// Automático: se elige la evidencia más fuerte entre el texto completo y el propio tramo.
			std::string elegido = global.confianza >= minimo ? global.idioma : "";
			double conf = global.confianza;
			if ((banderas & XT_TF_MIXED) && tramos.size() > 1) {
				OpcionesDeteccion o2 = od;
				if (global.confianza >= c.umbral_deteccion) {
					o2.pista = global.idioma;
				}
				const auto d = detectar(t.texto, o2);
				size_t letras = 0;
				escritura_dominante(t.texto, &letras);
				// El tramo manda si su propia detección es fiable; si no, solo si supera al global.
				const bool corto = letras < c.min_letras_tramo;
				const bool fiable = d.confianza >= c.umbral_deteccion && (!corto || letras >= 4);
				if (!d.idioma.empty() && d.motivo != "pista" && d.confianza >= minimo &&
					(elegido.empty() || fiable || d.confianza > conf || d.motivo == "escritura")) {
					elegido = d.idioma;
					conf = d.confianza;
				}
				detalle[i]["confidence"] = std::round(conf * 1000.0) / 1000.0;
			}
			idioma = elegido;
			if (idioma.empty()) {
				idioma = c.origen_reserva;
				if (!idioma.empty()) {
					detalle[i]["fallback"] = true;
				}
			}
		} else if ((banderas & XT_TF_KEEP_TARGET) && modelo_fijo.empty() && !coincide_idioma(origen_fijo, destino)) {
			// Origen fijo: los tramos que ya están claramente en el idioma destino se conservan.
			OpcionesDeteccion o2;
			o2.candidatos = {origen_fijo, destino};
			o2.umbral = c.umbral_deteccion;
			const auto d = detectar(t.texto, o2);
			if (coincide_idioma(d.idioma, destino) && d.confianza >= std::min(0.95, c.umbral_deteccion + 0.2) && d.motivo != "pista") {
				idioma = d.idioma;
			}
		}
		detalle[i]["src"] = idioma;
		if (idioma.empty()) {
			detalle[i]["status"] = "kept";
			detalle[i]["reason"] = "idioma_indeterminado";
			n_conservados_++;
			continue;
		}
		if ((banderas & XT_TF_KEEP_TARGET) && coincide_idioma(idioma, destino) && modelo_fijo.empty()) {
			detalle[i]["status"] = "kept";
			detalle[i]["reason"] = "ya_en_destino";
			n_conservados_++;
			continue;
		}
		std::string g;
		if (buscar_glosario(idioma, destino, t.texto, g)) {
			salida[i] = g;
			detalle[i]["status"] = "ok";
			detalle[i]["route"] = "glosario";
			continue;
		}
		Ruta ruta;
		try {
			ruta = resolver_ruta(idioma, destino, banderas, modelo_fijo);
		} catch (const Error& e) {
			detalle[i]["status"] = "kept";
			detalle[i]["reason"] = e.codigo() == XT_E_NO_PAIR ? "sin_modelo" : "error";
			n_conservados_++;
			if (!avisados.count(idioma)) {
				avisados.insert(idioma);
				info["warnings"].push_back({{"code", e.codigo()}, {"lang", idioma}, {"lang_name", nombre_idioma(idioma)},
					{"message", e.what()}});
			}
			continue;
		}
		std::string clave_ruta;
		for (const auto& e : ruta.etapas) {
			clave_ruta += e.id + "|";
		}
		detalle[i]["route"] = clave_ruta.substr(0, clave_ruta.size() - 1);
		const bool mayus = c.mayusculas && todo_mayusculas(t.texto);
		const std::string entrada = mayus ? capitalizar(t.texto) : t.texto;
		// Caché: la clave incluye los modelos (con versión) y el modo de mayúsculas.
		std::string cacheado;
		const std::string clave_cache = clave_ruta + "\x1f" + (mayus ? "M" : "") + entrada;
		if (!(banderas & XT_TF_NO_CACHE) && cache_.buscar(clave_cache, cacheado)) {
			salida[i] = cacheado;
			detalle[i]["status"] = "ok";
			detalle[i]["cached"] = true;
			continue;
		}
		auto& grupo = por_ruta[clave_ruta];
		grupo.first = ruta;
		grupo.second.push_back({i, entrada, mayus, idioma});
	}

	// Inferencia agrupada por ruta (un lote por modelo).
	for (auto& [clave_ruta, grupo] : por_ruta) {
		comprobar_cancelacion(cancel);
		std::vector<std::string> entradas;
		for (const auto& p : grupo.second) {
			entradas.push_back(p.entrada);
		}
		std::vector<std::string> res;
		try {
			res = ejecutar_ruta(grupo.first, entradas, c, cancel);
		} catch (const Error& e) {
			if (e.codigo() == XT_E_CANCELLED) {
				throw;
			}
			for (const auto& p : grupo.second) {
				detalle[p.tramo]["status"] = "kept";
				detalle[p.tramo]["reason"] = "error_motor";
				n_conservados_++;
			}
			info["warnings"].push_back({{"code", e.codigo()}, {"message", e.what()}});
			n_errores_++;
			continue;
		}
		for (size_t k = 0; k < grupo.second.size(); ++k) {
			const auto& p = grupo.second[k];
			std::string out = k < res.size() ? res[k] : "";
			// Marcadores protegidos (URL, rutas, correos): deben volver exactamente.
			const auto marcas = marcadores(tramos[p.tramo].texto);
			bool perdidos = false;
			for (const auto& m : marcas) {
				perdidos = perdidos || out.find(m) == std::string::npos;
			}
			if (perdidos && !out.empty()) {
				// Reintento: se traducen los trozos entre marcadores y los marcadores se copian tal cual.
				std::string original = tramos[p.tramo].texto;
				std::vector<std::string> trozos;
				std::vector<bool> es_marca;
				size_t pos = 0;
				for (const auto& m : marcas) {
					const size_t q = original.find(m, pos);
					if (q == std::string::npos) {
						continue;
					}
					trozos.push_back(original.substr(pos, q - pos));
					es_marca.push_back(false);
					trozos.push_back(m);
					es_marca.push_back(true);
					pos = q + m.size();
				}
				trozos.push_back(original.substr(pos));
				es_marca.push_back(false);
				std::vector<std::string> a_traducir;
				for (size_t z = 0; z < trozos.size(); ++z) {
					if (!es_marca[z] && !es_protegido(trozos[z])) {
						a_traducir.push_back(trozos[z]);
					}
				}
				try {
					auto r2 = ejecutar_ruta(grupo.first, a_traducir, c, cancel);
					std::string rebuilt;
					size_t w = 0;
					for (size_t z = 0; z < trozos.size(); ++z) {
						if (!es_marca[z] && !es_protegido(trozos[z])) {
							const std::string& tr = w < r2.size() ? r2[w] : trozos[z];
							++w;
							// Conserva los espacios de los bordes del trozo original.
							const std::string& orig = trozos[z];
							const size_t ia = orig.find_first_not_of(' ');
							const size_t ib = orig.find_last_not_of(' ');
							rebuilt += (ia == std::string::npos ? orig : orig.substr(0, ia)) + tr +
								(ib == std::string::npos ? "" : orig.substr(ib + 1));
						} else {
							rebuilt += trozos[z];
						}
					}
					out = rebuilt;
					detalle[p.tramo]["markers_retry"] = true;
				} catch (const Error& e) {
					if (e.codigo() == XT_E_CANCELLED) {
						throw;
					}
					out.clear();
				}
			}
			if (out.empty()) {
				detalle[p.tramo]["status"] = "kept";
				detalle[p.tramo]["reason"] = "salida_vacia";
				n_conservados_++;
				continue;
			}
			if (p.mayus) {
				out = a_mayusculas(out);
			}
			out = corregir_salida(p.idioma, destino, out);
			salida[p.tramo] = out;
			detalle[p.tramo]["status"] = "ok";
			if (!(banderas & XT_TF_NO_CACHE)) {
				cache_.guardar(clave_ruta + "\x1f" + (p.mayus ? "M" : "") + p.entrada, out);
			}
		}
	}

	std::string resultado;
	size_t ok = 0;
	size_t conservados = 0;
	for (size_t i = 0; i < tramos.size(); ++i) {
		resultado += salida[i];
		if (tramos[i].traducible) {
			if (detalle[i].value("status", "") == "ok") {
				++ok;
			} else {
				++conservados;
			}
		}
		info["segments"].push_back(detalle[i]);
	}
	if (ok == 0) {
		info["status"] = "kept";
	} else if (conservados > 0) {
		info["status"] = "partial";
	}
	info["dst"] = destino;
	return resultado;
}

nlohmann::json Instancia::traducir(const std::vector<std::string>& textos, const std::string& origen, const std::string& destino,
	uint32_t banderas, const Cancelacion* c, const std::string& modelo_fijo) {
	if (apagando_) {
		throw Error(XT_E_SHUTDOWN, "La instancia se está cerrando.");
	}
	const double t0 = reloj_ms();
	nlohmann::json r;
	r["schema"] = 1;
	r["items"] = nlohmann::json::array();
	for (const auto& t : textos) {
		nlohmann::json info;
		const double ti = reloj_ms();
		std::string out = traducir_uno(t, origen, destino, banderas, c, modelo_fijo, info);
		info["text"] = out;
		info["ms"] = std::round((reloj_ms() - ti) * 100.0) / 100.0;
		r["items"].push_back(std::move(info));
		n_traducciones_++;
	}
	const double ms = reloj_ms() - t0;
	r["ms"] = std::round(ms * 100.0) / 100.0;
	registrar_latencia(ms);
	return r;
}

void Instancia::registrar_latencia(double ms) {
	std::lock_guard<std::mutex> l(est_m_);
	latencias_[pos_latencia_] = ms;
	pos_latencia_ = (pos_latencia_ + 1) % latencias_.size();
}

void Instancia::limpiar_cache() {
	cache_.limpiar();
}

// ================================================================ trabajos asíncronos

int64_t Instancia::traducir_async(std::vector<std::string> textos, const std::string& o, const std::string& d, uint32_t banderas,
	int prioridad, int64_t grupo) {
	if (apagando_) {
		throw Error(XT_E_SHUTDOWN, "La instancia se está cerrando.");
	}
	if (prioridad < XT_PRIO_HIGH || prioridad > XT_PRIO_LOW) {
		throw Error(XT_E_INVALID_ARG, "Prioridad no válida.");
	}
	auto t = std::make_shared<Trabajo>();
	t->id = siguiente_trabajo_++;
	t->grupo = grupo;
	t->prioridad = prioridad;
	t->banderas = banderas;
	t->origen = o;
	t->destino = d;
	t->textos = std::move(textos);
	t->t_creado = reloj_ms();
	const size_t max_cola = cfg().max_cola;
	{
		std::lock_guard<std::mutex> l(trab_m_);
		auto& cola = prioridad == XT_PRIO_HIGH ? cola_alta_ : (prioridad == XT_PRIO_NORMAL ? cola_normal_ : cola_baja_);
		// Cola acotada: si se llena se descartan los trabajos más antiguos de la misma prioridad.
		while (cola_alta_.size() + cola_normal_.size() + cola_baja_.size() >= max_cola && !cola.empty()) {
			auto viejo = cola.front();
			cola.pop_front();
			viejo->estado = XT_JOB_CANCELLED;
			viejo->t_fin = reloj_ms();
			viejo->resultado = nlohmann::json({{"schema", 1}, {"error_code", XT_E_BUSY}, {"error", "Descartado: cola llena."}}).dump();
			viejo->cv.notify_all();
			n_descartados_++;
		}
		// Retención acotada de trabajos sin liberar (clientes que no llaman a xt_release_job).
		if (trabajos_.size() > 4096) {
			for (auto it = trabajos_.begin(); it != trabajos_.end() && trabajos_.size() > 2048;) {
				if (it->second->estado.load() >= XT_JOB_DONE) {
					it = trabajos_.erase(it);
				} else {
					++it;
				}
			}
		}
		trabajos_[t->id] = t;
		cola.push_back(t);
	}
	trab_cv_.notify_one();
	return t->id;
}

void Instancia::bucle_trabajos() {
	for (;;) {
		std::shared_ptr<Trabajo> t;
		{
			std::unique_lock<std::mutex> l(trab_m_);
			trab_cv_.wait(l, [&] { return apagando_.load() || !cola_alta_.empty() || !cola_normal_.empty() || !cola_baja_.empty(); });
			if (apagando_) {
				return;
			}
			// Alta prioridad: el más reciente primero (prevalece el último foco).
			if (!cola_alta_.empty()) {
				t = cola_alta_.back();
				cola_alta_.pop_back();
			} else if (!cola_normal_.empty()) {
				t = cola_normal_.front();
				cola_normal_.pop_front();
			} else {
				t = cola_baja_.front();
				cola_baja_.pop_front();
			}
			++ejecutando_;
		}
		if (t->cancelacion.load() || t->liberado.load()) {
			t->estado = XT_JOB_CANCELLED;
		} else {
			t->estado = XT_JOB_RUNNING;
			t->t_inicio = reloj_ms();
			std::string res;
			int fin = XT_JOB_DONE;
			try {
				nlohmann::json j = traducir(t->textos, t->origen, t->destino, t->banderas, &t->cancelacion, t->modelo_fijo);
				j["queue_ms"] = std::round((t->t_inicio - t->t_creado) * 100.0) / 100.0;
				j["job"] = t->id;
				j["group"] = t->grupo;
				res = j.dump();
				if (t->cancelacion.load()) {
					fin = XT_JOB_CANCELLED;
				}
			} catch (const Error& e) {
				fin = e.codigo() == XT_E_CANCELLED ? XT_JOB_CANCELLED : XT_JOB_FAILED;
				res = nlohmann::json({{"schema", 1}, {"job", t->id}, {"error_code", e.codigo()}, {"error", e.what()}}).dump();
				if (fin == XT_JOB_FAILED) {
					n_errores_++;
				}
			} catch (const std::bad_alloc&) {
				fin = XT_JOB_FAILED;
				res = nlohmann::json({{"schema", 1}, {"job", t->id}, {"error_code", XT_E_NOMEM}, {"error", "Memoria insuficiente."}}).dump();
			} catch (const std::exception& e) {
				fin = XT_JOB_FAILED;
				res = nlohmann::json({{"schema", 1}, {"job", t->id}, {"error_code", XT_E_INTERNAL}, {"error", e.what()}}).dump();
			}
			{
				std::lock_guard<std::mutex> l(t->m);
				t->resultado = std::move(res);
				t->t_fin = reloj_ms();
			}
			if (fin == XT_JOB_CANCELLED) {
				n_cancelados_++;
			}
			t->estado = fin;
		}
		t->cv.notify_all();
		{
			std::lock_guard<std::mutex> l(trab_m_);
			--ejecutando_;
			if (t->liberado.load()) {
				trabajos_.erase(t->id);
			}
		}
	}
}

int Instancia::consultar(int64_t id) {
	std::lock_guard<std::mutex> l(trab_m_);
	auto it = trabajos_.find(id);
	if (it == trabajos_.end()) {
		throw Error(XT_E_NOT_FOUND, "Trabajo desconocido o ya liberado.");
	}
	return it->second->estado.load();
}

int Instancia::esperar(int64_t id, uint32_t ms) {
	std::shared_ptr<Trabajo> t;
	{
		std::lock_guard<std::mutex> l(trab_m_);
		auto it = trabajos_.find(id);
		if (it == trabajos_.end()) {
			throw Error(XT_E_NOT_FOUND, "Trabajo desconocido o ya liberado.");
		}
		t = it->second;
	}
	std::unique_lock<std::mutex> l(t->m);
	t->cv.wait_for(l, std::chrono::milliseconds(ms), [&] { return t->estado.load() >= XT_JOB_DONE; });
	return t->estado.load();
}

std::string Instancia::resultado_trabajo(int64_t id) {
	std::shared_ptr<Trabajo> t;
	{
		std::lock_guard<std::mutex> l(trab_m_);
		auto it = trabajos_.find(id);
		if (it == trabajos_.end()) {
			throw Error(XT_E_NOT_FOUND, "Trabajo desconocido o ya liberado.");
		}
		t = it->second;
	}
	if (t->estado.load() < XT_JOB_DONE) {
		throw Error(XT_E_BUSY, "El trabajo aún no ha terminado.");
	}
	std::lock_guard<std::mutex> l(t->m);
	if (t->resultado.empty()) {
		return nlohmann::json({{"schema", 1}, {"job", id}, {"error_code", XT_E_CANCELLED}, {"error", "Cancelado."}}).dump();
	}
	return t->resultado;
}

void Instancia::cancelar(int64_t id) {
	std::lock_guard<std::mutex> l(trab_m_);
	auto it = trabajos_.find(id);
	if (it == trabajos_.end()) {
		throw Error(XT_E_NOT_FOUND, "Trabajo desconocido o ya liberado.");
	}
	auto& t = it->second;
	t->cancelacion = true;
	for (auto* cola : {&cola_alta_, &cola_normal_, &cola_baja_}) {
		auto p = std::find(cola->begin(), cola->end(), t);
		if (p != cola->end()) {
			cola->erase(p);
			t->estado = XT_JOB_CANCELLED;
			t->t_fin = reloj_ms();
			n_cancelados_++;
			t->cv.notify_all();
		}
	}
}

size_t Instancia::cancelar_grupo(int64_t grupo) {
	std::vector<int64_t> ids;
	{
		std::lock_guard<std::mutex> l(trab_m_);
		for (const auto& [id, t] : trabajos_) {
			if (t->grupo == grupo && t->estado.load() <= XT_JOB_RUNNING) {
				ids.push_back(id);
			}
		}
	}
	for (int64_t id : ids) {
		try {
			cancelar(id);
		} catch (...) {
		}
	}
	return ids.size();
}

void Instancia::liberar(int64_t id) {
	std::lock_guard<std::mutex> l(trab_m_);
	auto it = trabajos_.find(id);
	if (it == trabajos_.end()) {
		throw Error(XT_E_NOT_FOUND, "Trabajo desconocido o ya liberado.");
	}
	auto t = it->second;
	t->liberado = true;
	t->cancelacion = true;
	if (t->estado.load() == XT_JOB_RUNNING) {
		return; // el hilo de trabajo lo eliminará al terminar
	}
	for (auto* cola : {&cola_alta_, &cola_normal_, &cola_baja_}) {
		auto p = std::find(cola->begin(), cola->end(), t);
		if (p != cola->end()) {
			cola->erase(p);
		}
	}
	trabajos_.erase(it);
}

} // namespace xt
