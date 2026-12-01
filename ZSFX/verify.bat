@echo off
setlocal
:: verify.bat zpaqfranz.cpp
:: Are the modules inside zpaqfranz.cpp exactly the ones made by build.bat (on your PC, from the sources)?
:: Exit code: 0 yes, byte by byte. 1 no. 2 error. See SFX.md

if "%~1"=="" (
	echo Usage: verify.bat zpaqfranz.cpp
	exit /b 2
)
set "B=%~dp0build"
if not exist "%B%\sfxtool.exe" (
	echo ERROR: run build.bat first
	exit /b 2
)
"%B%\sfxtool.exe" verify "%~1" "%B%\zsfx.exe" "%B%\zsfx32.exe"
exit /b %ERRORLEVEL%
