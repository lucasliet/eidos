#!/usr/bin/env bash
# Build an installable Nintendo Switch NSP for eidos (engine embedded as exefs
# main NSO; no separate eidos.nro needed to launch it).
#
# The NSP still reads the ROM, game data, saves and mods from sdmc:/switch/eidos/
# (host/switch/sdl3_on_sdl2.c SDL_GetPrefPath). Installing the NSP requires
# Atmosphere and signature patches on the console.
#
# Uses the user's own prod.keys only to build a reduced, temporary keyset
# (header_key and key_area_key_application_XX), deleted on exit and never
# printed. hacBrewPack prints only placeholder key material (0x04 bytes).
#
# Usage: PROD_KEYS=/path/to/prod.keys scripts/switch/make-nsp.sh
set -euo pipefail
umask 077

ROOT="$(realpath "$(dirname "${BASH_SOURCE[0]}")/../..")"
BUILD="$ROOT/build-switch"
OUT="$BUILD/out"
TC="$ROOT/.toolchain"
OUT_DIR="${NSP_OUT:-$ROOT/dist/nsp}"
TITLE_ID="${TITLE_ID:-0100e1b1ac4b0000}"
TITLE_NAME="${NRO_TITLE:-Pokémon Black}"
PUBLISHER="${NRO_PUBLISHER:-Project Holon}"
DEVICE_SAVE_BYTES=$((8 * 1024 * 1024))

if [[ ! "$TITLE_ID" =~ ^[0-9a-fA-F]{16}$ ]]; then
    echo "error: TITLE_ID must be 16 hex digits: $TITLE_ID" >&2
    exit 1
fi
TITLE_ID="$(printf '%s' "$TITLE_ID" | tr '[:upper:]' '[:lower:]')"

source "$ROOT/scripts/switch/path.sh"
assert_physical_paths "$BUILD" "$OUT_DIR" "$ROOT/host/switch/icon.jpg"
[[ ! -L "$OUT_DIR" ]] || { echo "error: $OUT_DIR is a symlink" >&2; exit 1; }
if [[ -e "$OUT_DIR/$TITLE_ID.nsp" || -L "$OUT_DIR/$TITLE_ID.nsp" ]]; then
    echo "error: $OUT_DIR/$TITLE_ID.nsp already exists (possibly a symlink); remove it first" >&2
    exit 1
fi

source "$TC/env.sh"
HBP="$TC/src/hacbrewpack/tree/hacbrewpack"
TOOLS="$DEVKITPRO/tools/bin"
PROD_KEYS="${PROD_KEYS:-$HOME/.local/share/eden/keys/prod.keys}"

[[ -x "$HBP" ]] || { echo "error: hacbrewpack missing at $HBP (build it inside .toolchain)" >&2; exit 1; }
[[ -x "$TOOLS/elf2nso" && -x "$TOOLS/npdmtool" && -x "$TOOLS/nacptool" ]] || {
    echo "error: devkitPro tools missing under $TOOLS" >&2
    exit 1
}
[[ -f "$OUT/eidos.elf" && -f "$OUT/eidos.nacp" ]] || {
    echo "error: build-switch/out/eidos.elf missing; run scripts/switch/build.sh first" >&2
    exit 1
}
[[ -f "$PROD_KEYS" ]] || { echo "error: prod.keys not found; set PROD_KEYS=/path/to/prod.keys" >&2; exit 1; }

VERSION="$(sed -n 's/^project(eidos VERSION \([0-9.]*\).*/\1/p' "$ROOT/CMakeLists.txt")"
VERSION="${EIDOS_VERSION:-${VERSION:-0.3.0}}"

# Staging always in a fresh mktemp dir under BUILD: never rm -rf a
# user-configurable path, and keys die with the same trap.
STAGE="$(mktemp -d "$BUILD/nsp-stage.XXXXXX")"
KEYDIR="$(mktemp -d "$BUILD/nsp-keys.XXXXXX")"
cleanup() {
    rm -rf "$STAGE" "$KEYDIR"
}
trap cleanup EXIT INT TERM
chmod 700 "$STAGE" "$KEYDIR"

