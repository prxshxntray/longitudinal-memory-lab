from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.fetch_openimages_subset import verify_inputs


def test_openimages_fetcher_requires_per_image_license_evidence(tmp_path: Path) -> None:
    image_list = tmp_path / "images.txt"
    image_list.write_text("validation/abc123\n", encoding="utf-8")
    manifest = tmp_path / "licenses.json"
    manifest.write_text(json.dumps({"images": {}}), encoding="utf-8")

    with pytest.raises(PermissionError, match="CC BY 2.0"):
        verify_inputs(image_list, manifest)


def test_openimages_fetcher_accepts_verified_cc_by_record(tmp_path: Path) -> None:
    image_list = tmp_path / "images.txt"
    image_list.write_text("validation/abc123\n", encoding="utf-8")
    manifest = tmp_path / "licenses.json"
    manifest.write_text(
        json.dumps(
            {
                "images": {
                    "abc123": {
                        "license": "CC-BY-2.0",
                        "source_url": "https://example.invalid/photo",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    assert verify_inputs(image_list, manifest) == ["validation/abc123"]
