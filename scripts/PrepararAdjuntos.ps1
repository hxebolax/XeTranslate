# Copyright (C) 2026 Héctor J. Benítez Corredera. Licencia GPL-2.0-or-later.
<#
.SYNOPSIS
	Prepara la carpeta adjuntos: clona las dependencias en las revisiones fijadas y crea el entorno de herramientas.
.DESCRIPTION
	Idempotente: reutiliza clones existentes comprobando origen y commit; nunca borra cambios locales
	ni hace reset destructivo. Lee las revisiones de scripts/fuentes.lock.json.
	Modos:
	  -Modo Minimo        solo lo necesario para compilar la DLL y el complemento (por defecto).
	  -Modo Investigacion añade los repositorios de referencia (bergamot, firefox-translations-models...).
	  -Modo SinRed        no usa la red; solo verifica que todo lo necesario ya está presente.
#>
param(
	[ValidateSet("Minimo", "Investigacion", "SinRed")]
	[string]$Modo = "Minimo"
)
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$Adjuntos = Join-Path $Raiz "adjuntos"
$Repos = Join-Path $Adjuntos "repos"
foreach ($d in "repos", "descargas", "catalogos", "modelos", "herramientas", "dependencias", "licencias", "parches", "pruebas") {
	New-Item -ItemType Directory -Force (Join-Path $Adjuntos $d) | Out-Null
}

function Comprobar-Herramienta($nombre) {
	$c = Get-Command $nombre -ErrorAction SilentlyContinue
	if ($c) { Write-Host "  $nombre: $($c.Source)" } else { Write-Host "  $nombre: NO ENCONTRADO" }
	return [bool]$c
}
Write-Host "Herramientas:"
$okGit = Comprobar-Herramienta git
Comprobar-Herramienta cmake | Out-Null
Comprobar-Herramienta ninja | Out-Null
Comprobar-Herramienta python | Out-Null
Comprobar-Herramienta uv | Out-Null
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (Test-Path $vswhere) {
	$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
	Write-Host "  MSVC x64: $vs"
} else {
	Write-Host "  MSVC x64: NO ENCONTRADO (instale Visual Studio 2022/2026 con C++ de escritorio)"
}

$lock = Get-Content (Join-Path $PSScriptRoot "fuentes.lock.json") -Raw -Encoding UTF8 | ConvertFrom-Json

function Preparar-Repo($r) {
	$destino = Join-Path $Repos $r.nombre
	if (Test-Path (Join-Path $destino ".git")) {
		$origen = (git -C $destino remote get-url origin).Trim()
		$commit = (git -C $destino rev-parse HEAD).Trim()
		if ($origen -ne $r.url) { Write-Warning "$($r.nombre): origen distinto ($origen); no se toca." ; return }
		if ($commit -eq $r.commit) { Write-Host "  $($r.nombre): correcto ($commit)"; return }
		if ($Modo -eq "SinRed") { Write-Warning "$($r.nombre): commit $commit distinto de $($r.commit)"; return }
		$cambios = git -C $destino status --porcelain
		if ($cambios) { Write-Warning "$($r.nombre): hay cambios locales; no se cambia de revisión."; return }
		git -C $destino fetch --depth 1 origin $r.commit
		git -C $destino checkout --quiet $r.commit
		return
	}
	if ($Modo -eq "SinRed") { throw "Falta $($r.nombre) y el modo SinRed no permite descargar." }
	if ($r.nombre -like "*/*") { return }  # submódulos: los gestiona el repositorio padre
	New-Item -ItemType Directory -Force $destino | Out-Null
	git -C $destino init --quiet
	git -C $destino remote add origin $r.url
	git -C $destino fetch --depth 1 --filter=blob:none origin $r.commit
	git -C $destino checkout --quiet FETCH_HEAD
	if ($r.submodulos) {
		foreach ($s in $r.submodulos) { git -C $destino submodule update --init --depth 1 $s }
	}
}

if ($okGit) {
	Write-Host "Repositorios ($Modo):"
	foreach ($r in $lock.repos) { Preparar-Repo $r }
	if ($Modo -eq "Investigacion") {
		$env:GIT_LFS_SKIP_SMUDGE = "1"
		$extra = @(
			@{n = "bergamot-translator"; u = "https://github.com/browsermt/bergamot-translator.git"},
			@{n = "firefox-translations-models"; u = "https://github.com/mozilla/firefox-translations-models.git"},
			@{n = "translateLocally"; u = "https://github.com/XapaJIaMnu/translateLocally.git"},
			@{n = "OPUS-MT-train"; u = "https://github.com/Helsinki-NLP/OPUS-MT-train.git"}
		)
		foreach ($e in $extra) {
			$d = Join-Path $Repos $e.n
			if (-not (Test-Path $d)) { git clone --depth 1 --filter=blob:none --no-checkout $e.u $d; git -C $d sparse-checkout set --cone README.md models src app }
		}
	}
}

if ($Modo -ne "SinRed") {
	Write-Host "Entorno de herramientas de desarrollo (adjuntos/herramientas/venv)..."
	$env:UV_CACHE_DIR = Join-Path $Adjuntos "herramientas\uv-cache"
	$venv = Join-Path $Adjuntos "herramientas\venv"
	if (-not (Test-Path $venv)) { uv venv --python 3.13 $venv }
	uv pip install --python (Join-Path $venv "Scripts\python.exe") -q scons markdown "ctranslate2==4.6.0" "setuptools<80" numpy pyyaml sentencepiece "sacremoses==0.1.1" zstandard
	# Referencia de apply_bpe (argos-translate, MIT) para tests/python/comparar_moses.py.
	$ref = Join-Path $Adjuntos "herramientas\ref"
	New-Item -ItemType Directory -Force $ref | Out-Null
	if (-not (Test-Path (Join-Path $ref "apply_bpe.py"))) {
		Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/argosopentech/argos-translate/master/argostranslate/apply_bpe.py" -OutFile (Join-Path $ref "apply_bpe.py")
	}
}
Write-Host "Listo."
