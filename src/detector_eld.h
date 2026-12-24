// detector_eld.h - Detector de idioma ELD (Efficient Language Detector, 60 idiomas).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Adaptación a C++ del algoritmo de ELD-C 0.4.0 (https://github.com/nitotm/eldc, Nito T.M., Apache-2.0).
// Cambios respecto al original: la base de datos no va incrustada en el ejecutable, sino que se convierte
// al instalar (de large_db.h, tal como lo publica su autor, a un archivo binario) y se carga comprobando
// todos sus límites; y las puntuaciones se devuelven sin normalizar para combinarlas con fastText.
// Solo lectura tras cargar(): puntuar() se puede llamar desde varios hilos a la vez.
#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "util.h"

namespace xt {

class DetectorEld {
public:
	static constexpr size_t kMaxIdiomas = 64;
	using Puntos = std::array<float, kMaxIdiomas>;

	/// Extrae la base de datos del paquete de código de ELD-C (.tar.gz) y la guarda en formato binario.
	/// Si se indica, guarda también la licencia del paquete.
	static void convertir(const fs::path& tar_gz, const fs::path& destino, const fs::path& licencia, const Cancelacion* c);

	/// Carga el archivo binario (lanza Error si no es válido).
	explicit DetectorEld(const fs::path& archivo);

	/// Códigos de idioma, en el orden de las puntuaciones.
	const std::vector<std::string>& idiomas() const { return idiomas_; }

	/// Puntuación media por n-grama de cada idioma (0 = sin indicios). Falso si no hay ningún n-grama.
	bool puntuar(std::string_view texto, Puntos& puntos) const;

private:
	struct Hueco {
		uint32_t huella;  // 32 bits altos del hash; 0 = libre
		uint32_t meta;    // bits 24-31: número de puntuaciones; bits 0-23: posición en puntos_
	};
	std::vector<std::string> idiomas_;
	std::vector<Hueco> tabla_;
	std::vector<uint32_t> puntos_;  // 24 bits altos: float truncado; 8 bits bajos: idioma
};

} // namespace xt
