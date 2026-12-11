# SPDX-License-Identifier: Apache-2.0
"""omp-gemini-cli export <GEMINI.md> <outdir> | import <export> <GEMINI.md>"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import gemini


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="omp-gemini-cli", description="Gemini CLI GEMINI.md <-> OMP v0.6 export"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="GEMINI.md -> OMP bundle directory")
    e.add_argument("file", type=Path)
    e.add_argument("outdir", type=Path)
    i = sub.add_parser("import", help="OMP bundle directory or inline JSON -> GEMINI.md")
    i.add_argument("export", type=Path)
    i.add_argument("file", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "export":
        print(f"exported {gemini.export(a.file, a.outdir)} memories -> {a.outdir}")
    else:
        print(f"imported {gemini.import_(a.export, a.file)} memories -> {a.file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
