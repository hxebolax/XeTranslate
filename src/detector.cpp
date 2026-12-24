// detector.cpp - Implementación de la detección de idioma.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "detector.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <functional>
#include <map>
#include <set>
#include <sstream>
#include <unordered_map>
#include <unordered_set>

#include "detector_eld.h"
#include "fasttext.h"
#include "idiomas.h"

namespace xt {

nlohmann::json ResultadoDeteccion::a_json() const {
	nlohmann::json j;
	j["schema"] = 1;
	j["lang"] = idioma;
	j["confidence"] = std::round(confianza * 1000.0) / 1000.0;
	j["reason"] = motivo;
	j["script"] = escritura;
	j["alternatives"] = nlohmann::json::array();
	for (const auto& [l, p] : alternativas) {
		j["alternatives"].push_back({{"lang", l}, {"p", std::round(p * 1000.0) / 1000.0}});
	}
	return j;
}

OpcionesDeteccion OpcionesDeteccion::desde_json(const std::string& texto) {
	OpcionesDeteccion o;
	if (texto.empty()) {
		return o;
	}
	auto j = nlohmann::json::parse(texto, nullptr, false);
	if (!j.is_object()) {
		throw Error(XT_E_INVALID_ARG, "Opciones de detección no válidas (se esperaba un objeto JSON).");
	}
	o.pista = normalizar_idioma(j.value("hint", ""));
	if (j.contains("candidates") && j["candidates"].is_array()) {
		for (const auto& c : j["candidates"]) {
			if (c.is_string()) {
				const std::string n = normalizar_idioma(c.get<std::string>());
				if (!n.empty()) {
					o.candidatos.push_back(n);
				}
			}
		}
	}
	o.min_letras = j.value("min_letters", o.min_letras);
	o.umbral = j.value("threshold", o.umbral);
	return o;
}

namespace {

const char* escritura_de(char32_t c) {
	if (c < 0x250 || (c >= 0x1E00 && c <= 0x1EFF)) {
		return "Latn";
	}
	if (c >= 0x370 && c <= 0x3FF) return "Grek";
	if (c >= 0x1F00 && c <= 0x1FFF) return "Grek";
	if (c >= 0x400 && c <= 0x52F) return "Cyrl";
	if (c >= 0x530 && c <= 0x58F) return "Armn";
	if (c >= 0x590 && c <= 0x5FF) return "Hebr";
	if ((c >= 0x600 && c <= 0x6FF) || (c >= 0x750 && c <= 0x77F) || (c >= 0xFB50 && c <= 0xFEFF)) return "Arab";
	if (c >= 0x900 && c <= 0x97F) return "Deva";
	if (c >= 0x980 && c <= 0x9FF) return "Beng";
	if (c >= 0xA00 && c <= 0xA7F) return "Guru";
	if (c >= 0xA80 && c <= 0xAFF) return "Gujr";
	if (c >= 0xB00 && c <= 0xB7F) return "Orya";
	if (c >= 0xB80 && c <= 0xBFF) return "Taml";
	if (c >= 0xC00 && c <= 0xC7F) return "Telu";
	if (c >= 0xC80 && c <= 0xCFF) return "Knda";
	if (c >= 0xD00 && c <= 0xD7F) return "Mlym";
	if (c >= 0xD80 && c <= 0xDFF) return "Sinh";
	if (c >= 0xE00 && c <= 0xE7F) return "Thai";
	if (c >= 0xE80 && c <= 0xEFF) return "Laoo";
	if (c >= 0xF00 && c <= 0xFFF) return "Tibt";
	if (c >= 0x1000 && c <= 0x109F) return "Mymr";
	if (c >= 0x10A0 && c <= 0x10FF) return "Geor";
	if (c >= 0x1100 && c <= 0x11FF) return "Hang";
	if (c >= 0x1200 && c <= 0x139F) return "Ethi";
	if (c >= 0x1780 && c <= 0x17FF) return "Khmr";
	if (c >= 0x3040 && c <= 0x30FF) return "Kana";
	if (c >= 0x31F0 && c <= 0x31FF) return "Kana";
	if ((c >= 0x3400 && c <= 0x4DBF) || (c >= 0x4E00 && c <= 0x9FFF) || (c >= 0x20000 && c <= 0x2FA1F)) return "Hani";
	if ((c >= 0xAC00 && c <= 0xD7AF) || (c >= 0x3130 && c <= 0x318F)) return "Hang";
	return "Zyyy";
}

/// Idioma deducible directamente de una escritura exclusiva.
const char* idioma_por_escritura(const std::string& e) {
	static const std::map<std::string, const char*> m = {
		{"Grek", "el"}, {"Armn", "hy"}, {"Hebr", "he"}, {"Beng", "bn"}, {"Guru", "pa"}, {"Gujr", "gu"},
		{"Orya", "or"}, {"Taml", "ta"}, {"Telu", "te"}, {"Knda", "kn"}, {"Mlym", "ml"}, {"Sinh", "si"},
		{"Thai", "th"}, {"Laoo", "lo"}, {"Tibt", "bo"}, {"Mymr", "my"}, {"Geor", "ka"}, {"Hang", "ko"},
		{"Ethi", "am"}, {"Khmr", "km"}, {"Kana", "ja"},
	};
	auto it = m.find(e);
	return it == m.end() ? nullptr : it->second;
}

/// Idioma por defecto de escrituras compartidas cuando no hay más información.
const char* idioma_por_defecto(const std::string& e) {
	if (e == "Cyrl") return "ru";
	if (e == "Arab") return "ar";
	if (e == "Deva") return "hi";
	if (e == "Hani") return "zh";
	return nullptr;
}

/// Palabras muy frecuentes por idioma (detector integrado, sin descargas).
const std::vector<std::pair<const char*, const char*>>& listas_palabras() {
	static const std::vector<std::pair<const char*, const char*>> v = {
		{"en", "the of and to in is you that it for was on are with as be at this have from or by not but what all were when we there can an your which their if do will each about how up out them then she many some so these would other into has more her two like him see time could no make than first been its who now people my made over did down only way find use may water long little very after words called just where most know get through back much go good new write our me man too any day same right look think also around another came come work three must because does part even place well such here take why help put different away again off went old number great tell men say small every found still between name should home big give air line set own under read last never us left end along while might next sound below saw something thought both few those always show large often together asked house world going want school important until form food keep children feet land side without boy once animal life enough took four head above kind began almost live page got earth need far hand high year mother light country father let night picture being study second soon story since white ever paper hard near sentence better best across during today however sure knew it's try told young sun thing whole hear example heard several change answer room sea against top turned learn point city play toward five himself usually money seen didn't car morning i'm body upon family later turn move face door cut done group true leave color red friends please open close file save settings download downloads downloading downloaded complete completed update updates updating error errors warning cancel ok yes button menu edit view tools options help about exit quit delete copy paste undo redo search replace print select enable disable enabled disabled loading wait failed success successfully connected disconnected network battery volume mute play pause stop previous forward start finish install uninstall installed version user password login logout sign account profile message messages send receive inbox folder document documents desktop window tab link image files saved checked unchecked selected item items level dialog unknown available size type modified yesterday minutes seconds hours remaining press click more less hide preferences notifications notification loaded unable cannot could found missing invalid required optional default custom advanced general privacy security display keyboard mouse"},
		{"es", "de la que el en y a los se del las un por con no una su para es al lo como más pero sus le ya o este sí porque esta entre cuando muy sin sobre también me hasta hay donde quien desde todo nos durante todos uno les ni contra otros ese eso ante ellos e esto mí antes algunos qué unos yo otro otras otra él tanto esa estos mucho quienes nada muchos cual poco ella estar estas algunas algo nosotros mi mis tú te ti tu tus ellas nosotras vosotros vosotras os mío mía míos mías tuyo tuya tuyos tuyas suyo suya suyos suyas nuestro nuestra nuestros nuestras vuestro vuestra vuestros vuestras esos esas estoy estás está estamos estáis están esté estés estemos estéis estén estaré estarás estará fue era son ser hacer puede archivo guardar abrir cerrar ventana configuración ayuda aceptar cancelar guardado descarga descargar descargando completa completado completada actualizar actualización advertencia botón menú editar herramientas opciones salir nuevo nueva eliminar borrar copiar pegar cortar deshacer rehacer buscar reemplazar imprimir seleccionar ninguno activar desactivar activado desactivado cargando espere favor falló éxito correctamente conectado desconectado batería volumen silencio reproducir pausa detener siguiente anterior atrás adelante inicio terminar instalar desinstalar instalado versión usuario contraseña iniciar sesión cuenta perfil mensaje mensajes enviar recibir bandeja carpeta documento documentos escritorio pestaña página enlace imagen archivos marcado seleccionado lista elemento nivel diálogo desconocido libre disponible tamaño nombre tipo fecha modificado hoy ayer minutos segundos horas restante pulse haga clic aquí menos mostrar ocultar sonido preferencias notificaciones no se puede encontrado"},
		{"fr", "le de un être et à il avoir ne je son que se qui ce dans en du elle au pour pas que vous par sur faire plus dire me on mon lui nous comme mais pouvoir avec tout y aller voir en bien où sans tu ou leur homme si deux mari moi vouloir te femme venir quand grand celui notre devoir là jour prendre même votre tout rien petit encore aussi quelque dont tout mer trouver donner temps ça peu même falloir sous parler alors main chose ton mettre vie savoir yeux passer autre après regarder toujours puis jamais cela aimer non heure croire cent monde donc enfant fois seul autre entre vers chez demander jeune jusque très moment rester répondre tout tête père fille mille premier car entendre ni bon trois cœur an quatre la les des est une fermer fenêtre fichier enregistrer ouvrir paramètres"},
		{"de", "der die und in den von zu das mit sich des auf für ist im dem nicht ein eine als auch es an werden aus er hat dass sie nach wird bei einer um am sind noch wie einem über einen so zum war haben nur oder aber vor zur bis mehr durch man sein wurde sei hatte kann gegen vom können schon wenn habe seine ihre dann unter wir soll ich eines jahr zwei jahren diese dieser wieder keine seiner worden will zwischen immer was sagte gibt alle diesem seit muss doch jetzt waren drei neue damit bereits da ihr seinen müssen ab ihrer ihren datei speichern öffnen schließen fenster einstellungen"},
		{"it", "di e il la che è per un in non una a sono del le si da mi con i ho ma come ti lo cosa se io della al questo gli dei nel anche ci più lei hai tu ha mio sei suo sua bene alla me dove essere fatto quando cui suoi tutto ne niente chi stato loro sì molto lui noi delle questa nella ancora fa tutti era può poi o però così fare vuole qui anni detto voglio sempre prima solo cosa siamo vi tuo mai casa file salva apri chiudi finestra impostazioni"},
		{"pt", "de a o que e do da em um para é com não uma os no se na por mais as dos como mas foi ao ele das tem à seu sua ou ser quando muito há nos já está eu também só pelo pela até isso ela entre era depois sem mesmo aos ter seus quem nas me esse eles estão você tinha foram essa num nem suas meu às minha têm numa pelos elas havia seja qual será nós tenho lhe deles essas esses pelas este fosse dele tu te vocês vos lhes meus minhas teu tua teus tuas nosso nossa nossos nossas arquivo salvar abrir fechar janela configurações"},
		{"nl", "de en van ik te dat die in een hij het niet zijn is was op aan met als voor had er maar om hem dan zou of wat mijn men dit zo door over ze zich bij ook tot je mij uit der daar haar naar heb hoe heeft hebben deze u want nog zal me zij nu ge geen omdat iets worden toch al waren veel meer doen toen moet ben zonder kan hun dus alles onder ja eens hier wie werd altijd doch wordt wezen kunnen ons zelf tegen na reeds wil kon niets uw iemand geweest andere bestand opslaan openen sluiten venster instellingen"},
		{"ca", "de la i el que a en un per les els del amb no és una al es més com però dels va són fer seu també hi ha ho ja sense aquest ser tot quan tenir molt jo nosaltres vosaltres ells elles aquesta això perquè on sí mai res fitxer desa obre tanca finestra configuració"},
		{"ro", "și în de la a o că un pe cu nu se este din care mai ce sa fi lui pentru ca dar sau au fost el ea ei ele acest această sunt dacă am ai mult când unde fișier salvează deschide închide fereastră setări"},
		{"pl", "i w nie na się z do że to jest jak co o a po ale tak jego od za czy już ich być przez tylko dla jej jeszcze mnie może są był było by gdy kiedy bardzo także plik zapisz otwórz zamknij okno ustawienia"},
		{"sv", "och i att det som en på är av för med till den har de inte om ett han men var jag sig från vi så kan man när år säga hon under också efter eller nu sin där vid mot ska skulle kommer ut får finns vara hade alla andra mycket fil spara öppna stäng fönster inställningar"},
		{"da", "og i at det en den til er som på de med han af for ikke der var mig sig men et har om vi min havde ham hun nu over da fra du ud sin dem os op man hans hvor eller hvad skal selv her alle vil blev kunne ind når være dog noget ville jo deres efter ned skulle denne end dette mit også fil gem åbn luk vindue indstillinger"},
		{"nb", "og i det på som er en til å han av for med at var de ikke den har jeg om et men så seg hun hadde fra vi du kan da ble ut skal når etter eller over hva ham hans dem dette nå også fil lagre åpne lukk vindu innstillinger"},
		{"fi", "ja on ei se että hän oli ole olla en mitä niin kun tai mutta jos kuin mikä minä sinä me te he tämä nyt vain sitten kanssa myös ovat olen olet hänen tiedosto tallenna avaa sulje ikkuna asetukset"},
		{"cs", "a se na je že v to s z do o jako ale by jsem jsou být tak ve pro jeho za jak už k mi když od které který byl jen co tam soubor uložit otevřít zavřít okno nastavení"},
		{"tr", "ve bir bu da de için ile çok ne o ama gibi daha var ben sen biz siz onlar mi mı değil kadar sonra olarak olan en her şey dosya kaydet aç kapat pencere ayarlar"},
		{"id", "yang dan di itu dengan untuk tidak ini dari dalam akan pada juga saya ke karena tersebut bisa ada mereka lebih kami anda apa sudah atau berkas simpan buka tutup jendela pengaturan"},
		{"eu", "eta da ez du bat ere zen dira baina hau hori bere nire zure gu zuek haiek dut duzu dugu baita fitxategia gorde ireki itxi leihoa ezarpenak"},
		{"gl", "de e o a que en un do da non se os as para unha con por máis mais pero xa como ao seu súa tamén cando moi sen sobre ata hai onde quen arquivo gardar abrir pechar xanela configuración"},
	};
	return v;
}

struct ListasPalabras {
	std::unordered_map<std::string, std::vector<std::string>> por_palabra;
	ListasPalabras() {
		for (const auto& [idioma, lista] : listas_palabras()) {
			std::istringstream in(lista);
			std::string w;
			while (in >> w) {
				auto& v = por_palabra[w];
				if (std::find(v.begin(), v.end(), idioma) == v.end()) {
					v.push_back(idioma);
				}
			}
		}
	}
};

const ListasPalabras& palabras() {
	static const ListasPalabras l;
	return l;
}

/// Caracteres distintivos: suman evidencia a ciertos idiomas.
void sumar_caracteres(char32_t c, std::map<std::string, double>& p) {
	switch (c) {
		case U'ñ': p["es"] += 2.0; p["gl"] += 0.6; p["eu"] += 0.4; break;
		case U'¿': case U'¡': p["es"] += 3.0; break;
		case U'ç': p["fr"] += 0.8; p["pt"] += 0.8; p["ca"] += 0.8; p["tr"] += 0.5; break;
		case U'ã': case U'õ': p["pt"] += 2.0; break;
		case U'ß': p["de"] += 2.5; break;
		case U'ä': p["de"] += 0.7; p["fi"] += 0.8; p["sv"] += 0.7; break;
		case U'ö': p["de"] += 0.6; p["fi"] += 0.7; p["sv"] += 0.6; p["tr"] += 0.6; break;
		case U'ü': p["de"] += 0.7; p["tr"] += 0.6; break;
		case U'ø': case U'æ': p["da"] += 1.2; p["nb"] += 1.2; break;
		case U'å': p["sv"] += 0.8; p["da"] += 0.6; p["nb"] += 0.6; break;
		case U'è': p["fr"] += 0.5; p["it"] += 0.5; p["ca"] += 0.5; break;
		case U'ê': case U'â': case U'î': case U'û': case U'ô': p["fr"] += 0.8; break;
		case U'œ': p["fr"] += 2.0; break;
		case U'ł': case U'ż': case U'ś': case U'ź': case U'ć': case U'ń': case U'ą': case U'ę': p["pl"] += 2.0; break;
		case U'ř': case U'ě': case U'ů': p["cs"] += 2.0; break;
		case U'ș': case U'ț': case U'ă': p["ro"] += 2.0; break;
		case U'ğ': case U'ş': case U'ı': p["tr"] += 2.0; break;
		case U'ŀ': p["ca"] += 3.0; break;
		default: break;
	}
}

/// Suma los puntos de cada idioma por palabras frecuentes y caracteres distintivos; devuelve cuántas palabras hay.
size_t contar_palabras(std::string_view texto, std::map<std::string, double>& puntos) {
	std::string palabra;
	size_t n_palabras = 0;
	auto cerrar = [&] {
		if (palabra.empty()) {
			return;
		}
		++n_palabras;
		auto it = palabras().por_palabra.find(minusculas(palabra));
		if (it != palabras().por_palabra.end()) {
			const double peso = 1.0 / static_cast<double>(it->second.size());
			for (const auto& l : it->second) {
				puntos[l] += peso;
			}
		}
		palabra.clear();
	};
	size_t i = 0;
	while (i < texto.size()) {
		const size_t ini = i;
		const char32_t c = leer_cp(texto, i);
		sumar_caracteres(es_mayuscula(c) ? a_u32(minusculas(texto.substr(ini, i - ini)))[0] : c, puntos);
		if (es_letra(c) || c == '\'') {
			palabra.append(texto.substr(ini, i - ini));
		} else {
			cerrar();
		}
	}
	cerrar();
	return n_palabras;
}

/// Detector integrado de palabras frecuentes y caracteres distintivos (escritura latina).
bool puntuar_palabras(std::string_view texto, const std::function<bool(const std::string&)>& permitido,
	ResultadoDeteccion& r) {
	std::map<std::string, double> puntos;
	const size_t n_palabras = contar_palabras(texto, puntos);
	std::vector<std::pair<std::string, double>> orden;
	double total = 0.0;
	for (const auto& [l, p] : puntos) {
		if (permitido(l) && p > 0) {
			orden.emplace_back(l, p);
			total += p;
		}
	}
	std::sort(orden.begin(), orden.end(), [](const auto& a, const auto& b) { return a.second > b.second; });
	if (!orden.empty()) {
		const double margen = orden.size() > 1 ? (orden[0].second - orden[1].second) / orden[0].second : 1.0;
		// Cobertura: proporción de palabras reconocidas; textos de una palabra dan poca confianza.
		const double cobertura = std::min(1.0, orden[0].second / std::max<double>(1.0, static_cast<double>(n_palabras) * 0.5));
		const double fuerza = std::min(1.0, total / 3.0);
		r.idioma = orden[0].first;
		r.confianza = std::clamp(0.25 + 0.45 * margen * cobertura + 0.3 * fuerza * margen, 0.0, 0.95);
		r.motivo = "palabras";
		for (size_t k = 1; k < orden.size() && k < 5; ++k) {
			r.alternativas.emplace_back(orden[k].first, std::min(0.9, orden[k].second / total));
		}
		return true;
	}
	return false;
}

/// Abre un modelo fastText comprobando su cabecera (lanza si no es válido).
std::unique_ptr<fasttext::FastText> abrir_fasttext(const fs::path& p) {
	std::ifstream f(p, std::ios::binary);
	if (!f) {
		throw std::runtime_error("no se puede abrir el archivo");
	}
	// Cabecera de fastText: número mágico y versión (lo que comprueba checkModel()).
	int32_t magico = 0;
	int32_t version = 0;
	f.read(reinterpret_cast<char*>(&magico), 4);
	f.read(reinterpret_cast<char*>(&version), 4);
	if (!f || magico != 793712314 || version > 12) {
		throw std::runtime_error("no es un modelo fastText válido");
	}
	auto ft = std::make_unique<fasttext::FastText>();
	ft->loadModel(f);
	return ft;
}

/// Detector preciso: combina las puntuaciones de ELD (60 idiomas, muy bueno con palabras sueltas y textos
/// cortos) con las de fastText (176 idiomas). Los pesos se ajustaron con textos de la interfaz de NVDA en 60
/// idiomas, frases, pares de palabras y palabras sueltas, y se comprobaron con textos distintos (docs/Rendimiento.md).
class Combinado {
public:
	Combinado(const fs::path& base, const fs::path& ftz) : eld_(base), ft_(abrir_fasttext(ftz)) {
		std::map<std::string, int> pos_eld;
		for (size_t i = 0; i < eld_.idiomas().size(); ++i) {
			// El kurdo de ELD es el escrito en árabe (sorani); fastText distingue los dos.
			const std::string& c = eld_.idiomas()[i];
			pos_eld[c == "ku" ? "ckb" : c] = static_cast<int>(i);
		}
		// ELD no separa el indonesio del malayo: comparten puntuación y decide fastText.
		pos_eld.emplace("id", pos_eld.count("ms") ? pos_eld["ms"] : -1);
		auto clase = [&](const std::string& codigo) {
			const std::string g = grupo(codigo);
			const auto [it, nueva] = indice_.emplace(g, clases_.size());
			if (nueva) {
				const auto e = pos_eld.find(g);
				clases_.push_back({g, e == pos_eld.end() ? -1 : e->second, frecuencia(g, e != pos_eld.end()), {g}});
			}
			auto& m = clases_[it->second].miembros;
			if (m.size() < kMaxMiembros && std::find(m.begin(), m.end(), codigo) == m.end()) {
				m.push_back(codigo);
			}
			return it->second;
		};
		for (const auto& [codigo, i] : pos_eld) {
			clase(codigo);
		}
		clase("nb");  // fastText lo llama «no»; así también vale como candidato
		for (int32_t i = 0; i < ft_->getDictionary()->nlabels(); ++i) {
			const std::string etiqueta = ft_->getDictionary()->getLabel(i);
			const std::string codigo = normalizar_idioma(empieza_por(etiqueta, "__label__") ? etiqueta.substr(9) : etiqueta);
			Etiqueta x;
			if (!codigo.empty()) {
				x.clase = static_cast<int>(clase(codigo));
				const auto& m = clases_[x.clase].miembros;
				x.miembro = static_cast<int>(std::find(m.begin(), m.end(), codigo) - m.begin());
			}
			etiquetas_.push_back(x);
		}
	}

