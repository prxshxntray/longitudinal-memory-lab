from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class MemoryState(StrEnum):
    EXACT = "exact"
    CONVENTIONALLY_COMPRESSED = "conventionally_compressed"
    LOSSY = "lossy"
    GENERATED = "generated"


@dataclass(frozen=True)
class BlobRef:
    sha256: str
    size_bytes: int
    media_type: str


@dataclass
class MemoryObject:
    id: str
    source_path: str
    original_sha256: str
    original_size_bytes: int
    mime_type: str
    created_at: str | None
    ingested_at: str
    last_accessed_at: str | None = None
    simulated_age_days: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)
    event_id: str | None = None
    location: dict[str, Any] | None = None
    importance: float = 0.5
    novelty: float = 0.5
    access_frequency: float = 0.0
    retention_strength: float = 1.0
    destructive_forgetting_allowed: bool = False
    captions: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    ocr: list[str] = field(default_factory=list)
    entities: list[dict[str, Any]] = field(default_factory=list)
    embedding_refs: list[str] = field(default_factory=list)
    scene_graph: dict[str, Any] | None = None
    semantic_packet: BlobRef | None = None
    structure_packet: BlobRef | None = None
    residual_packets: list[BlobRef] = field(default_factory=list)
    schema_refs: list[str] = field(default_factory=list)
    decoder_id: str = "packet-v0"
    decoder_revision: str = "1"
    adapter_revision: str | None = None
    representation_version: str = "memory-object-v1"
    reconstruction_history: list[dict[str, Any]] = field(default_factory=list)
    fidelity_level: float = 1.0
    exact_original_available: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Reconstruction:
    memory_id: str
    output_path: str
    state: MemoryState
    original_sha256: str
    exact_original_available: bool
    decoder: str
    decoder_revision: str
    reconstructed_at: str
    generated: bool
    notice: str

    @classmethod
    def now(
        cls,
        *,
        memory_id: str,
        output_path: str,
        state: MemoryState,
        original_sha256: str,
        exact_original_available: bool,
        decoder: str,
        decoder_revision: str,
    ) -> Reconstruction:
        generated = state is MemoryState.GENERATED
        notice = (
            "GENERATED RECONSTRUCTION - Not an exact copy of the original."
            if generated
            else f"Reconstruction state: {state.value}."
        )
        return cls(
            memory_id=memory_id,
            output_path=output_path,
            state=state,
            original_sha256=original_sha256,
            exact_original_available=exact_original_available,
            decoder=decoder,
            decoder_revision=decoder_revision,
            reconstructed_at=datetime.now(UTC).isoformat(),
            generated=generated,
            notice=notice,
        )
