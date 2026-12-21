// prueba_moses.cpp - Lee líneas UTF-8 y escribe, por línea: normalizado+tokenizado, BPE y destokenizado.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
// Uso: xt_prueba_moses <idioma_origen> <idioma_destino> <bpe.model> <entrada.txt> <salida.txt>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>

#include "moses.h"
#include "util.h"

int wmain(int argc, wchar_t** argv) {
	if (argc != 6) {
		std::printf("Uso: xt_prueba_moses <origen> <destino> <bpe.model> <entrada> <salida>\n");
		return 2;
	}
	try {
		xt::MosesTokenizador tok(xt::a_utf8(argv[1]));
		xt::MosesTokenizador det(xt::a_utf8(argv[2]));
		xt::Bpe bpe(xt::leer_archivo(argv[3]));
		std::ifstream in(argv[4], std::ios::binary);
		std::ofstream out(argv[5], std::ios::binary);
		std::string linea;
		while (std::getline(in, linea)) {
			if (!linea.empty() && linea.back() == '\r') {
				linea.pop_back();
			}
			auto tokens = tok.tokenizar(tok.normalizar(linea));
			auto piezas = bpe.segmentar(tokens);
			std::string a;
			std::string b;
			for (auto& t : tokens) a += (a.empty() ? "" : " ") + t;
			for (auto& p : piezas) b += (b.empty() ? "" : " ") + p;
			out << a << "\t" << b << "\t" << xt::destokenizar_bpe(det, piezas) << "\n";
		}
	} catch (const std::exception& e) {
		std::printf("ERROR: %s\n", e.what());
		return 1;
	}
	return 0;
}
