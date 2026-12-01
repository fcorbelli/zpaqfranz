# The SFX modules of zpaqfranz: how to rebuild them, byte by byte

On Windows zpaqfranz makes self-extracting archives (`a ... -sfx`, `sfx`). To do so it has inside its source
(`zpaqfranz.cpp`) two small executables, the *modules*: one of 64 and one of 32 bit. They are
binary blobs, and nobody should have to trust a blob.

With the files of this folder, and **one** public compiler, anybody can:

1. **rebuild** the two modules from their sources, identical to the official ones, byte by byte
2. **verify** that the modules inside a `zpaqfranz.cpp` are exactly those
3. **inject** their own modules into a `zpaqfranz.cpp`

No Python, no MSYS2, no make: a Windows command prompt is enough. No executable is shipped here: the tools are built from
their sources too.

| | 64 bit | 32 bit |
|---|---|---|
| Module | `zsfx.exe` | `zsfx32.exe` |
| Version | 66.1 | 66.1 |
| Size | 275,456 | 176,128 |
| Compressed (`.zpaq`) | 92,509 | 67,911 |
| In base64, inside the source | 123,348 | 90,548 |

SHA-256 of the modules (they are in `zpaqfranz.cpp` too, as `zsfx_hash`)

```
37f9516391020b62003fa228c89a24bd081e603bb63ab8b73db0f16612025c75  zsfx.exe
0f5f98aa726f501458dc4544fe96f0970b37e48b5b8a3d1080c2bd582175f1cf  zsfx32.exe
```

## In short

```
build.bat
verify.bat c:\somewhere\zpaqfranz.cpp
```

If the first says `OK: everything is identical, byte by byte, to the official build` and the second
`OK: the modules in the source are exactly the ones you have built`, then the blobs in that source come from
the sources you have here.

## What is in this folder

| File | What |
|---|---|
| `zsfx.cpp` | The source of the module |
| `libzpaq.cpp`, `libzpaq.h` | libzpaq (Matt Mahoney), **cut down**, for the module. What is used only to compress is inside `#ifdef LIBZPAQ_COMPRESS`, that is never defined |
| `zpipe/zpipe.cpp` | The compressor of the modules (it is **not** inside zpaqfranz) |
| `zpipe/libzpaq.cpp`, `zpipe/libzpaq.h` | libzpaq 7.15, **complete**, for zpipe and sfxtool. The only change to the original is an end of line, in the header of `compress()` |
| `zpipe/COPYING` | The license (GPL v3) of zpipe |
| `sfxtool.cpp` | SHA-256, base64, inject, extract, verify |
| `build.bat` | It does everything: tools, modules, compression, base64, and checks the results |
| `inject.bat` | Puts the modules into a copy of `zpaqfranz.cpp` |
| `verify.bat` | Compares the modules inside a `zpaqfranz.cpp` with the ones you have built |
| `SHA256SUMS_sources.txt` | SHA-256 of the C++ sources. `build.bat` stops if one is different |
| `SHA256SUMS_build.txt` | SHA-256 of everything that `build.bat` makes |
| `.gitattributes` | Tells git to never convert the ends of line |

The two `libzpaq` are different: do not mix them.

## 1. The compiler

Byte by byte identical executables need **exactly the same compiler, linker and libraries**. It is a single archive,
about 46 MB: MinGW-W64 (the builds by niXman), GCC 7.3.0 with binutils 2.30.

| | |
|---|---|
| File | `i686-7.3.0-release-win32-sjlj-rt_v5-rev0.7z` |
| Size | 48,259,215 bytes |
| SHA-256 | `f69470f3d4734ff75058f5809247e2f4e1b02072002d33ebc96ee6d27fb21d41` |

<https://downloads.sourceforge.net/project/mingw-w64/Toolchains%20targetting%20Win32/Personal%20Builds/mingw-builds/7.3.0/threads-win32/sjlj/i686-7.3.0-release-win32-sjlj-rt_v5-rev0.7z>

**Only this one is needed, for the 64 bit module too** (with `-m64`: it is a *multilib* compiler). The `x86_64-...` archive
of the same release is another thing: its executables are not expected to be the same.

Check the archive before unpacking it

```
certutil -hashfile i686-7.3.0-release-win32-sjlj-rt_v5-rev0.7z SHA256
```

then unpack it (7-Zip) into `c:\`, to have `c:\mingw32\bin\g++.exe`. Any other folder is good too:
`build.bat d:\mycompilers\mingw32\bin`

```
c:\mingw32\bin\g++ --version
g++.exe (i686-win32-sjlj-rev0, Built by MinGW-W64 project) 7.3.0

