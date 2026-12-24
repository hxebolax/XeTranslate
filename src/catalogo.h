// catalogo.h - Catálogo normalizado de modelos descargables de todos los proveedores.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Proveedores actuales:
//   - "opusmt": OPUS-MT de Helsinki-NLP (índice oficial released-models.txt del Tatoeba
//     Challenge). Paquetes Marian originales (.npz) convertidos dentro de la DLL.
//   - "argos":  Argos Translate (índice argospm-index). Paquetes CTranslate2 listos.
//   - "firefox": modelos de Firefox Translations (Remote Settings translations-models-v2),
//     estudiantes Marian con decodificador SSRU, ejecutados por el motor nativo motor_marian.
//   - "fasttext": modelo de identificación de idioma lid.176.ftz (detector opcional).
//   - "eldc": detector preciso, ELD-C combinado con lid.176.ftz (opcional, recomendado).
// Añadir un proveedor consiste en implementar su función de descubrimiento aquí y su
// preparación en instancia.cpp; los clientes no cambian.
#pragma once

#include <mutex>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "util.h"

namespace xt {

struct EntradaCatalogo {
	std::string id;            // identificador estable: "opusmt:eng-spa/opus-2021-02-19"
	std::string proveedor;     // "opusmt" | "argos" | "fasttext" | "eldc"...
	std::string familia;       // familia de modelo (para preferencias): "opusmt", "argos", "detector"
	std::string motor;         // "ctranslate2" | "marian" | "fasttext" | "eldc"
	std::string origen;        // código canónico o "*" para el detector
	std::string destino;
	std::string version;
	std::string variante;      // "base", "big", "tiny", "lid176"...
	std::string url;
	std::string licencia;
	std::string tokenizador;   // "spm", "bpe", "?"
	std::string compatibilidad = "desconocida"; // "compatible" | "incompatible" | "desconocida"
	std::string motivo;        // explicación de la incompatibilidad
	std::string fecha;         // fecha UTC de descubrimiento o comprobación
	std::string notas;
	uint64_t tamano = 0;       // bytes de la descarga (0 = desconocido)
	std::string sha256;        // hash publicado por el proveedor (si existe)
	double chrf = 0.0;
	double bleu = 0.0;
	bool integrado = false;    // entrada mínima incluida en la DLL para funcionar sin catálogo
	// Recursos de varios archivos (Firefox): [{"type","name","url","size","sha256","decompressed_sha256","decompressed_size"}]
		nlohmann::json archivos = nlohmann::json::array();
		std::string nombre;        // nombre visible de los multilingües: «NLLB-200 (202 idiomas)», «inglés → lenguas romances»
		std::string grupo;         // código del grupo de idiomas de OPUS-MT ("roa", "mul"...)
	};

nlohmann::json a_json(const EntradaCatalogo& e);
EntradaCatalogo entrada_desde_json(const nlohmann::json& j);

class Catalogo {
public:
	explicit Catalogo(fs::path carpeta);

	/// Carga la última copia válida del disco (o las entradas integradas si no existe).
	void cargar();
	/// Descarga y normaliza los índices de todos los proveedores. Conserva la copia anterior si falla.
	/// progreso(fraccion, mensaje) se llama desde el hilo de la tarea.
	void actualizar(const Cancelacion* c, const std::function<void(double, const std::string&)>& progreso,
		bool sondear_argos);

	std::vector<EntradaCatalogo> entradas() const;
	bool buscar(const std::string& id, EntradaCatalogo& salida) const;
	std::string fecha_actualizacion() const;
	/// Actualiza datos conocidos tras descargar (tamaño real, tokenizador, compatibilidad).
	void anotar(const std::string& id, uint64_t tamano, const std::string& compat, const std::string& motivo);

private:
	void guardar_locked();
	std::vector<EntradaCatalogo> integradas() const;

	fs::path carpeta_;
	mutable std::mutex m_;
	std::vector<EntradaCatalogo> entradas_;
	std::string actualizado_;
};

} // namespace xt
