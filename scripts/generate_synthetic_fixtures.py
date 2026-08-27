#!/usr/bin/env python3
"""Generate deterministic, non-personal media fixtures for local and CI experiments."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def generate(output: Path) -> dict[str, object]:
    output.mkdir(parents=True, exist_ok=True)
    image_path = output / "gradient-grid.png"
    image = Image.new("RGB", (256, 192))
    pixels = image.load()
    for y in range(image.height):
        for x in range(image.width):
            pixels[x, y] = (x % 256, y % 256, (x * 3 + y * 5) % 256)
    draw = ImageDraw.Draw(image)
    draw.rectangle((24, 24, 120, 96), outline=(255, 255, 255), width=3)
    draw.ellipse((148, 60, 220, 132), outline=(0, 0, 0), width=3)
    image.save(image_path, format="PNG", optimize=False)
    manifest = {
        "schema": "phantom.synthetic_fixture.v1",
        "generator": "scripts/generate_synthetic_fixtures.py",
        "license": "CC0-1.0",
        "contains_personal_media": False,
        "files": [image_path.name],
    }
    (output / "fixture-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("work/synthetic-fixtures"))
    args = parser.parse_args()
    print(json.dumps(generate(args.output), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
