#!/usr/bin/env python3
# (c) 2026 Franco Corbelli
"""Cuts zpaqfranz.cpp into its pieces, and checks that they go back together.

    python unmongo.py
    python unmongo.py zpaqfranz.cpp src
    python unmongo.py zpaqfranz.cpp src --force
    python unmongo.py zpaqfranz.cpp pieces --makefile Makefile     (a folder ready for make: one .o for every piece)

The original is still the single file: the pieces are a view of it, to be made again at any time. A piece not
touched after the last extraction is updated (or removed, if it is no longer there); one that was edited by hand
stops everything, without writing anything (--force: the edit is lost). Keep mongo.py next to unmongo.py.

The markers, all of them in column 1:
    /// LICENSE_START.28  /// LICENSE_END.28          a library (the NAMES table): vendor/zstd.cpp
    /// PIECE_START.mc.cpp  /// PIECE_END.mc.cpp      a piece of the program: mc.cpp. If it is a .h it goes before
                                                      all the pieces that compila.py compiles by themselves
    /// API_START.zstd  /// API_END.zstd              (compila.py uses them) inside a piece, what the rest of the
                                                      program needs: the piece becomes a .o of its own

With --makefile (it needs compila.py next to it) make is enough to compile the folder, without Python: you can copy
it to a machine with little RAM. mongo.py puts it back together just like the other one. In addition there are:
    api/add.h            the API of add.cpp, taken out of it: every line is in one place only
    unit/add.cpp         what gets compiled: the #include that add.cpp needs, and add.cpp
    zpaq_version.h       ZPAQ_VERSION and ZPAQ_DATE
    Makefile             the one you gave, with the usual options: only the way it compiles is different
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import posixpath
import re

from mongo import DIRECTIVE, SOLOMAKE, merge


# I riferimenti nella tabella delle licenze sono indentati. I marcatori del
# codice iniziano in colonna 1. Le voci 25 e 26 delimitano solo documentazione.
LICENSE = re.compile(rb"/// LICENSE_(START|END)\.(\d+)\s*")
PIECE = re.compile(rb"/// PIECE_(START|END)\.([a-z0-9_]+\.(?:cpp|h))\s*")
NAMES = {
    1: "aes", 2: "salsa20", 3: "unzpaq", 5: "sha1_asm", 6: "divsufsort",
    7: "aligned_malloc", 8: "nilsimsa", 10: "crc32", 11: "md5_sha3",
    12: "crc32c", 13: "wyhash", 14: "xxhash", 15: "blake3", 16: "whirlpool",
    18: "highwayhash", 20: "sha_intrinsics", 22: "lz4", 23: "ascii_art",
    24: "curl.h", 27: "lzav", 28: "zstd", 29: "postami", 31: "franzsodium",
    33: "franzwireguard",
}

# Marcatori propri, indipendenti dalla versione della libreria.
SPECIAL = {
    b"/* ======== ZIPPAMI BEGIN": ("vendor/zippami.cpp", True),
    b"/* ======== ZIPPAMI END": ("vendor/zippami.cpp", False),
    b"/* ==================== BEGIN MBEDTLS AMALGAMATION": ("vendor/mbedtls.cpp", True),
    b"/* ==================== END MBEDTLS AMALGAMATION": ("vendor/mbedtls.cpp", False),
    b"#ifndef NOKOMLA /// KOMLASTART": ("vendor/komla.cpp", True),
    b"#endif /// KOMLAEND": ("vendor/komla.cpp", False),
}
PREFIXES = (b"/// LICENSE_", b"/// PIECE_", *SPECIAL)
PRINCIPALE = "zpaqfranz.cpp"
MANIFESTO = ".unmongo.json"


def marker(line):
    """None, oppure (percorso del pezzo, True se comincia)"""
    if not line.startswith(PREFIXES):
        return None
    match = LICENSE.fullmatch(line)
    if match:
        number = int(match[2])
        if number not in (25, 26):
            nome = NAMES.get(number, f"license_{number}")
            return "vendor/" + (nome if "." in nome else nome + ".cpp"), match[1] == b"START"
        return None
    match = PIECE.fullmatch(line)
    if match:
        return match[2].decode("ascii"), match[1] == b"START"
    if line.startswith(b"/// PIECE_"):
        raise ValueError(f"Bad marker {line!r}")
    for prefix, event in SPECIAL.items():
        if line.startswith(prefix):
            return event
    return None


def split(data):
    if DIRECTIVE.search(data):
        raise ValueError("The source already contains /// @include directives")

    files = {PRINCIPALE: bytearray()}
    stack = [PRINCIPALE]
    for number, line in enumerate(io.BytesIO(data), 1):
        event = marker(line)
        if event is None:
            files[stack[-1]].extend(line)
            continue

        key, start = event
        if start:
            if key in files:
                raise ValueError(f"Line {number} - duplicate block {key}")
            relative = posixpath.relpath(key, posixpath.dirname(stack[-1]) or ".")
            newline = b"\r\n" if line.endswith(b"\r\n") else b"\n"
            files[stack[-1]].extend(f'/// @include "{relative}"'.encode("ascii") + newline)
            files[key] = bytearray(line)
            stack.append(key)
        else:
            if stack[-1] != key:
                raise ValueError(f"Line {number} - unexpected end of {key} in {stack[-1]}")
            files[stack.pop()].extend(line)

    if len(stack) > 1:
        raise ValueError(f"The end of block {stack[-1]} is missing")
    if len(files) == 1:
        raise ValueError("No known block in the source")
    return files


def taglia_per_make(data, makefile):
    """i file della cartella che si compila con make: {nome: contenuto}"""
    from compila import API, VERSIONE, condizioni, trova  # compila.py importa questo file

    if DIRECTIVE.search(data):
        raise ValueError("The source already contains /// @include directives")
    righe = data.splitlines(keepends=True)
    pezzi = trova(righe)
    unita = [p for p in pezzi if p.api]
    if not unita:
        raise ValueError("No piece with an API in the source: there is nothing to compile by itself")
    cond = condizioni(righe, [i for p in pezzi for i in [p.inizio, p.fine + 1] + [x for a, b in p.api for x in (a, b + 1)]])
    # Un file incluso davvero deve avere gli #if chiusi: un pezzo che non li ha (sha_intrinsics comincia dentro un
    # #ifdef e finisce dopo il suo #endif) resta nel testo di quello che lo contiene
    storti = [p for p in pezzi if cond[p.inizio] != cond[p.fine + 1]]
    for p in storti:
        if p.api or p.nome.endswith(".h"):
            raise ValueError(f"{p.nome}: the #if open at the beginning are not those open at the end")
    pezzi = [p for p in pezzi if p not in storti]
    usate = [i for i, riga in enumerate(righe) if VERSIONE.match(riga)]
    files = {}

    def scrivi(nome, contenuto):
        if nome in files:
            raise ValueError(f"Two files with the same name, {nome}")
        files[nome] = contenuto

    def riga(da, compilatore, mongo):
        qui = posixpath.dirname(da) or "."
        return f'#include "{posixpath.relpath(compilatore, qui)}" /// @include "{posixpath.relpath(mongo, qui)}"\n'.encode("ascii")

    def tra(pila, contenuto):
        return b"".join(x for voce in pila for x in voce) + contenuto + b"#endif\n" * len(pila)

    def includi(nome):
        return f'#include "../{nome}"\n'.encode("ascii")

    # Il posto di ogni blocco delle API: api/add.h, oppure api/hash_1.h, api/hash_2.h... e api/hash.h che li chiama
    blocco = {}
    for p in unita:
        api = [(a, b) for a, b in p.api if a <= b]  # vuota: il pezzo non da' niente agli altri, ma e' un .o
        nudi = [cond[a][len(cond[p.inizio]):] for a, b in api]
        if len(api) == 1 and not nudi[0]:
            blocco[api[0][0]] = (api[0][1], f"api/{p.breve}.h")
            continue
        insieme = SOLOMAKE + b": all the API of this piece\n"
        for n, ((a, b), pila) in enumerate(zip(api, nudi), 1):
            blocco[a] = (b, f"api/{p.breve}_{n}.h")
            insieme += tra(pila, f'#include "{p.breve}_{n}.h"\n'.encode("ascii"))
        scrivi(f"api/{p.breve}.h", insieme)

    # I pezzi, come split(): ma al loro posto resta un #include vero
    inizio, fine = {p.inizio: p for p in pezzi}, {p.fine for p in pezzi}
    pila, corpi, i = [PRINCIPALE], {PRINCIPALE: bytearray()}, 0
    while i < len(righe):
        if i in inizio:
            p = inizio[i]
            corpi[pila[-1]] += riga(pila[-1], f"api/{p.breve}.h" if p.api else p.nome, p.nome)
            if p.nome in corpi:
                raise ValueError(f"Line {i + 1} - duplicate block {p.nome}")
            corpi[p.nome] = bytearray()
            pila.append(p.nome)
        if i in blocco:
            ultima, nome = blocco[i]
            corpi[pila[-1]] += riga(pila[-1], nome, nome)
            scrivi(nome, b"".join(righe[i:ultima + 1]))
            i = ultima + 1
            continue
        if i in usate:
            if "zpaq_version.h" not in files:
                corpi[pila[-1]] += riga(pila[-1], "zpaq_version.h", "zpaq_version.h")
                files["zpaq_version.h"] = b""
            elif i - 1 not in usate:
                raise ValueError(f"Line {i + 1} - ZPAQ_VERSION and ZPAQ_DATE are not next to each other")
            files["zpaq_version.h"] += righe[i]
        else:
            corpi[pila[-1]] += righe[i]
        if i in fine:
            pila.pop()
        i += 1
    for nome, corpo in corpi.items():
        scrivi(nome, bytes(corpo))

    # Quello che si compila. Davanti a un pezzo ci sono i .h e le API che nel file unico vengono prima di lui
    scrivi(f"unit/{PRINCIPALE}", SOLOMAKE + b": make compiles this one\n" + includi(PRINCIPALE))
    for u in unita:
        testo = SOLOMAKE + b": make compiles this one\n"
        if any(b"ZPAQ_VERSION" in r or b"ZPAQ_DATE" in r for r in righe[u.inizio:u.fine]):
            testo += includi("zpaq_version.h")
        for p in pezzi:
            if p.fine < u.inizio and (p.api or p.nome.endswith(".h")):
                testo += tra(cond[p.inizio], includi(f"api/{p.breve}.h" if p.api else p.nome))
        scrivi(f"unit/{u.breve}.cpp", testo + tra(cond[u.inizio], includi(u.nome)))
    scrivi("Makefile", makefile_a_pezzi(makefile, [Path(PRINCIPALE).stem] + [u.breve for u in unita]))
    return files


# Le righe del Makefile che cambiano: (che cos'e', com'e', come diventa). Tutto il resto passa com'e'
MAKEFILE = [
    ("the SOURCE line", r"^SOURCE[ \t]*:=[ \t]*zpaqfranz\.cpp[ \t]*\n", """\
