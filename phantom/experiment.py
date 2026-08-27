from __future__ import annotations

import csv
import json
import math
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .baselines import image_baselines
from .codec import PacketCodec
from .evaluation import ImageSemanticEvaluator
from .ingest import ingest_path
from .retention import retained_fraction, retention_strength
from .schemas import build_schemas
from .storage import PhantomStore


def parse_duration(value: str) -> float:
    value = value.strip().lower()
    units = {"d": 1.0, "m": 30.4375, "y": 365.25}
    suffix = value[-1]
    if suffix not in units:
        raise ValueError("Duration must end in d, m, or y")
    return float(value[:-1]) * units[suffix]


def run_experiment(
    *,
    source: Path,
    store: PhantomStore,
    output: Path,
    recursive: bool,
    sample: int | None,
    timewarp: str,
    step: str,
    evaluator: ImageSemanticEvaluator | None = None,
) -> dict[str, Any]:
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in ("representations", "reconstructions", "plots", "failures"):
        (output / name).mkdir(exist_ok=True)

    memories = ingest_path(source, store, recursive=recursive, limit=sample)
    if not memories:
        raise ValueError("No files were available for the experiment")

    experiment_id = str(uuid.uuid4())
    max_days = parse_duration(timewarp)
    step_days = parse_duration(step)
    checkpoints = [0.0]
    while checkpoints[-1] + step_days < max_days:
        checkpoints.append(checkpoints[-1] + step_days)
    if checkpoints[-1] != max_days:
        checkpoints.append(max_days)

    config = {
        "schema": "phantom.experiment.v1",
        "experiment_id": experiment_id,
        "source": str(source.resolve()),
        "recursive": recursive,
        "sample": sample,
        "timewarp": timewarp,
        "step": step,
        "keep_originals": True,
        "codec": "packet-v0",
        "semantic_evaluator": evaluator.model_id if evaluator else None,
        "semantic_evaluator_revision": evaluator.model_revision if evaluator else None,
        "created_at": datetime.now(UTC).isoformat(),
    }
    _write_json(output / "config.json", config)
    _write_simple_yaml(output / "config.yaml", config)

    original_stats = {
        "memory_count": len(memories),
        "original_bytes": sum(memory.original_size_bytes for memory in memories),
        "originals_modified": False,
    }
    _write_json(output / "original_stats.json", original_stats)
    _write_json(output / "manifest.json", {"memories": [m.to_dict() for m in memories]})
    schemas = build_schemas(store)
    _write_json(output / "schemas.json", {"schemas": schemas})

    codec = PacketCodec()
    rows: list[dict[str, Any]] = []
    latest_reconstructions: list[dict[str, Any]] = []
    baseline_results: list[dict[str, Any]] = []
    semantic_results: list[dict[str, Any]] = []
    for memory in memories:
        for baseline in image_baselines(memory, store):
            baseline_results.append({"memory_id": memory.id, **baseline})
        for age_days in checkpoints:
            strength = retention_strength(memory, age_days)
            fraction = retained_fraction(strength)
            retained_packets = math.floor(len(memory.residual_packets) * fraction)
            retained_bytes = (
                (memory.semantic_packet.size_bytes if memory.semantic_packet else 0)
                + (memory.structure_packet.size_bytes if memory.structure_packet else 0)
                + sum(ref.size_bytes for ref in memory.residual_packets[:retained_packets])
            )
            effective_bytes = retained_bytes
            row = {
                "experiment_id": experiment_id,
                "memory_id": memory.id,
                "source_path": memory.source_path,
                "age_days": age_days,
                "retention_strength": strength,
                "retained_fraction": fraction,
                "retained_packets": retained_packets,
                "representation_bytes": retained_bytes,
                "effective_bytes": effective_bytes,
                "semantic_utility": None,
                "semantic_utility_status": "not_run:no_semantic_model",
                "pixel_fidelity": None,
                "pixel_fidelity_status": "not_run:no_image_metric_backend",
                "retrieval_fidelity": None,
                "retrieval_fidelity_status": "not_run:no_frozen_queries",
            }
            rows.append(row)
        payload, state, media_type = codec.decode(memory, store, retained_fraction=0.0)
        suffix = ".jpg" if media_type == "image/jpeg" else ".generated.json"
        reconstruction_path = output / "reconstructions" / f"{memory.id}{suffix}"
        reconstruction_path.write_bytes(payload)
        if evaluator is not None and memory.mime_type.startswith("image/"):
            similarity = evaluator.similarity(store.get_blob(memory.original_sha256), payload)
            final_memory_rows = [row for row in rows if row["memory_id"] == memory.id]
            final_memory_rows[-1]["semantic_utility"] = similarity
            final_memory_rows[-1]["semantic_utility_status"] = "measured:dinov2_final_checkpoint"
            semantic_results.append(
                {
                    "memory_id": memory.id,
                    "score": similarity,
                    "model_id": evaluator.model_id,
                    "model_revision": evaluator.model_revision,
                    "checkpoint": "final",
                }
            )
        latest_reconstructions.append(
            {
                "memory_id": memory.id,
                "state": state.value,
                "generated": state.value == "generated",
                "notice": (
                    "GENERATED RECONSTRUCTION - Not an exact copy of the original."
                    if state.value == "generated"
                    else f"Reconstruction state: {state.value}."
                ),
                "path": str(reconstruction_path),
            }
        )

    _write_csv(output / "metrics.csv", rows)
    _write_csv(output / "timeline.csv", rows)
    _write_parquet_or_status(output / "metrics.parquet", rows)
    _write_parquet_or_status(output / "timeline.parquet", rows)
    _write_json(
        output / "baselines.json",
        {
            "status": "measured" if baseline_results else "not_run:no_eligible_images",
            "results": baseline_results,
        },
    )
    store.save_experiment(
        experiment_id=experiment_id,
        created_at=str(config["created_at"]),
        config=config,
        output_path=str(output),
        status="complete",
        rows=rows,
    )
    storage_accounting = store.storage_accounting()
    summary = build_summary(
        config,
        original_stats,
        rows,
        latest_reconstructions,
        baseline_results,
        storage_accounting,
        semantic_results,
        evaluator.overhead_bytes if evaluator else 0,
    )
    _write_json(output / "summary.json", summary)
    (output / "report.md").write_text(render_markdown(summary), encoding="utf-8")
    (output / "report.html").write_text(render_html(summary), encoding="utf-8")
    return summary


