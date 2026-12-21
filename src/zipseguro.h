// zipseguro.h - Lectura y escritura de ZIP con validación estricta (miniz).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Reglas de seguridad al extraer:
//   - Se rechazan rutas absolutas, unidades, "..", barras iniciales y nombres con ':'.
//   - Se rechazan enlaces simbólicos y ejecutables (.exe, .dll, .bat, .ps1, .py, .pt, .pkl...).
//   - Límites de número de entradas, tamaño por entrada y tamaño total descomprimido.
//   - Se verifica el CRC-32 de cada entrada extraída.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "util.h"

namespace xt {

struct EntradaZip {
	std::string nombre;     // ruta interna con barras '/'
	uint64_t tamano = 0;    // descomprimido
	uint64_t comprimido = 0;
	bool carpeta = false;
	uint32_t indice = 0;
};

struct LimitesZip {
	uint32_t max_entradas = 4096;
	uint64_t max_por_entrada = 3ull * 1024 * 1024 * 1024;
	uint64_t max_total = 6ull * 1024 * 1024 * 1024;
};

class LectorZip {
public:
	explicit LectorZip(const fs::path& archivo, const LimitesZip& limites = {});
	~LectorZip();
	LectorZip(const LectorZip&) = delete;
	LectorZip& operator=(const LectorZip&) = delete;

	const std::vector<EntradaZip>& entradas() const { return entradas_; }
	const EntradaZip* buscar(const std::string& nombre) const;
	/// Primera entrada cuyo nombre termina en el sufijo dado (sin distinguir carpeta raíz).
	const EntradaZip* buscar_sufijo(const std::string& sufijo) const;
	/// Extrae una entrada a un archivo (ruta Unicode), comprobando límites y CRC.
	void extraer(const EntradaZip& e, const fs::path& destino, const Cancelacion* c = nullptr);
	/// Lee una entrada pequeña a memoria.
	std::string leer(const EntradaZip& e, uint64_t limite);

private:
	struct Impl;
	std::unique_ptr<Impl> impl_;
	std::vector<EntradaZip> entradas_;
	LimitesZip limites_;
};

/// Comprueba si un nombre interno es seguro para extraer. No lanza.
bool nombre_zip_seguro(const std::string& nombre);

/// Lista los nombres del directorio central a partir de la cola de un ZIP
/// (los últimos bytes descargados con Range). Tolera directorios incompletos.
std::vector<std::string> listar_cola_zip(const std::string& cola);

/// Escritor ZIP sencillo (sin compresión: los modelos apenas comprimen).
class EscritorZip {
public:
	explicit EscritorZip(const fs::path& archivo);
	~EscritorZip();
	EscritorZip(const EscritorZip&) = delete;
	EscritorZip& operator=(const EscritorZip&) = delete;
	void agregar_archivo(const std::string& nombre, const fs::path& origen);
	void agregar_texto(const std::string& nombre, const std::string& datos);
	void cerrar();
private:
	struct Impl;
	std::unique_ptr<Impl> impl_;
};

} // namespace xt
