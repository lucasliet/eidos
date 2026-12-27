#!/usr/bin/env python3
"""Package the Switch homebrew without player data or ZIP metadata drift."""

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from package_release import Package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nro", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    package = Package()
    package.add("switch/eidos/eidos.nro", os.path.abspath(args.nro))
    package.add("switch/eidos/GAMESPY-LICENSE.txt", os.path.join(ROOT, "GAMESPY-LICENSE.txt"))
    package.write_zip(os.path.abspath(args.out))


if __name__ == "__main__":
    main()
