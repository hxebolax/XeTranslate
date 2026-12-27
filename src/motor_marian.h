// motor_marian.h - Motor nativo para los modelos de traducción de Firefox (Marian/Bergamot).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Los modelos de Firefox (Remote Settings translations-models-v2) son estudiantes Marian:
// codificador Transformer post-norm y decodificador con celdas SSRU en lugar de autoatención,
// pesos cuantizados intgemm8 (int8 por tensor, ya traspuestos) y una lista léxica (shortlist)
// que restringe la capa de salida. CTranslate2 no ejecuta SSRU, así que este motor reproduce
// las operaciones de Marian (browsermt/marian-dev 2781d73, src/models/transformer.h y
// src/rnn/cells.h) con GEMM int8 de oneDNN y búsqueda voraz.
#pragma once

#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "util.h"

namespace xt {

struct OpcionesDecodificacion;

class MotorMarian {
public:
	/// spm_destino puede ser igual a spm_origen (vocabulario compartido). lex puede estar vacío.
	MotorMarian(const fs::path& modelo, const fs::path& spm_origen, const fs::path& spm_destino, const fs::path& lex);
	~MotorMarian();
	/// puntuaciones (opcional): log-probabilidad media por token de cada traducción (más alto = más seguro).
	/// rango_inicial: 0 = decodificación voraz normal; k > 0 fuerza como primer token el k-ésimo más probable,
	/// lo que da traducciones alternativas con el mismo coste que una normal.
	/// hilos: frases que se traducen a la vez, contando el hilo que llama. Los hilos de más se toman de un cupo
	/// común a todo el proceso, distinto para la voz y para las tareas de fondo; si no quedan, se sigue en uno.
	/// al_terminar(i, texto) avisa de cada frase acabada, desde cualquiera de los hilos y sin orden fijo.
	std::vector<std::string> traducir(const std::vector<std::string>& frases, size_t max_longitud, const Cancelacion* c,
		std::vector<float>* puntuaciones = nullptr, size_t rango_inicial = 0, size_t hilos = 1, bool fondo = false,
		const std::function<void(size_t, const std::string&)>& al_terminar = {}) const;
	std::string descripcion() const;

private:
	struct Impl;
	std::string traducir_frase(const std::string& frase, size_t max_longitud, const Cancelacion* cancel, float* puntuacion,
		size_t rango_inicial) const;
	std::unique_ptr<Impl> impl_;
};

} // namespace xt
