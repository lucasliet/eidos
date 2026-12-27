#!/usr/bin/env python3
"""Build deterministic PT-BR mod and Switch SD packages without ROM data."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import stat

README_SWITCH = """Pokemon Black PT-BR - Nintendo Switch

1. Extraia este ZIP na raiz do SD (o conteudo de switch/ ja fica no lugar certo).
2. Copie SEU ROM .nds de Pokemon Black para sdmc:/switch/eidos/.
   Este pacote nao contem ROM, nem arquivos extraidos do jogo.
3. No Homebrew Menu, inicie o eidos com title takeover (segure R ao abrir um jogo)
   para ter memoria suficiente.
4. O mod PT-BR ja esta em profiles/Black/mods/ptbr e nasce habilitado no Mod Manager.

Na primeira execucao o eidos verifica o ROM e extrai os dados no SD. O mod nao altera
a ROM. Nomes de especies, pessoas, cidades, habilidades e itens ficam em ingles.
O pacote contem o NRO compilado do fork lucasliet/eidos.
"""


ALLOWED_MOD_SUFFIXES = {".msg", ".txt", ".md"}
MAX_TEXT_BYTES = 2 * 1024 * 1024
WIDTHS_NOT_CHECKED = 2     # check_width.py's status without the ROM's data
MSG_LINE_RE = re.compile(r"^\s*\d+\s*=")


def check_mod_text_file(path):
    data = path.read_bytes()
    if len(data) > MAX_TEXT_BYTES:
        raise SystemExit(f"mod file exceeds 2 MiB limit: {path}")
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise SystemExit(f"mod file is not strict UTF-8 text: {path}") from None
    if "\x00" in text:
        raise SystemExit(f"mod file contains NUL byte: {path}")
    if path.suffix.lower() == ".msg":
        for line in text.split("\n"):
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and not MSG_LINE_RE.match(line):
                raise SystemExit(f"invalid .msg line in {path}: {line[:60]!r}")


def add_tree(items, source, prefix):
    root = source.resolve()
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise SystemExit(f"refusing symlink in mod tree: {path}")
        if not path.is_file() or path.name == ".DS_Store":
            continue
        if not path.resolve().is_relative_to(root):
            raise SystemExit(f"path escapes mod directory: {path}")
        if path.suffix.lower() not in ALLOWED_MOD_SUFFIXES:
            raise SystemExit(f"disallowed file type in mod package: {path}")
        check_mod_text_file(path)
        items.append((f"{prefix}/{path.relative_to(source).as_posix()}", path))


def write_zip(items, out):
    names = sorted(arc for arc, _ in items)
    if len(names) != len(set(names)):
        raise SystemExit(f"duplicate archive names in {out}")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for arc, source in sorted(items):
            info = zipfile.ZipInfo(arc, date_time=(2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            payload = source.read_bytes() if isinstance(source, Path) else source
            archive.writestr(info, payload)


def check_widths(mod):
    """Refuse a mod whose text the game would cut.  Without the ROM's data (as in
    the release workflow) the checker says so and the package is still made."""
    checker = ROOT / "tools" / "ptbr" / "check_width.py"
    status = subprocess.run([sys.executable, str(checker), "--mod", str(mod)]).returncode
    if status not in (0, WIDTHS_NOT_CHECKED):
        raise SystemExit(f"text does not fit its windows in {mod}, see above")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", required=True)
    parser.add_argument("--nro")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    mod = Path(args.mod).resolve()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not (mod / "eidos_mod.txt").is_file():
        raise SystemExit(f"not a mod directory: {mod}")
    check_widths(mod)

    mod_items = []
    add_tree(mod_items, mod, "ptbr")
    mod_zip_path = out / "Pokemon Black PT-BR (mod).zip"
    write_zip(mod_items, mod_zip_path)

    paths = [mod_zip_path]
    if args.nro:
        nro = Path(args.nro).resolve()
        if not nro.is_file() or nro.suffix.lower() != ".nro":
            raise SystemExit(f"expected an .nro executable, got: {nro}")
        with nro.open("rb") as handle:
            header = handle.read(0x14)
        if len(header) < 0x14 or header[0x10:0x14] != b"NRO0":
            raise SystemExit(f"file is not a valid NRO executable: {nro}")
        switch_items = [("switch/eidos/eidos.nro", nro)]
        add_tree(switch_items, mod, "switch/eidos/profiles/Black/mods/ptbr")
        switch_items.append(("switch/eidos/GAMESPY-LICENSE.txt", ROOT / "GAMESPY-LICENSE.txt"))
        switch_items.append(("switch/eidos/LEIA-ME.txt", README_SWITCH.encode("utf-8")))
        switch_path = out / "Pokemon Black PT-BR (Switch).zip"
        write_zip(switch_items, switch_path)
        paths.append(switch_path)

    for path in paths:
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise SystemExit(f"corrupt zip member in {path}")
            names = archive.namelist()
            if any(name.lower().endswith((".nds", ".sav", ".srl", ".dsi")) for name in names):
                raise SystemExit(f"ROM/save-like member in {path}")
        print(path)


if __name__ == "__main__":
    main()
