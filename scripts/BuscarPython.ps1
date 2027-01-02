# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
# Función común de Empaquetar.ps1 y Probar.ps1: se carga con «. BuscarPython.ps1».

function Buscar-Python([string]$Raiz, [string]$Modulos, [string]$Paquetes) {
	# El primero que arranca y puede importar $Modulos. No basta con que exista: el entorno puede apuntar a un
	# Python desinstalado, y el "python" de WindowsApps solo abre la tienda.
	$ErrorActionPreference = "Continue"  # lo que escriban en la salida de error no detiene el script
	$candidatos = @((Join-Path $Raiz "adjuntos\herramientas\venv\Scripts\python.exe"))
	if (Get-Command py -ErrorAction SilentlyContinue) {
		$candidatos += @(& py -3.13 -c "import sys; print(sys.executable)" 2>$null)
	}
	$candidatos += @(Get-Command python -All -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
	foreach ($c in $candidatos) {
		if (-not $c -or -not (Test-Path $c)) { continue }
		& $c -c "import $Modulos" 2>$null | Out-Null
		if ($LASTEXITCODE -eq 0) { return $c }
	}
	throw "Hace falta Python 3.13 con estos paquetes: $Paquetes (py -3.13 -m pip install $Paquetes)"
}
