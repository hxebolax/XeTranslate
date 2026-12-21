# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Compila XeTranslate.dll (Release x64) y la herramienta de pruebas nativa. No usa la red.
#>
param([int]$Paralelo = 6)
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$Msvc = Join-Path $PSScriptRoot "msvc.cmd"
Push-Location $Raiz
try {
	& cmd /c "`"$Msvc`" cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release"
	if ($LASTEXITCODE -ne 0) { throw "Configuración fallida" }
	for ($i = 1; $i -le 3; $i++) {
		& cmd /c "`"$Msvc`" cmake --build build --parallel $Paralelo"
		if ($LASTEXITCODE -eq 0) { break }
		if ($i -eq 3) { throw "Compilación fallida" }
		Write-Warning "Reintento de compilación ($i)"
	}
	$dll = Join-Path $Raiz "build\XeTranslate.dll"
	Write-Host ("XeTranslate.dll: {0:N1} MiB" -f ((Get-Item $dll).Length / 1MB))
	& cmd /c "`"$Msvc`" dumpbin /nologo /dependents build\XeTranslate.dll" | Select-String "\.dll" | ForEach-Object { Write-Host "  dependencia:$_" }
} finally {
	Pop-Location
}
