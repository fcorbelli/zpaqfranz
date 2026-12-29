#!/usr/bin/env python3
# (c) 2026 Franco Corbelli
"""Compiles zpaqfranz in pieces: every piece with an API of its own in a .o, the rest in zpaqfranz.o, then the link.

    python compila.py zpaqfranz.cpp -o zpaqfranz.exe
    python compila.py src -o zpaqfranz.exe                    (the folder made by unmongo.py)
    python compila.py zpaqfranz.cpp --lista                   (just the list of the pieces)
    python compila.py zpaqfranz.cpp -o test -- -O3 -Wall -DHWSHA2 -pthread

Only what has really changed is compiled again (comments do not count). After -- the compiler options, instead of the
usual ones (RIGA). It is for working on the source: the release is compiled from the single file, as always.
Errors and warnings carry the name and the line of the file you are editing: the single file, or the piece.

How: it reads the single file (or rebuilds it in memory from the folder). A piece that contains
/// API_START.name ... /// API_END.name (even more than once) is compiled by itself; before it go the .h pieces
(config.h, platform.h, system.h) and the APIs of the pieces that come before it in the source. In its place, in the
big source, only the lines of its API are left. The #if around a piece, or an API, are put back.
Only a piece that uses ZPAQ_VERSION and ZPAQ_DATE gets them: the others are not compiled again at every version.
"""

import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from mongo import DIRECTIVE, INCLUDE
from unmongo import PRINCIPALE, marker

WINDOWS = os.name == "nt"
if WINDOWS:
    RIGA = ["-O3", "-s", "-DSFTP", "-DHWSHA2", "-DHWBLAKE3", "-DZPAQMOUNT", "-IC:/Program Files (x86)/WinFsp/inc",
            "C:/zpaqfranz/blake3_windows_gnu.S", "-pthread", "-static", "-Wall", "-Wpedantic",
            "-frandom-seed=1234", "-flarge-source-files"]
    UCRT64 = "C:/msys64/ucrt64/bin"
else:
    RIGA = ["-O3", "-Wall", "-DHWSHA2", "-pthread"]

API = re.compile(rb"/// API_(START|END)\.([a-z0-9_]+)\s*")
VERSIONE = re.compile(rb"#define ZPAQ_(VERSION|DATE) ")
SOLOLINK = re.compile(r"-l|-L|-Wl,|-static|-s$|-ldl")
# Un commento, una stringa, un carattere: li' dentro un #if non e' un #if
PAROLE = re.compile(rb'R"([^()\\\s]{0,16})\(.*?\)\1"|//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
                    rb'|^[ \t]*#[ \t]*(if|ifdef|ifndef|elif|else|endif)\b', re.DOTALL | re.MULTILINE)


class Pezzo:
    def __init__(self, nome, inizio):
        self.nome, self.inizio, self.fine, self.api = nome, inizio, None, []

    @property
    def breve(self):
        return Path(self.nome).stem


def leggi(sorgente):
    """le righe del file unico e, di ognuna, da dove viene: (file, riga)"""
    righe, origini = [], []

    def espandi(percorso):
        nome = percorso.resolve().as_posix()
        for numero, riga in enumerate(percorso.read_bytes().splitlines(keepends=True), 1):
            if DIRECTIVE.match(riga):
                direttiva = INCLUDE.fullmatch(riga)
                if not direttiva:
                    raise ValueError(f"{percorso}, line {numero}: bad @include directive")
                espandi(percorso.parent / direttiva[1].decode("ascii"))
            else:
                righe.append(riga)
                origini.append((nome, numero))

    espandi(sorgente / PRINCIPALE if sorgente.is_dir() else sorgente)
    return righe, origini


