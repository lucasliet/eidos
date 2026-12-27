#!/bin/sh
set -eu

src=$1
object="$OUT/game/$(basename "$src" .c).o"
if [ "$(realpath -m "$object")" != "$object" ]; then
    echo "compile_game.sh: object path must not cross symlinks: $object" >&2
    exit 1
fi
if [ "$object" -nt "$src" ]; then
    exit 0
fi
"${DKA}-gcc" $COMMON -c "$src" -o "$object"
