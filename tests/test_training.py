from __future__ import annotations

import json
from pathlib import Path

import pytest

from phantom.training import plan_training


def test_training_plan_is_license_gated_and_non_destructive(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "fixture.bin").write_bytes(bytes(range(32)))
    manifest = data / "manifest.json"
    manifest.write_text(
        json.dumps({"license": "CC0-1.0", "contains_personal_media": False}),
        encoding="utf-8",
    )

    plan = plan_training(data, manifest, output=tmp_path / "out", steps=2, seed=11)

    assert plan["dry_run"] is True
    assert plan["files"] == 1
    assert plan["destructive_forgetting"] is False


def test_training_rejects_unverified_personal_media_flag(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "fixture.bin").write_bytes(b"fixture")
    manifest = data / "manifest.json"
    manifest.write_text(json.dumps({"license": "unknown"}), encoding="utf-8")

    with pytest.raises(PermissionError, match="contains_personal_media=false"):
        plan_training(data, manifest, output=tmp_path / "out", steps=2, seed=11)