def trova(righe):
    """i pezzi, nell'ordine del sorgente. inizio e fine: indici da 0, i marcatori sono dentro"""
    pezzi, pila, aperta = [], [], None
    for i, riga in enumerate(righe):
        if not riga.startswith((b"/// ", b"/* ===", b"#ifndef NOKOMLA", b"#endif /// KOMLAEND")):
            continue
        evento = marker(riga)
        if evento:
            nome, comincia = evento
            if comincia:
                pila.append(Pezzo(nome, i))
                pezzi.append(pila[-1])
            elif not pila or pila[-1].nome != nome:
                raise ValueError(f"Line {i + 1}: unexpected end of {nome}")
            else:
                pila.pop().fine = i
            continue
        api = API.fullmatch(riga)
        if api:
            nome = api[2].decode("ascii")
            if api[1] == b"START":
                proprietari = [p for p in pila if p.breve == nome]
                if aperta or not proprietari:
                    raise ValueError(f"Line {i + 1}: API_START.{nome} outside its piece, or inside another API")
                aperta = (proprietari[0], i + 1)
            else:
                if not aperta or aperta[0].breve != nome:
                    raise ValueError(f"Line {i + 1}: unexpected API_END.{nome}")
                aperta[0].api.append((aperta[1], i - 1))
                aperta = None
    if pila or aperta:
        raise ValueError(f"The end of {pila[-1].nome if pila else aperta[0].breve} is missing")
    return pezzi


def condizioni(righe, volute):
    """per ogni riga voluta gli #if aperti prima di lei: [[#if, #elif, #else...], ...]"""
    testo = b"".join(righe)
    inizi, somma = [], 0
    for riga in righe:
        inizi.append(somma)
        somma += len(riga)
    inizi.append(somma)  # the line after the last one: a piece can be the end of the file
    risultato, pila, mancano = {}, [], sorted(set(volute))
    k = 0

    def scatta(fino):
        nonlocal k
        while k < len(mancano) and inizi[mancano[k]] <= fino:
            risultato[mancano[k]] = [list(x) for x in pila]
            k += 1

    for m in PAROLE.finditer(testo):
        if not m[2]:
            continue
        scatta(m.start())
        if m[2] == b"endif":
            if not pila:
                raise ValueError(f"One #endif too many at line {testo.count(10, 0, m.start()) + 1}")
            pila.pop()
            continue
        fine = testo.find(b"\n", m.start())
        while testo[fine - 1:fine] == b"\\":
            fine = testo.find(b"\n", fine + 1)
        direttiva = re.sub(rb"/\*.*?(\*/|$)|//[^\n]*", b" ", testo[m.start():fine], flags=re.DOTALL).strip() + b"\n"
        if m[2] in (b"if", b"ifdef", b"ifndef"):
            pila.append([direttiva])
        else:
            pila[-1].append(direttiva)
    if pila:
        raise ValueError(f"An #endif is missing ({pila[-1][0]!r})")
    scatta(somma)
    return risultato


class Testo:
    """un sorgente da compilare: righe del file unico, con le #line dove si salta"""

    def __init__(self, righe, origini):
        self.righe, self.origini, self.pezzi, self.attesa = righe, origini, [], None

    def metti(self, a, b):
        for i in range(a, b + 1):
            nome, numero = self.origini[i]
            if self.attesa != (nome, numero):
                self.pezzi.append(f'#line {numero} "{nome}"\n'.encode("utf-8"))
            self.pezzi.append(self.righe[i])
            self.attesa = (nome, numero + 1)

    def apri(self, pila):
        for voce in pila:
            self.pezzi.extend(voce)
        if pila:
            self.attesa = None

    def chiudi(self, pila):
        if pila:
            self.pezzi.append(b"#endif\n" * len(pila))
            self.attesa = None

    def byte(self):
        return b"".join(self.pezzi)

    def impronta(self):
        """senza le #line: una riga in piu' sopra non fa ricompilare quello che c'e' sotto"""
        return hashlib.sha256(b"".join(x for x in self.pezzi if not x.startswith(b"#line "))).hexdigest()


