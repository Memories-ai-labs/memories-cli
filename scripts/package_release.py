from __future__ import annotations

import argparse
import json
from pathlib import Path

from memories_cli.release_packaging import package_release_archive


def build_parser() -> argparse.ArgumentParser:
    package_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--release-tag", required=True)
    parser.add_argument("--platform", required=True)
    parser.add_argument(
        "--pyproject", type=Path, default=package_root / "pyproject.toml"
    )
    parser.add_argument(
        "--output-dir", type=Path, default=package_root / "dist" / "release"
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    archive_path = package_release_archive(
        binary_path=args.binary,
        release_tag=args.release_tag,
        pyproject_path=args.pyproject,
        platform=args.platform,
        output_dir=args.output_dir,
    )
    print(
        json.dumps({"archivePath": str(archive_path), "archiveName": archive_path.name})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
