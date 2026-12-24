// tareas.cpp - Implementación del gestor de tareas.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
#include "tareas.h"

#include <algorithm>
#include <cmath>

#include "red.h"

namespace xt {

void Tarea::etapa(const std::string& e, const std::string& mensaje) {
	std::lock_guard<std::mutex> l(m_);
	etapa_ = e;
	mensaje_ = mensaje;
}

void Tarea::bytes(uint64_t recibidos, uint64_t total, double velocidad) {
	std::lock_guard<std::mutex> l(m_);
	recibidos_ = recibidos;
	total_ = total;
	velocidad_ = velocidad;
	if (total) {
		fraccion_ = static_cast<double>(recibidos) / static_cast<double>(total);
	}
}

void Tarea::fraccion(double f, const std::string& mensaje) {
	std::lock_guard<std::mutex> l(m_);
	fraccion_ = f;
	if (!mensaje.empty()) {
		mensaje_ = mensaje;
	}
}

void Tarea::dato(const std::string& clave, const nlohmann::json& v) {
	std::lock_guard<std::mutex> l(m_);
	datos_[clave] = v;
}

nlohmann::json Tarea::a_json() const {
	static const char* estados[] = {"queued", "running", "done", "cancelled", "failed", "paused"};
	std::lock_guard<std::mutex> l(m_);
	nlohmann::json j;
	j["schema"] = 1;
	j["id"] = id;
	j["group"] = grupo;
	j["kind"] = tipo;
	j["target"] = objetivo;
	const int e = estado.load();
	j["state"] = estados[std::clamp(e, 0, 5)];
	j["resumable"] = tipo == "download" && (e == XT_JOB_PAUSED || e == XT_JOB_FAILED || e == XT_JOB_CANCELLED);
	j["pausable"] = tipo == "download" && e <= XT_JOB_RUNNING;
	j["state_code"] = e;
	j["stage"] = etapa_;
	j["message"] = mensaje_;
	j["bytes"] = recibidos_;
	j["total"] = total_;
	j["speed"] = std::round(velocidad_);
	j["fraction"] = std::round(fraccion_ * 10000.0) / 10000.0;
	if (velocidad_ > 1 && total_ > recibidos_) {
		j["eta_s"] = std::round(static_cast<double>(total_ - recibidos_) / velocidad_);
	} else {
		j["eta_s"] = nullptr;
	}
	j["error_code"] = codigo;
	j["error"] = error;
	j["elapsed_ms"] = std::round((t_fin > 0 ? t_fin : (t_inicio > 0 ? reloj_ms() : t_inicio)) - (t_inicio > 0 ? t_inicio : 0));
	j["data"] = datos_;
	return j;
}

GestorTareas::GestorTareas() = default;

GestorTareas::~GestorTareas() {
	apagar();
	esperar_fin();
}

void GestorTareas::configurar(size_t paralelas) {
	std::lock_guard<std::mutex> l(m_);
	paralelas_ = std::clamp<size_t>(paralelas, 1, 6);
	cv_.notify_all();
}

int64_t GestorTareas::nuevo_grupo() {
	return siguiente_++;
}

void GestorTareas::asegurar_hilos_locked() {
	// Los hilos se crean bajo demanda (nunca en DllMain) y se reutilizan.
	while (hilos_.size() < paralelas_) {
		hilos_.emplace_back([this] { bucle(); });
	}
}

int64_t GestorTareas::lanzar(const std::string& tipo, const std::string& objetivo, int64_t grupo, std::function<void(Tarea&)> f) {
	std::lock_guard<std::mutex> l(m_);
	if (apagando_) {
		throw Error(XT_E_SHUTDOWN, "La instancia se está cerrando.");
	}
	auto t = std::make_shared<Tarea>();
	t->id = siguiente_++;
	t->grupo = grupo ? grupo : t->id;
	t->tipo = tipo;
	t->objetivo = objetivo;
	t->t_creada = reloj_ms();
	tareas_[t->id] = t;
	cola_.push_back({t, std::move(f)});
	asegurar_hilos_locked();
	cv_.notify_one();
	return t->id;
}

void GestorTareas::bucle() {
	for (;;) {
		Pendiente p;
		{
			std::unique_lock<std::mutex> l(m_);
			cv_.wait(l, [&] { return apagando_ || (!cola_.empty() && ejecutando_ < paralelas_); });
			if (apagando_ && cola_.empty()) {
				return;
			}
			if (cola_.empty()) {
				continue;
			}
			p = std::move(cola_.front());
			cola_.pop_front();
			++ejecutando_;
			p.tarea->estado = XT_JOB_RUNNING;  // con el cerrojo: desde aquí ya no se puede sacar de la cola
		}
		Tarea& t = *p.tarea;
		auto fijar = [&t](xt_status c, const std::string& e) {
			std::lock_guard<std::mutex> g(t.m_);
			t.codigo = c;
			t.error = e;
		};
		if (t.cancelacion.load()) {
			fijar(t.pausar.load() ? XT_OK : XT_E_CANCELLED, "");
			t.etapa(t.pausar.load() ? "pausado" : "cancelado");
			t.t_fin = reloj_ms();
			t.estado = t.pausar.load() ? XT_JOB_PAUSED : XT_JOB_CANCELLED;
		} else {
			t.t_inicio = reloj_ms();
			try {
				p.f(t);
				if (t.cancelacion.load()) {
					throw Error(XT_E_CANCELLED, "Operación cancelada.");
				}
				t.etapa("terminado");
				t.fraccion(1.0);
				t.estado = XT_JOB_DONE;
			} catch (const Error& e) {
				if (e.codigo() == XT_E_CANCELLED && t.pausar.load()) {
					fijar(XT_OK, "");
					t.etapa("pausado", "Descarga en pausa; lo descargado se conserva.");
					t.estado = XT_JOB_PAUSED;
				} else {
					fijar(e.codigo(), e.what());
					t.etapa(e.codigo() == XT_E_CANCELLED ? "cancelado" : "error", e.what());
					t.estado = e.codigo() == XT_E_CANCELLED ? XT_JOB_CANCELLED : XT_JOB_FAILED;
				}
			} catch (const std::bad_alloc&) {
				fijar(XT_E_NOMEM, "Memoria insuficiente.");
				t.etapa("error", "Memoria insuficiente.");
				t.estado = XT_JOB_FAILED;
			} catch (const std::exception& e) {
				fijar(XT_E_INTERNAL, e.what());
				t.etapa("error", e.what());
				t.estado = XT_JOB_FAILED;
			} catch (...) {
				fijar(XT_E_INTERNAL, "Error desconocido.");
				t.etapa("error", "Error desconocido.");
				t.estado = XT_JOB_FAILED;
			}
			t.t_fin = reloj_ms();
		}
		{
			std::lock_guard<std::mutex> l(m_);
			--ejecutando_;
		}
		cv_.notify_all();
	}
}

nlohmann::json GestorTareas::listar() const {
	std::lock_guard<std::mutex> l(m_);
	nlohmann::json j;
	j["schema"] = 1;
	j["tasks"] = nlohmann::json::array();
	for (const auto& [id, t] : tareas_) {
		j["tasks"].push_back(t->a_json());
	}
	return j;
}

bool GestorTareas::estado(int64_t id, nlohmann::json& salida) const {
	std::lock_guard<std::mutex> l(m_);
	auto it = tareas_.find(id);
	if (it == tareas_.end()) {
		return false;
	}
	salida = it->second->a_json();
	return true;
}

void GestorTareas::quitar_de_cola_locked(const std::shared_ptr<Tarea>& t) {
	// Así se puede reanudar en el momento, sin esperar a que le llegue el turno.
	std::erase_if(cola_, [&](const Pendiente& p) { return p.tarea == t; });
}

size_t GestorTareas::cancelar(int64_t id) {
	std::lock_guard<std::mutex> l(m_);
	size_t n = 0;
	for (auto& [tid, t] : tareas_) {
		if ((tid == id || t->grupo == id) && t->estado.load() <= XT_JOB_RUNNING) {
			t->cancelacion = true;
			red_abortar(&t->cancelacion);
			if (t->estado.load() == XT_JOB_QUEUED) {
				t->estado = XT_JOB_CANCELLED;
				t->codigo = XT_E_CANCELLED;
				t->etapa("cancelado");
				t->t_fin = reloj_ms();
				quitar_de_cola_locked(t);
			}
			++n;
		}
	}
	cv_.notify_all();
	return n;
}

size_t GestorTareas::pausar(int64_t id) {
	std::lock_guard<std::mutex> l(m_);
	size_t n = 0;
	for (auto& [tid, t] : tareas_) {
		if ((tid == id || t->grupo == id) && t->tipo == "download" && t->estado.load() <= XT_JOB_RUNNING) {
			t->pausar = true;
			t->cancelacion = true;
			red_abortar(&t->cancelacion);
			if (t->estado.load() == XT_JOB_QUEUED) {
				t->estado = XT_JOB_PAUSED;
				t->etapa("pausado", "Descarga en pausa.");
				t->t_fin = reloj_ms();
				quitar_de_cola_locked(t);
			}
			++n;
		}
	}
	cv_.notify_all();
	return n;
}

size_t GestorTareas::limpiar(const std::string& filtro) {
	std::lock_guard<std::mutex> l(m_);
	size_t n = 0;
	for (auto it = tareas_.begin(); it != tareas_.end();) {
		const int e = it->second->estado.load();
		bool quitar = false;
		if (filtro == "done") {
			quitar = e == XT_JOB_DONE;
		} else if (filtro == "failed") {
			quitar = e == XT_JOB_FAILED || e == XT_JOB_CANCELLED;
		} else if (filtro == "paused") {
			quitar = e == XT_JOB_PAUSED;
		} else if (filtro == "all") {
			quitar = e >= XT_JOB_DONE;
		}
		bool en_cola = false;
		for (const auto& p : cola_) {
			en_cola = en_cola || p.tarea == it->second;
		}
		if (quitar && !en_cola) {
			it = tareas_.erase(it);
			++n;
		} else {
			++it;
		}
	}
	return n;
}

bool GestorTareas::retirar(int64_t id, std::string& tipo, std::string& objetivo, int64_t& grupo) {
	std::lock_guard<std::mutex> l(m_);
	auto it = tareas_.find(id);
	if (it == tareas_.end() || it->second->estado.load() < XT_JOB_DONE || it->second->estado.load() == XT_JOB_DONE) {
		return false;
	}
	for (const auto& p : cola_) {
		if (p.tarea == it->second) {
			return false;
		}
	}
	tipo = it->second->tipo;
	objetivo = it->second->objetivo;
	grupo = it->second->grupo;
	tareas_.erase(it);
	return true;
}

void GestorTareas::olvidar_descargas(const std::string& objetivo) {
	std::lock_guard<std::mutex> l(m_);
	std::erase_if(tareas_, [&](const auto& par) {
		const auto& t = par.second;
		const int e = t->estado.load();
		return t->tipo == "download" && t->objetivo == objetivo && (e == XT_JOB_PAUSED || e == XT_JOB_FAILED || e == XT_JOB_CANCELLED) &&
			std::none_of(cola_.begin(), cola_.end(), [&](const Pendiente& p) { return p.tarea == t; });
	});
}

void GestorTareas::limpiar_terminadas() {
	std::lock_guard<std::mutex> l(m_);
	for (auto it = tareas_.begin(); it != tareas_.end();) {
		if (it->second->estado.load() >= XT_JOB_DONE) {
			// Las tareas canceladas aún en la cola se retiran al llegar a un hilo.
			bool en_cola = false;
			for (const auto& p : cola_) {
				en_cola = en_cola || p.tarea == it->second;
			}
			if (!en_cola) {
				it = tareas_.erase(it);
				continue;
			}
		}
		++it;
	}
}

bool GestorTareas::apagar() {
	{
		std::lock_guard<std::mutex> l(m_);
		apagando_ = true;
		for (auto& [id, t] : tareas_) {
			if (t->estado.load() <= XT_JOB_RUNNING) {
				t->cancelacion = true;
				red_abortar(&t->cancelacion);
			}
		}
		for (auto& p : cola_) {
			p.tarea->estado = XT_JOB_CANCELLED;
			p.tarea->codigo = XT_E_CANCELLED;
		}
		cola_.clear();
	}
	cv_.notify_all();
	return !activas();
}

bool GestorTareas::activas() const {
	std::lock_guard<std::mutex> l(m_);
	return ejecutando_ > 0;
}

void GestorTareas::esperar_fin() {
	std::vector<std::thread> hilos;
	{
		std::lock_guard<std::mutex> l(m_);
		hilos.swap(hilos_);
	}
	cv_.notify_all();
	for (auto& h : hilos) {
		if (h.joinable()) {
			h.join();
		}
	}
}

bool GestorTareas::objetivo_en_curso(const std::string& objetivo) const {
	std::lock_guard<std::mutex> l(m_);
	for (const auto& [id, t] : tareas_) {
		if (t->objetivo == objetivo && t->estado.load() <= XT_JOB_RUNNING) {
			return true;
		}
	}
	return false;
}

} // namespace xt
