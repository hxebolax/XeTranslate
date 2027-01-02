# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Ejecuta las pruebas automáticas (cliente Python, interceptor con NVDA simulado y verificación del paquete).
.DESCRIPTION
	Requiere build\XeTranslate.dll y la carpeta de datos de prueba con modelos instalados
	(por defecto adjuntos\pruebas\datos1; variable XT_DATOS para cambiarla). No usa la red.
#>
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "BuscarPython.ps1")
$python = Buscar-Python $Raiz "wx" "wxPython"
Write-Host "Python: $python"
Push-Location $Raiz
try {
	& $python -X utf8 -m unittest discover -s tests\python -p "test_*.py" -v
	if ($LASTEXITCODE -ne 0) { throw "Fallaron pruebas Python" }
	# Las mismas comprobaciones de diálogos con la interfaz en inglés (letras de acceso y Ctrl+H).
	$env:XT_IDIOMA = "en"
	& $python -X utf8 -m unittest discover -s tests\python -p "test_dialogos_wx.py"
	$codigo = $LASTEXITCODE
	Remove-Item Env:XT_IDIOMA
	if ($codigo -ne 0) { throw "Fallaron las pruebas de diálogos en inglés" }
	$paquete = Get-ChildItem dist\*.nvda-addon -ErrorAction SilentlyContinue | Select-Object -Last 1
	if ($paquete) {
		& $python -I scripts\verificar_paquete.py $paquete.FullName | Out-Null
		if ($LASTEXITCODE -ne 0) { throw "El paquete no supera la verificación" }
		Write-Host "Paquete verificado: $($paquete.Name)"
	}
	$datos = if ($env:XT_DATOS) { $env:XT_DATOS } else { Join-Path $Raiz "adjuntos\pruebas\datos1" }
	& build\xt_pruebas.exe $datos estres en es 100 | Select-Object -Last 3
} finally {
	Pop-Location
}