# The source is in pieces (unmongo.py --makefile): every piece is compiled by itself, unit/x.cpp -> o/x.o
PIECES  := @PEZZI@
OBJS    := $(PIECES:%=o/%.o)
SOURCE  := $(wildcard *.cpp *.h */*.cpp */*.h)
"""),
    (".NOTPARALLEL", r"^(?:# static, nointel and install-nointel[^\n]*\n)?\.NOTPARALLEL:[ \t]*\n", """\
# Many files to compile: make -j is good. "clean, then build" (static, nointel, install-nointel) and "install, then
# clean" stay in this order
CLEAN_FIRST := $(if $(filter clean static nointel install-nointel test-nointel,$(MAKECMDGOALS)),clean)
ifneq (,$(filter install-clean,$(MAKECMDGOALS)))
clean: | install
endif
.DELETE_ON_ERROR:
"""),
    ("build_command", r"^build_command = [^\n]*\n", """\
# A piece is an #include of unit/x.cpp: g++ and clang++ say something more about a file that is not the main one
ifneq (,$(shell echo | $(CXX) -dM -E -x c++ - 2>/dev/null | grep __clang__))
  PIECE_FLAGS := -Wno-unused-const-variable -Wno-unneeded-internal-declaration
else
  PIECE_FLAGS := -Wno-subobject-linkage
