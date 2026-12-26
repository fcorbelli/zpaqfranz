#!/usr/bin/env python3
"""Separa le librerie incorporate in zpaqfranz.cpp e verifica la ricomposizione.

    python unmongo.py
    python unmongo.py zpaqfranz.cpp src

Lascia invariati i file già identici. Se hai modificato i pezzi, scegli
un'altra cartella per la nuova estrazione. Tieni mongo.py accanto a unmongo.py.
"""

import argparse
import hashlib
import io
from pathlib import Path
import re

from mongo import DIRECTIVE, merge


# I riferimenti nella tabella delle licenze sono indentati. I marcatori del
# codice iniziano in colonna 1. Le voci 25 e 26 delimitano solo documentazione.
LICENSE = re.compile(rb"/// LICENSE_(START|END)\.(\d+)\s*")
NAMES = {
    1: "aes", 2: "salsa20", 3: "unzpaq", 5: "sha1_asm", 6: "divsufsort",
    7: "aligned_malloc", 8: "nilsimsa", 10: "crc32", 11: "md5_sha3",
    12: "crc32c", 13: "wyhash", 14: "xxhash", 15: "blake3", 16: "whirlpool",
    18: "highwayhash", 20: "sha_intrinsics", 22: "lz4", 23: "ascii_art",
    24: "curl", 27: "lzav", 28: "zstd", 29: "postami", 31: "franzsodium",
    33: "franzwireguard",
}

# Marcatori propri, indipendenti dalla versione della libreria.
SPECIAL = {
    b"/* ======== ZIPPAMI BEGIN": ("zippami", True),
    b"/* ======== ZIPPAMI END": ("zippami", False),
    b"/* ==================== BEGIN MBEDTLS AMALGAMATION": ("mbedtls", True),
    b"/* ==================== END MBEDTLS AMALGAMATION": ("mbedtls", False),
    b"#ifndef NOKOMLA /// KOMLASTART": ("komla", True),
    b"#endif /// KOMLAEND": ("komla", False),
}
PREFIXES = (b"/// LICENSE_", *SPECIAL)


def marker(line):
    match = LICENSE.fullmatch(line)
    if match:
        number = int(match[2])
        if number not in (25, 26):
            return NAMES.get(number, f"license_{number}"), match[1] == b"START"
    for prefix, event in SPECIAL.items():
        if line.startswith(prefix):
            return event
    return None


def split(data):
    if DIRECTIVE.search(data):
        raise ValueError("Il sorgente contiene già direttive /// @include")

    files = {"zpaqfranz.cpp": bytearray()}
    stack = ["zpaqfranz.cpp"]
    for number, line in enumerate(io.BytesIO(data), 1):
        event = marker(line) if line.startswith(PREFIXES) else None
        if event is None:
            files[stack[-1]].extend(line)
            continue

        name, start = event
        key = f"vendor/{name}.cpp"
        if start:
            if key in files:
                raise ValueError(f"Riga {number} - blocco duplicato {name}")
            relative = key if len(stack) == 1 else f"{name}.cpp"
            newline = b"\r\n" if line.endswith(b"\r\n") else b"\n"
            files[stack[-1]].extend(f'/// @include "{relative}"'.encode("ascii") + newline)
            files[key] = bytearray(line)
            stack.append(key)
        else:
            if stack[-1] != key:
                raise ValueError(f"Riga {number} - fine di {name} inattesa in {stack[-1]}")
            files[stack.pop()].extend(line)

    if len(stack) > 1:
        raise ValueError(f"Manca la fine del blocco {stack[-1]}")
    if len(files) == 1:
        raise ValueError("Nessun blocco riconosciuto nel sorgente")
    return files


def extract(source, directory):
    data = source.read_bytes()
    files = split(data)
    # Controlla tutti i conflitti prima di iniziare a scrivere.
    pending = []
    for name, content in files.items():
        path = directory / name
        if not path.exists():
            pending.append((path, content))
        elif path.read_bytes() != content:
            raise ValueError(f"{path} contiene modifiche. Scegli un'altra cartella.")

    (directory / "vendor").mkdir(parents=True, exist_ok=True)
    for path, content in pending:
        with path.open("xb") as out:
            out.write(content)

    main_file = directory / "zpaqfranz.cpp"
    rebuilt, inputs = merge(main_file)
    if rebuilt != data or len(inputs) != len(files):
        raise ValueError("Verifica fallita dopo la ricomposizione")
    print(f"{main_file} ({len(files['zpaqfranz.cpp'])} byte) + {len(files) - 1} frammenti")
    print(f"Ricomposizione identica a {source} ({len(data)} byte)")
    print(f"SHA-256 {hashlib.sha256(rebuilt).hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", type=Path, default=Path("zpaqfranz.cpp"))
    parser.add_argument("directory", nargs="?", type=Path, default=Path("src"))
    args = parser.parse_args()
    try:
        extract(args.source, args.directory)
    except (OSError, ValueError) as error:
        parser.exit(1, f"unmongo - {error}\n")


if __name__ == "__main__":
    main()
