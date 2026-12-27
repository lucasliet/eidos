# A contained Nintendo Switch build

The scripts under `scripts/switch/` build the existing Switch host without
Docker, `dkp-pacman`, `sudo`, or writes to a system devkitPro installation.
They currently support a Linux x86_64 build host.

CMake, Ninja, Git, `uv`, a host C/C++ compiler, and the usual archive tools
must already be present. The scripts do not install host packages. Everything
they download, unpack, generate, or compile for the toolchain stays under
`.toolchain/`; that directory is ignored by Git.

## Setup and build

```bash
scripts/switch/setup-toolchain.sh
scripts/switch/build.sh
```

Where `pkg.devkitpro.org` refuses the downloads (hosted CI runners), set
`EIDOS_DEVKITPRO` to an installed devkitPro and setup uses it instead of the
pinned packages.

`JOBS` changes the parallel compile count (default: 8):

```bash
JOBS=12 scripts/switch/build.sh
```

The checkout path is restricted to ASCII letters, digits, `_`, `.`, `/`, and
`-`; output directories must not cross symlinks. The scripts reject an unsafe
path before writing or removing anything. After setup, the quick regression
checks run without rebuilding the game:

```bash
scripts/switch/test.sh
```

Setup is idempotent. The devkitPro archives and their SHA-256 digests are
pinned in `scripts/switch/packages.lock` and
`scripts/switch/packages.linux.lock`. Setup also fetches the pinned SDL3,
wasi-sdk, Binaryen, WABT, Mbed TLS, and WAMR releases through the project's
existing fetchers, checks out the exact aletheia revision from
`cmake/aletheia_pin.cmake` in `.toolchain/src/aletheia`, and installs Python
3.11.15 in `.toolchain/uv-python`. Every `uv run` and CMake configure is
pinned to that interpreter. Before compiling,
the build runs the same `package_release.py placeholders` step as the
upstream release workflow, so no ROM is needed at build time (see
[release.md](release.md), "ROM bytes in the build"). The generated include
directory and the empty data-root marker are reset first, so bytes generated
from a ROM by an earlier build cannot survive into a release. The module uses
the release configuration and the ZIP writer fixes file order, timestamps,
and permissions for reproducible packages.

The build produces:

- `build-switch/out/eidos.nro`: the homebrew program;
- `dist/eidos-nintendo-switch.zip`: the SD-card package, containing
  `switch/eidos/eidos.nro` and the GameSpy license notice.

Neither output contains a ROM or extracted game assets. The module and host
build directories are under `build-switch/`, which is ignored by Git.

## Run it

Extract the ZIP at the root of the SD card, then copy a legally obtained
Pokémon Black or White `.nds` ROM to `sdmc:/switch/eidos/`. Do not add the ROM
to the ZIP or to Git. Start eidos from the Homebrew Menu with title takeover
(hold **R** while starting a game) so it can use the memory described in
[consoles.md](consoles.md).

On the first start, eidos verifies the ROM and extracts its game data on the
console. Saves, settings, mods, and logs also stay under
`sdmc:/switch/eidos/`.
