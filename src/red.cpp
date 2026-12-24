// red.cpp - Implementación del cliente HTTPS con WinHTTP.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "red.h"

#include <windows.h>
#include <winhttp.h>

#include <algorithm>
#include <fstream>
#include <map>

namespace xt {

namespace {

const wchar_t* kAgente = L"XeTranslate/1.0 (Windows; offline translation model manager)";

/// Dominios desde los que se permite descargar. Se comparan como sufijo de host.
const char* kDominios[] = {
	"argos-net.com",
	"raw.githubusercontent.com",
	"github.com",
	"objects.githubusercontent.com",
	"object.pouta.csc.fi",
	"huggingface.co",
	"cdn-lfs.huggingface.co",
	"cdn-lfs-us-1.huggingface.co",
	"cas-bridge.xethub.hf.co",
	"hf.co",  // CDN de Hugging Face (us.aws.cdn.hf.co, cdn-lfs.hf.co...)
	"dl.fbaipublicfiles.com",
	"files.pythonhosted.org",  // archivos de PyPI: base de datos del detector ELD (SHA-256 fijado en el catálogo)
	"firefox.settings.services.mozilla.com",
	"firefox-settings-attachments.cdn.mozilla.net",
};

struct UrlPartes {
	std::wstring host;
	std::wstring ruta;
	INTERNET_PORT puerto = INTERNET_DEFAULT_HTTPS_PORT;
};

std::string host_de(const std::string& url) {
	const auto p = url.find("://");
	if (p == std::string::npos) {
		return {};
	}
	const auto ini = p + 3;
	auto fin = url.find_first_of("/:?#", ini);
	return minusculas_ascii(url.substr(ini, fin == std::string::npos ? std::string::npos : fin - ini));
}

bool dominio_permitido(const std::string& host) {
	for (const char* d : kDominios) {
		const std::string dom = d;
		if (host == dom || (host.size() > dom.size() && termina_en(host, "." + dom))) {
			return true;
		}
	}
	return false;
}

UrlPartes partir_url(const std::string& url) {
	validar_url(url);
	std::wstring w = a_wide(url);
	URL_COMPONENTS uc{};
	uc.dwStructSize = sizeof(uc);
	wchar_t host[512];
	wchar_t ruta[8192];
	wchar_t extra[4096];
	uc.lpszHostName = host;
	uc.dwHostNameLength = 512;
	uc.lpszUrlPath = ruta;
	uc.dwUrlPathLength = 8192;
	uc.lpszExtraInfo = extra;
	uc.dwExtraInfoLength = 4096;
	if (!WinHttpCrackUrl(w.c_str(), 0, 0, &uc)) {
		throw Error(XT_E_INVALID_ARG, "URL no válida: " + url);
	}
	UrlPartes r;
	r.host.assign(uc.lpszHostName, uc.dwHostNameLength);
	r.ruta.assign(uc.lpszUrlPath, uc.dwUrlPathLength);
	r.ruta.append(uc.lpszExtraInfo, uc.dwExtraInfoLength);
	if (r.ruta.empty()) {
		r.ruta = L"/";
	}
	r.puerto = uc.nPort;
	return r;
}

/// Asas de WinHTTP con cierre automático.
struct Asa {
	HINTERNET h = nullptr;
	Asa() = default;
	explicit Asa(HINTERNET x) : h(x) {}
	Asa(const Asa&) = delete;
	Asa& operator=(const Asa&) = delete;
	~Asa() {
		if (h) {
			WinHttpCloseHandle(h);
		}
	}
	operator HINTERNET() const { return h; }
};

std::string error_winhttp(const char* que) {
	const DWORD e = GetLastError();
	std::string m = std::string(que) + " (WinHTTP " + std::to_string(e) + ")";
	switch (e) {
		case ERROR_WINHTTP_TIMEOUT: m += ": tiempo de espera agotado"; break;
		case ERROR_WINHTTP_NAME_NOT_RESOLVED: m += ": no se pudo resolver el servidor (¿sin conexión?)"; break;
		case ERROR_WINHTTP_CANNOT_CONNECT: m += ": no se pudo conectar"; break;
		case ERROR_WINHTTP_SECURE_FAILURE: m += ": fallo en la verificación TLS"; break;
		case ERROR_WINHTTP_CONNECTION_ERROR: m += ": conexión interrumpida"; break;
		case ERROR_WINHTTP_OPERATION_CANCELLED: m += ": cancelada"; break;
		default: break;
	}
	return m;
}

/// Registro de peticiones en curso para poder abortar una lectura bloqueante al cancelar.
/// Cerrar la asa desde otro hilo hace que WinHttpReadData vuelva con error de cancelación.
class RegistroPeticiones {
public:
	void registrar(const Cancelacion* c, HINTERNET h) {
		std::lock_guard<std::mutex> l(m_);
		activos_[c] = h;
	}
	/// Devuelve true si la asa ya fue cerrada por una cancelación (el dueño no debe cerrarla).
	bool quitar(const Cancelacion* c) {
		std::lock_guard<std::mutex> l(m_);
		activos_.erase(c);
		auto it = abortados_.find(c);
		if (it != abortados_.end()) {
			abortados_.erase(it);
			return true;
		}
		return false;
	}
	void abortar(const Cancelacion* c) {
		std::lock_guard<std::mutex> l(m_);
		auto it = activos_.find(c);
		if (it == activos_.end()) {
			return;
		}
		WinHttpCloseHandle(it->second);
		activos_.erase(it);
		abortados_[c] = true;
	}
private:
	std::mutex m_;
	std::map<const Cancelacion*, HINTERNET> activos_;
	std::map<const Cancelacion*, bool> abortados_;
};

RegistroPeticiones& registro() {
	static RegistroPeticiones r;
	return r;
}

struct Respuesta {
	const Cancelacion* c = nullptr;
	~Respuesta() {
		if (c && registro().quitar(c)) {
			peticion.h = nullptr;
		}
	}
	Asa sesion;
	Asa conexion;
	Asa peticion;
	DWORD estado = 0;
	uint64_t longitud = 0;   // Content-Length (0 si se desconoce)
	std::string etag;
	std::string url_final;
	std::string rango;       // Content-Range
};

std::string cabecera(HINTERNET req, DWORD info) {
	DWORD tam = 0;
	WinHttpQueryHeaders(req, info, WINHTTP_HEADER_NAME_BY_INDEX, nullptr, &tam, WINHTTP_NO_HEADER_INDEX);
	if (GetLastError() != ERROR_INSUFFICIENT_BUFFER || tam == 0) {
		return {};
	}
	std::wstring v(tam / sizeof(wchar_t), L'\0');
	if (!WinHttpQueryHeaders(req, info, WINHTTP_HEADER_NAME_BY_INDEX, v.data(), &tam, WINHTTP_NO_HEADER_INDEX)) {
		return {};
	}
	v.resize(tam / sizeof(wchar_t));
	return a_utf8(v);
}

/// Abre una petición GET y espera las cabeceras de la respuesta.
void abrir(Respuesta& r, const std::string& url, const std::wstring& cabeceras_extra, const Cancelacion* c) {
	comprobar_cancelacion(c);
	UrlPartes u = partir_url(url);
	r.sesion.h = WinHttpOpen(kAgente, WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
	if (!r.sesion) {
		throw Error(XT_E_NETWORK, error_winhttp("No se pudo iniciar WinHTTP"));
	}
	// TLS 1.2 y 1.3 únicamente.
	DWORD protocolos = WINHTTP_FLAG_SECURE_PROTOCOL_TLS1_2 | WINHTTP_FLAG_SECURE_PROTOCOL_TLS1_3;
	if (!WinHttpSetOption(r.sesion, WINHTTP_OPTION_SECURE_PROTOCOLS, &protocolos, sizeof(protocolos))) {
		protocolos = WINHTTP_FLAG_SECURE_PROTOCOL_TLS1_2;
		WinHttpSetOption(r.sesion, WINHTTP_OPTION_SECURE_PROTOCOLS, &protocolos, sizeof(protocolos));
	}
	WinHttpSetTimeouts(r.sesion, 20000, 20000, 30000, 30000);
	DWORD politica = WINHTTP_OPTION_REDIRECT_POLICY_DISALLOW_HTTPS_TO_HTTP;
	WinHttpSetOption(r.sesion, WINHTTP_OPTION_REDIRECT_POLICY, &politica, sizeof(politica));
	DWORD descompresion = WINHTTP_DECOMPRESSION_FLAG_ALL;
	WinHttpSetOption(r.sesion, WINHTTP_OPTION_DECOMPRESSION, &descompresion, sizeof(descompresion));

	r.conexion.h = WinHttpConnect(r.sesion, u.host.c_str(), u.puerto, 0);
	if (!r.conexion) {
		throw Error(XT_E_NETWORK, error_winhttp("No se pudo conectar"));
	}
	r.peticion.h = WinHttpOpenRequest(r.conexion, L"GET", u.ruta.c_str(), nullptr, WINHTTP_NO_REFERER,
		WINHTTP_DEFAULT_ACCEPT_TYPES, WINHTTP_FLAG_SECURE);
	if (!r.peticion) {
		throw Error(XT_E_NETWORK, error_winhttp("No se pudo crear la petición"));
	}
	if (c) {
		r.c = c;
		registro().registrar(c, r.peticion.h);
	}
	BOOL ok = WinHttpSendRequest(r.peticion, cabeceras_extra.empty() ? WINHTTP_NO_ADDITIONAL_HEADERS : cabeceras_extra.c_str(),
		cabeceras_extra.empty() ? 0 : static_cast<DWORD>(-1L), WINHTTP_NO_REQUEST_DATA, 0, 0, 0);
	if (ok) {
		ok = WinHttpReceiveResponse(r.peticion, nullptr);
	}
	if (!ok) {
		comprobar_cancelacion(c);
		throw Error(XT_E_NETWORK, error_winhttp("Error de red"));
	}
	DWORD estado = 0;
	DWORD tam = sizeof(estado);
	WinHttpQueryHeaders(r.peticion, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX,
		&estado, &tam, WINHTTP_NO_HEADER_INDEX);
	r.estado = estado;
	const std::string lon = cabecera(r.peticion, WINHTTP_QUERY_CONTENT_LENGTH);
	r.longitud = lon.empty() ? 0 : std::strtoull(lon.c_str(), nullptr, 10);
	r.etag = cabecera(r.peticion, WINHTTP_QUERY_ETAG);
	r.rango = cabecera(r.peticion, WINHTTP_QUERY_CONTENT_RANGE);

	// URL final tras las redirecciones: debe seguir siendo HTTPS y de un dominio permitido.
	DWORD tamUrl = 0;
	WinHttpQueryOption(r.peticion, WINHTTP_OPTION_URL, nullptr, &tamUrl);
	if (tamUrl) {
		std::wstring w(tamUrl / sizeof(wchar_t), L'\0');
		if (WinHttpQueryOption(r.peticion, WINHTTP_OPTION_URL, w.data(), &tamUrl)) {
			w.resize(wcsnlen(w.c_str(), w.size()));
			r.url_final = a_utf8(w);
		}
	}
	if (r.url_final.empty()) {
		r.url_final = url;
	}
	try {
		validar_url(r.url_final);
	} catch (...) {
		throw Error(XT_E_NETWORK, "Redirección a un destino no permitido: " + r.url_final);
	}
}

/// Lee un bloque. Devuelve 0 al terminar.
DWORD leer(Respuesta& r, char* buf, DWORD n, const Cancelacion* c) {
	comprobar_cancelacion(c);
	DWORD leidos = 0;
	if (!WinHttpReadData(r.peticion, buf, n, &leidos)) {
		comprobar_cancelacion(c);
		throw Error(XT_E_NETWORK, error_winhttp("Descarga interrumpida"));
	}
	return leidos;
}

void error_http(const Respuesta& r, const std::string& url) {
	if (r.estado == 404 || r.estado == 410) {
		throw Error(XT_E_NOT_FOUND, "El recurso ya no existe en el servidor (HTTP " + std::to_string(r.estado) + "): " + url);
	}
	throw Error(XT_E_NETWORK, "Respuesta HTTP " + std::to_string(r.estado) + " al descargar " + url);
}

} // namespace

void red_abortar(const Cancelacion* c) {
	registro().abortar(c);
}

void validar_url(const std::string& url) {
	if (!empieza_por(minusculas_ascii(url.substr(0, 8)), "https://")) {
		throw Error(XT_E_INVALID_ARG, "Solo se permiten descargas HTTPS: " + url);
	}
	const std::string host = host_de(url);
	if (host.empty() || !dominio_permitido(host)) {
		throw Error(XT_E_INVALID_ARG, "Dominio no permitido para descargas: " + host);
	}
	if (url.find_first_of(" \r\n\t") != std::string::npos) {
		throw Error(XT_E_INVALID_ARG, "URL con caracteres no válidos.");
	}
}

std::string http_get_texto(const std::string& url, uint64_t max_bytes, const Cancelacion* c) {
	Respuesta r;
	abrir(r, url, L"", c);
	if (r.estado != 200) {
		error_http(r, url);
	}
	std::string datos;
	std::vector<char> buf(64 * 1024);
	for (;;) {
		DWORD n = leer(r, buf.data(), static_cast<DWORD>(buf.size()), c);
		if (n == 0) {
			break;
		}
		datos.append(buf.data(), n);
		if (datos.size() > max_bytes) {
			throw Error(XT_E_CORRUPT, "La respuesta supera el tamaño máximo esperado: " + url);
		}
	}
	return datos;
}

std::string http_get_cola(const std::string& url, uint32_t n, uint64_t* total, const Cancelacion* c) {
	Respuesta r;
	abrir(r, url, L"Range: bytes=-" + std::to_wstring(n) + L"\r\n", c);
	if (r.estado != 206 && r.estado != 200) {
		error_http(r, url);
	}
	if (total) {
		*total = 0;
		const auto barra = r.rango.rfind('/');
		if (barra != std::string::npos) {
			*total = std::strtoull(r.rango.c_str() + barra + 1, nullptr, 10);
		} else if (r.estado == 200) {
			*total = r.longitud;
		}
	}
	std::string datos;
	std::vector<char> buf(64 * 1024);
	for (;;) {
		DWORD k = leer(r, buf.data(), static_cast<DWORD>(buf.size()), c);
		if (k == 0) {
			break;
		}
		datos.append(buf.data(), k);
		if (r.estado == 200 && datos.size() > 8u * 1024 * 1024) {
			// El servidor ignoró Range: no se descarga el archivo entero solo para sondear.
			throw Error(XT_E_NETWORK, "El servidor no admite peticiones parciales: " + url);
		}
	}
	if (r.estado == 200 && datos.size() > n) {
		datos = datos.substr(datos.size() - n);
	}
	return datos;
}

ResultadoDescarga http_descargar(const std::string& url, const fs::path& destino, const OpcionesDescarga& op) {
	fs::path parcial = destino;
	parcial += L".part";
	fs::path meta = destino;
	meta += L".part.meta";
	std::error_code ec;
	fs::create_directories(destino.parent_path(), ec);

	// ¿Se puede reanudar? El metadato guarda URL y ETag de la descarga anterior.
	uint64_t ya = 0;
	std::string etag_previo;
	if (op.reanudar && fs::exists(parcial, ec) && fs::exists(meta, ec)) {
		try {
			std::string m = leer_archivo(meta, 64 * 1024);
			const auto salto = m.find('\n');
			if (salto != std::string::npos && m.substr(0, salto) == url) {
				etag_previo = recortar(m.substr(salto + 1));
				if (!etag_previo.empty()) {
					ya = fs::file_size(parcial, ec);
				}
			}
		} catch (...) {
			ya = 0;
		}
	}
	if (ya == 0) {
		fs::remove(parcial, ec);
		fs::remove(meta, ec);
	}

	std::wstring cab;
	if (ya > 0) {
		cab = L"Range: bytes=" + std::to_wstring(ya) + L"-\r\nIf-Range: " + a_wide(etag_previo) + L"\r\n";
	}
	Respuesta r;
	abrir(r, url, cab, op.cancelacion);

	ResultadoDescarga res;
	res.url_final = r.url_final;
	res.etag = r.etag;
	uint64_t total = 0;
	bool anexar = false;
	if (r.estado == 206 && ya > 0) {
		anexar = true;
		res.reanudada = true;
		const auto barra = r.rango.rfind('/');
		if (barra != std::string::npos) {
			total = std::strtoull(r.rango.c_str() + barra + 1, nullptr, 10);
		}
	} else if (r.estado == 200) {
		ya = 0;
		total = r.longitud;
	} else if (r.estado == 416 && ya > 0) {
		// Rango no satisfacible: el parcial no vale. Se reinicia la próxima vez.
		fs::remove(parcial, ec);
		fs::remove(meta, ec);
		throw Error(XT_E_NETWORK, "La descarga parcial no es válida; vuelva a intentarlo.");
	} else {
		error_http(r, url);
	}
	if (op.tamano_esperado && total && total != op.tamano_esperado) {
		throw Error(XT_E_CORRUPT, "El tamaño anunciado por el servidor no coincide con el catálogo.");
	}
	if (total > op.max_bytes) {
		throw Error(XT_E_CORRUPT, "El archivo supera el tamaño máximo permitido.");
	}
	// Espacio en disco: el archivo más un margen para extraer y convertir.
	if (total) {
		const uint64_t necesario = (total - ya) + total * 2;
		if (espacio_libre(destino.parent_path()) < necesario) {
			throw Error(XT_E_DISK_FULL, "Espacio en disco insuficiente para descargar e instalar el modelo.");
		}
	}
	if (!r.etag.empty()) {
		escribir_atomico(meta, url + "\n" + r.etag);
	}

	std::ofstream f(parcial, std::ios::binary | (anexar ? std::ios::app : std::ios::trunc));
	if (!f) {
		throw Error(XT_E_IO, "No se puede escribir el archivo temporal de descarga.");
	}
	ProgresoDescarga pg;
	pg.recibidos = ya;
	pg.total = total;
	double t0 = reloj_ms();
	double t_ultimo = t0;
	uint64_t bytes_ventana = 0;
	std::vector<char> buf(256 * 1024);
	for (;;) {
		DWORD n = leer(r, buf.data(), static_cast<DWORD>(buf.size()), op.cancelacion);
		if (n == 0) {
			break;
		}
		f.write(buf.data(), n);
		if (!f) {
			throw Error(XT_E_DISK_FULL, "Error al escribir la descarga (¿disco lleno?).");
		}
		pg.recibidos += n;
		bytes_ventana += n;
		if (pg.recibidos > op.max_bytes || (total && pg.recibidos > total)) {
			throw Error(XT_E_CORRUPT, "El servidor envió más datos de los anunciados.");
		}
		const double ahora = reloj_ms();
		if (ahora - t_ultimo >= 250.0) {
			const double inst = bytes_ventana * 1000.0 / (ahora - t_ultimo);
			pg.velocidad = pg.velocidad <= 0 ? inst : pg.velocidad * 0.7 + inst * 0.3;
			bytes_ventana = 0;
			t_ultimo = ahora;
			if (op.progreso) {
				op.progreso(pg);
			}
		}
	}
	f.close();
	if (total && pg.recibidos != total) {
		throw Error(XT_E_NETWORK, "Descarga incompleta: se recibieron " + std::to_string(pg.recibidos) + " de " +
			std::to_string(total) + " bytes.");
	}
	if (op.progreso) {
		op.progreso(pg);
	}
	fs::remove(destino, ec);
	fs::rename(parcial, destino, ec);
	if (ec) {
		throw Error(XT_E_IO, "No se pudo completar el archivo descargado: " + ec.message());
	}
	fs::remove(meta, ec);
	res.tamano = pg.recibidos;
	return res;
}

} // namespace xt