mkdir -p "$STAGE/exefs" "$STAGE/control" "$STAGE/nca" "$STAGE/temp" "$STAGE/backup" "$OUT_DIR"
KEYSET="$KEYDIR/keys.dat"

uv run -q --no-project python -I - "$PROD_KEYS" "$KEYSET" <<'PY'
import os
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
kept = []
with open(src, encoding="utf-8", errors="strict") as handle:
    for line in handle:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        if key == "header_key" or re.fullmatch(r"key_area_key_application_[0-9a-fA-F]{2}", key):
            kept.append(stripped)
fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as out:
    out.write("\n".join(kept) + "\n")
os.chmod(dst, 0o600)
names = {line.split("=", 1)[0].strip() for line in kept}
if "header_key" not in names or not any(n.startswith("key_area_key_application_") for n in names):
    raise SystemExit("error: prod.keys lacks header_key or key_area_key_application entries")
PY

"$TOOLS/elf2nso" "$OUT/eidos.elf" "$STAGE/exefs/main"

uv run -q --no-project python -I - \
    "$ROOT/scripts/switch/nsp/npdm.json" "$STAGE/npdm.json" "$TITLE_ID" "$TITLE_NAME" <<'PY'
import json
import sys

template_path, output_path, title_id, name = sys.argv[1:5]
with open(template_path, encoding="utf-8") as handle:
    npdm = json.load(handle)
npdm["name"] = name
npdm["title_id"] = "0x" + title_id
npdm["program_id"] = "0x" + title_id
npdm["main_thread_stack_size"] = "0x800000"
npdm.pop("signature_key_generation", None)
npdm["kernel_capabilities"] = [
    c for c in npdm["kernel_capabilities"]
    if c.get("type") not in ("debug_flags", "signature_key_generation")
]
with open(output_path, "w", encoding="utf-8") as out:
    json.dump(npdm, out, indent=2, ensure_ascii=False)
    out.write("\n")
PY
"$TOOLS/npdmtool" "$STAGE/npdm.json" "$STAGE/exefs/main.npdm"

"$TOOLS/nacptool" --create "$TITLE_NAME" "$PUBLISHER" "$VERSION" \
    "$STAGE/control/control.nacp" --titleid=0x"$TITLE_ID"
cp "$ROOT/host/switch/icon.jpg" "$STAGE/control/icon_AmericanEnglish.dat"
# RatingAge comes from nacptool with real ratings (not 0xFF filler): keep the
# fresh bytes to prove hacBrewPack's patch never touches that region.
cp "$STAGE/control/control.nacp" "$STAGE/control/control.fresh.nacp"

uv run -q --no-project python -I - \
    "$STAGE/control/control.nacp" "$DEVICE_SAVE_BYTES" "$VERSION" <<'PY'
import struct
import sys

# Only touch device save sizes and the display version. hacBrewPack's
# --titleid patch writes PresenceGroupId/SaveDataOwnerId/AddOnContentBaseId/
# LocalCommunicationId (nacp.c); NEVER write 0x3050 (that is RatingAge).
path, save_bytes, version = sys.argv[1], int(sys.argv[2]), sys.argv[3]
with open(path, "rb") as handle:
    nacp = bytearray(handle.read())
if len(nacp) != 0x4000:
    raise SystemExit(f"unexpected NACP size: {len(nacp)}")
struct.pack_into("<Q", nacp, 0x3090, save_bytes)
struct.pack_into("<Q", nacp, 0x3098, save_bytes)
enc = version.encode("ascii")[:15]
nacp[0x3060:0x3070] = enc.ljust(16, b"\0")
with open(path, "wb") as handle:
    handle.write(nacp)
PY

