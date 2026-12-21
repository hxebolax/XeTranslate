// segmentador.h - Segmentación en frases conservando espacios, saltos y posiciones.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Los desplazamientos (inicio, fin) son índices de BYTES UTF-8 sobre el texto original.
// Para convertirlos a índices de Python (puntos de código), contar los puntos de código
// de text[:inicio]; el cliente Python incluye la función de conversión.
#pragma once

#include <string>
#include <string_view>
#include <vector>

namespace xt {

struct Tramo {
	size_t inicio = 0;
	size_t fin = 0;            // exclusivo
	std::string texto;
	bool traducible = false;   // contiene letras y no es solo un marcador protegido
};

/// Divide el texto en tramos que, concatenados, reproducen exactamente el original.
std::vector<Tramo> segmentar(std::string_view texto, size_t max_bytes = 480);

/// Cierto si el texto completo es un marcador que nunca se traduce (URL, correo, ruta, número, versión).
bool es_protegido(std::string_view s);

/// Marcadores protegidos contenidos en una frase (URL, correo, rutas, versiones) que deben
/// aparecer intactos en la traducción.
std::vector<std::string> marcadores(std::string_view s);

/// Cierto si todas las letras del texto están en mayúsculas (y hay al menos dos).
bool todo_mayusculas(std::string_view s);

} // namespace xt
