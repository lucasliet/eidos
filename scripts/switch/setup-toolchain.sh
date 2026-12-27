#!/usr/bin/env bash
set -euo pipefail

ROOT="$(realpath "$(dirname "${BASH_SOURCE[0]}")/../..")"
if [[ "$ROOT" =~ [^A-Za-z0-9_./-] ]]; then
    echo "error: the Switch toolchain path contains unsafe characters: $ROOT" >&2
    exit 1
fi
TC="$ROOT/.toolchain"
DKP="${EIDOS_DEVKITPRO:-$TC/opt/devkitpro}"
PKGS="$TC/pkgs"
MARKS="$TC/.extracted-linux"
LIBS_LOCK="$ROOT/scripts/switch/packages.lock"
LINUX_LOCK="$ROOT/scripts/switch/packages.linux.lock"
ALETHEIA="$TC/src/aletheia"
source "$ROOT/scripts/switch/path.sh"
assert_physical_paths "$TC" "$PKGS" "$DKP" "$MARKS" "$TC/src" \
    "$TC/.extract-tmp" "$TC/uv-cache" "$TC/uv-python" \
    "$TC/uv-python-bin" "$TC/wasm" "$TC/sdl" "$TC/mbedtls" \
    "$TC/wamr" "$TC/aletheia-cache" "$TC/xdg-cache" "$TC/env.sh" "$ALETHEIA"

if [[ "$(uname -s):$(uname -m)" != "Linux:x86_64" ]]; then
    echo "error: this pinned toolchain supports Linux x86_64 only" >&2
    exit 1
fi

for tool in cmake ninja curl tar zstd xz git uv gcc g++ realpath pkg-config sha256sum; do
    command -v "$tool" >/dev/null || {
        echo "error: required host tool not found: $tool" >&2
        exit 1
    }
done

mkdir -p "$PKGS" "$DKP" "$MARKS" "$TC/src"
export UV_CACHE_DIR="$TC/uv-cache"
export UV_PYTHON_INSTALL_DIR="$TC/uv-python"
export UV_PYTHON_BIN_DIR="$TC/uv-python-bin"
export UV_MANAGED_PYTHON=1
PYTHON_VERSION=3.11.15
uv python install --no-bin "$PYTHON_VERSION"
UV_PYTHON="$(uv python find --managed-python "$PYTHON_VERSION")"
export UV_PYTHON
case "$UV_PYTHON" in
    "$TC"/uv-python/*) ;;
    *) echo "error: uv selected a Python outside $TC: $UV_PYTHON" >&2; exit 1 ;;
esac

# EIDOS_DEVKITPRO names a devkitPro that is already installed (CI copies it from
# devkitPro's image, because pkg.devkitpro.org answers 403 to hosted runners).
if [[ -z "${EIDOS_DEVKITPRO:-}" ]]; then
manifest_output="$(uv run -q --no-project python "$ROOT/scripts/switch/manifest.py" \
    "$LIBS_LOCK" "$LINUX_LOCK")"
if [[ -z "$manifest_output" ]]; then
    echo "error: the devkitPro manifest is empty" >&2
    exit 1
fi

while read -r file sha url; do
    tarball="$PKGS/$file"
    assert_physical_paths "$tarball" "$tarball.part" "$MARKS/$file"
    if [[ -f "$tarball" ]] && ! echo "$sha  $tarball" | sha256sum -c - >/dev/null 2>&1; then
        rm -f "$tarball" "$MARKS/$file"
    fi
    if [[ ! -f "$tarball" ]]; then
        echo "fetch $file"
        curl --http1.1 -fsSL --retry 3 -A dkp-pacman/6.0.2 \
            -o "$tarball.part" "$url"
        mv "$tarball.part" "$tarball"
    fi
    echo "$sha  $tarball" | sha256sum -c - >/dev/null || {
        echo "error: SHA-256 mismatch: $file" >&2
        exit 1
    }
done <<< "$manifest_output"

scratch="$TC/.extract-tmp"
assert_physical_paths "$scratch"
while read -r file sha url; do
    [[ -f "$MARKS/$file" ]] && continue
    assert_physical_paths "$scratch" "$MARKS/$file"
    echo "extract $file"
    rm -rf "$scratch"
    mkdir -p "$scratch"
    tar --no-same-owner --no-same-permissions -xf "$PKGS/$file" -C "$scratch"
    if [[ -d "$scratch/opt/devkitpro" ]]; then
        cp -a "$scratch/opt/devkitpro/." "$DKP/"
    else
        cp -a "$scratch/." "$DKP/"
    fi
    touch "$MARKS/$file"
done <<< "$manifest_output"
rm -rf "$scratch"

grep -rlF "/opt/devkitpro" "$DKP" \
    --include='*.pc' --include='*.la' --include='*.cmake' \
    --include='*.specs' --include='*.sh' --include='*.py' 2>/dev/null |
    while read -r file; do
        sed -i -e "s|$DKP|@@DKP@@|g" -e "s|/opt/devkitpro|$DKP|g" -e "s|@@DKP@@|$DKP|g" "$file"
    done
fi

{
    printf 'export DEVKITPRO=%q\n' "$DKP"
    printf 'export DEVKITA64=%q\n' "$DKP/devkitA64"
    printf '%s\n' 'export PATH="$DEVKITA64/bin:$DEVKITPRO/tools/bin:$PATH"'
    printf 'export EIDOS_WASM_CACHE=%q\n' "$TC/wasm"
    printf 'export EIDOS_SDL_CACHE=%q\n' "$TC/sdl"
    printf 'export EIDOS_MBEDTLS_CACHE=%q\n' "$TC/mbedtls"
    printf 'export EIDOS_WAMR_CACHE=%q\n' "$TC/wamr"
    printf 'export EIDOS_ALETHEIA_CACHE=%q\n' "$TC/aletheia-cache"
    printf 'export XDG_CACHE_HOME=%q\n' "$TC/xdg-cache"
    printf 'export UV_CACHE_DIR=%q\n' "$TC/uv-cache"
    printf 'export UV_PYTHON_INSTALL_DIR=%q\n' "$TC/uv-python"
    printf 'export UV_PYTHON_BIN_DIR=%q\n' "$TC/uv-python-bin"
    printf 'export UV_MANAGED_PYTHON=1\n'
    printf 'export UV_PYTHON=%q\n' "$UV_PYTHON"
} > "$TC/env.sh"

source "$TC/env.sh"

PIN="$(sed -n 's/.*EIDOS_ALETHEIA_PIN "\([0-9a-f]\{40\}\)".*/\1/p' \
    "$ROOT/cmake/aletheia_pin.cmake" | head -n 1)"
