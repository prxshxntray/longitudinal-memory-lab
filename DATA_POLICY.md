# Data policy

Initial training and evaluation may use synthetic fixtures and public, license-audited datasets.
Personal media is not a training source. Dataset fetchers record source, version, checksums,
license evidence, permitted uses, and immutable train/validation/test splits. Large media is never
committed to Git. Community telemetry and uploads are off by default.

Open Images use is gated per image: the repository metadata warns that license status is not
warranted, so the fetch wrapper requires a local manifest containing the source URL and recorded
CC BY 2.0 license for every requested ID. DIV2K is recorded as academic-research-only and is not
approved for open training. Unresolved Kodak and CLIC licensing remains fail-closed.
