@echo off
setlocal
:: build.bat [folder of g++]
:: From the sources to the two SFX modules of zpaqfranz, in the folder build. See SFX.md
:: The default is c:\mingw32\bin (MinGW-W64 i686-7.3.0-release-win32-sjlj-rt_v5-rev0): it makes both the 64 and
:: the 32 bit module. ANOTHER COMPILER MAKES GOOD MODULES, BUT NOT THE SAME ONES (the SHA-256 will be different)

cd /d "%~dp0"
set "GCC=%~1"
if "%GCC%"=="" set "GCC=c:\mingw32\bin"
if not exist "%GCC%\g++.exe" (
	echo ERROR: g++.exe is not in "%GCC%"
	echo Usage: build.bat [folder of g++.exe]
	exit /b 2
)
:: only this compiler (and Windows), nothing else of your PATH. No flags from outside
set "PATH=%GCC%;%SystemRoot%\system32;%SystemRoot%"
set "CPATH="
set "C_INCLUDE_PATH="
set "CPLUS_INCLUDE_PATH="
set "LIBRARY_PATH="
set "GCC_EXEC_PREFIX="
set "COMPILER_PATH="

:: Just like zpaqfranz: 1 January 2025, 00:00:00 UTC. It would become __DATE__, that nobody uses here: the date
:: shown by the modules is ZSFX_DATE, in zsfx.cpp
set "SOURCE_DATE_EPOCH=1735689600"

echo === The compiler (it must be 7.3.0, i686-win32-sjlj-rev0)
"%GCC%\g++.exe" --version | findstr /c:"g++"
"%GCC%\ld.exe" --version | findstr /c:"GNU ld"

if exist build\ (
	del /q build\zpipe.exe build\sfxtool.exe build\zsfx.exe build\zsfx32.exe 2>nul
	del /q build\zsfx.zpaq build\zsfx32.zpaq build\zsfx.mime build\zsfx32.mime build\zsfx.back build\zsfx32.back 2>nul
)
if not exist build\ mkdir build

echo === The tools
"%GCC%\g++.exe" -m32 -O2 -s -static -frandom-seed=1234 -Wl,--no-insert-timestamp -Izpipe zpipe\zpipe.cpp zpipe\libzpaq.cpp -o build\zpipe.exe
if errorlevel 1 goto error
"%GCC%\g++.exe" -m32 -O2 -s -static -frandom-seed=1234 -Wl,--no-insert-timestamp -Izpipe sfxtool.cpp zpipe\libzpaq.cpp -o build\sfxtool.exe
if errorlevel 1 goto error

echo === The sources
build\sfxtool.exe check SHA256SUMS_sources.txt
if errorlevel 2 goto error
if errorlevel 1 goto sources

echo === The modules
:: -frandom-seed           no random names (as for zpaqfranz)
:: --no-insert-timestamp   this ld (2.30) does not know SOURCE_DATE_EPOCH, the date inside the .exe is 0
:: -flto                  32 bit ONLY: with this compiler it makes a 64 bit module that crashes at once
:: -pie -e mainCRTStartup  for a real ASLR: without, this ld does not write the .reloc section
set "COMMON=-Os -s -static -fno-rtti -Wl,--gc-sections -frandom-seed=1234 -Wl,--no-insert-timestamp -Wl,--nxcompat"
"%GCC%\g++.exe" -m64 %COMMON% -Wl,--dynamicbase,--high-entropy-va -Wl,-pie -Wl,-e,mainCRTStartup zsfx.cpp libzpaq.cpp -o build\zsfx.exe
if errorlevel 1 goto error
"%GCC%\g++.exe" -m32 %COMMON% -flto zsfx.cpp libzpaq.cpp -o build\zsfx32.exe
if errorlevel 1 goto error

echo === Compress (method 5 of libzpaq 7.15), decompress and compare
for %%m in (zsfx zsfx32) do (
	build\zpipe.exe -5 <build\%%m.exe >build\%%m.zpaq
	if errorlevel 1 goto error
	build\zpipe.exe -d <build\%%m.zpaq >build\%%m.back
	if errorlevel 1 goto error
	fc /b build\%%m.exe build\%%m.back >nul
	if errorlevel 1 goto error
	del /q build\%%m.back
	build\sfxtool.exe mime build\%%m.zpaq build\%%m.mime
	if errorlevel 1 goto error
)

echo === The results
build\sfxtool.exe check SHA256SUMS_build.txt
if errorlevel 2 goto error
if errorlevel 1 goto different
echo.
echo OK: everything is identical, byte by byte, to the official build
exit /b 0

:sources
echo.
echo ERROR: the sources are not the official ones (changed? CR/LF converted by git?). See SFX.md
exit /b 1

:different
echo.
echo *** DIFFERENT from the official build ***
echo The modules are in the folder build, but they are NOT the official ones. Is the compiler the right one? See SFX.md
exit /b 1

:error
echo.
echo ERROR: something went wrong, the modules are not good
exit /b 2
