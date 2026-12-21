// motor.h - Motor de inferencia CTranslate2 + SentencePiece y caché LRU de modelos cargados.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#pragma once

#include <atomic>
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
	nlohmann::json bruto;
};

ManifiestoModelo manifiesto_desde_json(const nlohmann::json& j, const fs::path& carpeta);

struct OpcionesMotor {
	size_t hilos_inter = 1;     // réplicas que traducen en paralelo (comparten los pesos)
	size_t hilos_intra = 1;     // hilos por réplica
	bool forzar_float = false;  // desactiva int8 (diagnóstico)
};

struct OpcionesDecodificacion {
	size_t haz = 1;              // beam size (1 = voraz, el más rápido)
	size_t max_longitud = 256;   // tokens de salida máximos por frase
	float penalizacion_repeticion = 1.0f;
	size_t sin_repetir_ngramas = 0;
};

/// Modelo cargado en memoria, seguro para usar desde varios hilos.
class ModeloCargado {
public:
	ModeloCargado(const ManifiestoModelo& m, const OpcionesMotor& op);
	~ModeloCargado();
	/// Traduce frases ya segmentadas. Devuelve una traducción por frase.
	std::vector<std::string> traducir(const std::vector<std::string>& frases, const OpcionesDecodificacion& op,
		const Cancelacion* c);
	const ManifiestoModelo& manifiesto() const { return man_; }
	double ms_carga() const { return ms_carga_; }
	std::string tipo_calculo() const { return tipo_calculo_; }

private:
	std::vector<std::string> tokenizar(const std::string& texto) const;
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
	nlohmann::json estado();

private:
	void recortar_locked();
	std::mutex m_;
	size_t max_cargados_ = 2;
	OpcionesMotor op_;
	std::list<std::string> orden_;   // frente = más reciente
	std::map<std::string, std::shared_ptr<ModeloCargado>> cargados_;
	std::map<std::string, std::shared_future<std::shared_ptr<ModeloCargado>>> cargando_;
};

/// Normalización de entrada usada por los paquetes OPUS-MT (réplica de preprocess.sh).
std::string preprocesar_opusmt(std::string_view texto);

} // namespace xt
