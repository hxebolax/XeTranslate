// instancia.h - Estado de una instancia de XeTranslate (lo que representa un xt_handle).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#pragma once

#include <atomic>
#include <condition_variable>
#include <deque>
#include <list>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <shared_mutex>
#include <string>
#include <tuple>
#include <thread>
#include <unordered_map>
#include <vector>

#include <nlohmann/json.hpp>

#include "catalogo.h"
#include "detector.h"
#include "motor.h"
#include "tareas.h"
#include "util.h"

namespace xt {

/// Configuración de la instancia (claves JSON en inglés, documentadas en docs/API.md).
struct Config {
	bool red = true;                         // network_enabled
	size_t trabajadores = 2;                 // workers: hilos de trabajos de traducción
	size_t hilos_inter = 1;                  // inter_threads: réplicas del modelo
	size_t hilos_intra = 1;                  // intra_threads
	size_t hilos_frases = 0;                 // sentence_threads: frases de un texto a la vez (motor Marian; 0 = según el equipo)
	size_t max_modelos = 2;                  // max_loaded_models
	size_t haz = 1;                          // beam_size
	size_t max_longitud = 256;               // max_decoding_length
	size_t cache_entradas = 4000;            // cache_entries (0 = sin caché)
	bool pivote = true;                      // pivot_enabled
	std::string idioma_pivote = "en";        // pivot_language
	std::vector<std::string> familias = {"firefox", "softcatala", "opusmt", "argos", "hplt", "nllb", "small100", "m2m100"};  // family_preference
	std::map<std::string, std::string> preferidos;            // preferred_models: "en>es" -> id
	std::set<std::string> bloqueados;                         // blocked_models
	double umbral_deteccion = 0.45;          // detect_threshold
	std::string origen_reserva;              // fallback_source: idioma si la detección falla ("" = conservar)
	size_t descargas_paralelas = 2;          // parallel_downloads
	bool mayusculas = true;                  // smart_case
	size_t max_cola = 64;                    // max_queued_jobs
	size_t min_letras_tramo = 12;            // mixed_min_letters: letras mínimas para detectar por tramo
	bool forzar_float = false;               // force_float32
	nlohmann::json a_json() const;
	void aplicar(const nlohmann::json& j);   // lanza Error(XT_E_INVALID_ARG) si hay valores no válidos
};

struct EntradaGlosario {
	std::string origen;
	std::string destino;
	std::string de;
	std::string a;
	std::string app;
	std::string modo = "exact";  // "exact" (sustituye el tramo completo) | "output" (corrige la salida)
	bool palabra_completa = true;
	bool mayusculas = false;     // distinguir mayúsculas
};

struct Ruta {
	std::vector<std::string> idiomas;    // [origen, (pivote), destino]
	std::vector<ManifiestoModelo> etapas;
	bool directa = true;
	double coste = 0;
	nlohmann::json a_json() const;
};

/// Lo que ya está traducido de un trabajo en curso: siempre el principio de cada texto, sin huecos.
struct Parcial {
	std::mutex m;
	std::vector<std::string> textos;  // los terminados y, al final, el principio del que está en curso
	size_t completos = 0;
};

/// Trabajo de traducción asíncrono.
struct Trabajo {
	int64_t id = 0;
	int64_t grupo = 0;
	int prioridad = XT_PRIO_NORMAL;
	uint32_t banderas = 0;
	std::string origen;
	std::string destino;
	std::string modelo_fijo;
	std::vector<std::string> textos;
	std::atomic<int> estado{XT_JOB_QUEUED};
	Cancelacion cancelacion{false};
	std::atomic<bool> liberado{false};
	std::string resultado;   // JSON
	Parcial parcial;         // solo con XT_TF_PARTIAL
	double t_creado = 0;
	double t_inicio = 0;
	double t_fin = 0;
	std::mutex m;
	std::condition_variable cv;
};

class CacheTraducciones {
public:
	void configurar(size_t max);
	bool buscar(const std::string& clave, std::string& valor);
	void guardar(const std::string& clave, const std::string& valor);
	void limpiar();
	/// Pares (clave, valor) del más reciente al más antiguo.
	std::vector<std::pair<std::string, std::string>> exportar();
	size_t tamano();
	uint64_t aciertos() const { return aciertos_.load(); }
	uint64_t fallos() const { return fallos_.load(); }
private:
	std::mutex m_;
	size_t max_ = 4000;
	std::list<std::pair<std::string, std::string>> lista_;
	std::unordered_map<std::string, std::list<std::pair<std::string, std::string>>::iterator> mapa_;
	std::atomic<uint64_t> aciertos_{0};
	std::atomic<uint64_t> fallos_{0};
};

class Instancia {
public:
	Instancia(const fs::path& datos, const std::string& config_json);
	~Instancia();

