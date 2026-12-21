// zipseguro.cpp - Envoltorio seguro de miniz.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "zipseguro.h"

#include <cstring>
#include <fstream>

#include "miniz.h"

namespace xt {

namespace {
const char* kExtensionesProhibidas[] = {
	".exe", ".dll", ".com", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".jse", ".wsf", ".msi", ".scr",
	".py", ".pyc", ".pyd", ".pt", ".pth", ".pkl", ".pickle", ".sys", ".lnk", ".url", ".hta", ".cpl",
};
} // namespace

bool nombre_zip_seguro(const std::string& n) {
	if (n.empty() || n.size() > 400) {
		return false;
	}
	if (n[0] == '/' || n[0] == '\\' || n.find(':') != std::string::npos) {
		return false;
	}
	if (n.find('\\') != std::string::npos || n.find('\0') != std::string::npos) {
		return false;
	}
	// Ningún componente puede ser ".." ni empezar o terminar en espacio o punto (rarezas de Windows).
	size_t ini = 0;
	while (ini <= n.size()) {
		size_t fin = n.find('/', ini);
		if (fin == std::string::npos) {
			fin = n.size();
		}
		std::string comp = n.substr(ini, fin - ini);
		if (comp == ".." || comp == ".") {
			return false;
		}
		if (!comp.empty() && (comp.back() == ' ' || comp.back() == '.')) {
			return false;
		}
		ini = fin + 1;
	}
	const std::string bajo = minusculas_ascii(n);
	for (const char* ext : kExtensionesProhibidas) {
		if (termina_en(bajo, ext)) {
			return false;
		}
	}
	return true;
}

struct LectorZip::Impl {
	mz_zip_archive zip{};
	bool abierto = false;
};

LectorZip::LectorZip(const fs::path& archivo, const LimitesZip& limites) : impl_(std::make_unique<Impl>()), limites_(limites) {
	const std::string r = ruta_utf8(archivo);
	if (!mz_zip_reader_init_file(&impl_->zip, r.c_str(), 0)) {
		throw Error(XT_E_CORRUPT, "El archivo no es un ZIP válido o está dañado: " + r);
	}
	impl_->abierto = true;
	const mz_uint n = mz_zip_reader_get_num_files(&impl_->zip);
	if (n > limites_.max_entradas) {
		throw Error(XT_E_CORRUPT, "El paquete contiene demasiados archivos.");
	}
	uint64_t total = 0;
	for (mz_uint i = 0; i < n; ++i) {
		mz_zip_archive_file_stat st{};
		if (!mz_zip_reader_file_stat(&impl_->zip, i, &st)) {
			throw Error(XT_E_CORRUPT, "Directorio ZIP dañado.");
		}
		EntradaZip e;
		e.nombre = st.m_filename;
		e.tamano = st.m_uncomp_size;
		e.comprimido = st.m_comp_size;
		e.carpeta = st.m_is_directory != 0;
		e.indice = i;
		// Enlaces simbólicos (atributos UNIX S_IFLNK en los bits altos).
		const uint32_t modo = static_cast<uint32_t>(st.m_external_attr >> 16);
		if ((modo & 0170000) == 0120000) {
			throw Error(XT_E_CORRUPT, "El paquete contiene enlaces simbólicos, no se admite: " + e.nombre);
		}
		total += e.tamano;
		entradas_.push_back(std::move(e));
	}
	if (total > limites_.max_total) {
		throw Error(XT_E_CORRUPT, "El contenido descomprimido del paquete supera el límite permitido.");
	}
}

LectorZip::~LectorZip() {
	if (impl_ && impl_->abierto) {
		mz_zip_reader_end(&impl_->zip);
	}
}

const EntradaZip* LectorZip::buscar(const std::string& nombre) const {
	for (const auto& e : entradas_) {
		if (e.nombre == nombre) {
			return &e;
		}
	}
	return nullptr;
}

const EntradaZip* LectorZip::buscar_sufijo(const std::string& sufijo) const {
	for (const auto& e : entradas_) {
		if (!e.carpeta && (e.nombre == sufijo || termina_en(e.nombre, "/" + sufijo))) {
			return &e;
		}
	}
	return nullptr;
}

namespace {
struct ContextoEscritura {
	std::ofstream* f;
	const Cancelacion* c;
	uint64_t escritos;
	uint64_t limite;
	bool cancelado;
	bool excedido;
};

size_t escribir_cb(void* opaco, mz_uint64 /*ofs*/, const void* buf, size_t n) {
	auto* ctx = static_cast<ContextoEscritura*>(opaco);
	if (ctx->c && ctx->c->load(std::memory_order_relaxed)) {
		ctx->cancelado = true;
		return 0;
	}
	ctx->escritos += n;
	if (ctx->escritos > ctx->limite) {
		ctx->excedido = true;
		return 0;
	}
	ctx->f->write(static_cast<const char*>(buf), static_cast<std::streamsize>(n));
	return ctx->f->good() ? n : 0;
}
} // namespace

void LectorZip::extraer(const EntradaZip& e, const fs::path& destino, const Cancelacion* c) {
	if (!nombre_zip_seguro(e.nombre)) {
		throw Error(XT_E_CORRUPT, "Nombre de archivo no permitido dentro del paquete: " + e.nombre);
	}
	if (e.tamano > limites_.max_por_entrada) {
		throw Error(XT_E_CORRUPT, "Archivo demasiado grande dentro del paquete: " + e.nombre);
	}
	if (espacio_libre(destino.parent_path()) < e.tamano + (64ull << 20)) {
		throw Error(XT_E_DISK_FULL, "Espacio en disco insuficiente para extraer " + e.nombre);
	}
	std::error_code ec;
	fs::create_directories(destino.parent_path(), ec);
	std::ofstream f(destino, std::ios::binary | std::ios::trunc);
	if (!f) {
		throw Error(XT_E_IO, "No se puede crear " + ruta_utf8(destino));
	}
	ContextoEscritura ctx{&f, c, 0, e.tamano, false, false};
	// miniz verifica el CRC-32 al terminar la extracción.
	const mz_bool ok = mz_zip_reader_extract_to_callback(&impl_->zip, e.indice, escribir_cb, &ctx, 0);
	f.close();
	if (!ok || ctx.cancelado || ctx.excedido || ctx.escritos != e.tamano) {
		fs::remove(destino, ec);
		if (ctx.cancelado) {
			throw Error(XT_E_CANCELLED, "Operación cancelada.");
		}
		if (ctx.excedido) {
			throw Error(XT_E_CORRUPT, "Una entrada del ZIP declara un tamaño falso: " + e.nombre);
		}
		const mz_zip_error err = mz_zip_get_last_error(&impl_->zip);
		if (err == MZ_ZIP_FILE_WRITE_FAILED) {
			throw Error(XT_E_DISK_FULL, "No se pudo escribir " + e.nombre + " (¿disco lleno?).");
		}
		throw Error(XT_E_CORRUPT, "Archivo dañado dentro del paquete (" + std::string(mz_zip_get_error_string(err)) + "): " + e.nombre);
	}
}

std::string LectorZip::leer(const EntradaZip& e, uint64_t limite) {
	if (e.tamano > limite) {
		throw Error(XT_E_CORRUPT, "Entrada demasiado grande: " + e.nombre);
	}
	std::string datos(static_cast<size_t>(e.tamano), '\0');
	if (e.tamano && !mz_zip_reader_extract_to_mem(&impl_->zip, e.indice, datos.data(), datos.size(), 0)) {
		throw Error(XT_E_CORRUPT, "No se pudo leer " + e.nombre + " del paquete.");
	}
	return datos;
}

std::vector<std::string> listar_cola_zip(const std::string& d) {
	std::vector<std::string> nombres;
	size_t j = 0;
	for (;;) {
		j = d.find("PK\x01\x02", j);
		if (j == std::string::npos || j + 46 > d.size()) {
			break;
		}
		auto u16 = [&](size_t p) {
			return static_cast<uint16_t>(static_cast<unsigned char>(d[p]) | (static_cast<unsigned char>(d[p + 1]) << 8));
		};
		const uint16_t nlen = u16(j + 28);
		const uint16_t elen = u16(j + 30);
		const uint16_t clen = u16(j + 32);
		if (j + 46 + nlen > d.size()) {
			break;
		}
		nombres.push_back(d.substr(j + 46, nlen));
		j += 46 + nlen + elen + clen;
	}
	return nombres;
}

struct EscritorZip::Impl {
	mz_zip_archive zip{};
	bool abierto = false;
};

EscritorZip::EscritorZip(const fs::path& archivo) : impl_(std::make_unique<Impl>()) {
	const std::string r = ruta_utf8(archivo);
	if (!mz_zip_writer_init_file_v2(&impl_->zip, r.c_str(), 0, MZ_ZIP_FLAG_WRITE_ZIP64)) {
		throw Error(XT_E_IO, "No se puede crear el paquete: " + r);
	}
	impl_->abierto = true;
}

EscritorZip::~EscritorZip() {
	if (impl_ && impl_->abierto) {
		mz_zip_writer_end(&impl_->zip);
	}
}

void EscritorZip::agregar_archivo(const std::string& nombre, const fs::path& origen) {
	const std::string r = ruta_utf8(origen);
	if (!mz_zip_writer_add_file(&impl_->zip, nombre.c_str(), r.c_str(), nullptr, 0, MZ_NO_COMPRESSION)) {
		throw Error(XT_E_IO, "No se pudo añadir al paquete: " + nombre);
	}
}

void EscritorZip::agregar_texto(const std::string& nombre, const std::string& datos) {
	if (!mz_zip_writer_add_mem(&impl_->zip, nombre.c_str(), datos.data(), datos.size(), MZ_BEST_COMPRESSION)) {
		throw Error(XT_E_IO, "No se pudo añadir al paquete: " + nombre);
	}
}

void EscritorZip::cerrar() {
	if (impl_->abierto) {
		const bool ok = mz_zip_writer_finalize_archive(&impl_->zip);
		mz_zip_writer_end(&impl_->zip);
		impl_->abierto = false;
		if (!ok) {
			throw Error(XT_E_IO, "No se pudo finalizar el paquete.");
		}
	}
}

} // namespace xt