endif
compile_command = $(CXX) $(ZPAQ_CPPFLAGS) $(ZPAQ_CXXFLAGS) $(PIECE_FLAGS)
link_command = $(CXX) $(ZPAQ_CXXFLAGS) $(LDFLAGS) $(OBJS) $(ZPAQ_LDLIBS) -o $(PROG)
build_command = $(compile_command) $(LDFLAGS) (the pieces) $(ZPAQ_LDLIBS) -o $(PROG)
"""),
    ("the $(CONFIG) rule", r"^\$\(CONFIG\): FORCE[ \t]*\n", "$(CONFIG): FORCE | $(CLEAN_FIRST)\n"),
    ("the $(PROG) rule", r"^\$\(PROG\): \$\(SOURCE\) \$\(CONFIG_DEP\)[ \t]*\n\t\$\(build_command\)[ \t]*\n", """\
$(PROG): $(OBJS)
	$(link_command)

# The files a piece includes are in its .d, written by the compiler: only what is needed is compiled again
$(OBJS): o/%.o: unit/%.cpp $(CONFIG_DEP) | $(CLEAN_FIRST)
	@$(MKDIR) o
	@echo "$(CXX) $*"
	@$(compile_command) -MMD -MP -c $< -o $@

-include $(OBJS:.o=.d)
"""),
    ("clean", r"^clean:[ \t]*\n(\t\$\(RM\) \$\(PROG\)[^\n]*\n)", "clean:\n\\1\t$(RM) o/*.o o/*.d\n"),
    ("_do_download", r"^_do_download:[ \t]*\n", """\