c:\mingw32\bin\ld --version
GNU ld (GNU Binutils) 2.30
```

Why not a newer compiler, the MSYS2 one for example? Because MSYS2 is a rolling release: its old packages are removed
after a while, and then nobody could do the same build again. Moreover these modules use `msvcrt.dll`, that
every Windows has, and not the UCRT. A newer compiler makes modules that work, but with another SHA-256.

## 2. Get the files, without changing them

The SHA-256 of the sources is checked, so the ends of line count: some files are CRLF, others LF. The `.gitattributes`
here keeps git from converting them. If you copy the folder into another repository, copy it too. If `build.bat`
says `the sources are not the official ones` look at this first.

## 3. Build

```
build.bat
```

or `build.bat folder_of_g++`. Everything goes into the folder `build`. These are the steps, for those who want to do them by
hand (from this folder, in a command prompt with nothing but the compiler and Windows in the `PATH`).

**Always, first of all:**

```
set PATH=c:\mingw32\bin;%SystemRoot%\system32;%SystemRoot%
set SOURCE_DATE_EPOCH=1735689600
mkdir build
```

**The tools**

```
g++ -m32 -O2 -s -static -frandom-seed=1234 -Wl,--no-insert-timestamp -Izpipe zpipe\zpipe.cpp zpipe\libzpaq.cpp -o build\zpipe.exe
g++ -m32 -O2 -s -static -frandom-seed=1234 -Wl,--no-insert-timestamp -Izpipe sfxtool.cpp zpipe\libzpaq.cpp -o build\sfxtool.exe
build\sfxtool check SHA256SUMS_sources.txt
```

**The 64 bit module** (a single line)

```
g++ -m64 -Os -s -static -fno-rtti -Wl,--gc-sections -frandom-seed=1234 -Wl,--no-insert-timestamp -Wl,--nxcompat -Wl,--dynamicbase,--high-entropy-va -Wl,-pie -Wl,-e,mainCRTStartup zsfx.cpp libzpaq.cpp -o build\zsfx.exe
```

**The 32 bit module** (a single line)

```
g++ -m32 -Os -s -static -fno-rtti -Wl,--gc-sections -frandom-seed=1234 -Wl,--no-insert-timestamp -Wl,--nxcompat -flto zsfx.cpp libzpaq.cpp -o build\zsfx32.exe
```

### What makes the build reproducible

It is how I build zpaqfranz.exe, plus a switch for this older linker.

| | Why |
|---|---|
| `SOURCE_DATE_EPOCH=1735689600` | 1 January 2025, 00:00:00 UTC: the compiler would use it for `__DATE__`. It is here as for zpaqfranz, but these sources do not use `__DATE__`: the modules show the date of their version, `ZSFX_DATE` in `zsfx.cpp`, written by hand. It is **not** when they were built |
| `-frandom-seed=1234` | No random names inside the object files |
| `-Wl,--no-insert-timestamp` | A Windows executable has a date in its header. This linker (2.30) does not know `SOURCE_DATE_EPOCH` and writes the current time, so two builds differ. With this switch the date is zero |
| `-s` | No symbols, as for zpaqfranz (and smaller) |
| The same compiler, sources and switches | The order of the files on the command line counts too |

The **name of the output** counts too, for the 64 bit module: with `-pie` the linker writes it inside the executable. It must be
`zsfx.exe` (any folder). With another name the module works, but it has another SHA-256.

The folder, the date and the time, and (as far as I know) the PC do not count.

### The other switches

| | Why |
|---|---|
| `-Os -fno-rtti -Wl,--gc-sections` | Small modules: they are inside every self-extracting archive |
| `-flto` | Even smaller, but for the **32 bit module only**. With this compiler the 64 bit one is built without errors (and it is reproducible), but it crashes as soon as it starts |
| `-static` | No DLL, except those of Windows |
| `-Wl,--nxcompat` | DEP (the data cannot be executed) |
| `-Wl,--dynamicbase,--high-entropy-va` | ASLR, 64 bit only |
| `-Wl,-pie -Wl,-e,mainCRTStartup` | Without them this linker does not write the `.reloc` section, and ASLR would be there only in name. With `-pie` it needs to be told where the program begins |

## 4. Compress

The modules are compressed with `zpipe`, **method 5** of libzpaq 7.15. Then they are decompressed and compared

```
build\zpipe -5 <build\zsfx.exe   >build\zsfx.zpaq
build\zpipe -5 <build\zsfx32.exe >build\zsfx32.zpaq

build\zpipe -d <build\zsfx.zpaq   >build\zsfx.back
build\zpipe -d <build\zsfx32.zpaq >build\zsfx32.back
fc /b build\zsfx.exe   build\zsfx.back
fc /b build\zsfx32.exe build\zsfx32.back
```

Use `cmd.exe`, not PowerShell, for these lines: PowerShell does not have `<`, and its `>` is not for binary files.

> **About the old modules (55.1).** My old zpipe ignored its level: it always used method 5, even when
> called with `-3`. That is why an original `zpipe -3` does not make the same `.zpaq`. With this
> zpipe, and `-5`, the old `zsfx.exe` and `zsfx32.exe` become exactly the old blobs (110,074 and 82,781 bytes). The old
> *executables*, instead, were not made in a reproducible way.

## 5. Convert to MIME (base64)

A C++ source is a text, so the `.zpaq` is written in base64: the standard alphabet (`A-Z a-z 0-9 + /`), with the
final `=` if needed, on a single line and without an end of line

```
build\sfxtool mime build\zsfx.zpaq   build\zsfx.mime
build\sfxtool mime build\zsfx32.zpaq build\zsfx32.mime
```

`certutil -encode` makes base64 too, but with a header, a footer and many lines: they have to be removed.

At the end `build\sfxtool check SHA256SUMS_build.txt` says if all of them are the official ones.

## 6. Inject into zpaqfranz.cpp

```
inject.bat c:\somewhere\zpaqfranz.cpp c:\somewhere\zpaqfranz_new.cpp
```

The source is only read: the new one is written elsewhere (it must not be there already). Before writing it, `sfxtool`
checks that each executable is of the right kind (64 or 32 bit) and version, that its `.zpaq` decompresses
exactly to it, and that in the source there are two modules, one for each kind. At the end it runs the same
check of `verify.bat`.

This is what changes in the source, and nothing else

```cpp
	#define ZSFX_VERSION "SFX64 66.1,"
	...
	#define ZSFX_VERSION "-SFX32 66.1,"