	bool detectar(std::string_view texto, size_t letras, const std::function<bool(const std::string&)>& permitido,
		bool hay_candidatos, ResultadoDeteccion& r) const {
		DetectorEld::Puntos crudos;
		if (!eld_.puntuar(texto, crudos)) {
			return false;
		}
		// Como en el ajuste, solo cuentan las 20 mejores puntuaciones de ELD.
		DetectorEld::Puntos orden = crudos;
		std::nth_element(orden.begin(), orden.begin() + 20, orden.end(), std::greater<float>());
		const float corte = orden[20];
		float mejor = 0.0f;
		for (auto& v : crudos) {
			v = v > corte ? std::min(v, 13.8f) : 0.0f;
			mejor = std::max(mejor, v);
		}

		std::vector<double> prob(clases_.size(), 0.0);
		std::vector<std::array<float, kMaxMiembros>> por_miembro(clases_.size(), std::array<float, kMaxMiembros>{});
		std::string linea(texto);
		std::replace(linea.begin(), linea.end(), '\n', ' ');
		std::istringstream in(linea + "\n");
		std::vector<int32_t> palabras_ft;
		std::vector<int32_t> etiquetas_ft;
		ft_->getDictionary()->getLine(in, palabras_ft, etiquetas_ft);
		if (!palabras_ft.empty()) {
			fasttext::Predictions pred;
			ft_->predict(static_cast<int32_t>(etiquetas_.size()), palabras_ft, pred, 1e-4f);
			for (const auto& [log_p, i] : pred) {
				const Etiqueta& x = etiquetas_[i];
				if (x.clase >= 0) {
					const float p = std::exp(log_p);
					prob[x.clase] += p;
					por_miembro[x.clase][x.miembro] += p;
				}
			}
		}

		// El peso de cada detector depende de la longitud: cuanto más corto el texto, más manda ELD.
		struct Pesos { double a0, a1, a2, b0, b1, b2, g, t, s0, s1; };
		static constexpr Pesos kLatina{1.365, -0.010, -1.198, -0.823, 0.707, -0.139, 0.193, -0.027, 0.488, 2.015};
		static constexpr Pesos kCirilica{2.538, 0.754, -0.295, -0.158, 0.712, 0.016, 0.662, 0.654, -0.753, 1.535};
		static constexpr Pesos kOtras{0.533, -0.348, 0.643, -0.028, 0.433, 0.317, 0.808, -0.356, 0.596, 0.656};
		const Pesos& w = r.escritura == "Latn" ? kLatina : r.escritura == "Cyrl" ? kCirilica : kOtras;
		const double x = std::clamp(std::log(static_cast<double>(std::max<size_t>(1, letras)) / 12.0), -1.6, 3.0);
		const double pa = std::exp(w.a0 + w.a1 * x + 0.3 * w.a2 * x * x);
		const double pb = std::exp(w.b0 + w.b1 * x + 0.3 * w.b2 * x * x);
		std::vector<double> z(clases_.size());
		for (size_t i = 0; i < clases_.size(); ++i) {
			const Clase& c = clases_[i];
			const double e = c.eld >= 0 ? crudos[c.eld] : w.g * mejor + w.t;
			// En textos largos el gallego necesita menos ayuda, o se quedaría con los portugueses.
			z[i] = pa * e + pb * std::log(prob[i] + 1e-5) + c.frecuencia + (c.eld >= 0 ? 0.0 : w.s0 + w.s1 * x - (c.grupo == "gl" ? 1.5 * std::max(0.0, x) : 0.0));
		}
		// Las palabras frecuentes (también las de menús y botones) deciden los textos muy cortos.
		if (r.escritura == "Latn" && letras <= 60) {
			std::map<std::string, double> puntos;
			const double n = static_cast<double>(std::max<size_t>(1, contar_palabras(texto, puntos)));
			for (const auto& [codigo, p] : puntos) {
				const auto it = indice_.find(grupo(codigo));
				if (it != indice_.end()) {
					z[it->second] += std::min(1.0, p / n);
				}
			}
		}
		const double maximo = *std::max_element(z.begin(), z.end());
		double suma = 0.0;
		for (auto& v : z) {
			v = std::exp(v - maximo);
			suma += v;
		}

		std::vector<std::pair<std::string, double>> res;
		double total = 0.0;
		for (size_t i = 0; i < clases_.size(); ++i) {
			// De cada grupo (bosnio y croata, los noruegos...) se da el miembro que ve claro fastText.
			std::string codigo;
			double p_miembro = -1.0;
			const auto& miembros = clases_[i].miembros;
			for (size_t k = 0; k < miembros.size(); ++k) {
				const double p = por_miembro[i][k] * (k == 0 ? 1.5 : 1.0);
				if (p > p_miembro && permitido(miembros[k])) {
					codigo = miembros[k];
					p_miembro = p;
				}
			}
			if (!codigo.empty()) {
				res.emplace_back(codigo, z[i] / suma);
				total += z[i] / suma;
			}
		}
		if (res.empty() || total <= 0.0) {
			return false;
		}
		const size_t n = std::min<size_t>(5, res.size());
		std::partial_sort(res.begin(), res.begin() + n, res.end(), [](const auto& a, const auto& b) { return a.second > b.second; });
		res.resize(n);
		if (hay_candidatos) {
			for (auto& [c, p] : res) {
				p = p / total * std::min(1.0, total + 0.35);
			}
		}
		r.idioma = res.front().first;
		r.confianza = res.front().second;
		r.alternativas.assign(res.begin() + 1, res.end());
		r.motivo = "eld";
		return true;
	}

private:
	struct Clase {
		std::string grupo;
		int eld;            // posición en ELD, o -1 si no conoce el idioma
		double frecuencia;  // ventaja de partida, para desempatar
		std::vector<std::string> miembros;
	};

