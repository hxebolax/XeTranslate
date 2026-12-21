// xt_pruebas.cpp - Herramienta nativa mínima de pruebas de XeTranslate.dll (solo desarrollo).
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
// Uso:
//   xt_pruebas <carpeta_datos> caps
//   xt_pruebas <carpeta_datos> instalar <id_modelo> <archivo>
//   xt_pruebas <carpeta_datos> traducir <origen> <destino> <texto>
//   xt_pruebas <carpeta_datos> detectar <texto>
//   xt_pruebas <carpeta_datos> estres <origen> <destino> <n>
#include <windows.h>

#include <chrono>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>

#include "XeTranslate.h"

static std::string utf8(const wchar_t* w) {
	int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, nullptr, 0, nullptr, nullptr);
	std::string s(n > 0 ? n - 1 : 0, '\0');
	WideCharToMultiByte(CP_UTF8, 0, w, -1, s.data(), n, nullptr, nullptr);
	return s;
}

static void imprimir_error() {
	char* e = nullptr;
	xt_last_error(&e);
	std::printf("ERROR: %s\n", e ? e : "?");
	xt_free_buffer(e);
}

int wmain(int argc, wchar_t** argv) {
	SetConsoleOutputCP(CP_UTF8);
	if (argc < 3) {
		std::printf("Uso: xt_pruebas <datos> <orden> [args]\n");
		return 2;
	}
	std::string datos = utf8(argv[1]);
	std::string orden = utf8(argv[2]);
	xt_create_options o{};
	o.struct_size = sizeof(o);
	o.abi_version = XT_ABI_VERSION;
	o.data_dir = datos.c_str();
	xt_handle h = nullptr;
	if (xt_create(&o, &h) != XT_OK) {
		imprimir_error();
		return 1;
	}
	int rc = 0;
	char* out = nullptr;
	char* info = nullptr;
	if (orden == "caps") {
		if (xt_capabilities(h, &out) == XT_OK) {
			std::printf("%s\n", out);
		}
		xt_free_buffer(out);
		std::printf("%s\n", xt_version_string());
	} else if (orden == "instalar" && argc >= 5) {
		std::string id = utf8(argv[3]);
		std::string archivo = utf8(argv[4]);
		int64_t t = 0;
		if (xt_install(h, id.c_str(), archivo.c_str(), &t) != XT_OK) {
			imprimir_error();
			rc = 1;
		} else {
			for (;;) {
				char* st = nullptr;
				xt_task_status(h, t, &st);
				std::string s = st ? st : "";
				xt_free_buffer(st);
				if (s.find("\"state\":\"done\"") != std::string::npos || s.find("\"state\":\"failed\"") != std::string::npos ||
					s.find("\"state\":\"cancelled\"") != std::string::npos) {
					std::printf("%s\n", s.c_str());
					rc = s.find("\"state\":\"done\"") != std::string::npos ? 0 : 1;
					break;
				}
				std::this_thread::sleep_for(std::chrono::milliseconds(500));
			}
		}
	} else if (orden == "traducir" && argc >= 6) {
		std::string src = utf8(argv[3]);
		std::string tgt = utf8(argv[4]);
		std::string texto = utf8(argv[5]);
		auto t0 = std::chrono::steady_clock::now();
		if (xt_translate(h, texto.c_str(), -1, src.c_str(), tgt.c_str(), XT_TF_DEFAULTS, &out, &info) != XT_OK) {
			imprimir_error();
			rc = 1;
		} else {
			auto ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
			std::printf("%s\n%s\n(%.1f ms)\n", out, info, ms);
		}
		xt_free_buffer(out);
		xt_free_buffer(info);
	} else if (orden == "detectar" && argc >= 4) {
		std::string texto = utf8(argv[3]);
		if (xt_detect(h, texto.c_str(), -1, nullptr, &out) == XT_OK) {
			std::printf("%s\n", out);
		} else {
			imprimir_error();
		}
		xt_free_buffer(out);
	} else if (orden == "estres" && argc >= 6) {
		std::string src = utf8(argv[3]);
		std::string tgt = utf8(argv[4]);
		int n = _wtoi(argv[5]);
		std::vector<std::thread> hilos;
		for (int k = 0; k < 4; ++k) {
			hilos.emplace_back([&, k] {
				for (int i = 0; i < n; ++i) {
					std::string t = "This is test number " + std::to_string(i) + " from thread " + std::to_string(k) + ".";
					const char* p = t.c_str();
					int64_t job = 0;
					if (xt_translate_async(h, &p, nullptr, 1, src.c_str(), tgt.c_str(), XT_TF_DEFAULTS, XT_PRIO_HIGH, k, &job) != XT_OK) {
						continue;
					}
					if (i % 3 == 0) {
						xt_cancel(h, job);
					}
					int32_t st = 0;
					xt_wait(h, job, 30000, &st);
					xt_release_job(h, job);
				}
			});
		}
		for (auto& t : hilos) {
			t.join();
		}
		xt_stats(h, &out);
		std::printf("%s\n", out);
		xt_free_buffer(out);
	} else {
		std::printf("Orden desconocida.\n");
		rc = 2;
	}
	int32_t idle = 0;
	xt_shutdown(h, &idle);
	xt_destroy(h);
	return rc;
}
