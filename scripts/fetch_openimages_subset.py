#!/usr/bin/env python3
"""Fetch a license-verified Open Images subset via Google's pinned downloader."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any, cast

UPSTREAM_COMMIT = "077282972acd0ad8628f1526760ad239a38a8a97"
UPSTREAM_SHA256 = "614947a4f8d8063292a5e5583c30b29e8b636de283949014b7a13ea5535cdb0b"
UPSTREAM_URL = (
    "https://raw.githubusercontent.com/openimages/dataset/"
    f"{UPSTREAM_COMMIT}/downloader.py"
)
APPROVED_LICENSES = {
    "https://creativecommons.org/licenses/by/2.0/",
    "CC-BY-2.0",
}


def verify_inputs(image_list: Path, license_manifest: Path) -> list[str]:
    requested = [line.strip() for line in image_list.read_text().splitlines() if line.strip()]
    records = cast(dict[str, Any], json.loads(license_manifest.read_text(encoding="utf-8")))
    entries = cast(dict[str, Any], records.get("images", {}))
    missing: list[str] = []
    for identifier in requested:
        image_id = identifier.split("/", 1)[-1]
        entry = cast(dict[str, Any], entries.get(image_id, {}))
        if entry.get("license") not in APPROVED_LICENSES or not entry.get("source_url"):
            missing.append(identifier)
    if missing:
        raise PermissionError(
            "Every requested image needs CC BY 2.0 evidence and a source_url; missing: "
            + ", ".join(missing)
        )
    return requested


def fetch_downloader(cache: Path) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    destination = cache / f"openimages-downloader-{UPSTREAM_COMMIT}.py"
    if not destination.exists():
        with urllib.request.urlopen(UPSTREAM_URL) as response:  # noqa: S310
            destination.write_bytes(response.read())
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    if digest != UPSTREAM_SHA256:
        raise OSError("Pinned Open Images downloader checksum mismatch")
    return destination


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("image_list", type=Path)
    parser.add_argument("--license-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(".datasets/open-images"))
    parser.add_argument("--cache", type=Path, default=Path(".datasets/tools"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    requested = verify_inputs(args.image_list, args.license_manifest)
    plan = {
        "dataset": "open-images-v6-selected",
        "images": len(requested),
        "upstream_commit": UPSTREAM_COMMIT,
        "upstream_sha256": UPSTREAM_SHA256,
        "dry_run": not args.apply,
        "output": str(args.output),
    }
    if not args.apply:
        print(json.dumps(plan, indent=2))
        return 0
    downloader = fetch_downloader(args.cache)
    args.output.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(  # noqa: S603 - pinned checksum-verified upstream script
        [
            sys.executable,
            str(downloader),
            str(args.image_list),
            f"--download_folder={args.output}",
        ],
        check=False,
    )
    if completed.returncode:
        return completed.returncode
    (args.output / "provenance.json").write_text(
        json.dumps(plan | {"dry_run": False}, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