def prepara(sorgente):
    righe, origini = leggi(sorgente)
    pezzi = trova(righe)
    volute = []
    for p in pezzi:
        volute += [p.inizio, p.fine + 1]  # komla: il suo #ifndef e' il marcatore, si chiude con la fine
        for a, b in p.api:
            volute += [a, b + 1]
    cond = condizioni(righe, volute)
    for p in pezzi:
        if p.api or p.nome.endswith(".h"):
            if cond[p.inizio] != cond[p.fine + 1]:
                raise ValueError(f"{p.nome}: the #if open at the beginning are not those open at the end")
        for a, b in p.api:
            if cond[a] != cond[b + 1]:
                raise ValueError(f"API of {p.nome}, line {a}: its #if are not closed inside it")
    unita = [p for p in pezzi if p.api]

    def api(testo, p, gia):
        for a, b in p.api:
            testo.apri(cond[a][gia:])
            testo.metti(a, b)
            testo.chiudi(cond[a][gia:])

    def corpo(testo, a, b, salta):
        """le righe da a a b, con le API al posto dei pezzi compilati da soli"""
        for p in unita:
            if p is salta or not (a <= p.inizio and p.fine <= b):
                continue
            testo.metti(a, p.inizio - 1)
            api(testo, p, len(cond[p.inizio]))
            a = p.fine + 1
        testo.metti(a, b)

    sorgenti = {}
    grosso = Testo(righe, origini)
    corpo(grosso, 0, len(righe) - 1, None)
    sorgenti["zpaqfranz"] = grosso
    versione = [i for i, riga in enumerate(righe) if VERSIONE.match(riga)]
    for u in unita:
        t = Testo(righe, origini)
        if any(b"ZPAQ_VERSION" in riga or b"ZPAQ_DATE" in riga for riga in righe[u.inizio:u.fine]):
            for i in versione:
                t.metti(i, i)
        for p in pezzi:
            if p.fine < u.inizio:
                if p.nome.endswith(".h"):
                    t.apri(cond[p.inizio])
                    t.metti(p.inizio, p.fine)
                    t.chiudi(cond[p.inizio])
                elif p.api:
                    api(t, p, 0)
        t.apri(cond[u.inizio])
        corpo(t, u.inizio, u.fine, u)
        t.chiudi(cond[u.inizio])
        sorgenti[u.breve] = t
    return righe, pezzi, sorgenti


def comando(cxx, argomenti, **altro):
    return subprocess.run([cxx, *argomenti], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, **altro)


def compila(cxx, opzioni, chi, sorgente, dove, radice, impronta):
    """il .o di un pezzo. Torna (cosa ha fatto, rc, quello che ha detto il compilatore)"""
    oggetto, ricordo, detto = dove / f"{chi}.o", dove / f"{chi}.txt", dove / f"{chi}.log"
    prima = ricordo.read_text("ascii").split() if (ricordo.exists() and oggetto.exists()) else ["", ""]
    if prima[0] == impronta:
        return "unchanged", 0, b""
    opzioni = [f"-frandom-seed={chi}" if o.startswith("-frandom-seed=") else o for o in opzioni]
    r = comando(cxx, [*opzioni, f"-I{radice}", "-E", "-P", str(sorgente)])
    espanso = hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else ""
    if espanso and prima[1] == espanso:
        ricordo.write_text(f"{impronta} {espanso}\n", "ascii")
        return "unchanged (only the comments are different)", 0, b""
    ricordo.unlink(missing_ok=True)
    provvisorio = dove / f"{chi}.nuovo.o"
    r = comando(cxx, [*opzioni, f"-I{radice}", "-c", str(sorgente), "-o", str(provvisorio)])
    detto.write_bytes(r.stdout)
    if r.returncode == 0:
        os.replace(provvisorio, oggetto)
        ricordo.write_text(f"{impronta} {espanso or '-'}\n", "ascii")
    return "compiled", r.returncode, r.stdout


