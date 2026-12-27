assert_physical_paths() {
    local path physical
    for path in "$@"; do
        physical="$(realpath -m "$path")"
        if [[ "$physical" != "$path" ]]; then
            echo "error: output path must not cross symlinks: $path" >&2
            return 1
        fi
    done
}
