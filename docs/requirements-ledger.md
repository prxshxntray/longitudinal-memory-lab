# Specification requirements ledger

Status values are evidence-bearing: `verified`, `partial`, `not_started`, `blocked`, and
`not_run`. The source specification called the project PhantomFS; public repository naming is
neutral to avoid confusion with unrelated prior work.

| # | Requirement | Status | Evidence / exit gate |
|---:|---|---|---|
| 1 | Core research hypothesis and utility-per-byte metrics | partial | Storage accounting works; semantic utility remains not run |
| 2 | Biological inspiration as analogy, not literal model | verified | Architecture disclaimer and research questions |
| 3 | Exact, lossy, and generated truth distinction | verified | `MemoryState`, reconstruction notice, tests |
| 4 | File-type-dependent destructive policy | verified | Fail-closed MIME policy and shadow mode |
| 5 | Central `MemoryObject` | verified | Versioned dataclass and SQLite persistence |
| 6 | Layered semantic, structure, residual representation | partial | Deterministic packet baseline; learned ordering pending |
| 7 | Replaceable Phantom Memory Codec architecture | partial | Backend protocol and packet baseline |
| 8 | Train for truncation | partial | Reference PyTorch trainer runs random latent-prefix truncation |
| 9 | Composite training objective | not_started | Learned codec milestone |
| 10 | Query-aware codec | not_started | Learned codec milestone |
| 11 | Schema memory across files | partial | Deterministic shared schemas built and persisted; learned schemas pending |
| 12 | Count model memorization and all overhead | verified | Physical blob/database accounting and explicit zero/not-used model/adapter fields |
| 13 | Replay and safe representation migration | partial | Prioritized shadow replay plan works; applied migration remains gated |
| 14 | Reconsolidation with provenance | not_started | Replay milestone |
| 15 | Configurable retention/forgetting model | partial | Heuristic and policies implemented |
| 16 | Fast-forward time simulator | verified | Working experiment/timewarp path |
| 17 | Multi-category evaluation | partial | Storage, PSNR and final-checkpoint DINOv2 run; QA/OCR/retrieval pending |
| 18 | Composite score plus individual metrics | not_started | Benchmark milestone |
| 19 | Conventional and learned baselines | partial | Measured JPEG/WebP/AVIF and trained reference backend; research codecs pending |
| 20 | Hugging Face registry, pins, hashes, licenses | partial | Three licenses/revisions audited and hf dry-runs verified; weights not downloaded |
| 21 | Swappable generative decoder strategy | verified | `ReconstructionBackend` protocol |
| 22 | Complete repository structure | partial | Working unified package; research modules grow by milestone |
| 23 | Functioning CLI contract | partial | Core commands work; learned commands report not run |
| 24 | Arbitrary-directory experiment | verified | Recursive scanner and real report |
| 25 | SQLite experiment database and Parquet analytics | verified | Experiments/metrics persisted; CSV plus Parquet or explicit not-run artifact |
| 26 | Non-negotiable reconstruction provenance | verified | Reconstruction record and generated notice |
| 27 | Immutable model evolution and decoder comparison | partial | Revision fields exist; comparison pending |
| 28 | Decoder/model overhead accounting | verified | Effective-storage report fields |
| 29 | Longitudinal benchmark | partial | Full time trajectory and scheduled regression work; larger corpus pending |
| 30 | Public dataset fetchers; no large committed media | partial | Pinned Open Images wrapper with per-image license gate; more corpora pending |
| 31 | Python/PyTorch training system with CUDA/MPS/CPU | verified | Reference training completed on CPU; CUDA/MPS preference implemented |
| 32 | Progressive training curriculum | partial | Configured curriculum and prefix-truncation stage run; later objectives pending |
| 33 | Personalized memory model | not_started | Personal-data training excluded from initial scope |
| 34 | Cross-memory reconstruction | not_started | Schema/replay milestone |
| 35 | Memory linking graph | not_started | Schema/replay milestone |
| 36 | Search without reconstruction | verified | Metadata query path |
| 37 | Scheduled verification | partial | GitHub workflows complete; self-hosted GPU remains gated |
| 38 | Scheduled local experiments | verified | One-shot and recurring foreground scheduler with JSONL evidence |
| 39 | High-integrity transactional destruction | partial | Blob transactions implemented; deletion disabled |
| 40 | Shadow mode default | verified | Destructive policy false and tested |
| 41 | Open-source licensing separation | verified | Apache code and model/data registries |
| 42 | Safe open-source adoption experiment | partial | One-command local experiment; container pending |
| 43 | Research/NAS target users and excluded domains | verified | README and safety boundaries |
| 44 | Read-only import adapters | partial | Plain directories work; object stores pending |
| 45 | Virtual filesystem layer | not_started | Deferred until storage safety audit |
| 46 | Balanced local dashboard | partial | Eight live local-only views work; richer comparisons/charts pending |
| 47 | Visual reconstruction comparison | not_started | Dashboard/evaluation milestone |
| 48 | Hallucination detector | not_started | Learned uncertainty milestone |
| 49 | Counterfactual reconstruction test | not_started | Learned uncertainty milestone |
| 50 | Learned forgetting policy | not_started | Optimization milestone |
| 51 | Opt-in local retrieval behavior | not_started | Telemetry remains off |
| 52 | Privacy, encryption, local-only operation | partial | Local-only/telemetry-off; encryption pending |
| 53 | Benchmark, metric, codec, data, checkpoint moat | partial | Open research framework established |
| 54 | Visible research questions | verified | `docs/RESEARCH_QUESTIONS.md` |
| 55 | Required full automated experiment | partial | Core artifact tree works; learned baselines/QA pending |
| 56 | Complete operational execution contract | partial | Repeated E2E, pinned hf, audits, CI and real reports; remaining research milestones tracked |
| 57 | Definition of success may falsify thesis | verified | No fabricated metrics; unavailable results are not run |
| 58 | North-star utility/bytes/time experiment | partial | Time/storage trajectory works; semantic utility pending |
