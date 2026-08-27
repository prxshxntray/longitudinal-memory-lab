from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from PIL import Image

from phantom.baselines import image_baselines
from phantom.experiment import run_experiment
from phantom.ingest import ingest_path
from phantom.models import audit_registry, sync_model
from phantom.schemas import build_schemas, replay_plan
from phantom.storage import PhantomStore


def test_classical_image_baselines_are_measured(tmp_path: Path) -> None:
    source = tmp_path / "fixture.png"
    image = Image.new("RGB", (64, 64), color=(20, 80, 140))
    image.save(source)
    store = PhantomStore(tmp_path / "store")
    memory = ingest_path(source, store)[0]

    results = image_baselines(memory, store)

    measured = [result for result in results if result["status"] == "measured"]
    assert {result["codec"] for result in measured} >= {"jpeg", "webp"}
    assert all(int(result["bytes"]) > 0 for result in measured)
    assert all(result["psnr_db"] is not None for result in measured)


def test_independent_semantic_evaluator_is_measured_and_accounted(tmp_path: Path) -> None:
    class Evaluator:
        model_id = "fake-independent-evaluator"
        model_revision = "b" * 40
        overhead_bytes = 1234

        def similarity(self, original: bytes, reconstruction: bytes) -> float:
            assert original
            assert reconstruction
            return 0.75

    source = tmp_path / "fixture.png"
    Image.new("RGB", (32, 32), color=(20, 80, 140)).save(source)
    summary = run_experiment(
        source=source,
        store=PhantomStore(tmp_path / "store"),
        output=tmp_path / "run",
        recursive=False,
        sample=None,
        timewarp="1y",
        step="90d",
        evaluator=Evaluator(),
    )

    assert summary["measurement_status"]["semantic_utility"].startswith("measured")
    assert summary["semantic_results"][0]["score"] == 0.75
    assert summary["evaluator_overhead_bytes"] == 1234


def test_schema_build_and_replay_are_safe(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.txt").write_text("one", encoding="utf-8")
    (source / "b.txt").write_text("two", encoding="utf-8")
    store = PhantomStore(tmp_path / "store")
    ingest_path(source, store, recursive=True)

    schemas = build_schemas(store)
    plan = replay_plan(store)

    assert schemas[0]["member_memory_ids"]
    assert store.list_schemas()[0]["member_count"] == 2
    assert all(item["candidate_residual_deletion"] is False for item in plan)


def test_model_registry_is_pinned_but_not_downloaded(tmp_path: Path) -> None:
    registry = {
        "models": [
            {
                "id": "example",
                "revision": "a" * 40,
                "license": "Apache-2.0",
                "integration_status": "license_approved_not_downloaded",
            }
        ]
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    assert audit_registry(path, tmp_path / "models") == [
        {"id": "example", "status": "not_downloaded"}
    ]


def test_model_sync_is_pinned_filtered_and_dry_run(
    tmp_path: Path, monkeypatch: Any
) -> None:
    registry = {
        "models": [
            {
                "id": "example",
                "repository": "org/example",
                "revision": "a" * 40,
                "license": "Apache-2.0",
                "license_source": "https://example.invalid/license",
                "download_include": ["*.safetensors", "*.json"],
                "integration_status": "license_approved_not_downloaded",
            }
        ]
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    commands: list[list[str]] = []

    def fake_run(command: list[str], **_: Any) -> SimpleNamespace:
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout='[{"file":"model.safetensors"}]', stderr="")

    monkeypatch.setattr("phantom.models.shutil.which", lambda _: "/usr/bin/hf")
    monkeypatch.setattr("phantom.models.subprocess.run", fake_run)
    result = sync_model(path, tmp_path / "models", "example")

    assert result["dry_run"] is True
    assert result["hf_plan"] == [{"file": "model.safetensors"}]
    assert "--revision" in commands[0]
    assert "a" * 40 in commands[0]
    assert commands[0].count("--include") == 2
    assert commands[0][-3:] == ["--dry-run", "--format", "json"]


def test_model_audit_rejects_empty_download_manifest(tmp_path: Path) -> None:
    registry = {
        "models": [
            {
                "id": "example",
                "repository": "org/example",
                "revision": "a" * 40,
                "license": "Apache-2.0",
                "integration_status": "approved",
            }
        ]
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    destination = tmp_path / "models" / "example"
    destination.mkdir(parents=True)
    (destination / "download-manifest.json").write_text(
        json.dumps({"repository": "org/example", "revision": "a" * 40, "files": []}),
        encoding="utf-8",
    )

    assert audit_registry(path, tmp_path / "models") == [
        {"id": "example", "status": "hash_mismatch"}
    ]
