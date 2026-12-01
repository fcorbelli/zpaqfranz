@echo off
setlocal
:: inject.bat zpaqfranz.cpp NEW.cpp
:: Put the modules made by build.bat (64 and 32 bit), with their SHA-256 and their version, into a COPY of
:: zpaqfranz.cpp. The source is only read, and NEW.cpp must not be there. See SFX.md
set "SFXVERSION=66.1"

if "%~2"=="" (
	echo Usage: inject.bat zpaqfranz.cpp NEW.cpp
	exit /b 2
)
set "B=%~dp0build"
if not exist "%B%\sfxtool.exe" (
	echo ERROR: run build.bat first
	exit /b 2
)
"%B%\sfxtool.exe" inject "%~1" "%~2" %SFXVERSION% "%B%\zsfx.exe" "%B%\zsfx.zpaq" "%B%\zsfx32.exe" "%B%\zsfx32.zpaq"
if errorlevel 1 exit /b 2
"%B%\sfxtool.exe" verify "%~2" "%B%\zsfx.exe" "%B%\zsfx32.exe"
exit /b %ERRORLEVEL%
