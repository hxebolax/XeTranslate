// idiomas.h - Tabla de idiomas, normalización de códigos BCP 47 e ISO 639-3.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#pragma once

#include <string>
#include <string_view>
#include <vector>

namespace xt {

struct InfoIdioma {
	const char* codigo;     // código canónico (BCP 47): "es", "pt-BR", "zh-Hant"
	const char* iso3;       // ISO 639-3 principal: "spa"
	const char* nombre_es;  // nombre en español
	const char* nombre_en;  // nombre en inglés
	const char* escritura;  // escritura principal (ISO 15924): "Latn", "Cyrl"...
};

/// Todos los idiomas conocidos.
const std::vector<InfoIdioma>& tabla_idiomas();

/// Normaliza un código (en, EN, eng, en_US, pt_br, zh-tw, pb, zt...) al código canónico.
/// Devuelve cadena vacía si no es reconocible.
std::string normalizar_idioma(std::string_view codigo);

/// Idioma base de un código canónico ("pt-BR" -> "pt").
std::string idioma_base(std::string_view codigo);

/// Información del idioma o nullptr.
const InfoIdioma* buscar_idioma(std::string_view codigo_canonico);

/// Nombre en español (o el propio código si no se conoce).
std::string nombre_idioma(std::string_view codigo);

/// Cierto si un código de modelo sirve para el pedido: iguales o con el mismo idioma base ("pt" y "pt-BR").
/// Como normalizar_idioma, pero acepta «*» (cualquier idioma): lados de un modelo preferido.
std::string normalizar_idioma_o_todos(const std::string& codigo);
bool coincide_idioma(const std::string& modelo, const std::string& pedido);

/// Cierto si el código es un idioma concreto (no un grupo de idiomas de OPUS-MT).
bool es_idioma_concreto(std::string_view codigo);

} // namespace xt
