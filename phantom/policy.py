from __future__ import annotations

from dataclasses import dataclass

RECONSTRUCTABLE_MEDIA = {
    "image/avif",
    "image/heic",
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/webp",
}

SEMANTIC_EXACT_DEFAULT = {
    "application/pdf",
    "application/vnd.ms-excel",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/markdown",
    "text/plain",
}

NEVER_DESTRUCTIVE_PREFIXES = ("application/", "text/x-")


@dataclass(frozen=True)
class FilePolicy:
    classification: str
    semantic_indexing_allowed: bool
    progressive_representation_allowed: bool
    destructive_forgetting_allowed: bool
    reason: str


def classify_mime(mime_type: str) -> FilePolicy:
    if mime_type in RECONSTRUCTABLE_MEDIA:
        return FilePolicy(
            classification="reconstructable_media",
            semantic_indexing_allowed=True,
            progressive_representation_allowed=True,
            destructive_forgetting_allowed=False,
            reason="Shadow mode: media may be simulated but originals are retained.",
        )
    if mime_type in SEMANTIC_EXACT_DEFAULT:
        return FilePolicy(
            classification="semanticizable_exact_default",
            semantic_indexing_allowed=True,
            progressive_representation_allowed=False,
            destructive_forgetting_allowed=False,
            reason="Semantic metadata is allowed; exact original remains authoritative.",
        )
    if mime_type.startswith(NEVER_DESTRUCTIVE_PREFIXES):
        return FilePolicy(
            classification="never_destructive",
            semantic_indexing_allowed=mime_type.startswith("text/"),
            progressive_representation_allowed=False,
            destructive_forgetting_allowed=False,
            reason="Potentially authoritative or executable data is exact-only.",
        )
    return FilePolicy(
        classification="unknown_exact_default",
        semantic_indexing_allowed=False,
        progressive_representation_allowed=False,
        destructive_forgetting_allowed=False,
        reason="Unknown formats are preserved exactly and skipped by reconstruction adapters.",
    )
