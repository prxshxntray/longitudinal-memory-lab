from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from phantom.cli import main
from phantom.dashboard import status_payload
from phantom.experiment import run_experiment
from phantom.ingest import ingest_path
from phantom.storage import PhantomStore


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_ingest_query_reconstruct_and_timewarp(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    note = source / "yosemite-notes.txt"
    note.write_text("Four people at Yosemite waterfall", encoding="utf-8")
    config = source / "settings.json"
    config.write_text('{"destructive": false}', encoding="utf-8")
    before = {path.name: digest(path) for path in source.iterdir()}

    store = PhantomStore(tmp_path / "store")
    memories = ingest_path(source, store, recursive=True)

    assert len(memories) == 2
    assert all(memory.exact_original_available for memory in memories)
    assert all(not memory.destructive_forgetting_allowed for memory in memories)
    assert [memory for memory in store.query("Yosemite") if memory.source_path.endswith(".txt")]
    assert {path.name: digest(path) for path in source.iterdir()} == before

    output = tmp_path / "run"
    summary = run_experiment(
        source=source,
        store=store,
        output=output,
        recursive=True,
        sample=1000,
        timewarp="2y",
        step="90d",
    )
    assert summary["originals_modified"] is False
    assert summary["measurement_status"]["semantic_utility"].startswith("not_run")
    assert (output / "report.md").is_file()
    assert (output / "report.html").is_file()
    assert (output / "metrics.csv").is_file()
    assert store.list_experiments()[0]["status"] == "complete"
    status = status_payload(store)
    assert status["destructive_operations"] is False
    assert status["storage"]["total_store_bytes"] == summary["final_effective_bytes"]
    assert {path.name: digest(path) for path in source.iterdir()} == before


def test_generated_reconstruction_is_labeled(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "source.txt"
    source.write_text("synthetic memory", encoding="utf-8")
    store_root = tmp_path / "store"
    memory = ingest_path(source, PhantomStore(store_root))[0]
    output = tmp_path / "generated.json"

    result = main(
        [
            "--store",
            str(store_root),
            "reconstruct",
            memory.id,
            "--retained-fraction",
            "0",
            "--output",
            str(output),
        ]
    )
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert result == 0
    assert payload["generated"] is True
    assert "Not an exact copy" in payload["notice"]
    assert "Not an exact copy" in output.read_text(encoding="utf-8")


def test_apply_forgetting_fails_closed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "source.txt"
    source.write_text("authoritative", encoding="utf-8")
    store_root = tmp_path / "store"
    memory = ingest_path(source, PhantomStore(store_root))[0]
    before = digest(source)
    result = main(
        [
            "--store",
            str(store_root),
            "forget",
            memory.id,
            "--target-bytes",
            "1",
            "--apply",
        ]
    )
    captured = capsys.readouterr()
    assert result == 2
    assert "Policy forbids" in captured.err
    assert digest(source) == before


def test_ingest_limit_is_applied_before_storage(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    for name in ("a.txt", "b.txt", "c.txt"):
        (source / name).write_text(name, encoding="utf-8")
    store = PhantomStore(tmp_path / "store")

    memories = ingest_path(source, store, recursive=True, limit=2)

    assert len(memories) == 2
    assert len(store.list_memories()) == 2


def test_directory_scan_does_not_follow_symlinks(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("must not ingest", encoding="utf-8")
    (source / "linked.txt").symlink_to(outside)
    store = PhantomStore(tmp_path / "store")

    assert ingest_path(source, store, recursive=True) == []
