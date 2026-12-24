// detector.h - Detección de idioma combinada.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Orden de decisión (de mayor a menor prioridad), documentado y calibrado:
//   1. Escritura Unicode exclusiva (hangul -> ko, kana -> ja, tailandés -> th, griego -> el...).
//   2. Detector preciso (ELD combinado con fastText) si está instalado; si no, fastText lid.176.ftz
//      si está instalado (opcionales, 176 idiomas).
//   3. Detector integrado de palabras frecuentes y caracteres distintivos (sin descargas).
//   4. Pista del cliente (contexto reciente de la ventana) cuando la confianza es baja.
// Si no hay indicios suficientes se devuelve idioma vacío y el cliente conserva el original.
#pragma once

#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "util.h"

namespace xt {

struct ResultadoDeteccion {
	std::string idioma;            // código canónico o "" si es indeterminado
	double confianza = 0.0;        // 0..1
	std::string motivo;            // "escritura", "eld", "fasttext", "palabras", "pista", "sin_letras", "indeterminado"
	std::string escritura;         // escritura dominante (ISO 15924)
	std::vector<std::pair<std::string, double>> alternativas;
	nlohmann::json a_json() const;
};

struct OpcionesDeteccion {
	std::string pista;                    // idioma probable por contexto
	std::vector<std::string> candidatos;  // limitar a estos idiomas (vacío = todos)
	size_t min_letras = 2;
	double umbral = 0.45;                 // confianza mínima para aceptar sin pista
	static OpcionesDeteccion desde_json(const std::string& j);
};

class Detector {
public:
	Detector();
	~Detector();
	/// Carga lid.176.ftz (no lanza; devuelve false si no es válido).
	bool cargar_fasttext(const fs::path& p, std::string* error = nullptr);
	void descargar_fasttext();
	bool fasttext_disponible() const;
	/// Carga el detector preciso: la base de datos de ELD y el lid.176.ftz que la acompaña (no lanza).
	bool cargar_eld(const fs::path& base, const fs::path& fasttext, std::string* error = nullptr);
	void descargar_eld();
	bool eld_disponible() const;
	ResultadoDeteccion detectar(std::string_view texto, const OpcionesDeteccion& op) const;

private:
	struct Impl;
	std::unique_ptr<Impl> impl_;
	mutable std::mutex m_;
};

/// Escritura dominante de un texto y número de letras contadas.
std::string escritura_dominante(std::string_view texto, size_t* letras = nullptr);

} // namespace xt