_do_download:
	@echo "This is the source in pieces: download the single zpaqfranz.cpp in another folder"; exit 1
"""),
]


def makefile_a_pezzi(testo, nomi):
    """il Makefile universale di zpaqfranz, per i pezzi"""
    testo = testo.replace(b"\r\n", b"\n").decode("utf-8")
    if "@PEZZI@" in testo or "PIECES  :=" in testo:
        raise ValueError("This Makefile is already the one for the pieces: give me the one of the single file")
    for cosa, prima, dopo in MAKEFILE:
        testo, quante = re.subn(prima, dopo if "\\1" in dopo else lambda m, d=dopo: d, testo, flags=re.MULTILINE)
        if quante != 1:
            raise ValueError(f"Makefile: {cosa} found {quante} times, it must be there exactly once. "
                             "Only the zpaqfranz Makefile will do (from build 1.10 on)")
    elenco, attuale = [], ""
    for nome in nomi:
        if len(attuale) + len(nome) > 100:
            elenco.append(attuale)
            attuale = ""
        attuale += " " + nome
    elenco.append(attuale)
    return testo.replace("@PEZZI@", "\\\n\t" + " \\\n\t".join(x.strip() for x in elenco)).encode("utf-8")


def impronta(data):
    return hashlib.sha256(data).hexdigest()


def extract(source, directory, force, makefile=None):
    data = source.read_bytes()
    files = taglia_per_make(data, makefile.read_bytes()) if makefile else split(data)
    solomake = {n for n, c in files.items() if n == "Makefile" or c.startswith(SOLOMAKE)}
    manifesto = directory / MANIFESTO
    prima = json.loads(manifesto.read_text("utf-8")) if manifesto.exists() else {}
    # Controlla tutti i conflitti prima di iniziare a scrivere.
    pending, modificati = [], []
    for name, content in files.items():
        path = directory / name
        if path.exists():
            c_e = path.read_bytes()
            if c_e == content:
                continue
            if impronta(c_e) != prima.get(name):
                modificati.append(name)
        pending.append((path, content))
    orfani = []
    for name, vecchia in prima.items():
        path = directory / name
        if name not in files and path.exists():
            orfani.append(path)
            if impronta(path.read_bytes()) != vecchia:
                modificati.append(name)
    # Gia' tutte nel file unico (mongo.py): non si perde niente.
    if modificati and not force:
        ricomposto, dentro = merge(directory / PRINCIPALE)
        if ricomposto == data:
            modificati = [n for n in modificati if (directory / n).resolve() not in dentro]
    if modificati and not force:
        raise ValueError(f"{directory}: edited by hand after the last extraction: {', '.join(sorted(modificati))}. "
                         "Run mongo.py first to bring the changes into the single file, or use --force to lose them"
                         + (" (Makefile and unit/ do not go through mongo.py: if you need them, copy them somewhere else)"
                            if any(n == "Makefile" or n.startswith("unit/") for n in modificati) else ""))

    directory.mkdir(parents=True, exist_ok=True)
    for path, content in pending:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    for path in orfani:
        path.unlink()
        if path.parent != directory and not any(path.parent.iterdir()):
            path.parent.rmdir()
    manifesto.write_text(json.dumps({n: impronta(c) for n, c in files.items()}, indent=1), "utf-8")

    main_file = directory / PRINCIPALE
    rebuilt, inputs = merge(main_file)
    if rebuilt != data or len(inputs) != len(files) - len(solomake):
        raise ValueError("The check failed: the rebuilt file is not the same")
    print(f"{main_file} ({files[PRINCIPALE].count(10)} lines) + {len(files) - len(solomake) - 1} pieces, "
          f"{len(pending)} written, {len(orfani)} removed")
    if makefile:
        print(f"{directory / 'Makefile'}: {sum(n.startswith('unit/') for n in files)} files to compile, then the link")
    print(f"Rebuilt file identical to {source} ({data.count(10)} lines, {len(data)} bytes)")
    print(f"SHA-256 {impronta(rebuilt)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", type=Path, default=Path("zpaqfranz.cpp"))
    parser.add_argument("directory", nargs="?", type=Path, default=Path("src"))
    parser.add_argument("--force", action="store_true", help="replace the pieces edited by hand too")
    parser.add_argument("--makefile", type=Path, metavar="FILE",
                        help="the zpaqfranz Makefile: the folder is ready for make, one .o for every piece")
    args = parser.parse_args()
    try:
        extract(args.source, args.directory, args.force, args.makefile)
    except (OSError, ValueError) as error:
        parser.exit(1, f"unmongo - {error}\n")


if __name__ == "__main__":
    main()