	// ---- general
	nlohmann::json capacidades();
	void configurar(const std::string& json);
	nlohmann::json config_json();
	nlohmann::json estadisticas();
	bool apagar();          // primera fase; true si ya está inactiva
	void esperar_apagado(); // segunda fase

	// ---- catálogo y modelos
	int64_t actualizar_catalogo(const std::string& opciones);
	nlohmann::json listar_catalogo(const std::string& filtro);
	nlohmann::json listar_idiomas();
	nlohmann::json listar_pares();
	nlohmann::json info_modelo(const std::string& id);
	nlohmann::json listar_instalados();
	nlohmann::json listar_motores();
	nlohmann::json listar_variantes(const std::string& o, const std::string& d);
	int64_t descargar(const std::vector<std::string>& ids);
	int64_t reanudar(int64_t tarea);
	int64_t instalar_archivo(const std::string& id, const fs::path& archivo);
	int64_t importar(const fs::path& archivo);
	int64_t exportar(const std::string& id, const fs::path& archivo);
	nlohmann::json eliminar(const std::vector<std::string>& ids);
	nlohmann::json verificar(const std::string& id);
	GestorTareas& tareas() { return tareas_; }

	// ---- detección
	ResultadoDeteccion detectar(std::string_view texto, const OpcionesDeteccion& op);
	nlohmann::json detectar_tramos(std::string_view texto, const OpcionesDeteccion& op);

	// ---- traducción
	Ruta resolver_ruta(const std::string& o, const std::string& d, uint32_t banderas, const std::string& modelo_fijo = "");
	void cargar_ruta(const std::string& o, const std::string& d);
	void descargar_modelo(const std::string& id);
	void fijar_preferido(const std::string& o, const std::string& d, const std::string& id);
	nlohmann::json modelo_activo(const std::string& o, const std::string& d);
	/// Traduce varios textos de forma síncrona. Devuelve el JSON de resultado.
	nlohmann::json traducir(const std::vector<std::string>& textos, const std::string& origen, const std::string& destino,
		uint32_t banderas, const Cancelacion* c, const std::string& modelo_fijo = "", bool fondo = false,
		Parcial* parcial = nullptr);
	int64_t traducir_async(std::vector<std::string> textos, const std::string& o, const std::string& d, uint32_t banderas,
		int prioridad, int64_t grupo);
	int consultar(int64_t id);
	int esperar(int64_t id, uint32_t ms);
	std::string resultado_trabajo(int64_t id);
	/// Traducción ya disponible de un trabajo creado con XT_TF_PARTIAL, aunque no haya terminado.
	std::string resultado_parcial(int64_t id);
	void cancelar(int64_t id);
	size_t cancelar_grupo(int64_t grupo);
	void liberar(int64_t id);

	// ---- glosario y caché
	void fijar_glosario(const std::string& json);
	int importar_glosario(const fs::path& archivo);
	void quitar_glosario(const std::string& o, const std::string& d, const std::string& de);
		void limpiar_cache();
		/// Guarda la caché de traducciones en un archivo JSON (escritura atómica). Devuelve las entradas guardadas.
		size_t guardar_cache(const fs::path& archivo);
		/// Carga una caché guardada (las entradas se añaden a las actuales). Devuelve las entradas cargadas.
		size_t cargar_cache(const fs::path& archivo);
		/// Descarga los modelos que no se usan desde hace más de 'segundos'. Devuelve cuántos.
		size_t descargar_inactivos(uint32_t segundos);
		/// Hasta n traducciones alternativas de un texto corto, con su puntuación.
		nlohmann::json alternativas(const std::string& texto, const std::string& origen, const std::string& destino, size_t n);

	private:
	// registro de instalados
	void escanear_instalados();
	void recuperar_tras_cierre();
	std::vector<ManifiestoModelo> instalados();
	bool instalado(const std::string& id, ManifiestoModelo* m = nullptr);
	void registrar(const ManifiestoModelo& m);
	void desregistrar(const std::string& id);
	void cargar_detector_instalado();

