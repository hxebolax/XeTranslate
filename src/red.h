// red.h - Cliente HTTPS mínimo sobre WinHTTP (API nativa de Windows).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Solo se usa en el modo de mantenimiento (catálogo y descargas). Garantías:
//   - Solo HTTPS; se prohíben redirecciones a HTTP.
//   - Lista de dominios permitidos, comprobada en la URL inicial y en la final.
//   - Límites de tamaño, tiempos de espera, cancelación y reanudación con ETag.
#pragma once

#include <cstdint>
#include <functional>
#include <mutex>
#include <string>
#include <vector>

#include "util.h"

namespace xt {

struct ProgresoDescarga {
	uint64_t recibidos = 0;      // bytes totales del archivo ya presentes (incluida la parte reanudada)
	uint64_t total = 0;          // 0 si se desconoce
	double velocidad = 0.0;      // bytes por segundo (media móvil)
};

using FuncionProgreso = std::function<void(const ProgresoDescarga&)>;

struct OpcionesDescarga {
	uint64_t max_bytes = 4ull * 1024 * 1024 * 1024; // límite duro
	uint64_t tamano_esperado = 0;                    // si se conoce, se exige
	bool reanudar = true;
	const Cancelacion* cancelacion = nullptr;
	FuncionProgreso progreso;
};

struct ResultadoDescarga {
	uint64_t tamano = 0;
	std::string etag;
	std::string url_final;
	bool reanudada = false;
};

/// Aborta la petición HTTP en curso asociada a la bandera de cancelación (si la hay).
void red_abortar(const Cancelacion* c);

/// Comprueba que la URL sea HTTPS y de un dominio permitido. Lanza Error si no.
void validar_url(const std::string& url);

/// Descarga un recurso pequeño (catálogos) a memoria.
std::string http_get_texto(const std::string& url, uint64_t max_bytes, const Cancelacion* c);

/// Descarga los últimos n bytes de un recurso (sondeo del directorio central ZIP).
/// Devuelve los datos y, en *total, el tamaño completo del recurso.
std::string http_get_cola(const std::string& url, uint32_t n, uint64_t* total, const Cancelacion* c);

/// Descarga a un archivo .part junto a destino y lo renombra al terminar.
/// Si existe un .part y su metadato (ETag y URL) coincide, reanuda con Range + If-Range.
ResultadoDescarga http_descargar(const std::string& url, const fs::path& destino, const OpcionesDescarga& op);

} // namespace xt
