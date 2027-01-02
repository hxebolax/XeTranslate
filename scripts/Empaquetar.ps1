# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Empaqueta el complemento .nvda-addon con la plantilla oficial (SCons) y lo verifica.
.DESCRIPTION
	Copia XeTranslate.dll, el cliente Python y los avisos de licencias al complemento, ejecuta SCons
	(con el Python de adjuntos/herramientas o, si no funciona, el del sistema) y comprueba que el único binario es XeTranslate.dll AMD64.
	La salida queda en dist/.
#>
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$Plugin = Join-Path $Raiz "nvda\addon\globalPlugins\xeTranslate"

function Buscar-Python {
	# El primero que arranca y tiene SCons y Markdown. No basta con que exista: el entorno puede apuntar a un
	# Python desinstalado, y el "python" de WindowsApps solo abre la tienda.
	$ErrorActionPreference = "Continue"  # lo que escriban en la salida de error no detiene el script
	$candidatos = @((Join-Path $Raiz "adjuntos\herramientas\venv\Scripts\python.exe"))
	if (Get-Command py -ErrorAction SilentlyContinue) {
		$candidatos += @(& py -3.13 -c "import sys; print(sys.executable)" 2>$null)
	}
	$candidatos += @(Get-Command python -All -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
	foreach ($c in $candidatos) {
		if (-not $c -or -not (Test-Path $c)) { continue }
		& $c -c "import SCons, markdown" 2>$null | Out-Null
		if ($LASTEXITCODE -eq 0) { return $c }
	}
	throw "Hace falta Python 3.13 con SCons y Markdown: ejecute scripts\PrepararAdjuntos.ps1 o python -m pip install scons markdown"
}

$python = Buscar-Python
Write-Host "Python: $python"
Copy-Item (Join-Path $Raiz "build\XeTranslate.dll") $Plugin -Force
Copy-Item (Join-Path $Raiz "python\xetranslate.py") $Plugin -Force
Copy-Item (Join-Path $Raiz "licencias\AVISOS_TERCEROS.txt") (Join-Path $Raiz "nvda\addon\AVISOS_TERCEROS.txt") -Force
Get-ChildItem -Path (Join-Path $Raiz "nvda\addon") -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Push-Location (Join-Path $Raiz "nvda")
try {
	# SCons no siempre nota que solo ha cambiado la DLL: se quita el paquete de esta versión para rehacerlo.
	$version = [regex]::Match((Get-Content -Raw "buildVars.py"), 'addon_version="([^"]+)"').Groups[1].Value
	if (-not $version) { throw "No se encuentra la versión en buildVars.py" }
	$nombre = "xeTranslate-$version.nvda-addon"
	if (Test-Path $nombre) { Remove-Item $nombre }
	& $python -m SCons
	if ($LASTEXITCODE -ne 0) { throw "SCons falló" }
	& $python -m SCons pot
	$paquete = Get-Item $nombre
	New-Item -ItemType Directory -Force (Join-Path $Raiz "dist") | Out-Null
	Copy-Item $paquete.FullName (Join-Path $Raiz "dist") -Force
	Copy-Item (Get-ChildItem -Filter "*.pot" | Select-Object -Last 1).FullName (Join-Path $Raiz "dist") -Force -ErrorAction SilentlyContinue
} finally {
	Pop-Location
}
& $python -I (Join-Path $PSScriptRoot "verificar_paquete.py") (Join-Path $Raiz ("dist\" + $paquete.Name))
if ($LASTEXITCODE -ne 0) { throw "El paquete no supera la verificación" }
# La DLL del paquete tiene que ser la recién compilada.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead((Join-Path $Raiz ("dist\" + $paquete.Name)))
try {
	$flujo = $zip.GetEntry("globalPlugins/xeTranslate/XeTranslate.dll").Open()
	$dentro = (Get-FileHash -InputStream $flujo -Algorithm SHA256).Hash
	$flujo.Dispose()
} finally {
	$zip.Dispose()
}
if ($dentro -ne (Get-FileHash (Join-Path $Raiz "build\XeTranslate.dll") -Algorithm SHA256).Hash) { throw "El paquete lleva una DLL distinta de la compilada" }
