#!/usr/bin/env python3
# (c) 2026 Franco Corbelli
"""Puts a source file back together, expanding the lines /// @include "file.cpp".

    python mongo.py
    python mongo.py src/zpaqfranz.cpp new.cpp
    python mongo.py src/zpaqfranz.cpp --check zpaqfranz.cpp

The paths are relative to the file that contains the directive. If a piece has no newline at the end, one is
added (otherwise its last line would be glued to the first line of the next piece). A .cpp or .h that is in the
folder, but that nobody includes, is reported: it is not in the rebuilt file.

In the folder made by unmongo.py --makefile the line is a double one: #include "api/add.h" /// @include "add.cpp"
The compiler reads an #include (the API of the piece), mongo the whole piece. The files that begin with
/// UNMONGO are only for make: here they do not count.
"""

import argparse
import hashlib
import os
from pathlib import Path
import re
import tempfile


DIRECTIVE = re.compile(rb'^(?:#include "[^"\n]*" )?/// @include[^\n]*\n?', re.MULTILINE)
INCLUDE = re.compile(rb'(?:#include "[^"\n]*" )?/// @include[ \t]+"([a-zA-Z0-9_./-]+\.(?:cpp|h))"[ \t]*\r?\n?')


SOLOMAKE = b"/// UNMONGO"


def merge(source):
    """Espande anche i frammenti annidati, senza ricodificare il testo."""
    source = source.resolve(strict=True)
    root = source.parent
    inputs = set()

    def expand(path):
        if path in inputs:
            raise ValueError(f"{path} is included twice, or includes itself")
        inputs.add(path)
        data = path.read_bytes()

        def replace(match):
            directive = INCLUDE.fullmatch(match[0])
            if not directive:
                line = data.count(b"\n", 0, match.start()) + 1
                raise ValueError(f"{path}, line {line} - bad @include directive")
            child = (path.parent / directive[1].decode("ascii")).resolve(strict=True)
            if root not in child.parents:
                raise ValueError(f"Piece outside {root} - {child}")
            testo = expand(child)
            return testo if testo.endswith(b"\n") or not testo else testo + b"\n"

        return DIRECTIVE.sub(replace, data)

    return expand(source), inputs


def dimenticati(source, inputs):
    """I sorgenti della cartella che nessuna direttiva nomina."""
    root = source.resolve().parent
    return sorted(str(p.relative_to(root)).replace(os.sep, "/") for p in root.rglob("*")
                  if p.suffix in (".cpp", ".h") and p.resolve() not in inputs
                  and not p.read_bytes().startswith(SOLOMAKE))


def save(output, data, inputs, force):
    if output.resolve() in inputs:
        raise ValueError(f"The destination is one of the source files - {output}")
    if not force:
        if output.exists():
            if output.read_bytes() == data:
                return
            raise ValueError(f"{output} already exists. Use --force to replace it.")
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
    parser.add_argument("output", nargs="?", type=Path, help="default ricostruito.cpp")
    parser.add_argument("--check", type=Path, metavar="FILE",
                        help="compare with FILE, byte for byte, without writing anything")
    parser.add_argument("--force", action="store_true", help="replace the destination")
    args = parser.parse_args()
    if args.check and (args.output or args.force):
        parser.error("--check does not go with output or --force")

    try:
        data, inputs = merge(args.source)
        if len(inputs) == 1:
            raise ValueError(f"No /// @include directive in {args.source}")
        for nome in dimenticati(args.source, inputs):
            print(f"WARNING: nobody includes {nome}, it does not end up in the file")
        if args.check:
            if args.check.read_bytes() != data:
                raise ValueError(f"The result is different from {args.check}")
            print(f"Identical, byte for byte, to {args.check}")
        else:
            output = args.output or Path("ricostruito.cpp")
            save(output, data, inputs, args.force)
            print(f"{len(inputs)} files -> {output} ({len(data)} bytes)")
        print(f"SHA-256 {hashlib.sha256(data).hexdigest()}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"mongo - {error}\n")


if __name__ == "__main__":
    main()
