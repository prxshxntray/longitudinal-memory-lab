from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .types import BlobRef, MemoryObject

SCHEMA_VERSION = 1


class PhantomStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.meta_root = self.root / ".phantom"
        self.blob_root = self.meta_root / "blobs"
        self.db_path = self.meta_root / "phantom.sqlite3"

    def initialize(self) -> None:
        self.blob_root.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_info (
                    version INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memory_objects (
                    id TEXT PRIMARY KEY,
                    source_path TEXT NOT NULL,
                    original_sha256 TEXT NOT NULL,
                    original_size_bytes INTEGER NOT NULL,
                    mime_type TEXT NOT NULL,
                    ingested_at TEXT NOT NULL,
                    object_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS representations (
                    memory_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    ordinal INTEGER NOT NULL,
                    blob_sha256 TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    media_type TEXT NOT NULL,
                    PRIMARY KEY (memory_id, kind, ordinal),
                    FOREIGN KEY(memory_id) REFERENCES memory_objects(id)
                );
                CREATE TABLE IF NOT EXISTS experiments (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    output_path TEXT NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS metrics (
                    experiment_id TEXT NOT NULL,
                    memory_id TEXT NOT NULL,
                    checkpoint_days REAL NOT NULL,
                    metric_name TEXT NOT NULL,
                    metric_value REAL,
                    status TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS schemas (
                    id TEXT PRIMARY KEY,
                    schema_type TEXT NOT NULL,
                    semantic_description TEXT NOT NULL,
                    member_count INTEGER NOT NULL,
                    bytes_used INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS schema_memberships (
                    schema_id TEXT NOT NULL,
                    memory_id TEXT NOT NULL,
                    PRIMARY KEY (schema_id, memory_id),
                    FOREIGN KEY(schema_id) REFERENCES schemas(id),
                    FOREIGN KEY(memory_id) REFERENCES memory_objects(id)
                );
                CREATE INDEX IF NOT EXISTS idx_memory_source ON memory_objects(source_path);
                CREATE INDEX IF NOT EXISTS idx_metrics_experiment ON metrics(experiment_id);
                """
            )
            row = connection.execute("SELECT version FROM schema_info LIMIT 1").fetchone()
            if row is None:
                connection.execute("INSERT INTO schema_info(version) VALUES (?)", (SCHEMA_VERSION,))

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        self.meta_root.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def put_blob(self, data: bytes, media_type: str) -> BlobRef:
        digest = hashlib.sha256(data).hexdigest()
        destination = self.blob_root / digest[:2] / digest[2:]
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            descriptor, temporary = tempfile.mkstemp(dir=destination.parent, prefix=".pending-")
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                if hashlib.sha256(Path(temporary).read_bytes()).hexdigest() != digest:
                    raise OSError("Blob verification failed before commit")
                os.replace(temporary, destination)
            finally:
                Path(temporary).unlink(missing_ok=True)
        return BlobRef(sha256=digest, size_bytes=len(data), media_type=media_type)

    def get_blob(self, reference: BlobRef | str) -> bytes:
        digest = reference.sha256 if isinstance(reference, BlobRef) else reference
        data = (self.blob_root / digest[:2] / digest[2:]).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise OSError(f"Blob checksum mismatch: {digest}")
        return data

    def save_memory(self, memory: MemoryObject) -> None:
        payload = json.dumps(memory.to_dict(), sort_keys=True, separators=(",", ":"))
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO memory_objects
                (id, source_path, original_sha256, original_size_bytes, mime_type,
                 ingested_at, object_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    memory.id,
                    memory.source_path,
                    memory.original_sha256,
                    memory.original_size_bytes,
                    memory.mime_type,
                    memory.ingested_at,
                    payload,
                ),
            )
            connection.execute("DELETE FROM representations WHERE memory_id = ?", (memory.id,))
            refs: list[tuple[str, int, BlobRef]] = []
            original_ref = BlobRef(
                memory.original_sha256, memory.original_size_bytes, memory.mime_type
            )
            refs.append(("original", 0, original_ref))
            if memory.semantic_packet:
                refs.append(("semantic", 0, memory.semantic_packet))
            if memory.structure_packet:
                refs.append(("structure", 0, memory.structure_packet))
            refs.extend(
                ("residual", index, ref)
                for index, ref in enumerate(memory.residual_packets)
            )
            connection.executemany(
                """
                INSERT INTO representations
                (memory_id, kind, ordinal, blob_sha256, size_bytes, media_type)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (memory.id, kind, ordinal, ref.sha256, ref.size_bytes, ref.media_type)
                    for kind, ordinal, ref in refs
                ],
            )

    def load_memory(self, memory_id: str) -> MemoryObject:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT object_json FROM memory_objects WHERE id = ?", (memory_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"Unknown memory: {memory_id}")
        return memory_from_dict(json.loads(row["object_json"]))

    def list_memories(self) -> list[MemoryObject]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT object_json FROM memory_objects ORDER BY source_path"
            ).fetchall()
        return [memory_from_dict(json.loads(row["object_json"])) for row in rows]

    def query(self, text: str) -> list[MemoryObject]:
        needle = f"%{text.lower()}%"
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT object_json FROM memory_objects
                WHERE lower(source_path) LIKE ? OR lower(mime_type) LIKE ?
                   OR lower(object_json) LIKE ?
                ORDER BY source_path
                """,
                (needle, needle, needle),
            ).fetchall()
        return [memory_from_dict(json.loads(row["object_json"])) for row in rows]

    def integrity_check(self) -> list[str]:
        errors: list[str] = []
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT DISTINCT blob_sha256 FROM representations ORDER BY blob_sha256"
            ).fetchall()
        for row in rows:
            try:
                self.get_blob(row["blob_sha256"])
            except (OSError, FileNotFoundError) as error:
                errors.append(str(error))
        return errors

    def save_experiment(
        self,
        *,
        experiment_id: str,
        created_at: str,
        config: dict[str, Any],
        output_path: str,
        status: str,
        rows: list[dict[str, Any]],
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO experiments
                (id, created_at, config_json, output_path, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    experiment_id,
                    created_at,
                    json.dumps(config, sort_keys=True),
                    output_path,
                    status,
                ),
            )
            connection.execute("DELETE FROM metrics WHERE experiment_id = ?", (experiment_id,))
            metric_rows: list[tuple[Any, ...]] = []
            for row in rows:
                for metric_name, status_name in (
                    ("effective_bytes", "storage"),
                    ("semantic_utility", "semantic_utility_status"),
                    ("pixel_fidelity", "pixel_fidelity_status"),
                    ("retrieval_fidelity", "retrieval_fidelity_status"),
                ):
                    raw_status = row.get(status_name)
                    status_value = "measured" if raw_status is None else str(raw_status)
                    metric_rows.append(
                        (
                            experiment_id,
                            row["memory_id"],
                            row["age_days"],
                            metric_name,
                            row.get(metric_name),
                            status_value,
                            json.dumps({"source_path": row["source_path"]}, sort_keys=True),
                        )
                    )
            connection.executemany(
                """
                INSERT INTO metrics
                (experiment_id, memory_id, checkpoint_days, metric_name,
                 metric_value, status, details_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                metric_rows,
            )

    def list_experiments(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, created_at, output_path, status, config_json
                FROM experiments ORDER BY created_at DESC
                """
            ).fetchall()
        return [
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "output_path": row["output_path"],
                "status": row["status"],
                "config": json.loads(row["config_json"]),
            }
            for row in rows
        ]

    def save_schema(
        self,
        *,
        schema_id: str,
        schema_type: str,
        description: str,
        member_ids: list[str],
        bytes_used: int,
        created_at: str,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO schemas
                (id, schema_type, semantic_description, member_count, bytes_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    schema_id,
                    schema_type,
                    description,
                    len(member_ids),
                    bytes_used,
                    created_at,
                ),
            )
            connection.execute("DELETE FROM schema_memberships WHERE schema_id = ?", (schema_id,))
            connection.executemany(
                "INSERT INTO schema_memberships(schema_id, memory_id) VALUES (?, ?)",
                [(schema_id, memory_id) for memory_id in member_ids],
            )

    def list_schemas(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, schema_type, semantic_description, member_count, bytes_used, created_at
                FROM schemas ORDER BY schema_type, id
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def storage_accounting(self) -> dict[str, int]:
        """Measure every persisted byte in the local memory store by category."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        blob_bytes = sum(
            path.stat().st_size for path in self.blob_root.rglob("*") if path.is_file()
        )
        database_bytes = sum(
            path.stat().st_size
            for path in self.meta_root.glob("phantom.sqlite3*")
            if path.is_file()
        )
        schema_bytes = sum(int(item["bytes_used"]) for item in self.list_schemas())
        return {
            "blob_bytes": blob_bytes,
            "database_bytes": database_bytes,
            "schema_bytes": min(schema_bytes, database_bytes),
            "index_and_metadata_bytes": max(0, database_bytes - schema_bytes),
            "total_store_bytes": blob_bytes + database_bytes,
        }


def memory_from_dict(data: dict[str, Any]) -> MemoryObject:
    def blob(value: dict[str, Any] | None) -> BlobRef | None:
        return BlobRef(**value) if value else None

    data = dict(data)
    data["semantic_packet"] = blob(data.get("semantic_packet"))
    data["structure_packet"] = blob(data.get("structure_packet"))
    data["residual_packets"] = [BlobRef(**item) for item in data.get("residual_packets", [])]
    return MemoryObject(**data)