def build_summary(
    config: dict[str, Any],
    original_stats: dict[str, Any],
    rows: list[dict[str, Any]],
    reconstructions: list[dict[str, Any]],
    baseline_results: list[dict[str, Any]],
    storage_accounting: dict[str, int],
    semantic_results: list[dict[str, Any]],
    evaluator_overhead_bytes: int,
) -> dict[str, Any]:
    final_age = max(float(row["age_days"]) for row in rows)
    final_rows = [row for row in rows if float(row["age_days"]) == final_age]
    final_representation_bytes = sum(int(row["effective_bytes"]) for row in final_rows)
    final_bytes = storage_accounting["total_store_bytes"]
    original_bytes = int(original_stats["original_bytes"])
    return {
        "schema": "phantom.report.v1",
        "experiment_id": config["experiment_id"],
        "generated_at": datetime.now(UTC).isoformat(),
        "memory_count": original_stats["memory_count"],
        "original_bytes": original_bytes,
        "final_representation_bytes": final_representation_bytes,
        "final_effective_bytes": final_bytes,
        "storage_saved_bytes": original_bytes - final_bytes,
        "storage_saved_fraction": (1.0 - final_bytes / original_bytes) if original_bytes else 0.0,
        "originals_modified": False,
        "model_overhead_bytes": 0,
        "evaluator_overhead_bytes": evaluator_overhead_bytes,
        "adapter_overhead_bytes": 0,
        "schema_overhead_bytes": storage_accounting["schema_bytes"],
        "index_overhead_bytes": storage_accounting["index_and_metadata_bytes"],
        "persisted_blob_bytes": storage_accounting["blob_bytes"],
        "storage_accounting": storage_accounting,
        "measurement_status": {
            "storage": "measured",
            "semantic_utility": (
                "measured:dinov2_final_checkpoint"
                if semantic_results
                else "not_run:no_semantic_model"
            ),
            "pixel_fidelity": "not_run:no_image_metric_backend",
            "retrieval_fidelity": "not_run:no_frozen_queries",
            "classical_baselines": (
                "measured" if baseline_results else "not_run:no_eligible_images"
            ),
            "model_overhead": "measured:not_used",
            "adapter_overhead": "measured:no_external_adapter",
            "schema_overhead": "measured",
            "index_overhead": "measured",
        },
        "classical_baselines": baseline_results,
        "semantic_results": semantic_results,
        "reconstructions": reconstructions,
        "limitations": [
            "packet-v0 is a deterministic safety baseline, not a learned memory codec",
            (
                "DINOv2 semantic similarity is measured only at the final image checkpoint"
                if semantic_results
                else "no semantic, perceptual, QA, OCR, or retrieval claim is made in this run"
            ),
            "effective storage includes recorded adapter/schema/index/model overhead",
        ],
    }


