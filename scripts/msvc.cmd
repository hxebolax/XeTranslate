@echo off
rem Ejecuta una orden dentro del entorno MSVC x64 (Visual Studio 2026 o 2022).
rem Uso: scripts\msvc.cmd <orden> [argumentos]
setlocal
set "VSDIR="
pushd "%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
for /f "usebackq tokens=*" %%i in (`.\vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
set "PATH=%CD%;%PATH%"
popd
if not defined VSDIR (
	echo No se encontro Visual Studio con las herramientas de C++ x64.
	exit /b 2
)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
if errorlevel 1 exit /b 3
%*
exit /b %errorlevel%
