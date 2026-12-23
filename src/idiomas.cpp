// idiomas.cpp - Tabla de idiomas usada por catálogo, detector y rutas.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "idiomas.h"

#include <algorithm>
#include <unordered_map>

#include "util.h"

namespace xt {

const std::vector<InfoIdioma>& tabla_idiomas() {
	static const std::vector<InfoIdioma> t = {
		{"af", "afr", "afrikáans", "Afrikaans", "Latn"},
		{"am", "amh", "amárico", "Amharic", "Ethi"},
		{"an", "arg", "aragonés", "Aragonese", "Latn"},
		{"ar", "ara", "árabe", "Arabic", "Arab"},
		{"as", "asm", "asamés", "Assamese", "Beng"},
		{"ast", "ast", "asturiano", "Asturian", "Latn"},
		{"az", "aze", "azerí", "Azerbaijani", "Latn"},
		{"ba", "bak", "baskir", "Bashkir", "Cyrl"},
		{"be", "bel", "bielorruso", "Belarusian", "Cyrl"},
		{"bg", "bul", "búlgaro", "Bulgarian", "Cyrl"},
		{"bn", "ben", "bengalí", "Bengali", "Beng"},
		{"bo", "bod", "tibetano", "Tibetan", "Tibt"},
		{"br", "bre", "bretón", "Breton", "Latn"},
		{"bs", "bos", "bosnio", "Bosnian", "Latn"},
		{"ca", "cat", "catalán", "Catalan", "Latn"},
		{"ceb", "ceb", "cebuano", "Cebuano", "Latn"},
		{"cs", "ces", "checo", "Czech", "Latn"},
		{"cv", "chv", "chuvasio", "Chuvash", "Cyrl"},
		{"cy", "cym", "galés", "Welsh", "Latn"},
		{"da", "dan", "danés", "Danish", "Latn"},
		{"de", "deu", "alemán", "German", "Latn"},
		{"el", "ell", "griego", "Greek", "Grek"},
		{"en", "eng", "inglés", "English", "Latn"},
		{"eo", "epo", "esperanto", "Esperanto", "Latn"},
		{"es", "spa", "español", "Spanish", "Latn"},
		{"et", "est", "estonio", "Estonian", "Latn"},
		{"eu", "eus", "euskera", "Basque", "Latn"},
		{"fa", "fas", "persa", "Persian", "Arab"},
		{"fi", "fin", "finés", "Finnish", "Latn"},
		{"fil", "fil", "filipino", "Filipino", "Latn"},
		{"fo", "fao", "feroés", "Faroese", "Latn"},
		{"fr", "fra", "francés", "French", "Latn"},
		{"fy", "fry", "frisón", "Western Frisian", "Latn"},
		{"ga", "gle", "irlandés", "Irish", "Latn"},
		{"gd", "gla", "gaélico escocés", "Scottish Gaelic", "Latn"},
		{"gl", "glg", "gallego", "Galician", "Latn"},
		{"gn", "grn", "guaraní", "Guarani", "Latn"},
		{"gu", "guj", "guyaratí", "Gujarati", "Gujr"},
		{"ha", "hau", "hausa", "Hausa", "Latn"},
		{"he", "heb", "hebreo", "Hebrew", "Hebr"},
		{"hi", "hin", "hindi", "Hindi", "Deva"},
		{"hr", "hrv", "croata", "Croatian", "Latn"},
		{"ht", "hat", "criollo haitiano", "Haitian Creole", "Latn"},
		{"hu", "hun", "húngaro", "Hungarian", "Latn"},
		{"hy", "hye", "armenio", "Armenian", "Armn"},
		{"ia", "ina", "interlingua", "Interlingua", "Latn"},
		{"id", "ind", "indonesio", "Indonesian", "Latn"},
		{"ig", "ibo", "igbo", "Igbo", "Latn"},
		{"ilo", "ilo", "ilocano", "Iloko", "Latn"},
		{"is", "isl", "islandés", "Icelandic", "Latn"},
		{"it", "ita", "italiano", "Italian", "Latn"},
		{"ja", "jpn", "japonés", "Japanese", "Jpan"},
		{"jv", "jav", "javanés", "Javanese", "Latn"},
		{"ka", "kat", "georgiano", "Georgian", "Geor"},
		{"kk", "kaz", "kazajo", "Kazakh", "Cyrl"},
		{"km", "khm", "jemer", "Khmer", "Khmr"},
		{"kn", "kan", "canarés", "Kannada", "Knda"},
		{"ko", "kor", "coreano", "Korean", "Kore"},
		{"ku", "kur", "kurdo", "Kurdish", "Latn"},
		{"ky", "kir", "kirguís", "Kyrgyz", "Cyrl"},
		{"la", "lat", "latín", "Latin", "Latn"},
		{"lb", "ltz", "luxemburgués", "Luxembourgish", "Latn"},
		{"lg", "lug", "luganda", "Ganda", "Latn"},
		{"ln", "lin", "lingala", "Lingala", "Latn"},
		{"lo", "lao", "lao", "Lao", "Laoo"},
		{"lt", "lit", "lituano", "Lithuanian", "Latn"},
		{"lv", "lav", "letón", "Latvian", "Latn"},
		{"mg", "mlg", "malgache", "Malagasy", "Latn"},
		{"mi", "mri", "maorí", "Maori", "Latn"},
		{"mk", "mkd", "macedonio", "Macedonian", "Cyrl"},
		{"ml", "mal", "malayalam", "Malayalam", "Mlym"},
		{"mn", "mon", "mongol", "Mongolian", "Cyrl"},
		{"mr", "mar", "maratí", "Marathi", "Deva"},
		{"ms", "msa", "malayo", "Malay", "Latn"},
		{"mt", "mlt", "maltés", "Maltese", "Latn"},
		{"my", "mya", "birmano", "Burmese", "Mymr"},
		{"nb", "nob", "noruego bokmål", "Norwegian Bokmål", "Latn"},
		{"ne", "nep", "nepalí", "Nepali", "Deva"},
		{"nl", "nld", "neerlandés", "Dutch", "Latn"},
		{"nn", "nno", "noruego nynorsk", "Norwegian Nynorsk", "Latn"},
		{"no", "nor", "noruego", "Norwegian", "Latn"},
		{"ny", "nya", "chichewa", "Chichewa", "Latn"},
		{"oc", "oci", "occitano", "Occitan", "Latn"},
		{"or", "ori", "oriya", "Odia", "Orya"},
		{"pa", "pan", "panyabí", "Punjabi", "Guru"},
		{"pap", "pap", "papiamento", "Papiamento", "Latn"},
		{"pl", "pol", "polaco", "Polish", "Latn"},
		{"ps", "pus", "pastún", "Pashto", "Arab"},
		{"pt", "por", "portugués", "Portuguese", "Latn"},
		{"pt-BR", "por", "portugués de Brasil", "Brazilian Portuguese", "Latn"},
		{"qu", "que", "quechua", "Quechua", "Latn"},
		{"rm", "roh", "romanche", "Romansh", "Latn"},
		{"ro", "ron", "rumano", "Romanian", "Latn"},
		{"ru", "rus", "ruso", "Russian", "Cyrl"},
		{"rw", "kin", "kinyarwanda", "Kinyarwanda", "Latn"},
		{"sa", "san", "sánscrito", "Sanskrit", "Deva"},
		{"sd", "snd", "sindi", "Sindhi", "Arab"},
		{"si", "sin", "cingalés", "Sinhala", "Sinh"},
		{"sk", "slk", "eslovaco", "Slovak", "Latn"},
		{"sl", "slv", "esloveno", "Slovenian", "Latn"},
		{"sm", "smo", "samoano", "Samoan", "Latn"},
		{"sn", "sna", "shona", "Shona", "Latn"},
		{"so", "som", "somalí", "Somali", "Latn"},
		{"sq", "sqi", "albanés", "Albanian", "Latn"},
		{"sr", "srp", "serbio", "Serbian", "Cyrl"},
		{"st", "sot", "sesoto", "Southern Sotho", "Latn"},
		{"su", "sun", "sundanés", "Sundanese", "Latn"},
		{"sv", "swe", "sueco", "Swedish", "Latn"},
		{"sw", "swa", "suajili", "Swahili", "Latn"},
		{"ta", "tam", "tamil", "Tamil", "Taml"},
		{"te", "tel", "telugu", "Telugu", "Telu"},
		{"tg", "tgk", "tayiko", "Tajik", "Cyrl"},
		{"th", "tha", "tailandés", "Thai", "Thai"},
		{"ti", "tir", "tigriña", "Tigrinya", "Ethi"},
		{"tk", "tuk", "turcomano", "Turkmen", "Latn"},
		{"tl", "tgl", "tagalo", "Tagalog", "Latn"},
		{"tn", "tsn", "setsuana", "Tswana", "Latn"},
		{"tr", "tur", "turco", "Turkish", "Latn"},
		{"tt", "tat", "tártaro", "Tatar", "Cyrl"},
		{"ug", "uig", "uigur", "Uyghur", "Arab"},
		{"uk", "ukr", "ucraniano", "Ukrainian", "Cyrl"},
		{"ur", "urd", "urdu", "Urdu", "Arab"},
		{"uz", "uzb", "uzbeko", "Uzbek", "Latn"},
		{"vi", "vie", "vietnamita", "Vietnamese", "Latn"},
		{"wa", "wln", "valón", "Walloon", "Latn"},
		{"wo", "wol", "wólof", "Wolof", "Latn"},
		{"xh", "xho", "xhosa", "Xhosa", "Latn"},
		{"yi", "yid", "yidis", "Yiddish", "Hebr"},
		{"yo", "yor", "yoruba", "Yoruba", "Latn"},
		{"zh", "zho", "chino", "Chinese", "Hans"},
		{"zh-Hant", "zho", "chino tradicional", "Traditional Chinese", "Hant"},
		{"zu", "zul", "zulú", "Zulu", "Latn"},
		// Idiomas de NLLB-200 que no estaban en la tabla (2026-12-22).
		{"ace", "ace", "achinés", "Acehnese", "Latn"},
		{"acm", "acm", "árabe mesopotámico", "Mesopotamian Arabic", "Arab"},
		{"acq", "acq", "árabe taizí-adení", "Ta'izzi-Adeni Arabic", "Arab"},
		{"aeb", "aeb", "árabe tunecino", "Tunisian Arabic", "Arab"},
		{"ajp", "ajp", "árabe levantino meridional", "South Levantine Arabic", "Arab"},
		{"ak", "aka", "akan", "Akan", "Latn"},
		{"apc", "apc", "árabe levantino septentrional", "North Levantine Arabic", "Arab"},
		{"ars", "ars", "árabe najdí", "Najdi Arabic", "Arab"},
		{"ary", "ary", "árabe marroquí", "Moroccan Arabic", "Arab"},
		{"arz", "arz", "árabe egipcio", "Egyptian Arabic", "Arab"},
		{"awa", "awa", "awadhi", "Awadhi", "Deva"},
		{"ayr", "ayr", "aimara central", "Central Aymara", "Latn"},
		{"azb", "azb", "azerí del sur", "South Azerbaijani", "Arab"},
		{"bm", "bam", "bambara", "Bambara", "Latn"},
		{"ban", "ban", "balinés", "Balinese", "Latn"},
		{"bem", "bem", "bemba", "Bemba", "Latn"},
		{"bho", "bho", "bhojpuri", "Bhojpuri", "Deva"},
		{"bjn", "bjn", "banjar", "Banjar", "Latn"},
		{"bug", "bug", "buginés", "Buginese", "Latn"},
		{"cjk", "cjk", "chokwe", "Chokwe", "Latn"},
		{"ckb", "ckb", "kurdo central (sorani)", "Central Kurdish", "Arab"},
		{"crh", "crh", "tártaro de Crimea", "Crimean Tatar", "Latn"},
		{"dik", "dik", "dinka suroccidental", "Southwestern Dinka", "Latn"},
		{"dyu", "dyu", "diula", "Dyula", "Latn"},
		{"dz", "dzo", "dzongkha", "Dzongkha", "Tibt"},
		{"ee", "ewe", "ewe", "Ewe", "Latn"},
		{"fj", "fij", "fiyiano", "Fijian", "Latn"},
		{"fon", "fon", "fon", "Fon", "Latn"},
		{"fur", "fur", "friulano", "Friulian", "Latn"},
		{"fuv", "fuv", "fula de Nigeria", "Nigerian Fulfulde", "Latn"},
		{"hne", "hne", "chhattisgarhi", "Chhattisgarhi", "Deva"},
		{"kab", "kab", "cabilio", "Kabyle", "Latn"},
		{"kac", "kac", "jingpho", "Jingpho", "Latn"},
		{"kam", "kam", "kamba", "Kamba", "Latn"},
		{"ks", "kas", "cachemir", "Kashmiri", "Arab"},
		{"knc", "knc", "kanuri central", "Central Kanuri", "Latn"},
		{"kbp", "kbp", "kabiyé", "Kabiyè", "Latn"},
		{"kea", "kea", "criollo caboverdiano", "Kabuverdianu", "Latn"},
		{"ki", "kik", "kikuyu", "Kikuyu", "Latn"},
		{"kmb", "kmb", "kimbundu", "Kimbundu", "Latn"},
		{"kg", "kon", "kikongo", "Kikongo", "Latn"},
		{"kmr", "kmr", "kurdo septentrional (kurmanji)", "Northern Kurdish", "Latn"},
		{"lij", "lij", "ligur", "Ligurian", "Latn"},
		{"li", "lim", "limburgués", "Limburgish", "Latn"},
		{"lmo", "lmo", "lombardo", "Lombard", "Latn"},
		{"ltg", "ltg", "latgaliano", "Latgalian", "Latn"},
		{"lua", "lua", "luba-lulua", "Luba-Kasai", "Latn"},
		{"luo", "luo", "luo", "Luo", "Latn"},
		{"lus", "lus", "mizo", "Mizo", "Latn"},
		{"mag", "mag", "magahi", "Magahi", "Deva"},
		{"mai", "mai", "maithili", "Maithili", "Deva"},
		{"min", "min", "minangkabau", "Minangkabau", "Latn"},
		{"mni", "mni", "manipurí", "Meitei", "Beng"},
		{"mos", "mos", "mossi", "Mossi", "Latn"},
		{"nso", "nso", "sotho del norte", "Northern Sotho", "Latn"},
		{"nus", "nus", "nuer", "Nuer", "Latn"},
		{"pag", "pag", "pangasinán", "Pangasinan", "Latn"},
		{"pbt", "pbt", "pastún del sur", "Southern Pashto", "Arab"},
		{"quy", "quy", "quechua ayacucho", "Ayacucho Quechua", "Latn"},
		{"rn", "run", "kirundi", "Kirundi", "Latn"},
		{"sg", "sag", "sango", "Sango", "Latn"},
		{"sat", "sat", "santali", "Santali", "Beng"},
		{"scn", "scn", "siciliano", "Sicilian", "Latn"},
		{"shn", "shn", "shan", "Shan", "Mymr"},
		{"als", "als", "albanés tosco", "Tosk Albanian", "Latn"},
		{"sc", "srd", "sardo", "Sardinian", "Latn"},
		{"ss", "ssw", "suazi", "Swati", "Latn"},
		{"szl", "szl", "silesio", "Silesian", "Latn"},
		{"taq", "taq", "tamasheq", "Tamasheq", "Latn"},
		{"tpi", "tpi", "tok pisin", "Tok Pisin", "Latn"},
		{"ts", "tso", "tsonga", "Tsonga", "Latn"},
		{"tum", "tum", "tumbuka", "Tumbuka", "Latn"},
		{"tw", "twi", "twi", "Twi", "Latn"},
		{"tzm", "tzm", "tamazight del Atlas central", "Central Atlas Tamazight", "Tfng"},
		{"umb", "umb", "umbundu", "Umbundu", "Latn"},
		{"vec", "vec", "véneto", "Venetian", "Latn"},
		{"war", "war", "samareño (waray)", "Waray", "Latn"},
		{"ydd", "ydd", "yidis oriental", "Eastern Yiddish", "Hebr"},
	};
	return t;
}

namespace {
struct Indices {
	std::unordered_map<std::string, const InfoIdioma*> por_codigo;
	std::unordered_map<std::string, std::string> alias;
	Indices() {
		for (const auto& i : tabla_idiomas()) {
			por_codigo[minusculas_ascii(i.codigo)] = &i;
			// El primer idioma con un código ISO 639-3 dado es el que lo representa.
			if (!alias.count(i.iso3)) {
				alias[i.iso3] = i.codigo;
			}
		}
		// Variantes y macroidiomas habituales en los catálogos.
		const std::pair<const char*, const char*> extra[] = {
			{"pb", "pt-BR"}, {"pt-br", "pt-BR"}, {"pt_br", "pt-BR"}, {"zt", "zh-Hant"}, {"zh-tw", "zh-Hant"},
			{"zh-hk", "zh-Hant"}, {"zh-hant", "zh-Hant"}, {"zh-cn", "zh"}, {"zh-hans", "zh"}, {"cmn", "zh"},
			{"yue", "zh-Hant"}, {"iw", "he"}, {"in", "id"}, {"ji", "yi"}, {"jw", "jv"}, {"tgl", "tl"},
			{"zsm", "ms"}, {"zlm", "ms"}, {"pes", "fa"}, {"prs", "fa"}, {"arb", "ar"}, {"ekk", "et"},
			{"lvs", "lv"}, {"swh", "sw"}, {"azj", "az"}, {"uzn", "uz"}, {"khk", "mn"}, {"npi", "ne"},
			{"ory", "or"}, {"plt", "mg"}, {"gaz", "om"}, {"nor", "nb"}, {"hbs", "hr"}, {"sh", "hr"},
			{"cat", "ca"}, {"ces", "cs"}, {"cze", "cs"}, {"ger", "de"}, {"fre", "fr"}, {"dut", "nl"},
			{"gre", "el"}, {"chi", "zh"}, {"per", "fa"}, {"rum", "ro"}, {"slo", "sk"}, {"alb", "sq"},
			{"arm", "hy"}, {"baq", "eu"}, {"geo", "ka"}, {"ice", "is"}, {"mac", "mk"}, {"may", "ms"},
			{"wel", "cy"}, {"bur", "my"}, {"tib", "bo"}, {"fil", "fil"},
		};
		for (const auto& [a, b] : extra) {
			alias[a] = b;
		}
	}
};
const Indices& indices() {
	static const Indices i;
	return i;
}
} // namespace

std::string normalizar_idioma(std::string_view codigo) {
	std::string c = minusculas_ascii(recortar(codigo));
	std::replace(c.begin(), c.end(), '_', '-');
	if (c.empty()) {
		return {};
	}
	const auto& ix = indices();
	if (auto it = ix.alias.find(c); it != ix.alias.end()) {
		return it->second;
	}
	if (auto it = ix.por_codigo.find(c); it != ix.por_codigo.end()) {
		return it->second->codigo;
	}
	// "en-US" -> "en", "spa_Latn" -> "es".
	const auto guion = c.find('-');
	if (guion != std::string::npos) {
		std::string base = c.substr(0, guion);
		if (auto it = ix.alias.find(base); it != ix.alias.end()) {
			return it->second;
		}
		if (auto it = ix.por_codigo.find(base); it != ix.por_codigo.end()) {
			return it->second->codigo;
		}
	}
	return {};
}

std::string idioma_base(std::string_view codigo) {
	const auto g = codigo.find('-');
	return std::string(g == std::string_view::npos ? codigo : codigo.substr(0, g));
}

const InfoIdioma* buscar_idioma(std::string_view codigo) {
	const auto& ix = indices();
	auto it = ix.por_codigo.find(minusculas_ascii(std::string(codigo)));
	return it == ix.por_codigo.end() ? nullptr : it->second;
}

std::string nombre_idioma(std::string_view codigo) {
	const InfoIdioma* i = buscar_idioma(codigo);
	return i ? i->nombre_es : std::string(codigo);
}

bool es_idioma_concreto(std::string_view codigo) {
	return !normalizar_idioma(codigo).empty();
}

std::string normalizar_idioma_o_todos(const std::string& codigo) {
	return codigo == "*" ? codigo : normalizar_idioma(codigo);
}

bool coincide_idioma(const std::string& modelo, const std::string& pedido) {
	return modelo == pedido || idioma_base(modelo) == idioma_base(pedido);
}

} // namespace xt