	// instalación
	void tarea_descarga(Tarea& t, const EntradaCatalogo& e);
	void instalar_desde(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo);
	void preparar_argos(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo, const fs::path& staging, nlohmann::json& man);
	void preparar_opusmt(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo, const fs::path& staging, nlohmann::json& man);
	void instalar_firefox(Tarea& t, const EntradaCatalogo& e);
	/// Descarga una lista de archivos [{"name","url","size","sha256"}] comprobando tamaño y SHA-256, y los deja en destino.
	void descargar_archivos(Tarea& t, const nlohmann::json& archivos, const fs::path& tmp, const fs::path& destino);
	/// Modelos multilingües CTranslate2 de Hugging Face (NLLB-200, M2M100): idiomas leídos del vocabulario.
	void instalar_multilingue(Tarea& t, const EntradaCatalogo& e);
	/// Modelos Marian de HPLT (Hugging Face): se descargan y se convierten a CTranslate2 int8.
	void instalar_softcatala(Tarea& t, const EntradaCatalogo& e);
	void instalar_hf_marian(Tarea& t, const EntradaCatalogo& e);
	/// Detector preciso: base de datos de ELD (convertida del paquete de su autor) y lid.176.ftz.
	void instalar_eld(Tarea& t, const EntradaCatalogo& e);
	void preparar_fasttext(Tarea& t, const EntradaCatalogo& e, const fs::path& archivo, const fs::path& staging, nlohmann::json& man);
	void probar_y_activar(Tarea& t, const fs::path& staging, nlohmann::json& man);
	fs::path carpeta_modelo(const std::string& id) const;

	// traducción
	std::string traducir_uno(const std::string& texto, const std::string& origen, const std::string& destino, uint32_t banderas,
		const Cancelacion* c, const std::string& modelo_fijo, nlohmann::json& info, bool fondo, Parcial* parcial);
	std::vector<std::string> ejecutar_ruta(const Ruta& r, const std::vector<std::string>& frases, const Config& cfg,
		const Cancelacion* c, std::vector<float>* puntuaciones = nullptr, bool fondo = false,
		const std::function<void(size_t, const std::string&)>& al_terminar = {});
	/// Traduce un texto partiéndolo por marcas que no se traducen (marcadores, términos del glosario):
	/// se traducen los trozos de alrededor y cada marca se sustituye por su texto de salida.
	std::string traducir_trozos(const Ruta& r, const std::string& original,
		const std::vector<std::tuple<size_t, size_t, std::string>>& marcas, const Config& cfg, const Cancelacion* c, bool fondo);
	/// Apariciones (posición, longitud, sustituto) de los términos del glosario en modo «term».
	std::vector<std::tuple<size_t, size_t, std::string>> buscar_terminos(const std::string& o, const std::string& d,
		const std::string& texto);
	bool buscar_glosario(const std::string& o, const std::string& d, const std::string& texto, std::string& salida);
	std::string corregir_salida(const std::string& o, const std::string& d, std::string texto);
	void bucle_trabajos();
	void registrar_latencia(double ms);
	Config cfg();

	fs::path datos_;
	fs::path dir_modelos_;
	fs::path dir_tmp_;
	std::mutex cfg_m_;
	Config cfg_;

	Catalogo catalogo_;
	Detector detector_;
	GestorModelos modelos_;
	GestorTareas tareas_;
	CacheTraducciones cache_;

	std::shared_mutex reg_m_;
	std::mutex cambios_m_;  // descargar, reanudar y eliminar se deciden de una en una
	std::map<std::string, ManifiestoModelo> instalados_;

	std::mutex glos_m_;
	std::vector<EntradaGlosario> glosario_;

	// trabajos asíncronos
	std::mutex trab_m_;
	std::condition_variable trab_cv_;
	std::map<int64_t, std::shared_ptr<Trabajo>> trabajos_;
	std::deque<std::shared_ptr<Trabajo>> cola_alta_;
	std::deque<std::shared_ptr<Trabajo>> cola_normal_;
	std::deque<std::shared_ptr<Trabajo>> cola_baja_;
	std::vector<std::thread> trabajadores_;
	size_t ejecutando_ = 0;
	std::atomic<bool> apagando_{false};
	std::atomic<int64_t> siguiente_trabajo_{1};

	// estadísticas
	std::mutex est_m_;
	std::vector<double> latencias_;
	size_t pos_latencia_ = 0;
	std::atomic<uint64_t> n_traducciones_{0};
	std::atomic<uint64_t> n_tramos_{0};
	std::atomic<uint64_t> n_conservados_{0};
	std::atomic<uint64_t> n_errores_{0};
	std::atomic<uint64_t> n_cancelados_{0};
	std::atomic<uint64_t> n_descartados_{0};
	double t_creacion_ = 0;
};

} // namespace xt
