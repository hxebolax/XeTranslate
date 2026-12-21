// util.h - Utilidades comunes del núcleo: errores, UTF-8, rutas, archivos, hash y tiempo.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#pragma once

#include <atomic>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include "XeTranslate.h"

namespace xt {

namespace fs = std::filesystem;

/// Excepción interna con código de estado de la API. Nunca cruza la frontera C.
class Error : public std::runtime_error {
public:
	Error(xt_status codigo, const std::string& mensaje) : std::runtime_error(mensaje), codigo_(codigo) {}
	xt_status codigo() const noexcept { return codigo_; }
private:
	xt_status codigo_;
};

/// Bandera de cancelación compartida entre la API y los hilos de trabajo.
using Cancelacion = std::atomic<bool>;

/// Lanza Error(XT_E_CANCELLED) si la bandera está activa.
void comprobar_cancelacion(const Cancelacion* c);

// --------------------------------------------------------------- UTF-8
std::wstring a_wide(std::string_view utf8);
std::string a_utf8(std::wstring_view wide);
/// Sustituye secuencias UTF-8 no válidas por U+FFFD para que nada inválido llegue al motor.
std::string sanear_utf8(std::string_view entrada);
/// Decodifica un punto de código en la posición i y avanza i. Devuelve U+FFFD si es inválido.
char32_t leer_cp(std::string_view s, size_t& i);
void escribir_cp(std::string& salida, char32_t cp);
std::u32string a_u32(std::string_view s);
std::string desde_u32(std::u32string_view s);
std::string minusculas_ascii(std::string s);
std::string recortar(std::string_view s);
bool empieza_por(std::string_view s, std::string_view prefijo);
bool termina_en(std::string_view s, std::string_view sufijo);
/// Minúsculas Unicode simplificadas (latín, griego, cirílico) para comparar textos cortos.
std::string minusculas(std::string_view s);
bool es_letra(char32_t cp);
bool es_digito(char32_t cp);
bool es_espacio(char32_t cp);
bool es_mayuscula(char32_t cp);
bool es_puntuacion(char32_t cp);

// --------------------------------------------------------------- rutas y archivos
fs::path ruta(std::string_view utf8);
std::string ruta_utf8(const fs::path& p);
std::string leer_archivo(const fs::path& p, uint64_t limite = UINT64_MAX);
/// Escritura atómica: archivo temporal + MoveFileEx(REPLACE_EXISTING | WRITE_THROUGH).
void escribir_atomico(const fs::path& p, std::string_view datos);
uint64_t tamano_carpeta(const fs::path& p);
uint64_t espacio_libre(const fs::path& p);
/// Elimina una carpeta: primero la renombra (para que desaparezca de forma atómica) y luego la borra.
bool borrar_carpeta(const fs::path& p);
/// Nombre de carpeta seguro a partir de un identificador de modelo.
std::string nombre_seguro(std::string_view id);

// --------------------------------------------------------------- hash
/// SHA-256 en hexadecimal con BCrypt (API nativa de Windows).
std::string sha256_archivo(const fs::path& p, const Cancelacion* c = nullptr);
std::string sha256_datos(std::string_view datos);

// --------------------------------------------------------------- tiempo
/// Milisegundos de un reloj monotónico.
double reloj_ms();
std::string fecha_utc_iso();

// --------------------------------------------------------------- búferes de la API
/// Copia un texto a memoria reservada por la DLL (liberar con xt_free_buffer).
char* duplicar_bufer(std::string_view s);

} // namespace xt