def main():
    argomenti = sys.argv[1:]
    riga = RIGA
    if "--" in argomenti:
        riga = argomenti[argomenti.index("--") + 1:]
        argomenti = argomenti[:argomenti.index("--")]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", type=Path, default=Path("zpaqfranz.cpp"))
    parser.add_argument("-o", "--output", type=Path, default=Path("zpaqfranz.exe" if WINDOWS else "zpaqfranz"))
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--oggetti", type=Path, default=Path(__file__).resolve().parent / "o", help="where the .o files are")
    parser.add_argument("--lista", action="store_true", help="just the list of the pieces")
    parser.add_argument("-j", type=int, default=min(8, os.cpu_count() or 1), help="compilers at the same time (default %(default)s)")
    args = parser.parse_args(argomenti)

    try:
        righe, pezzi, sorgenti = prepara(args.source)
    except (OSError, ValueError) as error:
        parser.exit(1, f"compila - {error}\n")
    if args.lista:
        for p in pezzi:
            print("%8d lines  %-4s %s" % (p.fine - p.inizio + 1, ".o" if p.api else (".h" if p.nome.endswith(".h") else ""), p.nome))
    fuori = sum(p.fine - p.inizio + 1 for p in pezzi if p.api)
    print(f"{args.source}: {len(righe)} lines, {fuori} in {len(sorgenti) - 1} pieces compiled by themselves: {len(righe) - fuori} are left")
    if args.lista:
        return

    if WINDOWS and args.cxx == "g++":
        os.environ["PATH"] = UCRT64 + os.pathsep + os.environ["PATH"]
        args.cxx = UCRT64 + "/g++.exe"
    versione = comando(args.cxx, ["--version"]).stdout.split(b"\n")[0]
    compilazione = [o for o in riga if not SOLOLINK.match(o) and not re.search(r"(?<!^)\.(S|s|c|cpp|o|a)$", o)]
    if b"clang" not in versione:
        # con le #line una classe del sorgente gli sembra di un .h: franzwireguard ha dentro tipi senza nome
        compilazione.append("-Wno-subobject-linkage")
    pezzi_soli = []
    if b"clang" in versione:
        # base.h da' a tutti i pezzi, e al file principale, anche quello che usano in pochi (FPNULL, RB)
        pezzi_soli = ["-Wno-unused-const-variable", "-Wno-unneeded-internal-declaration"]
    altri = [o for o in riga if re.search(r"\.(S|s|c|cpp)$", o) and not o.startswith("-")]
    finali = [o for o in riga if o not in altri]
    # una cartella per ogni riga di compilazione: passare da una all'altra non butta via niente
    dove = args.oggetti.resolve() / hashlib.sha256(repr((versione, compilazione)).encode()).hexdigest()[:8]
    dove.mkdir(parents=True, exist_ok=True)
    (dove / "riga.txt").write_text(f"{versione.decode('utf-8', 'replace')}\n{' '.join(compilazione)}\n", "utf-8")
    os.environ["TMPDIR"] = os.environ["TMP"] = os.environ["TEMP"] = str(dove)
    radice = (args.source if args.source.is_dir() else args.source.parent).resolve().as_posix()

    lavori = []
    for chi, testo in sorgenti.items():
        file, dati = dove / f"{chi}.cpp", testo.byte()
        if not file.exists() or file.read_bytes() != dati:
            file.write_bytes(dati)
        lavori.append((chi, file, testo.impronta()))
    for altro in altri:
        lavori.append((Path(altro).stem, Path(altro), hashlib.sha256(Path(altro).read_bytes()).hexdigest()))
    male = 0
    with concurrent.futures.ThreadPoolExecutor(max(1, args.j)) as squadra:
        futuri = {squadra.submit(compila, args.cxx, compilazione + pezzi_soli, chi, file, dove, radice, impronta): chi
                  for chi, file, impronta in lavori}
        for futuro in concurrent.futures.as_completed(futuri):
            cosa, rc, detto = futuro.result()
            print(f"{futuri[futuro]}.o: {cosa if rc == 0 else 'ERROR'}", flush=True)
            if detto:
                sys.stdout.buffer.write(detto)
                sys.stdout.buffer.flush()
            male += rc != 0
    if male:
        parser.exit(1, f"compila - {male} pieces not compiled\n")
    r = comando(args.cxx, [str(dove / f"{chi}.o") for chi, _, _ in lavori] + finali + ["-o", str(args.output)])
    sys.stdout.buffer.write(r.stdout)
    sys.stdout.buffer.flush()
    if r.returncode != 0:
        parser.exit(1, "compila - the link failed\n")
    print(f"{args.output}: {args.output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
