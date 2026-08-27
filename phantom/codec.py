from __future__ import annotations

import io
import json
import math
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .storage import PhantomStore
from .types import BlobRef, MemoryObject, MemoryState


@dataclass(frozen=True)
class EncodedMemory:
    semantic_packet: BlobRef
    structure_packet: BlobRef | None
    residual_packets: list[BlobRef]


class ReconstructionBackend(Protocol):
    id: str
    revision: str

    def encode(self, source: Path, store: PhantomStore, *, mime_type: str) -> EncodedMemory: ...

    def decode(
        self, memory: MemoryObject, store: PhantomStore, *, retained_fraction: float
    ) -> tuple[bytes, MemoryState, str]: ...


class PacketCodec:
    """Deterministic baseline codec; not a learned or utility-ranked codec."""

    id = "packet-v0"
    revision = "1"
    packet_size = 64 * 1024

    def encode(self, source: Path, store: PhantomStore, *, mime_type: str) -> EncodedMemory:
        original = source.read_bytes()
        semantic = {
            "filename": source.name,
            "suffix": source.suffix.lower(),
            "mime_type": mime_type,
            "size_bytes": len(original),
            "note": "Deterministic metadata baseline; no learned semantics.",
        }
        semantic_ref = store.put_blob(
            zlib.compress(json.dumps(semantic, sort_keys=True).encode("utf-8"), level=9),
            "application/vnd.phantom.semantic+zlib",
        )
        structure_ref = self._thumbnail(source, store, mime_type)
        residuals = [
            store.put_blob(zlib.compress(chunk, level=9), "application/vnd.phantom.residual+zlib")
            for chunk in (
                original[offset : offset + self.packet_size]
                for offset in range(0, len(original), self.packet_size)
            )
        ]
        return EncodedMemory(semantic_ref, structure_ref, residuals)

    def _thumbnail(self, source: Path, store: PhantomStore, mime_type: str) -> BlobRef | None:
        if not mime_type.startswith("image/"):
            return None
        try:
            from PIL import Image
        except ImportError:
            return None
        try:
            with Image.open(source) as image:
                converted = image.convert("RGB")
                converted.thumbnail((256, 256))
                output = io.BytesIO()
                converted.save(output, format="JPEG", quality=70, optimize=True)
        except Exception:
            return None
        return store.put_blob(output.getvalue(), "image/jpeg")

    def decode(
        self, memory: MemoryObject, store: PhantomStore, *, retained_fraction: float
    ) -> tuple[bytes, MemoryState, str]:
        retained_fraction = max(0.0, min(1.0, retained_fraction))
        if retained_fraction >= 1.0 and memory.exact_original_available:
            return store.get_blob(memory.original_sha256), MemoryState.EXACT, memory.mime_type

        count = math.floor(len(memory.residual_packets) * retained_fraction)
        if count == len(memory.residual_packets) and count > 0:
            data = b"".join(zlib.decompress(store.get_blob(ref)) for ref in memory.residual_packets)
            return data, MemoryState.EXACT, memory.mime_type

        if memory.structure_packet is not None:
            return store.get_blob(memory.structure_packet), MemoryState.LOSSY, "image/jpeg"

        if memory.semantic_packet is None:
            raise ValueError("Memory has no semantic packet")
        semantic_data = zlib.decompress(store.get_blob(memory.semantic_packet)).decode("utf-8")
        semantic = json.loads(semantic_data)
        payload = {
            "notice": "GENERATED RECONSTRUCTION - Not an exact copy of the original.",
            "memory_id": memory.id,
            "original_sha256": memory.original_sha256,
            "stored_semantic_trace": semantic,
        }
        return (
            json.dumps(payload, indent=2, sort_keys=True).encode("utf-8"),
            MemoryState.GENERATED,
            "application/json",
        )