if [[ ! "$PIN" =~ ^[0-9a-f]{40}$ ]]; then
    echo "error: could not read the aletheia pin" >&2
    exit 1
fi

if [[ ! -d "$ALETHEIA/.git" ]]; then
    if [[ -e "$ALETHEIA" ]]; then
        echo "error: $ALETHEIA exists but is not a git checkout" >&2
        exit 1
    fi
    git init -q "$ALETHEIA"
    git -C "$ALETHEIA" remote add origin https://github.com/Project-Holon/aletheia.git
fi
if [[ "$(git -C "$ALETHEIA" remote get-url origin)" != "https://github.com/Project-Holon/aletheia.git" ]]; then
    echo "error: unexpected aletheia origin in $ALETHEIA" >&2
    exit 1
fi
if ! git -C "$ALETHEIA" cat-file -e "$PIN^{commit}" 2>/dev/null; then
    git -C "$ALETHEIA" fetch --depth 1 origin "$PIN"
fi
if [[ "$(git -C "$ALETHEIA" rev-parse HEAD 2>/dev/null || true)" != "$PIN" ]]; then
    if [[ -n "$(git -C "$ALETHEIA" status --porcelain --untracked-files=no)" ]]; then
        echo "error: refusing to replace local aletheia changes in $ALETHEIA" >&2
        exit 1
    fi
    git -C "$ALETHEIA" checkout -q --detach "$PIN"
fi
if [[ -n "$(git -C "$ALETHEIA" status --porcelain --untracked-files=no)" ]]; then
    echo "error: the pinned aletheia checkout has tracked changes" >&2
    exit 1
fi

uv run -q --no-project python "$ROOT/tools/fetch_sdl.py" --flavor mingw
uv run -q --no-project python "$ROOT/tools/fetch_wasm.py"
uv run -q --no-project python "$ROOT/tools/fetch_mbedtls.py"
uv run -q --no-project python "$ROOT/tools/fetch_wamr.py"

"$DEVKITA64/bin/aarch64-none-elf-gcc" --version | head -n 1
test -x "$DEVKITPRO/tools/bin/elf2nro"
test -x "$DEVKITPRO/tools/bin/nacptool"
echo "toolchain ready: $TC"
