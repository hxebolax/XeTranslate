// conversor_marian.h - Conversión nativa de modelos Marian (OPUS-MT, .npz) al formato CTranslate2.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Reimplementa en C++ el conversor oficial ctranslate2/converters/marian.py (CTranslate2 4.6.0)
// para que el usuario nunca necesite Python, NumPy ni herramientas externas. El resultado se
// cuantiza a int8 por filas exactamente igual que la referencia (escala 127/max|fila|, redondeo
// al par más cercano), de modo que el archivo model.bin resultante es idéntico byte a byte.
#pragma once

#include <string>
#include <vector>

#include "util.h"

namespace xt {

struct ResultadoConversion {
	std::string arquitectura;   // p. ej. "transformer 6-6, 8 cabezas, post-norm, swish"
	uint64_t parametros = 0;
	bool vocabulario_compartido = true;
	uint32_t vocab_origen = 0;
	uint32_t vocab_destino = 0;
};

/// Lee la configuración special:model.yml de un .npz de Marian (clave: valor, sin anidar).
std::vector<std::pair<std::string, std::string>> leer_config_marian(const fs::path& npz);

/// Convierte modelo .npz + vocabularios .yml (1 compartido o 2 separados) en carpeta_salida
/// (model.bin, config.json, *_vocabulary.json). Lanza Error(XT_E_INCOMPATIBLE) si la
/// arquitectura no está soportada (por ejemplo, decodificadores SSRU "tiny").
ResultadoConversion convertir_marian(const fs::path& npz, const std::vector<fs::path>& vocabularios,
	const fs::path& carpeta_salida, const Cancelacion* c);

/// Cierto si el .npz es un estudiante «tiny» con decodificador SSRU (lo ejecuta el motor Marian propio).
bool es_marian_ssru(const fs::path& npz);

/// Cuantiza a int8 un .npz con decodificador SSRU y lo guarda en el formato binario de Marian que lee
/// MotorMarian (el mismo de los modelos de Firefox).
ResultadoConversion cuantizar_marian_ssru(const fs::path& npz, const fs::path& salida_bin, const Cancelacion* c);

/// Carga un vocabulario Marian en YAML (réplica de load_vocab de la referencia).
std::vector<std::string> cargar_vocab_marian(const fs::path& yml);

} // namespace xt