	struct Etiqueta {
		int clase = -1;
		int miembro = 0;
	};
	static constexpr size_t kMaxMiembros = 4;  // el grupo mayor tiene tres (no, nb, nn)

	static std::string grupo(const std::string& c) {
		static const std::map<std::string, std::string> g = {{"nb", "no"}, {"nn", "no"}, {"bs", "hr"}, {"arz", "ar"},
			{"fil", "tl"}, {"zh-Hant", "zh"}};
		const auto it = g.find(c);
		return it == g.end() ? c : it->second;
	}
	static double frecuencia(const std::string& c, bool en_eld) {
		static const std::map<std::string, double> f = {{"en", 0.8}, {"es", 0.4}, {"fr", 0.3}, {"de", 0.3}, {"it", 0.2},
			{"pt", 0.3}, {"ru", 0.3}, {"zh", 0.3}, {"ja", 0.2}};
		const auto it = f.find(c);
		if (it != f.end()) {
			return it->second;
		}
		// Los que ELD no conoce tienden a perder con sus parientes, sobre todo el gallego con el español y el portugués.
		return en_eld ? 0.0 : c == "gl" ? 2.0 : 0.5;
	}

	DetectorEld eld_;
	std::unique_ptr<fasttext::FastText> ft_;
	std::vector<Clase> clases_;
	std::map<std::string, size_t> indice_;
	std::vector<Etiqueta> etiquetas_;  // por número de etiqueta de fastText
};

} // namespace

std::string escritura_dominante(std::string_view texto, size_t* letras) {
	std::map<std::string, size_t> cuenta;
	size_t n = 0;
	size_t i = 0;
	bool kana = false;
	while (i < texto.size()) {
		const char32_t c = leer_cp(texto, i);
		if (!es_letra(c)) {
			continue;
		}
		const std::string e = escritura_de(c);
		if (e == "Zyyy") {
			continue;
		}
		kana = kana || e == "Kana";
		cuenta[e]++;
		++n;
	}
	if (letras) {
		*letras = n;
	}
	if (cuenta.empty()) {
		return "";
	}
	// El japonés mezcla kanji y kana: cualquier kana con escritura han dominante es japonés.
	if (kana && cuenta.count("Hani")) {
		return "Kana";
	}
	return std::max_element(cuenta.begin(), cuenta.end(), [](const auto& a, const auto& b) { return a.second < b.second; })->first;
}

struct Detector::Impl {
	std::unique_ptr<fasttext::FastText> ft;
	std::unique_ptr<Combinado> eld;
};

Detector::Detector() : impl_(std::make_unique<Impl>()) {}
Detector::~Detector() = default;

bool Detector::cargar_fasttext(const fs::path& p, std::string* error) {
	try {
		auto ft = abrir_fasttext(p);
		std::lock_guard<std::mutex> l(m_);
		impl_->ft = std::move(ft);
		return true;
	} catch (const std::exception& e) {
		if (error) {
			*error = e.what();
		}
		return false;
	}
}

void Detector::descargar_fasttext() {
	std::lock_guard<std::mutex> l(m_);
	impl_->ft.reset();
}

bool Detector::fasttext_disponible() const {
	std::lock_guard<std::mutex> l(m_);
	return impl_->ft != nullptr;
}

bool Detector::cargar_eld(const fs::path& base, const fs::path& fasttext, std::string* error) {
	try {
		auto eld = std::make_unique<Combinado>(base, fasttext);
		std::lock_guard<std::mutex> l(m_);
		impl_->eld = std::move(eld);
		return true;
	} catch (const std::exception& e) {
		if (error) {
			*error = e.what();
		}
		return false;
	}
}

void Detector::descargar_eld() {
	std::lock_guard<std::mutex> l(m_);
	impl_->eld.reset();
}

bool Detector::eld_disponible() const {
	std::lock_guard<std::mutex> l(m_);
	return impl_->eld != nullptr;
}

ResultadoDeteccion Detector::detectar(std::string_view texto, const OpcionesDeteccion& op) const {
	ResultadoDeteccion r;
	size_t letras = 0;
	r.escritura = escritura_dominante(texto, &letras);
	auto permitido = [&](const std::string& l) {
		if (op.candidatos.empty()) {
			return true;
		}
		for (const auto& c : op.candidatos) {
			if (c == l || idioma_base(c) == idioma_base(l)) {
				return true;
			}
		}
		return false;
	};
	auto con_pista = [&](ResultadoDeteccion& res) {
		if (!op.pista.empty() && res.confianza < op.umbral) {
			// La pista solo se acepta si es coherente con la escritura del texto.
			const InfoIdioma* info = buscar_idioma(op.pista);
			const bool coherente = !info || r.escritura.empty() || std::string(info->escritura) == r.escritura ||
				(r.escritura == "Hani" && op.pista.rfind("zh", 0) == 0) || (r.escritura == "Kana" && op.pista == "ja");
			if (coherente) {
				if (!res.idioma.empty() && res.idioma != op.pista) {
					res.alternativas.insert(res.alternativas.begin(), {res.idioma, res.confianza});
				}
				res.idioma = op.pista;
				res.confianza = std::max(res.confianza, op.umbral);
				res.motivo = "pista";
			}
		}
	};
	if (letras < op.min_letras) {
		r.motivo = "sin_letras";
		con_pista(r);
		if (r.motivo != "pista") {
			r.idioma.clear();
		}
		return r;
	}

	// 1. Escritura exclusiva.
	if (const char* l = idioma_por_escritura(r.escritura)) {
		r.idioma = l;
		r.confianza = 0.97;
		r.motivo = "escritura";
		if (r.escritura == "Hebr" && !permitido("he") && permitido("yi")) {
			r.idioma = "yi";
		}
		return r;
	}

	// 2. Detector preciso (ELD + fastText) o fastText solo.
	{
		std::lock_guard<std::mutex> l(m_);
		if (impl_->eld && impl_->eld->detectar(texto, letras, permitido, !op.candidatos.empty(), r)) {
			con_pista(r);
			return r;
		}
		if (impl_->ft) {
			std::string linea(texto);
			std::replace(linea.begin(), linea.end(), '\n', ' ');
			std::istringstream in(linea + "\n");
			std::vector<std::pair<fasttext::real, std::string>> pred;
			impl_->ft->predictLine(in, pred, 8, 0.0f);
			double total = 0.0;
			for (const auto& [p, etiqueta] : pred) {
				std::string cod = etiqueta;
				if (empieza_por(cod, "__label__")) {
					cod = cod.substr(9);
				}
				cod = normalizar_idioma(cod);
				if (cod.empty() || !permitido(cod)) {
					continue;
				}
				r.alternativas.emplace_back(cod, static_cast<double>(p));
				total += p;
			}
			if (!r.alternativas.empty()) {
				// Con candidatos, la probabilidad se renormaliza entre ellos (más estable en textos cortos).
				if (!op.candidatos.empty() && total > 0) {
					for (auto& a : r.alternativas) {
						a.second = a.second / total * std::min(1.0, total + 0.35);
					}
				}
				r.idioma = r.alternativas.front().first;
				r.confianza = r.alternativas.front().second;
				r.alternativas.erase(r.alternativas.begin());
				r.motivo = "fasttext";
				// fastText es débil con textos de interfaz muy cortos: si duda, se consulta el
				// detector de palabras y, si este tiene una opinión clara, se combinan.
				if (r.confianza < op.umbral && r.escritura == "Latn") {
					ResultadoDeteccion p;
					p.escritura = r.escritura;
					if (puntuar_palabras(texto, permitido, p) && p.confianza >= 0.55) {
						double prob_ft = p.idioma == r.idioma ? r.confianza : 0.0;
						for (const auto& a : r.alternativas) {
							if (a.first == p.idioma) {
								prob_ft = a.second;
							}
						}
						if (p.idioma != r.idioma) {
							r.alternativas.insert(r.alternativas.begin(), {r.idioma, r.confianza});
							r.alternativas.erase(std::remove_if(r.alternativas.begin() + 1, r.alternativas.end(),
								[&](const auto& a) { return a.first == p.idioma; }), r.alternativas.end());
						}
						r.idioma = p.idioma;
						r.confianza = std::min(0.95, std::max(prob_ft, 0.0) * 0.5 + p.confianza * 0.6);
						r.motivo = "fasttext+palabras";
					}
				}
				if (r.alternativas.size() > 4) {
					r.alternativas.resize(4);
				}
				con_pista(r);
				return r;
			}
		}
	}

	// 3. Detector integrado.
	if (r.escritura == "Latn") {
		if (puntuar_palabras(texto, permitido, r)) {
			con_pista(r);
			if (r.confianza < 0.2) {
				r.motivo = "indeterminado";
			}
			return r;
		}
	} else if (const char* l = idioma_por_defecto(r.escritura)) {
		r.idioma = l;
		r.confianza = 0.6;
		r.motivo = "escritura";
		con_pista(r);
		return r;
	}
	r.motivo = "indeterminado";
	con_pista(r);
	return r;
}

} // namespace xt
