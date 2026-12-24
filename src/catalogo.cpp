// catalogo.cpp - Descubrimiento y normalización de los índices de proveedores.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "catalogo.h"

#include <algorithm>
#include <atomic>
#include <map>
#include <set>
#include <sstream>
#include <thread>

#include "idiomas.h"
#include "red.h"
#include "zipseguro.h"

namespace xt {

namespace {
const char* kUrlArgos = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json";
const char* kUrlTatoeba = "https://raw.githubusercontent.com/Helsinki-NLP/Tatoeba-Challenge/master/models/released-models.txt";
const char* kUrlRemoteSettings = "https://firefox.settings.services.mozilla.com/v1/";
const char* kColeccionFirefox = "buckets/main/collections/translations-models-v2/records?_limit=10000";
const char* kUrlLid = "https://dl.fbaipublicfiles.com/fasttext/supervised-models/lid.176.ftz";
} // namespace

nlohmann::json a_json(const EntradaCatalogo& e) {
	nlohmann::json j;
	j["id"] = e.id;
	j["provider"] = e.proveedor;
	j["family"] = e.familia;
	j["engine"] = e.motor;
	j["src"] = e.origen;
	j["tgt"] = e.destino;
	j["src_name"] = e.origen == "*" ? "varios" : nombre_idioma(e.origen);
	j["tgt_name"] = e.destino == "*" ? "varios" : nombre_idioma(e.destino);
	if (!e.nombre.empty()) {
		j["name"] = e.nombre;
	}
	if (!e.grupo.empty()) {
		j["group"] = e.grupo;
	}
	j["version"] = e.version;
	j["variant"] = e.variante;
	j["url"] = e.url;
	j["license"] = e.licencia;
	j["tokenizer"] = e.tokenizador;
	j["compatibility"] = e.compatibilidad;
	j["reason"] = e.motivo;
	j["date"] = e.fecha;
	j["notes"] = e.notas;
	j["size"] = e.tamano;
	j["sha256"] = e.sha256;
	j["chrf"] = e.chrf;
	j["bleu"] = e.bleu;
	j["builtin"] = e.integrado;
	if (!e.archivos.empty()) {
		j["files"] = e.archivos;
	}
	return j;
}

EntradaCatalogo entrada_desde_json(const nlohmann::json& j) {
	EntradaCatalogo e;
	e.id = j.value("id", "");
	e.proveedor = j.value("provider", "");
	e.familia = j.value("family", e.proveedor);
	e.motor = j.value("engine", "ctranslate2");
	e.origen = j.value("src", "");
	e.destino = j.value("tgt", "");
	e.version = j.value("version", "");
	e.variante = j.value("variant", "");
	e.url = j.value("url", "");
	e.licencia = j.value("license", "");
	e.tokenizador = j.value("tokenizer", "");
	e.compatibilidad = j.value("compatibility", "desconocida");
	e.motivo = j.value("reason", "");
	e.fecha = j.value("date", "");
	e.notas = j.value("notes", "");
	e.tamano = j.value("size", uint64_t{0});
	e.sha256 = j.value("sha256", "");
	e.chrf = j.value("chrf", 0.0);
	e.bleu = j.value("bleu", 0.0);
	e.integrado = j.value("builtin", false);
		if (j.contains("files") && j["files"].is_array()) {
			e.archivos = j["files"];
		}
		e.nombre = j.value("name", "");
		e.grupo = j.value("group", "");
		return e;
	}

