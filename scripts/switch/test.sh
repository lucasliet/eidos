#!/usr/bin/env bash
set -euo pipefail

ROOT="$(realpath "$(dirname "${BASH_SOURCE[0]}")/../..")"
TEST_ROOT="$ROOT/build-switch/script-tests"
TC="$ROOT/.toolchain"

source "$TC/env.sh"
resolved_python="$(uv run -q --no-project python -I -c 'import sys; print(sys.executable)')"
case "$resolved_python" in
    "$TC"/uv-python/*) ;;
    *) echo "error: Python escaped the toolchain: $resolved_python" >&2; exit 1 ;;
esac
echo "contained Python: ok"

source "$ROOT/scripts/switch/path.sh"
assert_physical_paths "$ROOT/build-switch" "$TEST_ROOT"
rm -rf "$TEST_ROOT"
mkdir -p "$TEST_ROOT"

expect_status() {
    local expected=$1
    shift
    local actual
    set +e
    "$@"
    actual=$?
    set -e
    if [[ "$actual" -ne "$expected" ]]; then
        echo "error: expected status $expected, got $actual: $*" >&2
        exit 1
    fi
}

for rom in Black.nds Black.dsi Black.srl; do
    git -C "$ROOT" check-ignore -q --no-index "$rom"
done
echo "ROM ignore rules: ok"

mkdir -p "$TC/src/aletheia/build/gen"
printf 'ROM_SENTINEL\n' > "$TC/src/aletheia/build/gen/h16_ov119_021E8190.inc"
mkdir -p "$ROOT/build-switch/no-game-data/extract"
printf 'stale data\n' > "$ROOT/build-switch/no-game-data/extract/arm9_dec.bin"
"$ROOT/scripts/switch/prepare-rom-free.sh"
if grep -R 'ROM_SENTINEL' "$TC/src/aletheia/build/gen" >/dev/null; then
    echo "error: ROM-derived include survived preparation" >&2
    exit 1
fi
test ! -e "$ROOT/build-switch/no-game-data"
echo "ROM-free source preparation: ok"

mkdir -p "$TEST_ROOT/compiler/bin" "$TEST_ROOT/compiler/out/game"
printf '#!/bin/sh\nexit 42\n' > "$TEST_ROOT/compiler/bin/aarch64-none-elf-gcc"
chmod +x "$TEST_ROOT/compiler/bin/aarch64-none-elf-gcc"
printf 'int game;\n' > "$TEST_ROOT/compiler/game_0.c"
printf 'old object\n' > "$TEST_ROOT/compiler/out/game/game_0.o"
touch -d '2020-01-01' "$TEST_ROOT/compiler/out/game/game_0.o"
expect_status 42 env OUT="$TEST_ROOT/compiler/out" \
    DKA="$TEST_ROOT/compiler/bin/aarch64-none-elf" COMMON='-O0' \
    sh "$ROOT/host/switch/compile_game.sh" "$TEST_ROOT/compiler/game_0.c"
echo "compiler failure propagation: ok"

expect_status 1 sh "$ROOT/host/switch/build.sh" \
    "$TEST_ROOT/path with spaces" "$TEST_ROOT" "$TEST_ROOT" "$TEST_ROOT/out"
mkdir -p "$TEST_ROOT/space root/scripts/switch"
cp "$ROOT/scripts/switch/build.sh" "$TEST_ROOT/space root/scripts/switch/build.sh"
expect_status 1 bash "$TEST_ROOT/space root/scripts/switch/build.sh"
echo "whitespace guards: ok"

unsafe_root="$TEST_ROOT/"'$(touch${IFS}ENV_COMMAND_RAN)'
mkdir -p "$unsafe_root/scripts/switch"
cp "$ROOT/scripts/switch/build.sh" "$unsafe_root/scripts/switch/build.sh"
expect_status 1 bash "$unsafe_root/scripts/switch/build.sh"
test ! -e "$ROOT/ENV_COMMAND_RAN"
echo "command-substitution path guard: ok"

symlink_root="$TEST_ROOT/symlink-prepare"
mkdir -p "$symlink_root/scripts/switch" "$symlink_root/.toolchain/src/aletheia" \
    "$symlink_root/build-switch" "$TEST_ROOT/external-gen/gen"
cp "$ROOT/scripts/switch/prepare-rom-free.sh" "$symlink_root/scripts/switch/prepare-rom-free.sh"
cp "$ROOT/scripts/switch/path.sh" "$symlink_root/scripts/switch/path.sh"
ln -s "$TEST_ROOT/external-gen" "$symlink_root/.toolchain/src/aletheia/build"
printf 'keep\n' > "$TEST_ROOT/external-gen/gen/sentinel"
expect_status 1 bash "$symlink_root/scripts/switch/prepare-rom-free.sh"
test -f "$TEST_ROOT/external-gen/gen/sentinel"

mkdir -p "$symlink_root/.toolchain/src/aletheia/build" "$TEST_ROOT/external-output"
rm "$symlink_root/.toolchain/src/aletheia/build"
mkdir -p "$symlink_root/.toolchain/src/aletheia/build"
rmdir "$symlink_root/build-switch"
ln -s "$TEST_ROOT/external-output" "$symlink_root/build-switch"
expect_status 1 bash "$symlink_root/scripts/switch/prepare-rom-free.sh"

cp "$ROOT/scripts/switch/build.sh" "$symlink_root/scripts/switch/build.sh"
expect_status 1 bash "$symlink_root/scripts/switch/build.sh"

out_root="$TEST_ROOT/symlink-out"
mkdir -p "$out_root/scripts/switch" "$out_root/build-switch" "$out_root/dist" \
    "$TEST_ROOT/external-nro"
cp "$ROOT/scripts/switch/build.sh" "$out_root/scripts/switch/build.sh"
cp "$ROOT/scripts/switch/path.sh" "$out_root/scripts/switch/path.sh"
ln -s "$TEST_ROOT/external-nro" "$out_root/build-switch/out"
printf 'keep old NRO\n' > "$TEST_ROOT/external-nro/eidos.nro"
expect_status 1 bash "$out_root/scripts/switch/build.sh"
test "$(cat "$TEST_ROOT/external-nro/eidos.nro")" = 'keep old NRO'

setup_root="$TEST_ROOT/symlink-setup"
mkdir -p "$setup_root/scripts/switch" "$TEST_ROOT/external-toolchain"
cp "$ROOT/scripts/switch/setup-toolchain.sh" "$setup_root/scripts/switch/setup-toolchain.sh"
cp "$ROOT/scripts/switch/path.sh" "$setup_root/scripts/switch/path.sh"
ln -s "$TEST_ROOT/external-toolchain" "$setup_root/.toolchain"
printf 'keep env\n' > "$TEST_ROOT/external-toolchain/env.sh"
expect_status 1 bash "$setup_root/scripts/switch/setup-toolchain.sh"
test "$(cat "$TEST_ROOT/external-toolchain/env.sh")" = 'keep env'

mkdir -p "$TEST_ROOT/host-out" "$TEST_ROOT/external-host/game"
ln -s "$TEST_ROOT/external-host/game" "$TEST_ROOT/host-out/game"
expect_status 1 env DEVKITPRO="$TC/opt/devkitpro" sh "$ROOT/host/switch/build.sh" \
    "$TEST_ROOT" "$TEST_ROOT" "$TEST_ROOT" "$TEST_ROOT/host-out"

mkdir -p "$TEST_ROOT/host-files-out/game" "$TEST_ROOT/host-files-out/host" \
    "$TEST_ROOT/external-host-files"
printf 'do not overwrite\n' > "$TEST_ROOT/external-host-files/important"
ln -s "$TEST_ROOT/external-host-files/important" "$TEST_ROOT/host-files-out/sdl2_names.txt"
expect_status 1 env DEVKITPRO="$TC/opt/devkitpro" sh "$ROOT/host/switch/build.sh" \
    "$TEST_ROOT" "$TEST_ROOT" "$TEST_ROOT" "$TEST_ROOT/host-files-out"
test "$(cat "$TEST_ROOT/external-host-files/important")" = 'do not overwrite'

setup_cache_root="$TEST_ROOT/symlink-cache"
mkdir -p "$setup_cache_root/scripts/switch" "$setup_cache_root/.toolchain" \
    "$TEST_ROOT/external-wasm"
cp "$ROOT/scripts/switch/setup-toolchain.sh" "$setup_cache_root/scripts/switch/setup-toolchain.sh"
cp "$ROOT/scripts/switch/path.sh" "$setup_cache_root/scripts/switch/path.sh"
ln -s "$TEST_ROOT/external-wasm" "$setup_cache_root/.toolchain/wasm"
printf 'keep cache\n' > "$TEST_ROOT/external-wasm/sentinel"
expect_status 1 bash "$setup_cache_root/scripts/switch/setup-toolchain.sh"
test -f "$TEST_ROOT/external-wasm/sentinel"

printf 'keep object\n' > "$TEST_ROOT/external-host-files/object"
rm "$TEST_ROOT/compiler/out/game/game_0.o"
ln -s "$TEST_ROOT/external-host-files/object" "$TEST_ROOT/compiler/out/game/game_0.o"
expect_status 1 env OUT="$TEST_ROOT/compiler/out" \
    DKA="$TEST_ROOT/compiler/bin/aarch64-none-elf" COMMON='-O0' \
    sh "$ROOT/host/switch/compile_game.sh" "$TEST_ROOT/compiler/game_0.c"
test "$(cat "$TEST_ROOT/external-host-files/object")" = 'keep object'
echo "symlink deletion guards: ok"

printf '{invalid json\n' > "$TEST_ROOT/invalid.lock"
expect_status 1 uv run -q --no-project python "$ROOT/scripts/switch/manifest.py" \
    "$TEST_ROOT/invalid.lock" "$ROOT/scripts/switch/packages.linux.lock"
echo "invalid manifest rejection: ok"

uv run -q --no-project python -I - \
    "$ROOT/scripts/switch/packages.linux.lock" "$TEST_ROOT/incomplete.lock" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    document = json.load(handle)
del document["packages"]["uam"]
with open(sys.argv[2], "w", encoding="utf-8") as handle:
    json.dump(document, handle)
PY
expect_status 1 uv run -q --no-project python "$ROOT/scripts/switch/manifest.py" \
    "$ROOT/scripts/switch/packages.lock" "$TEST_ROOT/incomplete.lock"
echo "incomplete manifest rejection: ok"

mkdir -p "$TEST_ROOT/package"
printf 'NRO test payload\n' > "$TEST_ROOT/package/eidos.nro"
uv run -q --no-project python "$ROOT/tools/package_switch.py" \
    --nro "$TEST_ROOT/package/eidos.nro" --out "$TEST_ROOT/package/first.zip"
uv run -q --no-project python "$ROOT/tools/package_switch.py" \
    --nro "$TEST_ROOT/package/eidos.nro" --out "$TEST_ROOT/package/second.zip"
cmp "$TEST_ROOT/package/first.zip" "$TEST_ROOT/package/second.zip"
uv run -q --no-project python -I - "$TEST_ROOT/package/first.zip" <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as package:
    assert package.namelist() == ["switch/eidos/GAMESPY-LICENSE.txt", "switch/eidos/eidos.nro"]
    assert package.infolist()[0].date_time == (2020, 1, 1, 0, 0, 0)
PY
echo "deterministic package: ok"
