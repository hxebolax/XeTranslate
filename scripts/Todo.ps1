# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Reproduce todo desde un árbol limpio: adjuntos, dependencias, DLL, pruebas y paquete.
.EXAMPLE
	powershell -ExecutionPolicy Bypass -File scripts\Todo.ps1            # con red (prepara adjuntos)
	powershell -ExecutionPolicy Bypass -File scripts\Todo.ps1 -SinRed    # con adjuntos ya preparados
#>
param([switch]$SinRed, [switch]$SinPruebas)
$ErrorActionPreference = "Stop"
$s = $PSScriptRoot
& "$s\PrepararAdjuntos.ps1" -Modo ($(if ($SinRed) { "SinRed" } else { "Minimo" }))
& "$s\CompilarDependencias.ps1"
& "$s\Compilar.ps1"
& "$s\Empaquetar.ps1"
if (-not $SinPruebas) { & "$s\Probar.ps1" }
