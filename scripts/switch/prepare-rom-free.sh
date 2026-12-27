#!/usr/bin/env bash
set -euo pipefail

ROOT="$(realpath "$(dirname "${BASH_SOURCE[0]}")/../..")"
if [[ "$ROOT" =~ [^A-Za-z0-9_./-] ]]; then
    echo "error: the Switch build path contains unsafe characters: $ROOT" >&2
    exit 1
fi
TC="$ROOT/.toolchain"
GEN="$TC/src/aletheia/build/gen"
GEN_PARENT="$TC/src/aletheia/build"
NO_GAME_DATA="$ROOT/build-switch/no-game-data"

source "$ROOT/scripts/switch/path.sh"
assert_physical_paths "$GEN_PARENT" "$ROOT/build-switch"
source "$TC/env.sh"
rm -rf "$GEN" "$NO_GAME_DATA"
uv run -q --no-project python "$ROOT/tools/package_release.py" placeholders \
    --aletheia-root "$TC/src/aletheia"
