# Architecture

## Invariants

1. Ingestion is read-only with respect to source files.
2. Exact recovery, lossy reconstruction, and generated reconstruction are distinct states.
3. Generated reconstructions are never represented as originals.
4. Destructive forgetting is disabled in shadow mode and defaults to dry-run everywhere.
5. Every stored blob is content-addressed and verified on read.
6. Experiments freeze configuration and expose unavailable measurements as `not_run`.
7. Effective storage includes representation, metadata, index, schema, adapter, and model bytes.

## Current end-to-end path

```text
arbitrary directory
  -> deterministic scanner
  -> MIME safety policy
  -> SHA-256 immutable original blob
  -> packet-v0 semantic / structure / residual representations
  -> SQLite MemoryObject metadata
  -> retention/timewarp simulation
  -> reconstruction with explicit state
  -> measured storage accounting
  -> persisted experiment and metric rows
  -> CSV/Parquet-status + Markdown/HTML report
  -> live local-only dashboard and verification scheduler
```

`packet-v0` deliberately provides a boring, deterministic baseline. It splits source bytes into
independently stored zlib packets and optionally creates a low-resolution JPEG anchor. It makes
the storage, provenance, timewarp, and reporting paths testable before learned models are trusted.
It does not claim semantic utility or learned compression performance.

## Storage

Each store owns `.phantom/phantom.sqlite3` and `.phantom/blobs/`. Blobs are addressed by their
SHA-256 digest and committed through a temporary file, `fsync`, verification, and atomic rename.
The database stores the serialized `MemoryObject`, representation references, experiments, and
metrics. The exact original is copied into the blob store but the source remains untouched.

## Codec boundary

`ReconstructionBackend` separates the repository from external codecs. Implementations return
bytes, a reconstruction state, and media type. External research code remains outside the core
and is invoked only by a license-audited adapter pinned to an immutable revision.

## Model boundary

`models/registry.json` is fail-closed. A model is not integrated until its repository, immutable
revision, license, expected weight hash, role, and hardware requirements have been recorded.
The model audit distinguishes `not_integrated`, `not_downloaded`, `hash_mismatch`, and `ok`.
`phantom models sync` invokes the current Hugging Face `hf` CLI, defaults to a download dry-run,
and requires a recorded compatible license plus a 40-character immutable revision. Applied
downloads produce per-file SHA-256 manifests.

## Training reference path

`TrainingBackend` separates training implementations. The included PyTorch reference backend
learns a byte-histogram autoencoder under random latent-prefix truncation. It chooses CUDA, then
MPS, then CPU, records input and checkpoint hashes, and refuses datasets without an explicit
non-personal/license manifest. It proves infrastructure, not semantic codec quality.

## Dataset boundary

Synthetic fixtures are deterministic and CC0. The Open Images fetch wrapper calls Google's
official downloader at a pinned revision and checksum and requires per-image CC BY evidence.
Academic-only datasets remain excluded from open training; unresolved licenses fail closed.

## Independent evaluation boundary

`ImageSemanticEvaluator` is separate from the codec and training backend. The audited DINOv2
adapter loads only local files with remote code disabled. Its revision and full local byte overhead
are reported with every score. Evaluator bytes are not misclassified as deployed codec bytes.

## Planned learned path

The progressive codec will encode a semantic core, structural anchor, and utility-ranked residual
packets. Training will randomly truncate the residual prefix and optimize actual coded bytes,
pixel/perceptual fidelity, independent semantic representations, frozen QA/OCR facts,
monotonicity, and calibrated uncertainty. No learned result is claimed until that path is executed.
