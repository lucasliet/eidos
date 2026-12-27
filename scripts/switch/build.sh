#!/usr/bin/env bash
set -euo pipefail

ROOT="$(realpath "$(dirname "${BASH_SOURCE[0]}")/../..")"
if [[ "$ROOT" =~ [^A-Za-z0-9_./-] ]]; then
    echo "error: the Switch build path contains unsafe characters: $ROOT" >&2
    exit 1
fi
TC="$ROOT/.toolchain"
BUILD="$ROOT/build-switch"
HOST_BUILD="$BUILD/host"
OUT="$BUILD/out"
DIST="$ROOT/dist/eidos-nintendo-switch.zip"
JOBS="${JOBS:-8}"
RELAY="${EIDOS_DEFAULT_RELAY:-tls://relay.project-holon.com:20609}"

source "$ROOT/scripts/switch/path.sh"
assert_physical_paths "$BUILD" "$BUILD/module" "$HOST_BUILD" "$OUT" "$ROOT/dist" "$DIST"
if [[ ! -f "$TC/env.sh" ]]; then
    echo "error: run scripts/switch/setup-toolchain.sh first" >&2
    exit 1
fi
source "$TC/env.sh"
case "${UV_PYTHON:-}" in
    "$TC"/uv-python/*) ;;
    *) echo "error: run the updated scripts/switch/setup-toolchain.sh first" >&2; exit 1 ;;
esac

SDL3_PREFIX="$(uv run -q --no-project python "$ROOT/tools/fetch_sdl.py" \
    --locate mingw | tail -n 1)"
WABT_ROOT="$(uv run -q --no-project python "$ROOT/tools/fetch_wasm.py" \
    --locate | sed -n 's/^WABT_ROOT=//p')"
if [[ ! -d "$SDL3_PREFIX/include/SDL3" || ! -f "$WABT_ROOT/wasm2c/wasm-rt-impl.c" ]]; then
    echo "error: the contained SDL3 or wasm2c installation is incomplete" >&2
    exit 1
fi

rm -f "$OUT/eidos.nro" "$DIST"
"$ROOT/scripts/switch/prepare-rom-free.sh"
uv run -q --no-project python "$ROOT/tools/build64.py" \
    --build-dir "$BUILD" \
    --aletheia-root "$TC/src/aletheia" \
    --data-root "$BUILD/no-game-data/extract/data" \
    --sdl3-prefix "$SDL3_PREFIX" \
    --relay "$RELAY" \
    --release --generate --fast --host-jobs "$JOBS"

cmake -S "$ROOT/host" -B "$HOST_BUILD" \
    -DEIDOS_HOST_BOUNDS_CHECKS=ON \
    -DCMAKE_MAKE_PROGRAM="$(command -v ninja)" \
    -DPython3_EXECUTABLE="$UV_PYTHON" \
    -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF \
    -DCMAKE_EXPORT_NO_PACKAGE_REGISTRY=ON
cmake --build "$HOST_BUILD" --target game.h gl_imports.c

VERSION="$(sed -n 's/^project(eidos VERSION \([0-9.]*\).*/\1/p' "$ROOT/CMakeLists.txt")"
if [[ -z "$VERSION" ]]; then
    echo "error: could not read the eidos version" >&2
    exit 1
fi

EIDOS_VERSION="${EIDOS_VERSION:-$VERSION}" JOBS="$JOBS" \
    sh "$ROOT/host/switch/build.sh" \
    "$HOST_BUILD" "$WABT_ROOT" "$SDL3_PREFIX/include" "$OUT"

mkdir -p "$(dirname "$DIST")"
uv run -q --no-project python "$ROOT/tools/package_switch.py" \
    --nro "$OUT/eidos.nro" --out "$DIST"

sha256sum "$OUT/eidos.nro" "$DIST"
echo "NRO: $OUT/eidos.nro"
echo "package: $DIST"
