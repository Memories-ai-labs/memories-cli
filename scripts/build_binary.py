from __future__ import annotations

import argparse
import json
from pathlib import Path

from memories_cli.release_packaging import run_pyinstaller_build


def build_parser() -> argparse.ArgumentParser:
    package_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-root", type=Path, default=package_root)
    parser.add_argument(
        "--dist-dir", type=Path, default=package_root / "dist" / "pyinstaller"
    )
    parser.add_argument(
        "--work-dir", type=Path, default=package_root / "build" / "pyinstaller"
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    binary_path = run_pyinstaller_build(args.package_root, args.dist_dir, args.work_dir)
    print(json.dumps({"binaryPath": str(binary_path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