	std::vector<EntradaCatalogo> entradas_multilingues() {
		// Conversiones a CTranslate2 int8 publicadas en Hugging Face, fijadas a una revisión concreta y con el
		// SHA-256 de cada archivo comprobado a mano (2026-12-22). Se instalan descargando esos archivos tal cual.
		std::vector<EntradaCatalogo> v;
		auto archivo = [](const std::string& repo, const std::string& rev, const std::string& nombre, uint64_t tam, const std::string& sha) {
			return nlohmann::json{{"name", nombre}, {"url", "https://huggingface.co/" + repo + "/resolve/" + rev + "/" + nombre},
				{"size", tam}, {"sha256", sha}, {"zstd", false}};
		};
		{
			const std::string repo = "JustFrederik/nllb-200-distilled-600M-ct2-int8";
			const std::string rev = "302d78f00e6fdb50a1064059df7c392b735e9d05";
			EntradaCatalogo e;
			e.id = "nllb:200-distilled-600M@int8";
			e.proveedor = "nllb";
			e.familia = "nllb";
			e.motor = "ctranslate2";
			e.origen = "*";
			e.destino = "*";
			e.version = "200-distilled-600M";
			e.variante = "int8";
			e.url = "https://huggingface.co/" + repo;
			e.licencia = "CC-BY-NC 4.0 (Meta AI, No Language Left Behind): uso no comercial.";
			e.tokenizador = "spm";
			e.compatibilidad = "compatible";
			e.nombre = "NLLB-200 (Meta): 200 idiomas, traducción directa entre todos ellos";
			e.notas = "Modelo multilingüe de 600 millones de parámetros: más lento y pesado que los bilingües. Se usa cuando no hay un modelo bilingüe para el par. Conversión a CTranslate2 int8 de JustFrederik.";
			e.archivos = nlohmann::json::array({
				archivo(repo, rev, "model.bin", 622595991, "ed1beaf75134de7505315a5223162f56acff397eff6b50638a500d3936fe707b"),
				archivo(repo, rev, "sentencepiece.bpe.model", 4852054, "14bb8dfb35c0ffdea7bc01e56cea38b9e3d5efcdcb9c251d6b40538e1aab555a"),
				archivo(repo, rev, "shared_vocabulary.txt", 2568098, "a132a83330f45514c2476eb81d1d69b3c41762264d16ce0a7ea982e5d6c728e5"),
				archivo(repo, rev, "config.json", 159, "0c2f6fa2057c7264d052fb4a62ba3476eeae70487acddfa8e779a53a00cbf44c"),
			});
			for (const auto& f : e.archivos) {
				e.tamano += f.value("size", uint64_t{0});
			}
			e.integrado = true;
			v.push_back(e);
		}
		{
			const std::string repo = "Rohith04/ct2fast_m2m100_418M";
			const std::string rev = "433124554a6591f9b40da435e2f8c39c183cd53a";
			EntradaCatalogo e;
			e.id = "m2m100:418M@int8";
			e.proveedor = "m2m100";
			e.familia = "m2m100";
			e.motor = "ctranslate2";
			e.origen = "*";
			e.destino = "*";
			e.version = "418M";
			e.variante = "int8";
			e.url = "https://huggingface.co/" + repo;
			e.licencia = "MIT (Meta AI, M2M-100).";
			e.tokenizador = "spm";
			e.compatibilidad = "compatible";
			e.nombre = "M2M-100 (Meta): 100 idiomas, traducción directa entre todos ellos";
			e.notas = "Modelo multilingüe de 418 millones de parámetros con licencia MIT. Se usa cuando no hay un modelo bilingüe para el par. Conversión a CTranslate2 int8 de Rohith04.";
			e.archivos = nlohmann::json::array({
				archivo(repo, rev, "model.bin", 487900865, "a68b104a4e4db53165562b6d7d30839b318242e5042081a5407885cc2266a66c"),
				archivo(repo, rev, "sentencepiece.bpe.model", 2423393, "d8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a"),
				archivo(repo, rev, "shared_vocabulary.json", 2796509, "7eb5d0ff184c6095c7c10f9911c0aea492250abd12854f9c3d787c64b1c6397e"),
				archivo(repo, rev, "config.json", 189, "4244772990e30069563e3ddfb4ad6dc95bdfd2ac3de667ea8858c9b0a8433fa8"),
			});
			for (const auto& f : e.archivos) {
				e.tamano += f.value("size", uint64_t{0});
			}
			e.integrado = true;
			v.push_back(e);
		}
		{
			const std::string repo = "solavr/small100-ctranslate2-int8";
			const std::string rev = "3c5af8e17d5c4f35bda849b7ffceaa1dfc62eb84";
			EntradaCatalogo e;
			e.id = "small100:330M@int8";
			e.proveedor = "small100";
			e.familia = "small100";
			e.motor = "ctranslate2";
			e.origen = "*";
			e.destino = "*";
			e.version = "330M";
			e.variante = "int8";
			e.url = "https://huggingface.co/" + repo;
			e.licencia = "MIT (SMaLL-100, Alireza Mohammadshahi y otros; destilado de M2M-100 de Meta AI).";
			e.tokenizador = "spm";
			e.compatibilidad = "compatible";
			e.nombre = "SMaLL-100: 100 idiomas, traducción directa entre todos ellos";
			e.notas = "Modelo multilingüe de 330 millones de parámetros destilado de M2M-100, más ligero y rápido que él y con los mismos 100 idiomas. Se usa cuando no hay un modelo bilingüe para el par. Conversión a CTranslate2 int8 de solavr.";
			e.archivos = nlohmann::json::array({
				archivo(repo, rev, "model.bin", 338727246, "24e8b51720b7267cfd8faacedce50128bf11c4327f039632a494deb5e1c421f6"),
				archivo(repo, rev, "sentencepiece.bpe.model", 2423393, "d8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a"),
				archivo(repo, rev, "shared_vocabulary.json", 2924622, "18916ac68f9ac8fbd5250ca603dcb3861aac8672924d93a8dadc82eb3147f941"),
				archivo(repo, rev, "config.json", 233, "72901fbd8abd89fb5cf4a388f26fc681f5c4c58a1e1a88b30b879f107270e7ee"),
			});
			for (const auto& f : e.archivos) {
				e.tamano += f.value("size", uint64_t{0});
			}
			e.integrado = true;
			v.push_back(e);
		}
		return v;
	}

Catalogo::Catalogo(fs::path carpeta) : carpeta_(std::move(carpeta)) {}

std::vector<EntradaCatalogo> Catalogo::integradas() const {
	// Entradas mínimas verificadas manualmente (2026-12-21) para que inglés <-> español
	// pueda instalarse aunque nunca se haya actualizado el catálogo.
	std::vector<EntradaCatalogo> v;
	auto opus = [&](const char* par3, const char* o, const char* d, const char* ver, uint64_t tam, double chrf, double bleu) {
		EntradaCatalogo e;
		e.id = std::string("opusmt:") + par3 + "/" + ver;
		e.proveedor = "opusmt";
		e.familia = "opusmt";
		e.motor = "ctranslate2";
		e.origen = o;
		e.destino = d;
		e.version = ver;
		e.variante = "base";
		e.url = std::string("https://object.pouta.csc.fi/Tatoeba-MT-models/") + par3 + "/" + ver + ".zip";
		e.licencia = "CC-BY 4.0 (Helsinki-NLP, OPUS-MT / Tatoeba Challenge)";
		e.tokenizador = "spm";
		e.compatibilidad = "compatible";
		e.tamano = tam;
		e.chrf = chrf;
		e.bleu = bleu;
		e.integrado = true;
		e.notas = "Paquete Marian original; se convierte a CTranslate2 int8 al instalar.";
		v.push_back(e);
	};
	opus("eng-spa", "en", "es", "opus-2021-02-19", 289668492, 0.721, 55.1);
	opus("spa-eng", "es", "en", "opus-2021-02-19", 289211608, 0.739, 59.6);
	EntradaCatalogo a;
	a.id = "argos:en-es@1.0";
	a.proveedor = "argos";
	a.familia = "argos";
	a.motor = "ctranslate2";
	a.origen = "en";
	a.destino = "es";
	a.version = "1.0";
	a.variante = "base";
	a.url = "https://argos-net.com/v1/translate-en_es-1_0.argosmodel";
	a.licencia = "Ver README del paquete (Argos Translate; datos OPUS)";
	a.tokenizador = "spm";
	a.compatibilidad = "compatible";
	a.tamano = 87503191;
	a.integrado = true;
	v.push_back(a);
	EntradaCatalogo f;
	f.id = "fasttext:lid.176";
	f.proveedor = "fasttext";
	f.familia = "detector";
	f.motor = "fasttext";
	f.origen = "*";
	f.destino = "*";
	f.version = "lid.176.ftz";
	f.variante = "lid176";
	f.url = kUrlLid;
	f.licencia = "CC BY-SA 3.0 (Facebook AI Research)";
	f.tokenizador = "";
	f.compatibilidad = "compatible";
	f.tamano = 938013;
	f.integrado = true;
	f.notas = "Detector estadístico de 176 idiomas (opcional; mejora la detección en textos cortos).";
	v.push_back(f);
	EntradaCatalogo d;
	d.id = "eldc:0.4.0+lid.176";
	d.proveedor = "eldc";
	d.familia = "detector";
	d.motor = "eldc";
	d.origen = "*";
	d.destino = "*";
	d.version = "0.4.0";
	d.variante = "eld60";
	d.url = "https://github.com/nitotm/eldc";
	d.licencia = "Apache-2.0 (ELD-C, Nito T.M.) y CC BY-SA 3.0 (lid.176, Facebook AI Research)";
	d.compatibilidad = "compatible";
	d.integrado = true;
	d.notas = "Detector preciso: combina ELD (60 idiomas, muy fiable con palabras sueltas y textos cortos) con fastText "
		"(176 idiomas). Mientras está instalado se usa en lugar del detector fastText.";
	// Paquete de código que publica el autor en PyPI, con su SHA-256 fijado: de él solo se lee la base de datos.
	d.archivos = nlohmann::json::array({
		{{"name", "eldc-0.4.0.tar.gz"},
			{"url", "https://files.pythonhosted.org/packages/87/8b/aa380e744ee46369312cce87c3bc948f9d46ae0074da4729533fd9f95117/eldc-0.4.0.tar.gz"},
			{"size", 14705896}, {"sha256", "889f7c2ce0719502684277583d4cf8495e4944a90908fb8bf0da02d0bc394c66"}, {"zstd", false}},
		{{"name", "lid.176.ftz"}, {"url", kUrlLid}, {"size", 938013},
			{"sha256", "8f3472cfe8738a7b6099e8e999c3cbfae0dcd15696aac7d7738a8039db603e83"}, {"zstd", false}},
	});
	d.tamano = 14705896 + 938013;
	v.push_back(d);
	for (auto& m : entradas_multilingues()) {
		v.push_back(std::move(m));
	}
	return v;
}

void Catalogo::cargar() {
	std::lock_guard<std::mutex> l(m_);
	entradas_ = integradas();
	actualizado_.clear();
	std::error_code ec;
	const fs::path archivo = carpeta_ / L"catalogo.json";
	if (!fs::exists(archivo, ec)) {
		return;
	}
	try {
		auto j = nlohmann::json::parse(leer_archivo(archivo, 64ull << 20));
		if (j.value("schema", 0) != 1) {
			return;
		}
		std::vector<EntradaCatalogo> v;
		std::set<std::string> ids;
		for (const auto& x : j.at("entries")) {
			EntradaCatalogo e = entrada_desde_json(x);
			// Catálogos guardados por versiones anteriores marcaban BPE como incompatible.
			if (e.proveedor == "argos" && e.tokenizador == "bpe" && e.compatibilidad == "incompatible") {
				e.compatibilidad = "compatible";
				e.motivo.clear();
			}
			// ... y los tiny con SSRU, que ahora ejecuta el motor Marian propio.
			if (e.proveedor == "opusmt" && e.variante == "tiny" && e.compatibilidad == "incompatible" &&
				e.motivo.find("SSRU") != std::string::npos) {
				e.motor = "marian";
				e.compatibilidad = "compatible";
				e.motivo.clear();
			}
			if (!ids.insert(e.id).second) {
				continue;  // los catálogos de versiones anteriores podían traer paquetes repetidos
			}
			v.push_back(std::move(e));
		}
		// Se mantienen las integradas que el catálogo descargado no contenga.
		for (const auto& i : entradas_) {
			if (std::none_of(v.begin(), v.end(), [&](const EntradaCatalogo& e) { return e.id == i.id; })) {
				v.push_back(i);
			}
		}
		entradas_ = std::move(v);
		actualizado_ = j.value("updated", "");
	} catch (...) {
		// Catálogo dañado: se conserva una copia para diagnóstico y se usan las integradas.
		fs::path danado = archivo;
		danado += L".danado";
		fs::rename(archivo, danado, ec);
	}
}

void Catalogo::guardar_locked() {
	nlohmann::json j;
	j["schema"] = 1;
	j["updated"] = actualizado_;
	j["entries"] = nlohmann::json::array();
	for (const auto& e : entradas_) {
		j["entries"].push_back(a_json(e));
	}
	escribir_atomico(carpeta_ / L"catalogo.json", j.dump(1));
}

std::vector<EntradaCatalogo> Catalogo::entradas() const {
	std::lock_guard<std::mutex> l(m_);
	return entradas_;
}

bool Catalogo::buscar(const std::string& id, EntradaCatalogo& salida) const {
	std::lock_guard<std::mutex> l(m_);
	for (const auto& e : entradas_) {
		if (e.id == id) {
			salida = e;
			return true;
		}
	}
	return false;
}

std::string Catalogo::fecha_actualizacion() const {
	std::lock_guard<std::mutex> l(m_);
	return actualizado_;
}

void Catalogo::anotar(const std::string& id, uint64_t tamano, const std::string& compat, const std::string& motivo) {
	std::lock_guard<std::mutex> l(m_);
	for (auto& e : entradas_) {
		if (e.id == id) {
			if (tamano) {
				e.tamano = tamano;
			}
			if (!compat.empty()) {
				e.compatibilidad = compat;
				e.motivo = motivo;
			}
		}
	}
	try {
		guardar_locked();
	} catch (...) {
	}
}

namespace {

/// Variante de un paquete OPUS-MT según su nombre de archivo publicado.
void clasificar_opus(EntradaCatalogo& e, const std::string& archivo) {
	const std::string a = minusculas_ascii(archivo);
	if (a.find("tiny") != std::string::npos) {
		e.variante = "tiny";
		e.motor = "marian";
		e.compatibilidad = "compatible";
		e.notas = "Modelo tiny: muy rápido y ligero, con algo menos de calidad. Se cuantiza a int8 al instalar y lo ejecuta el motor Marian propio de XeTranslate.";
	} else if (a.find("transformer-big") != std::string::npos) {
		e.variante = "big";
		e.compatibilidad = "compatible";
		e.notas = "Modelo grande: mejor calidad, más lento y con más memoria.";
	} else if (a.find("small") != std::string::npos) {
		e.variante = "small";
		e.compatibilidad = "desconocida";
	} else {
		e.variante = "base";
		e.compatibilidad = "compatible";
	}
}

/// Nombre en español de un grupo de idiomas de OPUS-MT (ISO 639-5); si no se conoce, el nombre en inglés del índice.
std::string nombre_grupo_opus(const std::string& g, const std::string& ingles) {
	static const std::map<std::string, std::string> nombres = {
		{"mul", "varios idiomas"}, {"roa", "lenguas romances"}, {"itc", "lenguas itálicas"}, {"gem", "lenguas germánicas"},
		{"gmw", "lenguas germánicas occidentales"}, {"gmq", "lenguas germánicas del norte"}, {"sla", "lenguas eslavas"},
		{"zle", "lenguas eslavas orientales"}, {"zls", "lenguas eslavas meridionales"}, {"zlw", "lenguas eslavas occidentales"},
		{"cel", "lenguas celtas"}, {"ine", "lenguas indoeuropeas"}, {"sem", "lenguas semíticas"}, {"bat", "lenguas bálticas"},
		{"fiu", "lenguas finoúgrias"}, {"urj", "lenguas urálicas"}, {"trk", "lenguas túrquicas"}, {"afa", "lenguas afroasiáticas"},
		{"alv", "lenguas atlántico-congoleñas"}, {"art", "lenguas artificiales"}, {"aav", "lenguas austroasiáticas"},
		{"ber", "lenguas bereberes"}, {"bnt", "lenguas bantúes"}, {"ccs", "lenguas caucásicas del sur"},
		{"cpp", "criollos de base portuguesa"}, {"cpf", "criollos de base francesa"}, {"cus", "lenguas cusitas"},
		{"dra", "lenguas dravídicas"}, {"grk", "lenguas griegas"}, {"iir", "lenguas indoiranias"}, {"inc", "lenguas índicas"},
		{"ira", "lenguas iranias"}, {"map", "lenguas austronesias"}, {"mkh", "lenguas mon-jemer"}, {"nic", "lenguas nigerocongoleñas"},
		{"phi", "lenguas filipinas"}, {"poz", "lenguas malayo-polinesias"}, {"sit", "lenguas sinotibetanas"}, {"tai", "lenguas tai"},
		{"tut", "lenguas altaicas"}, {"wen", "lenguas sorabas"}, {"zhx", "lenguas chinas"}, {"jpx", "lenguas japónicas"},
		{"nah", "lenguas nahuas"}, {"sal", "lenguas salish"}, {"euq", "lenguas vascas"}, {"esx", "lenguas esquimo-aleutianas"},
		{"hmn", "lenguas hmong"}, {"kro", "lenguas kru"}, {"crp", "lenguas criollas"}, {"pqe", "lenguas malayo-polinesias orientales"},
		{"pqw", "lenguas malayo-polinesias occidentales"}, {"sqj", "lenguas albanesas"}, {"xgn", "lenguas mongólicas"},
	};
	auto it = nombres.find(g);
	return it != nombres.end() ? it->second : ingles;
}

/// Modelos OPUS-MT «tiny» de Helsinki-NLP en Hugging Face (Transformer pequeño, unos 66 MB de descarga).
std::vector<EntradaCatalogo> descubrir_opus_tiny(const Cancelacion* c, const std::string& fecha) {
	const auto lista = nlohmann::json::parse(http_get_texto(
		"https://huggingface.co/api/models?author=Helsinki-NLP&search=tiny&limit=1000", 8ull << 20, c));
	std::vector<EntradaCatalogo> r;
	if (!lista.is_array()) {
		return r;
	}
	const std::string autor = "Helsinki-NLP/";
	for (const auto& m : lista) {
		const std::string id = m.value("id", m.value("modelId", ""));
		if (!empieza_por(id, autor + "opus-mt")) {
			continue;
		}
		std::string licencia;
		for (const auto& t : m.value("tags", nlohmann::json::array())) {
			if (t.is_string() && empieza_por(t.get<std::string>(), "license:")) {
				licencia = t.get<std::string>().substr(8);
			}
		}
		if (licencia.empty()) {
			continue;  // sin licencia publicada no se ofrece (a 2026-12-22, coreano -> inglés)
		}
		EntradaCatalogo e;
		const std::string nombre = id.substr(autor.size());
		const std::string pre = "opus-mt_tiny_";
		if (nombre == "opus-mt-caenes-eo_tiny") {
			e.origen = "*";
			e.destino = "eo";
			e.grupo = "caenes";
			e.nombre = "catalán, inglés y español → esperanto";
		} else if (nombre == "opus-mt-eo-caenes_tiny") {
			e.origen = "eo";
			e.destino = "*";
			e.grupo = "caenes";
			e.nombre = "esperanto → catalán, inglés y español";
		} else if (empieza_por(nombre, pre)) {
			const std::string par = nombre.substr(pre.size());
			const auto g = par.find('-');
			if (g == std::string::npos) {
				continue;
			}
			e.origen = normalizar_idioma(par.substr(0, g));
			e.destino = normalizar_idioma(par.substr(g + 1));
			if (e.origen.empty() || e.destino.empty() || e.origen == e.destino) {
				continue;
			}
		} else {
			continue;
		}
		e.id = "opusmt:hf/" + nombre;
		e.proveedor = "opusmt";
		e.familia = "opusmt";
		e.motor = "ctranslate2";
		e.version = "tiny";
		e.variante = "tiny";
		e.url = "https://huggingface.co/" + id;
		e.licencia = (licencia == "apache-2.0" ? "Apache-2.0" : licencia == "cc-by-4.0" ? "CC-BY 4.0" : licencia) + " (Helsinki-NLP, OPUS-MT tiny)";
		e.tokenizador = "spm";
		e.compatibilidad = "compatible";
		e.tamano = 69534786;  // aproximado: el exacto se conoce al instalar
		e.fecha = fecha;
		e.notas = "Modelo tiny: rápido y ligero, con algo menos de calidad que los OPUS-MT normales. Se convierte a CTranslate2 int8 al instalar.";
		r.push_back(std::move(e));
	}
	return r;
}

/// Modelos de Softcatalà en Hugging Face: del catalán y al catalán, ya en formato CTranslate2.
std::vector<EntradaCatalogo> descubrir_softcatala(const Cancelacion* c, const std::string& fecha) {
	const auto lista = nlohmann::json::parse(http_get_texto(
		"https://huggingface.co/api/models?author=softcatala&search=translate-&limit=1000", 8ull << 20, c));
	std::vector<EntradaCatalogo> r;
	if (!lista.is_array()) {
		return r;
	}
	const std::string pre = "softcatala/translate-";
	for (const auto& m : lista) {
		const std::string id = m.value("id", m.value("modelId", ""));
		if (!empieza_por(id, pre)) {
			continue;
		}
		const std::string par = id.substr(pre.size());
		const auto g = par.find('-');
		if (g == std::string::npos) {
			continue;
		}
		EntradaCatalogo e;
		e.origen = normalizar_idioma(par.substr(0, g));
		e.destino = normalizar_idioma(par.substr(g + 1));
		if (e.origen.empty() || e.destino.empty() || e.origen == e.destino) {
			continue;
		}
		e.id = "softcatala:" + par;
		e.proveedor = "softcatala";
		e.familia = "softcatala";
		e.motor = "ctranslate2";
		e.version = "1";
		e.variante = "base";
		e.url = "https://huggingface.co/" + id;
		e.licencia = "MIT (Softcatalà)";
		e.tokenizador = "spm";
		e.compatibilidad = "compatible";
		e.tamano = 72400000;  // aproximado: el exacto se conoce al instalar
		e.fecha = fecha;
		e.notas = "Modelo de Softcatalà especializado en el catalán, ligero y rápido.";
		r.push_back(std::move(e));
	}
	return r;
}

std::vector<EntradaCatalogo> descubrir_hplt(const Cancelacion* c, const std::string& fecha) {
	// Modelos de traducción de HPLT (High Performance Language Technologies) en Hugging Face.
	const auto lista = nlohmann::json::parse(http_get_texto(
		"https://huggingface.co/api/models?author=HPLT&search=translate-&limit=1000", 8ull << 20, c));
	std::vector<EntradaCatalogo> r;
	if (!lista.is_array()) {
		return r;
	}
	for (const auto& m : lista) {
		const std::string id = m.value("id", m.value("modelId", ""));
		const std::string pre = "HPLT/translate-";
		if (!empieza_por(id, pre)) {
			continue;
		}
		const std::string resto = id.substr(pre.size());  // xx-yy-v2.0-hplt_opus
		const auto v = resto.find("-v");
		if (v == std::string::npos) {
			continue;
		}
		const std::string par = resto.substr(0, v);
		const std::string ver = resto.substr(v + 1);  // v2.0-hplt_opus
		const auto g = par.find('-');
		if (g == std::string::npos) {
			continue;
		}
		const std::string o = normalizar_idioma(par.substr(0, g));
		const std::string d = normalizar_idioma(par.substr(g + 1));
		if (o.empty() || d.empty() || o == d) {
			continue;
		}
		const auto guion = ver.find('-');
		EntradaCatalogo e;
		e.id = "hplt:" + par + "@" + ver;
		e.proveedor = "hplt";
		e.familia = "hplt";
		e.motor = "ctranslate2";
		e.origen = o;
		e.destino = d;
		e.version = guion == std::string::npos ? ver : ver.substr(0, guion);
		e.variante = guion == std::string::npos ? "base" : ver.substr(guion + 1);
		e.url = "https://huggingface.co/" + id;
		e.licencia = "CC-BY 4.0 (proyecto HPLT, High Performance Language Technologies)";
		e.tokenizador = "spm";
		e.compatibilidad = "compatible";
		e.tamano = 309400000;  // pesos Marian (~308 MB) + SentencePiece; el tamaño exacto se conoce al instalar
		e.fecha = fecha;
		e.notas = "Modelo Marian del proyecto europeo HPLT; se convierte a CTranslate2 int8 al instalar (tamaño aproximado).";
		r.push_back(std::move(e));
	}
	return r;
}

std::vector<EntradaCatalogo> descubrir_opus(const Cancelacion* c, const std::string& fecha) {
	const std::string texto = http_get_texto(kUrlTatoeba, 32ull << 20, c);
	std::vector<EntradaCatalogo> r;
	std::map<std::string, size_t> vistos;
	std::istringstream in(texto);
	std::string linea;
	while (std::getline(in, linea)) {
		if (!linea.empty() && linea.back() == '\r') {
			linea.pop_back();
		}
		std::vector<std::string> col;
		size_t ini = 0;
		while (true) {
			auto p = linea.find('\t', ini);
			col.push_back(linea.substr(ini, p == std::string::npos ? std::string::npos : p - ini));
			if (p == std::string::npos) {
				break;
			}
			ini = p + 1;
		}
		if (col.size() < 5 || !empieza_por(col[0], "https://")) {
			continue;
		}
		const std::string& par3 = col[1];
		if (par3.find('+') != std::string::npos) {
			continue;
		}
		const auto g = par3.find('-');
		if (g == std::string::npos) {
			continue;
		}
		std::string o = normalizar_idioma(par3.substr(0, g));
		std::string d = normalizar_idioma(par3.substr(g + 1));
		std::string grupo;
		if (o.empty() != d.empty()) {
			// Modelo de grupo (inglés -> lenguas romances, eslavas -> inglés...): un lado es un idioma y el otro un
			// grupo. Los idiomas concretos se leen de su README al instalarlo.
			grupo = o.empty() ? par3.substr(0, g) : par3.substr(g + 1);
			if (grupo.size() != 3 || !std::all_of(grupo.begin(), grupo.end(), [](char x) { return x >= 'a' && x <= 'z'; })) {
				continue;
			}
			(o.empty() ? o : d) = "*";
		} else if (o.empty() || d.empty() || o == d) {
			continue; // grupo a grupo o el mismo idioma: no se listan
		}
		const std::string url = col[0];
		const auto barra = url.rfind('/');
		std::string archivo = url.substr(barra + 1);
		if (!termina_en(archivo, ".zip")) {
			continue;
		}
		EntradaCatalogo e;
		e.version = archivo.substr(0, archivo.size() - 4);
		e.id = "opusmt:" + par3 + "/" + e.version;
		e.proveedor = "opusmt";
		e.familia = "opusmt";
		e.motor = "ctranslate2";
		e.origen = o;
		e.destino = d;
		e.url = url;
		e.licencia = "CC-BY 4.0 (Helsinki-NLP, OPUS-MT / Tatoeba Challenge)";
		e.tokenizador = "spm";
		e.chrf = std::atof(col[3].c_str());
		e.bleu = std::atof(col[4].c_str());
		e.fecha = fecha;
		if (!grupo.empty()) {
			e.grupo = grupo;
			const std::string nombre_grupo = nombre_grupo_opus(grupo, col.size() > 6 ? (o == "*" ? col[5] : col[6]) : grupo);
			e.nombre = o == "*" ? nombre_grupo + " → " + nombre_idioma(d) : nombre_idioma(o) + " → " + nombre_grupo;
			e.notas = "Modelo de grupo de OPUS-MT (varios idiomas en un solo modelo); se convierte a CTranslate2 int8 al instalar.";
		}
		clasificar_opus(e, archivo);
		if (e.notas.empty()) {
			e.notas = "Paquete Marian original; se convierte a CTranslate2 int8 al instalar.";
		}
		// El índice repite algunos paquetes con distintas puntuaciones: se queda la mejor.
		const auto visto = vistos.find(e.id);
		if (visto != vistos.end()) {
			if (e.chrf > r[visto->second].chrf) {
				r[visto->second] = std::move(e);
			}
			continue;
		}
		vistos[e.id] = r.size();
		r.push_back(std::move(e));
	}
	if (r.empty()) {
		throw Error(XT_E_CORRUPT, "El índice de OPUS-MT no contiene modelos reconocibles.");
	}
	return r;
}

std::vector<EntradaCatalogo> descubrir_argos(const Cancelacion* c, const std::string& fecha) {
	const std::string texto = http_get_texto(kUrlArgos, 8ull << 20, c);
	auto j = nlohmann::json::parse(texto);
	if (!j.is_array()) {
		throw Error(XT_E_CORRUPT, "El índice de Argos no tiene el formato esperado.");
	}
	std::vector<EntradaCatalogo> r;
	for (const auto& x : j) {
		const std::string o = normalizar_idioma(x.value("from_code", ""));
		const std::string d = normalizar_idioma(x.value("to_code", ""));
		if (o.empty() || d.empty()) {
			continue;
		}
		std::string url;
		if (x.contains("links") && x["links"].is_array()) {
			for (const auto& l : x["links"]) {
				if (l.is_string() && empieza_por(l.get<std::string>(), "https://")) {
					url = l.get<std::string>();
					break;
				}
			}
		}
		if (url.empty()) {
			continue;
		}
		EntradaCatalogo e;
		e.version = x.value("package_version", "");
		e.id = "argos:" + o + "-" + d + "@" + e.version;
		e.proveedor = "argos";
		e.familia = "argos";
		e.motor = "ctranslate2";
		e.origen = o;
		e.destino = d;
		e.url = url;
		e.variante = "base";
		e.licencia = "Ver README del paquete (Argos Translate)";
		e.tokenizador = "?";
		e.compatibilidad = "desconocida";
		e.fecha = fecha;
		r.push_back(std::move(e));
	}
	return r;
}

/// Modelos de Firefox Translations desde Remote Settings. Agrupa por par, arquitectura y versión;
/// solo se aceptan grupos completos (modelo + lista léxica + vocabulario) de una misma versión.
std::vector<EntradaCatalogo> descubrir_firefox(const Cancelacion* c, const std::string& fecha) {
	auto raiz = nlohmann::json::parse(http_get_texto(kUrlRemoteSettings, 1 << 20, c));
	std::string base = raiz.at("capabilities").at("attachments").value("base_url", "");
	if (base.empty() || !empieza_por(base, "https://")) {
		throw Error(XT_E_CORRUPT, "Remote Settings no anuncia una base de adjuntos válida.");
	}
	if (base.back() != '/') {
		base.push_back('/');
	}
	validar_url(base);
	auto j = nlohmann::json::parse(http_get_texto(std::string(kUrlRemoteSettings) + kColeccionFirefox, 32ull << 20, c));
	const auto& datos = j.at("data");
	if (!datos.is_array() || datos.size() >= 10000) {
		throw Error(XT_E_CORRUPT, "Respuesta de Remote Settings inesperada.");
	}
	struct Grupo {
		std::string o, d, version, arq;
		nlohmann::json archivos = nlohmann::json::array();
		bool android = false;
		bool nightly = false;
	};
	std::map<std::string, Grupo> grupos;
	for (const auto& r : datos) {
		if (r.value("deleted", false) || !r.contains("attachment")) {
			continue;
		}
		const std::string filtro = r.value("filter_expression", "");
		// Los modelos exclusivos de Android no se ofrecen en Windows.
		if (filtro.find("OS == 'Android'") != std::string::npos) {
			continue;
		}
		const std::string o = normalizar_idioma(r.value("sourceLanguage", ""));
		const std::string d = normalizar_idioma(r.value("targetLanguage", ""));
		if (o.empty() || d.empty()) {
			continue;
		}
		const auto& a = r["attachment"];
		const std::string ubicacion = a.value("location", "");
		if (ubicacion.empty() || ubicacion.find("..") != std::string::npos || ubicacion[0] == '/') {
			continue;
		}
		Grupo& g = grupos[o + "|" + d + "|" + r.value("architecture", "") + "|" + r.value("version", "")];
		g.o = o;
		g.d = d;
		g.version = r.value("version", "");
		g.arq = r.value("architecture", "");
		g.nightly = g.nightly || filtro.find("nightly") != std::string::npos;
		g.archivos.push_back({{"type", r.value("fileType", "")}, {"name", r.value("name", "")}, {"url", base + ubicacion},
			{"size", a.value("size", uint64_t{0})}, {"sha256", a.value("hash", "")},
			{"decompressed_sha256", r.value("decompressedHash", "")}, {"decompressed_size", r.value("decompressedSize", uint64_t{0})},
			{"zstd", a.value("mimetype", "") == "application/zstd" || termina_en(a.value("filename", ""), ".zst")}});
	}
	// Por par y arquitectura se queda la versión más alta que esté completa.
	auto clave_version = [](const std::string& v) {
		std::vector<int> partes;
		size_t i = 0;
		while (i < v.size()) {
			if (v[i] >= '0' && v[i] <= '9') {
				int n = 0;
				while (i < v.size() && v[i] >= '0' && v[i] <= '9') {
					n = n * 10 + (v[i] - '0');
					++i;
				}
				partes.push_back(n);
			} else {
				// "3.0a1" (alfa) es anterior a "3.0".
				partes.push_back(-1);
				while (i < v.size() && !(v[i] >= '0' && v[i] <= '9')) {
					++i;
				}
			}
		}
		return partes;
	};
	std::map<std::string, const Grupo*> mejores;
	for (const auto& [k, g] : grupos) {
		std::set<std::string> tipos;
		for (const auto& f : g.archivos) {
			tipos.insert(f.value("type", ""));
		}
		const bool completo = tipos.count("model") && tipos.count("lex") && (tipos.count("vocab") || (tipos.count("srcvocab") && tipos.count("trgvocab")));
		if (!completo || g.archivos.size() > 5) {
			continue;
		}
		const std::string kp = g.o + "|" + g.d + "|" + g.arq;
		auto it = mejores.find(kp);
		if (it == mejores.end() || clave_version(g.version) > clave_version(it->second->version)) {
			mejores[kp] = &g;
		}
	}
	std::vector<EntradaCatalogo> r;
	for (const auto& [kp, g] : mejores) {
		EntradaCatalogo e;
		e.id = "firefox:" + g->o + "-" + g->d + "@" + g->version + "-" + g->arq;
		e.proveedor = "firefox";
		e.familia = "firefox";
		e.motor = "marian";
		e.origen = g->o;
		e.destino = g->d;
		e.version = g->version;
		e.variante = g->arq;
		e.url = g->archivos[0].value("url", "");
		e.licencia = "MPL-2.0 (Mozilla, Firefox Translations)";
		e.tokenizador = "spm";
		e.compatibilidad = "compatible";
		e.fecha = fecha;
		e.archivos = g->archivos;
		for (const auto& f : g->archivos) {
			e.tamano += f.value("size", uint64_t{0});
		}
		e.notas = "Modelo de Firefox (Marian con decodificador SSRU, int8), muy rápido; motor nativo de XeTranslate.";
		if (g->nightly) {
			e.notas += " Experimental: Firefox solo lo ofrece en Nightly.";
		}
		r.push_back(std::move(e));
	}
	if (r.empty()) {
		throw Error(XT_E_CORRUPT, "Remote Settings no contiene modelos de Firefox reconocibles.");
	}
	return r;
}

/// Lee el directorio central del ZIP con una petición Range para conocer el tokenizador
/// y el tamaño sin descargar el paquete entero.
void sondear_argos(EntradaCatalogo& e, const Cancelacion* c) {
	uint64_t total = 0;
	const std::string cola = http_get_cola(e.url, 65536, &total, c);
	const auto nombres = listar_cola_zip(cola);
	e.tamano = total;
	bool spm = false;
	bool bpe = false;
	bool modelo = false;
	for (const auto& n : nombres) {
		spm = spm || termina_en(n, "sentencepiece.model");
		bpe = bpe || termina_en(n, "bpe.model");
		modelo = modelo || termina_en(n, "model/model.bin");
	}
	if (!modelo) {
		e.tokenizador = "?";
		e.compatibilidad = "incompatible";
		e.motivo = "El paquete no contiene un modelo CTranslate2 (model/model.bin).";
	} else if (spm) {
		e.tokenizador = "spm";
		e.compatibilidad = "compatible";
		e.motivo.clear();
	} else if (bpe) {
		e.tokenizador = "bpe";
		e.compatibilidad = "compatible";
		e.motivo.clear();
		e.notas = "Tokenización Moses + BPE (subword-nmt), implementada de forma nativa.";
	} else {
		e.tokenizador = "?";
		e.compatibilidad = "incompatible";
		e.motivo = "Tokenizador desconocido.";
	}
}

} // namespace

void Catalogo::actualizar(const Cancelacion* c, const std::function<void(double, const std::string&)>& progreso,
	bool sondear) {
	const std::string fecha = fecha_utc_iso();
	std::vector<EntradaCatalogo> nuevas;
	std::vector<std::string> errores;

	progreso(0.02, "Descargando índice de OPUS-MT (Helsinki-NLP)...");
	try {
		auto v = descubrir_opus(c, fecha);
		nuevas.insert(nuevas.end(), v.begin(), v.end());
	} catch (const Error& e) {
		if (e.codigo() == XT_E_CANCELLED) {
			throw;
		}
		errores.push_back(std::string("OPUS-MT: ") + e.what());
	}
	comprobar_cancelacion(c);
	progreso(0.10, "Descargando índice de modelos de Firefox (Mozilla Remote Settings)...");
	try {
		auto v = descubrir_firefox(c, fecha);
		nuevas.insert(nuevas.end(), v.begin(), v.end());
	} catch (const Error& e) {
		if (e.codigo() == XT_E_CANCELLED) {
			throw;
		}
		errores.push_back(std::string("Firefox: ") + e.what());
	} catch (const std::exception& e) {
		errores.push_back(std::string("Firefox: ") + e.what());
	}
	comprobar_cancelacion(c);
	progreso(0.12, "Descargando índice de modelos HPLT (Hugging Face)...");
	try {
		auto v = descubrir_hplt(c, fecha);
		nuevas.insert(nuevas.end(), v.begin(), v.end());
	} catch (const Error& e) {
		if (e.codigo() == XT_E_CANCELLED) {
			throw;
		}
		errores.push_back(std::string("HPLT: ") + e.what());
	} catch (const std::exception& e) {
		errores.push_back(std::string("HPLT: ") + e.what());
	}
	const std::pair<const char*, std::vector<EntradaCatalogo> (*)(const Cancelacion*, const std::string&)> hugging[] = {
		{"OPUS-MT tiny", descubrir_opus_tiny}, {"Softcatalà", descubrir_softcatala}};
	for (const auto& [nombre, descubrir] : hugging) {
		comprobar_cancelacion(c);
		progreso(0.14, std::string("Descargando índice de modelos ") + nombre + " (Hugging Face)...");
		try {
			auto v = descubrir(c, fecha);
			nuevas.insert(nuevas.end(), v.begin(), v.end());
		} catch (const Error& e) {
			if (e.codigo() == XT_E_CANCELLED) {
				throw;
			}
			errores.push_back(std::string(nombre) + ": " + e.what());
		} catch (const std::exception& e) {
			errores.push_back(std::string(nombre) + ": " + e.what());
		}
	}
	for (auto& m : entradas_multilingues()) {
		m.fecha = fecha;
		nuevas.push_back(std::move(m));
	}
	comprobar_cancelacion(c);
	progreso(0.15, "Descargando índice de Argos Translate...");
	std::vector<EntradaCatalogo> argos;
	try {
		argos = descubrir_argos(c, fecha);
	} catch (const Error& e) {
		if (e.codigo() == XT_E_CANCELLED) {
			throw;
		}
		errores.push_back(std::string("Argos: ") + e.what());
	} catch (const std::exception& e) {
		errores.push_back(std::string("Argos: ") + e.what());
	}

	// Reutiliza los sondeos anteriores de paquetes con la misma URL.
	std::map<std::string, EntradaCatalogo> previos;
	for (const auto& e : entradas()) {
		if (e.proveedor == "argos" && e.compatibilidad != "desconocida" && e.tokenizador != "bpe") {
			previos[e.url] = e;
		}
	}
	std::vector<size_t> pendientes;
	for (size_t i = 0; i < argos.size(); ++i) {
		auto it = previos.find(argos[i].url);
		if (it != previos.end()) {
			argos[i].tamano = it->second.tamano;
			argos[i].tokenizador = it->second.tokenizador;
			argos[i].compatibilidad = it->second.compatibilidad;
			argos[i].motivo = it->second.motivo;
		} else {
			pendientes.push_back(i);
		}
	}
	if (sondear && !pendientes.empty()) {
		std::atomic<size_t> siguiente{0};
		std::atomic<size_t> hechos{0};
		std::vector<std::thread> hilos;
		const size_t n_hilos = std::min<size_t>(6, pendientes.size());
		for (size_t h = 0; h < n_hilos; ++h) {
			hilos.emplace_back([&] {
				for (;;) {
					const size_t k = siguiente++;
					if (k >= pendientes.size() || (c && c->load())) {
						return;
					}
					try {
						sondear_argos(argos[pendientes[k]], c);
					} catch (...) {
						argos[pendientes[k]].compatibilidad = "desconocida";
					}
					hechos.fetch_add(1);
				}
			});
		}
		while (hechos.load() < pendientes.size() && !(c && c->load())) {
			bool vivos = false;
			for (auto& t : hilos) {
				vivos = vivos || t.joinable();
			}
			progreso(0.2 + 0.75 * static_cast<double>(hechos.load()) / static_cast<double>(pendientes.size()),
				"Comprobando paquetes de Argos (" + std::to_string(hechos.load()) + " de " + std::to_string(pendientes.size()) + ")...");
			std::this_thread::sleep_for(std::chrono::milliseconds(200));
			if (siguiente.load() >= pendientes.size() && hechos.load() >= pendientes.size()) {
				break;
			}
			if (!vivos) {
				break;
			}
		}
		for (auto& t : hilos) {
			t.join();
		}
		comprobar_cancelacion(c);
	}
	nuevas.insert(nuevas.end(), argos.begin(), argos.end());

	if (nuevas.empty()) {
		std::string m = "No se pudo actualizar el catálogo; se conserva la copia anterior.";
		for (const auto& e : errores) {
			m += " " + e;
		}
		throw Error(XT_E_NETWORK, m);
	}
	// Las entradas integradas que no aparezcan (p. ej. el detector) se conservan.
	for (const auto& i : integradas()) {
		auto it = std::find_if(nuevas.begin(), nuevas.end(), [&](const EntradaCatalogo& e) { return e.id == i.id; });
		if (it == nuevas.end()) {
			nuevas.push_back(i);
		} else {
			if (!it->tamano) {
				it->tamano = i.tamano;
			}
			it->integrado = true;
		}
	}
	std::sort(nuevas.begin(), nuevas.end(), [](const EntradaCatalogo& a, const EntradaCatalogo& b) {
		if (a.origen != b.origen) {
			return a.origen < b.origen;
		}
		if (a.destino != b.destino) {
			return a.destino < b.destino;
		}
		return a.id < b.id;
	});
	{
		std::lock_guard<std::mutex> l(m_);
		entradas_ = std::move(nuevas);
		actualizado_ = fecha;
		guardar_locked();
	}
	progreso(1.0, errores.empty() ? "Catálogo actualizado." : "Catálogo actualizado parcialmente: " + errores.front());
}

} // namespace xt
