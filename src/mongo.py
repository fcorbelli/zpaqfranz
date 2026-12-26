#!/usr/bin/env python3
"""Ricompone un sorgente espandendo le righe /// @include "file.cpp".

    python mongo.py
    python mongo.py src/zpaqfranz.cpp ricostruito.cpp
    python mongo.py src/zpaqfranz.cpp --check zpaqfranz.cpp

I percorsi sono relativi al file che contiene la direttiva.
"""

import argparse
import hashlib
import os
from pathlib import Path
import re
import tempfile


DIRECTIVE = re.compile(rb'^/// @include[^\n]*\n?', re.MULTILINE)
INCLUDE = re.compile(rb'/// @include[ \t]+"([a-zA-Z0-9_./-]+\.cpp)"[ \t]*\r?\n?')


def merge(source):
    """Espande anche i frammenti annidati, senza ricodificare il testo."""
    source = source.resolve(strict=True)
    root = source.parent
    inputs = set()

    def expand(path):
        if path in inputs:
            raise ValueError(f"Inclusione ripetuta o circolare di {path}")
        inputs.add(path)
        data = path.read_bytes()

        def replace(match):
            directive = INCLUDE.fullmatch(match[0])
            if not directive:
                line = data.count(b"\n", 0, match.start()) + 1
                raise ValueError(f"{path}, riga {line} - direttiva @include non valida")
            child = (path.parent / directive[1].decode("ascii")).resolve(strict=True)
            if root not in child.parents:
                raise ValueError(f"Frammento esterno a {root} - {child}")
            return expand(child)

        return DIRECTIVE.sub(replace, data)

    return expand(source), inputs


def save(output, data, inputs, force):
    if output.resolve() in inputs:
        raise ValueError(f"La destinazione coincide con un file sorgente - {output}")
    if not force:
        if output.exists():
            if output.read_bytes() == data:
                return
            raise ValueError(f"{output} esiste già. Usa --force per sostituirlo.")
        with output.open("xb") as out:
            out.write(data)
        return

    # Completa la scrittura prima di sostituire un eventuale file esistente.
    tmp = tempfile.NamedTemporaryFile(dir=output.parent, delete=False)
    try:
        with tmp:
            tmp.write(data)
        os.replace(tmp.name, output)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", type=Path, default=Path("src/zpaqfranz.cpp"))
    parser.add_argument("output", nargs="?", type=Path, help="predefinito ricostruito.cpp")
    parser.add_argument("--check", type=Path, metavar="FILE",
                        help="confronta con FILE byte per byte senza scrivere")
    parser.add_argument("--force", action="store_true", help="sostituisci la destinazione")
    args = parser.parse_args()
    if args.check and (args.output or args.force):
        parser.error("--check esclude output e --force")

    try:
        data, inputs = merge(args.source)
        if len(inputs) == 1:
            raise ValueError(f"Nessuna direttiva /// @include in {args.source}")
        if args.check:
            if args.check.read_bytes() != data:
                raise ValueError(f"Il risultato differisce da {args.check}")
            print(f"Identico byte per byte a {args.check}")
        else:
            output = args.output or Path("ricostruito.cpp")
            save(output, data, inputs, args.force)
            print(f"{len(inputs)} file -> {output} ({len(data)} byte)")
        print(f"SHA-256 {hashlib.sha256(data).hexdigest()}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"mongo - {error}\n")


if __name__ == "__main__":
    main()
