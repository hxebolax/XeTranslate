// moses.h - Tokenización Moses + BPE (subword-nmt) para los paquetes Argos que no usan SentencePiece.
// Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
//
// Reproduce exactamente la tubería de argostranslate.tokenizer.BPETokenizer:
//   MosesPunctNormalizer(origen).normalize -> MosesTokenizer(origen).tokenize (sacremoses 0.1.1,
//   valores por defecto: escape=True, sin división agresiva de guiones) -> BPE.segment_tokens
//   (separador "@@") ... traducción ... -> unir, quitar "@@ " -> MosesDetokenizer(destino).
// Las reglas son las de sacremoses (portadas a mano, sin expresiones regulares) y las clases de
// caracteres salen de sus tablas (src/moses_datos.inc), para obtener la misma salida.
#pragma once

#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

namespace xt {

class MosesTokenizador {
public:
	explicit MosesTokenizador(const std::string& idioma);
	std::string normalizar(const std::string& texto) const;
	std::vector<std::string> tokenizar(const std::string& texto) const;
	std::string destokenizar(const std::vector<std::string>& tokens) const;

private:
	std::string idioma_;
	std::vector<std::u32string> prefijos_;
	std::vector<std::u32string> solo_numericos_;
	bool cjk_ = false;
};

class Bpe {
public:
	/// Carga un archivo de códigos BPE de subword-nmt (versión 0.1 o 0.2).
	explicit Bpe(const std::string& contenido);
	std::vector<std::string> segmentar(const std::vector<std::string>& tokens) const;

private:
	std::vector<std::string> codificar(const std::u32string& palabra) const;
	struct HashPar {
		size_t operator()(const std::pair<std::u32string, std::u32string>& p) const noexcept;
	};
	std::unordered_map<std::pair<std::u32string, std::u32string>, size_t, HashPar> codigos_;
	int version_ = 2;
};

/// Une las piezas BPE ("@@ "), y destokeniza con Moses en el idioma destino.
std::string destokenizar_bpe(const MosesTokenizador& destino, const std::vector<std::string>& piezas);

} // namespace xt
