#!/usr/bin/env python3
import json
import sys

REQUIRED_LIBS = {
    "devkitA64",
    "devkita64-cmake",
    "devkita64-newlib",
    "devkita64-rules",
    "dkp-cmake-common-utils",
    "libnx",
    "switch-cmake",
    "switch-curl",
    "switch-glad",
    "switch-libdrm_nouveau",
    "switch-libpng",
    "switch-mesa",
    "switch-pkg-config",
    "switch-sdl2",
    "switch-zlib",
}
REQUIRED_LINUX = {
    "devkita64-binutils",
    "devkita64-gcc",
    "general-tools",
    "switch-tools",
    "uam",
}


def load_packages(path, required):
    with open(path, encoding="utf-8") as handle:
        document = json.load(handle)
    packages = document["packages"]
    missing = sorted(required - packages.keys())
    unexpected = sorted(packages.keys() - required)
    if missing or unexpected:
        raise SystemExit(f"{path}: missing={missing}, unexpected={unexpected}")
    return document["base_url"], packages


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: manifest.py packages.lock packages.linux.lock")
    groups = (
        load_packages(sys.argv[1], REQUIRED_LIBS),
        load_packages(sys.argv[2], REQUIRED_LINUX),
    )
    for base_url, packages in groups:
        for package in packages.values():
            print(package["filename"], package["sha256"], f"{base_url}/{package['filename']}")


if __name__ == "__main__":
    main()