def render_markdown(summary: dict[str, Any]) -> str:
    percent = float(summary["storage_saved_fraction"]) * 100
    generated = sum(1 for item in summary["reconstructions"] if item["generated"])
    semantic_status = summary["measurement_status"]["semantic_utility"]
    return f"""# Longitudinal Memory Experiment Report

Experiment: `{summary['experiment_id']}`

## Measured results

- Memories: {summary['memory_count']}
- Original bytes: {summary['original_bytes']}
- Final retained representation bytes: {summary['final_representation_bytes']}
- Final effective bytes: {summary['final_effective_bytes']}
- Storage saved: {summary['storage_saved_bytes']} bytes ({percent:.2f}%)
- Original files modified: NO
- Generated reconstructions: {generated}

## Metric status

- Storage: measured
- Semantic utility: {semantic_status}
- Pixel fidelity: NOT RUN - no image metric backend
- Retrieval fidelity: NOT RUN - no frozen queries

Effective storage is the measured physical store size. It includes retained exact-original and
packet blobs plus the SQLite schema/index/metadata database. No external model or adapter was used
by the codec.
Independent evaluator overhead: {summary['evaluator_overhead_bytes']} bytes. Evaluator bytes are
reported but excluded from the codec's deployed storage because the evaluator is benchmark tooling.

## Provenance and safety

Every reconstruction is classified as exact, lossy, conventionally compressed, or generated.
Generated results carry the notice:
**GENERATED RECONSTRUCTION - Not an exact copy of the original.**

## Limitations

{chr(10).join(f'- {item}' for item in summary['limitations'])}
"""


def render_html(summary: dict[str, Any]) -> str:
    report = render_markdown(summary)
    escaped = (
        report.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Longitudinal Memory Report</title>
<style>
body{{font:16px system-ui;max-width:900px;margin:3rem auto;padding:0 1rem;
background:#0b0d10;color:#eef2f6}}
pre{{white-space:pre-wrap;background:#151a20;padding:2rem;border-radius:16px}}
a{{color:#74c0fc}}
</style>
</head><body><pre>{escaped}</pre></body></html>"""


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _write_simple_yaml(path: Path, data: dict[str, Any]) -> None:
    lines = [f"{key}: {json.dumps(value)}" for key, value in data.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_parquet_or_status(path: Path, rows: list[dict[str, Any]]) -> None:
    try:
        import pyarrow as pa  # type: ignore[import-not-found]
        import pyarrow.parquet as pq  # type: ignore[import-not-found]
    except ImportError:
        path.with_suffix(path.suffix + ".not_run.json").write_text(
            json.dumps({"status": "not_run", "reason": "pyarrow is not installed"}, indent=2),
            encoding="utf-8",
        )
        return
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path)
