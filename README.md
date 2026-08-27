# Longitudinal Memory Lab

An open-source, safety-first research framework for testing a question:

> What is the minimum information necessary to preserve a useful memory?

The original specification called the project PhantomFS. This repository uses a neutral
research name because an unrelated filesystem-security project already uses that name.
The installed CLI remains `phantom` while the research interface is evaluated.

## What works now

- Read-only recursive ingestion of arbitrary directories.
- SHA-256-addressed immutable blob storage and SQLite metadata.
- Exact originals plus semantic, structural, and residual packet representations.
- Exact, lossy, and generated reconstruction states with visible provenance.
- Dry-run-only forgetting under the default shadow policy.
- Metadata search without reconstruction.
- Longitudinal timewarp experiments with measured storage accounting.
- Markdown/HTML reports and CSV metrics; Parquet is produced when `pyarrow` is installed.
- Model and dataset registries that refuse to imply unrun or unaudited work.
- Local balanced research/operator dashboard.

This is an early research implementation. `packet-v0` is a deterministic baseline, not a
learned codec. Semantic, perceptual, QA, OCR, and retrieval results are reported as `NOT RUN`
until their evaluators are integrated and executed.

## Safety contract

- Source files are never modified or deleted during ingestion or experiments.
- Destructive forgetting is disabled and every `forget` operation defaults to dry-run.
- Unknown and authoritative formats retain exact originals.
- A generated result always says: **GENERATED RECONSTRUCTION - Not an exact copy of the original.**
- Model, adapter, schema, index, and decoder overhead must be counted in effective storage.
- Telemetry is off; public and synthetic datasets only are permitted for initial training.

## Quick start

Python 3.11 or 3.12 is supported.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install '.[dev,image,models]'
.venv/bin/phantom --store work/store init
.venv/bin/phantom --store work/store ingest tests/fixtures --recursive
```

Inspect and query:

```bash
.venv/bin/phantom --store work/store query "notes"
.venv/bin/phantom --store work/store inspect MEMORY_ID
```

## Exact end-to-end experiment

The repository's smallest arbitrary-directory experiment is:

```bash
.venv/bin/phantom --store work/store experiment tests/fixtures \
  --recursive \
  --sample 1000 \
  --timewarp 20y \
  --step 90d \
  --keep-originals \
  --output runs/full-memory-experiment
```

It produces a real report at `runs/full-memory-experiment/report.md` and records unsupported
or unavailable measurements as `not_run` instead of inventing results.

Generate deterministic image fixtures (no personal media) and benchmark them:

```bash
.venv/bin/python scripts/generate_synthetic_fixtures.py --output work/synthetic-fixtures
.venv/bin/phantom --store work/image-store benchmark \
  --source work/synthetic-fixtures --output runs/image-smoke
```

After the audited DINOv2 evaluator has been downloaded, run an independent semantic check:

```bash
.venv/bin/phantom models sync dinov2-base --apply
.venv/bin/phantom --store work/dino-store benchmark \
  --source work/synthetic-fixtures --output runs/dino-eval \
  --semantic-evaluator dinov2-base --model-root .models
```

Public training data is downloaded, never committed. The Open Images wrapper defaults to dry-run,
uses Google's downloader pinned to an immutable revision and checksum, and refuses IDs without a
per-image CC BY 2.0 evidence manifest. See [data policy](DATA_POLICY.md).

Preview or run the reference progressive trainer on the synthetic dataset:

```bash
.venv/bin/phantom train --data work/synthetic-fixtures \
  --dataset-manifest work/synthetic-fixtures/fixture-manifest.json \
  --steps 100 --output runs/reference-training
# Add --apply only after installing the ml extra to write a checkpoint.
```

The trainer learns a compact byte-histogram autoencoder under random latent-prefix truncation.
It proves the training/device/checkpoint path; it is not presented as the learned visual codec.

Start the local dashboard:

```bash
.venv/bin/phantom --store work/store dashboard --host 127.0.0.1 --port 8765
```

Run one safe local verification cycle, or start a recurring foreground scheduler:

```bash
.venv/bin/phantom --store work/store scheduler start --once
.venv/bin/phantom --store work/store scheduler start --interval-seconds 3600
```

## Development

```bash
.venv/bin/ruff check .
.venv/bin/mypy phantom
.venv/bin/pytest
```

See [architecture](docs/architecture.md), [safety](docs/safety.md), and the
[specification ledger](docs/requirements-ledger.md). Observed local measurements, including
negative compression results, are recorded in [verified runs](docs/verified-runs/2026-08-26.md).