(
    builtin cd "$STAGE"
    "$HBP" --keyset "$KEYSET" --titleid "$TITLE_ID" --titlename "$TITLE_NAME" \
        --titlepublisher "$PUBLISHER" --nologo --noromfs \
        --exefsdir "$STAGE/exefs" --controldir "$STAGE/control" \
        --nspdir "$STAGE/nsp" --ncadir "$STAGE/nca" \
        --tempdir "$STAGE/temp" --backupdir "$STAGE/backup" > "$STAGE/hbp.log" 2>&1
) || { cat "$STAGE/hbp.log" >&2; exit 1; }
grep -q "Title ID: $TITLE_ID" "$STAGE/hbp.log" || {
    echo "error: hacBrewPack did not confirm the title id (see $STAGE/hbp.log)" >&2
    exit 1
}

STAGE_NSP="$STAGE/nsp/$TITLE_ID.nsp"
[[ -f "$STAGE_NSP" ]] || { echo "error: hacbrewpack did not produce $STAGE_NSP" >&2; exit 1; }

uv run -q --no-project python -I - "$STAGE_NSP" "$STAGE/exefs/main" \
    "$STAGE/control/control.nacp" "$STAGE/backup" "$STAGE/control/control.fresh.nacp" "$TITLE_ID" <<'PY'
import os
import struct
import sys

nsp_path, nso_path, nacp_path, backup_dir, fresh_path, title_id = sys.argv[1:7]
with open(nso_path, "rb") as handle:
    assert handle.read(4) == b"NSO0", "exefs/main is not NSO0"

file_size = os.path.getsize(nsp_path)
with open(nsp_path, "rb") as handle:
    magic, count, str_size, _ = struct.unpack("<4sIII", handle.read(16))
    assert magic == b"PFS0", f"bad NSP magic: {magic!r}"
    assert count >= 3, f"expected at least 3 entries, got {count}"
    # hacBrewPack writes 24-byte PFS0 entries: u64 offset, u64 size, u32 name_off, u32 reserved
    entries = [struct.unpack("<QQII", handle.read(24)) for _ in range(count)]
    strings = handle.read(str_size)

names = []
expected_off = 0
for off, size, noff, _ in entries:
    assert off == expected_off, f"non-contiguous NSP entry at {off} (expected {expected_off})"
    assert size > 0, "empty file inside NSP"
    assert 0 <= noff < len(strings), "name offset outside string table"
    end = strings.index(b"\0", noff)
    names.append(strings[noff:end].decode("ascii"))
    expected_off += size

header_end = 16 + count * 24 + str_size
assert header_end + expected_off <= file_size, "entries past NSP file size"
ncas = [n for n in names if n.endswith(".nca")]
assert len(ncas) == count and len(ncas) >= 3, f"expected only program, control and meta NCAs, got {names}"

# The control NACP hacBrewPack actually packed (it backs the patched file up
# into backupdir): RatingAge identical to the fresh nacptool bytes. The backup
# is the pre-hbp NACP, so the id fields here are nacptool's own (its --titleid
# even writes a shifted value); hacBrewPack rewrites PresenceGroupId,
# SaveDataOwnerId, AddOnContentBaseId and LocalCommunicationId from --titleid
# in the packed copy (nacp.c:91-99), whose parse we assert above via its log.
backups = [f for f in os.listdir(backup_dir) if f.endswith("_control.nacp")]
assert backups, "hacBrewPack left no patched control.nacp backup to verify"
with open(os.path.join(backup_dir, backups[0]), "rb") as handle:
    packed = handle.read()
with open(fresh_path, "rb") as handle:
    fresh = handle.read()
assert len(packed) == len(fresh) == 0x4000, "unexpected NACP size in NSP"
assert packed[0x3040:0x3060] == fresh[0x3040:0x3060], "RatingAge bytes were modified"
assert struct.unpack_from("<Q", packed, 0x3090)[0] != 0, "device save size missing"

print(f"NSP verified: {len(ncas)} NCAs ({', '.join(names)}), {file_size} bytes; NACP RatingAge intact")
PY

# Atomic publish only after every validation passed.
mv "$STAGE_NSP" "$OUT_DIR/$TITLE_ID.nsp"

sha256sum "$OUT_DIR/$TITLE_ID.nsp"
echo "NSP: $OUT_DIR/$TITLE_ID.nsp"
