// motor.h - Motor de inferencia CTranslate2 + SentencePiece y caché LRU de modelos cargados.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#pragma once

#include <atomic>
#include <functional>
#include <future>
#include <list>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "util.h"

namespace xt {

/// Datos de un modelo instalado (manifest.json de su carpeta).
struct ManifiestoModelo {
	std::string id;
	std::string proveedor;
	std::string familia;
	std::string motor;
	std::string origen;
	std::string destino;
	std::string version;
	std::string variante;
	fs::path carpeta;
	std::string carpeta_ct2 = "model";      // subcarpeta con model.bin
	std::string spm_origen;                 // archivos relativos a carpeta
	std::string spm_destino;
	std::string tipo_tokenizador = "spm"; // "spm" | "bpe" (Moses + subword-nmt)
	std::string prefijo_origen;             // token de idioma destino (">>spa<<") si el modelo lo exige
	std::string preproceso = "ninguno";     // "opusmt" aplica la normalización de preprocess.sh
		uint64_t tamano_disco = 0;
		// Modelos multilingües: "" (bilingüe), "nllb", "m2m100", "small100" o "marian" (OPUS-MT de grupo con >>xxx<<).
		// origen/destino valen "*" cuando el modelo admite varios idiomas en ese lado; las listas y los
		// símbolos de idioma se leen del vocabulario del propio modelo al instalarlo.
		std::string multilingue;
		std::vector<std::string> idiomas_origen;            // si origen == "*"
		std::vector<std::string> idiomas_destino;           // si destino == "*"
		std::map<std::string, std::string> simbolos;        // código canónico -> símbolo del modelo
		bool admite_origen(const std::string& codigo) const;
		bool admite_destino(const std::string& codigo) const;
		nlohmann::json bruto;
	};

ManifiestoModelo manifiesto_desde_json(const nlohmann::json& j, const fs::path& carpeta);

struct OpcionesMotor {
	size_t hilos_inter = 1;     // réplicas que traducen en paralelo (comparten los pesos)
	size_t hilos_intra = 1;     // hilos por réplica
	bool forzar_float = false;  // desactiva int8 (diagnóstico)
};

struct OpcionesDecodificacion {
	std::string origen;          // idiomas concretos de esta etapa (necesarios en los modelos multilingües)
	std::string destino;
	size_t haz = 1;              // beam size (1 = voraz, el más rápido)
	size_t max_longitud = 256;   // tokens de salida máximos por frase
	float penalizacion_repeticion = 1.0f;
		size_t sin_repetir_ngramas = 0;
		size_t rango_inicial = 0;    // > 0: alternativa que empieza por el k-ésimo token más probable (motor Marian)
		size_t hilos_frases = 1;     // frases de un mismo texto que se traducen a la vez (motor Marian)
		bool fondo = false;          // trabajo de fondo: usa un cupo de hilos distinto del de la voz
		/// Aviso de cada frase terminada (índice y traducción). Puede llegar desde varios hilos a la vez.
		std::function<void(size_t, const std::string&)> al_terminar;
	};

	/// Una traducción alternativa con su puntuación (log-probabilidad media por token).
	struct Alternativa {
		std::string texto;
		float puntuacion = 0.0f;
	};

/// Modelo cargado en memoria, seguro para usar desde varios hilos.
class ModeloCargado {
public:
	ModeloCargado(const ManifiestoModelo& m, const OpcionesMotor& op);
	~ModeloCargado();
	/// Traduce frases ya segmentadas. Devuelve una traducción por frase.
	/// puntuaciones (opcional) recibe la log-probabilidad media por token de cada traducción.
	std::vector<std::string> traducir(const std::vector<std::string>& frases, const OpcionesDecodificacion& op,
		const Cancelacion* c, std::vector<float>* puntuaciones = nullptr);
	/// Hasta n traducciones distintas de una frase, de la más a la menos probable.
	std::vector<Alternativa> alternativas(const std::string& frase, size_t n, const OpcionesDecodificacion& op,
		const Cancelacion* c);
	const ManifiestoModelo& manifiesto() const { return man_; }
	double ms_carga() const { return ms_carga_; }
	std::string tipo_calculo() const { return tipo_calculo_; }

private:
	std::vector<std::string> tokenizar(const std::string& texto, const OpcionesDecodificacion& op) const;
	/// Prefijo de destino (símbolo de idioma) de los modelos NLLB y M2M100; vacío en los demás.
	std::vector<std::string> prefijo_destino(const OpcionesDecodificacion& op) const;
	std::string simbolo(const std::string& codigo) const;
	struct Impl;
	std::unique_ptr<Impl> impl_;
	ManifiestoModelo man_;
	double ms_carga_ = 0;
	std::string tipo_calculo_;
};

/// Caché LRU de modelos: solo se cargan bajo demanda y se descargan los menos usados.
class GestorModelos {
public:
	void configurar(size_t max_cargados, const OpcionesMotor& op);
	/// Devuelve el modelo cargado; lo carga si hace falta (bloquea al hilo llamante).
	std::shared_ptr<ModeloCargado> obtener(const ManifiestoModelo& m);
	/// Cierto si el modelo ya está en memoria (no carga nada).
	bool cargado(const std::string& id);
		void descargar(const std::string& id);
		void descargar_todo();
		/// Descarga los modelos que no se usan desde hace más de ms milisegundos. Devuelve cuántos.
		size_t descargar_inactivos(double ms);
		nlohmann::json estado();

	private:
	void recortar_locked();
	std::mutex m_;
	size_t max_cargados_ = 2;
	OpcionesMotor op_;
	std::list<std::string> orden_;   // frente = más reciente
	std::map<std::string, std::shared_ptr<ModeloCargado>> cargados_;
	std::map<std::string, double> ultimo_uso_;  // reloj_ms del último uso de cada modelo cargado
	std::map<std::string, std::shared_future<std::shared_ptr<ModeloCargado>>> cargando_;
};

/// Escribe vmap.txt (mapa de vocabulario de CTranslate2) en la carpeta de un modelo multilingüe: las piezas de
/// letra latina, los signos y los números. Al traducir entre idiomas de escritura latina, el motor solo puntúa
/// esas piezas y tarda bastante menos. No hace nada si el vocabulario no se puede leer.
void escribir_mapa_vocabulario(const fs::path& carpeta_ct2);

/// Normalización de entrada usada por los paquetes OPUS-MT (réplica de preprocess.sh).
std::string preprocesar_opusmt(std::string_view texto);

} // namespace xt
