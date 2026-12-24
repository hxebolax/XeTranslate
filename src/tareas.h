// tareas.h - Tareas de mantenimiento en segundo plano (catálogo, descargas, instalación...).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Cada tarea pasa por estados XT_JOB_* y alcanza exactamente un estado terminal.
// El progreso se consulta (poll); la DLL nunca llama al cliente.
#pragma once

#include <atomic>
#include <condition_variable>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include <nlohmann/json.hpp>

#include "util.h"

namespace xt {

class Tarea {
public:
	int64_t id = 0;
	int64_t grupo = 0;
	std::string tipo;      // "catalog", "download", "install", "import", "export"
	std::string objetivo;  // id de modelo o ruta
	Cancelacion cancelacion{false};
	std::atomic<bool> pausar{false};   // la cancelación es una pausa (se conserva lo descargado)

	/// Actualiza la etapa visible: "en_cola", "descargando", "verificando", "extrayendo",
	/// "convirtiendo", "probando", "activando", "terminado"...
	void etapa(const std::string& e, const std::string& mensaje = "");
	void bytes(uint64_t recibidos, uint64_t total, double velocidad);
	void fraccion(double f, const std::string& mensaje = "");
	void dato(const std::string& clave, const nlohmann::json& v);
	nlohmann::json a_json() const;

	std::atomic<int> estado{XT_JOB_QUEUED};
	xt_status codigo = XT_OK;
	std::string error;
	double t_creada = 0;
	double t_inicio = 0;
	double t_fin = 0;

private:
	friend class GestorTareas;
	mutable std::mutex m_;
	std::string etapa_ = "en_cola";
	std::string mensaje_;
	uint64_t recibidos_ = 0;
	uint64_t total_ = 0;
	double velocidad_ = 0;
	double fraccion_ = 0;
	nlohmann::json datos_ = nlohmann::json::object();
};

class GestorTareas {
public:
	GestorTareas();
	~GestorTareas();
	void configurar(size_t paralelas);
	int64_t nuevo_grupo();
	/// Encola una tarea. La función recibe la tarea y lanza Error ante fallos.
	int64_t lanzar(const std::string& tipo, const std::string& objetivo, int64_t grupo, std::function<void(Tarea&)> f);
	nlohmann::json listar() const;
	bool estado(int64_t id, nlohmann::json& salida) const;
	/// Cancela una tarea o todas las de un grupo. Devuelve cuántas se cancelaron.
	size_t cancelar(int64_t id_o_grupo);
	void limpiar_terminadas();
	/// filtro: "done", "failed" (fallidas y canceladas), "paused" o "all" (todas las no activas).
	size_t limpiar(const std::string& filtro);
	/// Pausa una tarea de descarga o las de un grupo. Devuelve cuántas.
	size_t pausar(int64_t id_o_grupo);
	/// Datos de una tarea terminada (para reanudarla) y la quita del registro.
	bool retirar(int64_t id, std::string& tipo, std::string& objetivo, int64_t& grupo);
	/// Olvida las descargas pausadas, fallidas o canceladas de un modelo (las sustituye una descarga nueva).
	void olvidar_descargas(const std::string& objetivo);
	/// Cancela todo y deja de aceptar tareas. Devuelve true si no queda nada en ejecución.
	bool apagar();
	bool activas() const;
	void esperar_fin();
	/// Cierto si hay una tarea no terminada para ese objetivo (evita duplicar descargas).
	bool objetivo_en_curso(const std::string& objetivo) const;

private:
	void bucle();
	void asegurar_hilos_locked();
	void quitar_de_cola_locked(const std::shared_ptr<Tarea>& t);
	struct Pendiente {
		std::shared_ptr<Tarea> tarea;
		std::function<void(Tarea&)> f;
	};
	mutable std::mutex m_;
	std::condition_variable cv_;
	std::deque<Pendiente> cola_;
	std::map<int64_t, std::shared_ptr<Tarea>> tareas_;
	std::vector<std::thread> hilos_;
	size_t paralelas_ = 2;
	size_t ejecutando_ = 0;
	bool apagando_ = false;
	std::atomic<int64_t> siguiente_{1};
};

} // namespace xt