```

```cpp
#if defined(_WIN32) && (defined(_WIN64))
char   zsfx_mime64[]= {"...zsfx.mime..."};
string zsfx_hash	= "...SHA-256 of zsfx.exe, uppercase...";
#endif
#if defined(_WIN32) && (!defined(_WIN64))
char   zsfx_mime64[]= {"...zsfx32.mime..."};
string zsfx_hash	= "...SHA-256 of zsfx32.exe, uppercase...";
#endif
```

`zsfx_hash` is the SHA-256 of the **executable**, not of the `.zpaq` nor of the base64. When zpaqfranz has to write
a module, it decodes the base64, decompresses it and checks this hash. This finds a *damaged* module, but it says
nothing about where the module comes from (who changes the module can change the hash too): for that there is `verify.bat`.

There is a third `zsfx_mime64`, for the systems that are not Windows: it is just the word `ERRORE` in base64, and it is never touched.

To do it by hand: paste the content of the two `.mime` files between the quotes, and the two SHA-256 (`sfxtool sha256`
writes them in uppercase), then change the two `ZSFX_VERSION`.

If you change `zsfx.cpp` give it another `ZSFX_VERSION` (and write it in `inject.bat` too) and another `ZSFX_DATE`. Of course
the checks of `build.bat` will (and must) fail, until you update the two `SHA256SUMS` files:

```
build\sfxtool sha256 zsfx.cpp
```

## 7. Verify the blobs of any zpaqfranz.cpp

This is the one that matters, for those who do not want to trust me

```
build.bat
verify.bat c:\somewhere\zpaqfranz.cpp
```

```
SFX64 inside the source:  275456 bytes, SHA-256 37F95163...
      hash in the source : OK
      ...\build\zsfx.exe : OK, byte by byte
SFX32 inside the source:  176128 bytes, SHA-256 0F5F98AA...
      hash in the source : OK
      ...\build\zsfx32.exe: OK, byte by byte
OK: the modules in the source are exactly the ones you have built
```

The base64 is decoded (there must be only one way to write it), decompressed, and compared byte by byte
with the modules that **you** have just built. If something has been changed, even a single character, the answer is not OK.

| Exit code of `build.bat` and `verify.bat` | |
|---|---|
| 0 | Everything is identical |
| 1 | Something is different |
| 2 | Error (no compiler, missing files, a blob that cannot be decoded...) |

To have the two executables that are inside a source, to examine them with your tools

```
build\sfxtool extract zpaqfranz.cpp zsfx_inside.exe zsfx32_inside.exe
```

The source must have the modules of this version (66.1). With an older one `verify.bat` says `DIFFERENT`, and it is right.

What this check does **not** prove: that the compiler itself is honest (it is the same for everybody, with a public
SHA-256), or that the sources do what they say (they are here to be read). It proves that there is nothing in
the blobs that does not come from these sources and that compiler.

## If the result is different

| What happens | Look at |
|---|---|
| `the sources are not the official ones` | The ends of line (see 2), or a changed file. The list says which one |
| zpipe and sfxtool are different too | Another compiler: `g++ --version` and `ld --version` must be exactly as above, and the SHA-256 of the archive too |
| Only `zsfx.exe` or `zsfx32.exe` (and what comes from it) is different | A changed switch |
| An executable disappears, or is different at every build | The antivirus. Self-extracting modules are often (wrongly) reported |
| `verify.bat` says DIFFERENT, but `build.bat` is OK | **The modules inside that source are not the official ones of this version.** Is it an older version? If not, please [open an issue](https://github.com/fcorbelli/zpaqfranz/issues) |

## Licenses

- `zsfx.cpp`, `sfxtool.cpp` and the batch files: Franco Corbelli, MIT
- `libzpaq` (both): Matt Mahoney, public domain. It includes libdivsufsort by Yuta Mori (MIT); some code for AES comes from
  libtomcrypt (public domain), and Salsa20/8 is by D. Bernstein (public domain). See the beginning of `libzpaq.cpp`
- `zpipe.cpp`: (C) 2010 Dell Inc., by Matt Mahoney, **GPL v3** (`zpipe/COPYING`), with my changes listed at its beginning.
  It is a separate program, used only to compress the modules: it is neither in the modules nor in zpaqfranz
