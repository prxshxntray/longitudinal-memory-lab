from __future__ import annotations

import hashlib
import mimetypes
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .codec import PacketCodec
from .policy import classify_mime
from .storage import PhantomStore
from .types import MemoryObject


def scan_paths(root: Path, *, recursive: bool) -> list[Path]:
    if root.is_symlink():
        raise ValueError("Symlink sources are not followed")
    root = root.resolve()
    if root.is_file():
        return [root]
    iterator = root.rglob("*") if recursive else root.glob("*")
    return sorted(
        path
        for path in iterator
        if path.is_file() and not path.is_symlink() and ".phantom" not in path.parts
    )


def ingest_path(
    source: Path,
    store: PhantomStore,
    *,
    recursive: bool = False,
    limit: int | None = None,
) -> list[MemoryObject]:
    if limit is not None and limit < 1:
        raise ValueError("Ingest limit must be at least 1")
    store.initialize()
    codec = PacketCodec()
    memories: list[MemoryObject] = []
    paths = scan_paths(source, recursive=recursive)
    if limit is not None:
        paths = paths[:limit]
    for path in paths:
        original = path.read_bytes()
        digest = hashlib.sha256(original).hexdigest()
        mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        policy = classify_mime(mime_type)
        original_ref = store.put_blob(original, mime_type)
        encoded = codec.encode(path, store, mime_type=mime_type)
        stat = path.stat()
        memory = MemoryObject(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{path.resolve()}:{digest}")),
            source_path=str(path.resolve()),
            original_sha256=original_ref.sha256,
            original_size_bytes=original_ref.size_bytes,
            mime_type=mime_type,
            created_at=datetime.fromtimestamp(stat.st_ctime, UTC).isoformat(),
            ingested_at=datetime.now(UTC).isoformat(),
            metadata={
                "filename": path.name,
                "suffix": path.suffix.lower(),
                "policy_classification": policy.classification,
                "policy_reason": policy.reason,
                "source_mode": oct(stat.st_mode & 0o777),
            },
            destructive_forgetting_allowed=policy.destructive_forgetting_allowed,
            semantic_packet=encoded.semantic_packet,
            structure_packet=encoded.structure_packet,
            residual_packets=encoded.residual_packets,
            decoder_id=codec.id,
            decoder_revision=codec.revision,
        )
        store.save_memory(memory)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise OSError(f"Source changed during read-only ingestion: {path}")
        memories.append(memory)
    return memories


def source_snapshot(paths: list[Path]) -> dict[str, tuple[int, int, str]]:
    result: dict[str, tuple[int, int, str]] = {}
    for path in paths:
        stat = os.stat(path)
        result[str(path)] = (
            stat.st_size,
            stat.st_mtime_ns,
            hashlib.sha256(path.read_bytes()).hexdigest(),
        )
    return result
