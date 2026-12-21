# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Empaqueta el complemento .nvda-addon con la plantilla oficial (SCons) y lo verifica.
.DESCRIPTION
	Copia XeTranslate.dll, el cliente Python y los avisos de licencias al complemento, ejecuta SCons
	(entorno de adjuntos/herramientas) y comprueba que el único binario es XeTranslate.dll AMD64.
	La salida queda en dist/.
#>
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$Plugin = Join-Path $Raiz "nvda\addon\globalPlugins\xeTranslate"
Copy-Item (Join-Path $Raiz "build\XeTranslate.dll") $Plugin -Force
Copy-Item (Join-Path $Raiz "python\xetranslate.py") $Plugin -Force
Copy-Item (Join-Path $Raiz "licencias\AVISOS_TERCEROS.txt") (Join-Path $Raiz "nvda\addon\AVISOS_TERCEROS.txt") -Force
Get-ChildItem -Path (Join-Path $Raiz "nvda\addon") -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
$scons = Join-Path $Raiz "adjuntos\herramientas\venv\Scripts\scons.exe"
Push-Location (Join-Path $Raiz "nvda")
try {
	& $scons
	if ($LASTEXITCODE -ne 0) { throw "SCons falló" }
	& $scons pot
	$paquete = Get-ChildItem -Filter "*.nvda-addon" | Sort-Object LastWriteTime | Select-Object -Last 1
	New-Item -ItemType Directory -Force (Join-Path $Raiz "dist") | Out-Null
	Copy-Item $paquete.FullName (Join-Path $Raiz "dist") -Force
	Copy-Item (Get-ChildItem -Filter "*.pot" | Select-Object -Last 1).FullName (Join-Path $Raiz "dist") -Force -ErrorAction SilentlyContinue
} finally {
	Pop-Location
}
python -I (Join-Path $PSScriptRoot "verificar_paquete.py") (Join-Path $Raiz ("dist\" + $paquete.Name))
if ($LASTEXITCODE -ne 0) { throw "El paquete no supera la verificación" }
