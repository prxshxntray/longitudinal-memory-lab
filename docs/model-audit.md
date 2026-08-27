# Initial model audit

Audit date: 2026-08-25 (America/Los_Angeles)

Public repository HEAD revisions were resolved read-only and recorded in `models/registry.json`.
DINOv2 was subsequently downloaded through the pinned filtered `hf` path; the other weights remain
undownloaded:

| Role | Repository | Revision | Recorded license | Status |
|---|---|---|---|---|
| Semantic encoder | `google/siglip2-base-patch16-224` | `75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2` | Apache-2.0 | Approved for download; not downloaded |
| Structured parser | `microsoft/Florence-2-base` | `5ca5edf5bd017b9919c05d08aebef5e4c7ac3bac` | MIT | Approved for download; not downloaded |
| Independent evaluator | `facebook/dinov2-base` | `f9e44c814b77203eaa57a6bdbbd535f21ede1415` | Apache-2.0 | Downloaded and hash-verified locally |

Before integration, `hf download` must target the recorded revision, a complete file manifest must
be retained, downloaded file hashes must be recorded, and the model card/weight license must be
rechecked. `trust_remote_code` remains disabled unless separately reviewed.

Pinned `hf download --dry-run --format json` plans were executed successfully for all three
entries. Approximate planned weight costs were 1.5 GB for SigLIP2; 463 MB each for Florence's
Safetensors and duplicate PyTorch formats; and 346 MB each for DINOv2's two formats. Those plans
did not download weights. Duplicate formats will not be fetched merely for completeness.

The filtered DINOv2 download then fetched 346,353,227 bytes including Hugging Face metadata. The
Safetensors file is 346,345,912 bytes with SHA-256
`d73036b56966966d07975d696bde331762f37297e2f095de8cea0040c3aa0841`. The complete local manifest
contains 19 hashed files and passes `phantom models audit`. No model files are committed to Git.
