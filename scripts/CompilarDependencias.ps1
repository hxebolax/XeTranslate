# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Compila oneDNN, CTranslate2 y SentencePiece como bibliotecas estáticas x64 (/MT) en adjuntos/dependencias.
.DESCRIPTION
	No usa la red. Requiere adjuntos/repos preparado (PrepararAdjuntos.ps1). Idempotente: si una
	biblioteca ya existe se omite (use -Forzar para recompilar). Reintenta la compilación ante el
	fallo intermitente C1083 de MSVC al compilar en paralelo.
#>
param([switch]$Forzar, [int]$Paralelo = 8)
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$Msvc = Join-Path $PSScriptRoot "msvc.cmd"
$R = Join-Path $Raiz "adjuntos\repos"
$D = Join-Path $Raiz "adjuntos\dependencias"
New-Item -ItemType Directory -Force $D | Out-Null

function Ejecutar([string]$orden) {
	& cmd /c "`"$Msvc`" $orden"
	return $LASTEXITCODE
}
function Construir([string]$dir, [string]$extra = "") {
	for ($i = 1; $i -le 4; $i++) {
		if ((Ejecutar "cmake --build `"$dir`" --parallel $Paralelo $extra") -eq 0) { return }
		Write-Warning "Compilación fallida (intento $i); se reintenta."
	}
	throw "No se pudo compilar $dir"
}

if ($Forzar -or -not (Test-Path "$D\onednn\lib\dnnl.lib")) {
	Write-Host "== oneDNN (estático, secuencial, solo inferencia)"
	$o = "-DCMAKE_BUILD_TYPE=Release -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded -DCMAKE_POLICY_DEFAULT_CMP0091=NEW " +
		"-DDNNL_LIBRARY_TYPE=STATIC -DDNNL_CPU_RUNTIME=SEQ -DDNNL_GPU_RUNTIME=NONE -DDNNL_BUILD_TESTS=OFF -DDNNL_BUILD_EXAMPLES=OFF " +
		"-DDNNL_ENABLE_WORKLOAD=INFERENCE `"-DDNNL_ENABLE_PRIMITIVE=MATMUL;REORDER;INNER_PRODUCT`" -DONEDNN_BUILD_GRAPH=OFF " +
		"-DDNNL_ENABLE_JIT_PROFILING=OFF -DDNNL_ENABLE_ITT_TASKS=OFF"
	if ((Ejecutar "cmake -S `"$R\onednn`" -B `"$D\build-onednn`" -G Ninja $o -DCMAKE_INSTALL_PREFIX=`"$D\onednn`"") -ne 0) { throw "Configuración de oneDNN fallida" }
	Construir "$D\build-onednn"
	Ejecutar "cmake --install `"$D\build-onednn`"" | Out-Null
}

if ($Forzar -or -not (Test-Path "$D\ct2\lib\ctranslate2.lib")) {
	Write-Host "== CTranslate2 (estático, oneDNN, sin OpenMP)"
	$dnnl = ($D -replace "\\", "/")
	$o = "-DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_SHARED_LIBS=OFF -DWITH_MKL=OFF -DWITH_DNNL=ON " +
		"-DDNNL_INCLUDE_DIR=$dnnl/onednn/include -DDNNL_LIBRARY=$dnnl/onednn/lib/dnnl.lib -DOPENMP_RUNTIME=NONE -DBUILD_CLI=OFF -DENABLE_CPU_DISPATCH=ON"
	if ((Ejecutar "cmake -S `"$R\ctranslate2`" -B `"$D\build-ct2`" -G Ninja $o -DCMAKE_INSTALL_PREFIX=`"$D\ct2`"") -ne 0) { throw "Configuración de CTranslate2 fallida" }
	Construir "$D\build-ct2"
	Ejecutar "cmake --install `"$D\build-ct2`"" | Out-Null
}

if ($Forzar -or -not (Test-Path "$D\spm\lib\sentencepiece.lib")) {
	Write-Host "== SentencePiece (estático, /MT)"
	$o = "-DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_POLICY_DEFAULT_CMP0091=NEW " +
		"-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded -DSPM_ENABLE_SHARED=OFF -DSPM_BUILD_TEST=OFF"
	if ((Ejecutar "cmake -S `"$R\sentencepiece`" -B `"$D\build-spm`" -G Ninja $o -DCMAKE_INSTALL_PREFIX=`"$D\spm`"") -ne 0) { throw "Configuración de SentencePiece fallida" }
	Construir "$D\build-spm" "--target sentencepiece-static"
	New-Item -ItemType Directory -Force "$D\spm\lib" | Out-Null
	Copy-Item "$D\build-spm\src\sentencepiece.lib" "$D\spm\lib\" -Force
}
Write-Host "Dependencias listas en $D"
