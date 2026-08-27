from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from .storage import PhantomStore


def build_schemas(store: PhantomStore) -> list[dict[str, Any]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for memory in store.list_memories():
        key = str(memory.metadata.get("suffix") or memory.mime_type.split("/", 1)[0])
        groups[key].append(memory.id)

    schemas: list[dict[str, Any]] = []
    for key, member_ids in sorted(groups.items()):
        description = f"Shared file-context schema for {key or 'unknown'} memories"
        payload = json.dumps(
            {"type": key, "description": description, "members": sorted(member_ids)},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        schema_id = hashlib.sha256(payload).hexdigest()
        created_at = datetime.now(UTC).isoformat()
        store.save_schema(
            schema_id=schema_id,
            schema_type=key,
            description=description,
            member_ids=member_ids,
            bytes_used=len(payload),
            created_at=created_at,
        )
        schemas.append(
            {
                "id": schema_id,
                "type": key,
                "description": description,
                "member_memory_ids": member_ids,
                "bytes_used": len(payload),
                "method": "deterministic_metadata_grouping_v0",
                "learned": False,
            }
        )
    return schemas


def replay_plan(store: PhantomStore) -> list[dict[str, Any]]:
    planned: list[dict[str, Any]] = []
    for memory in store.list_memories():
        uncertainty = 1.0 - memory.fidelity_level
        priority = memory.novelty * memory.importance * max(uncertainty, 0.01)
        planned.append(
            {
                "memory_id": memory.id,
                "priority": priority,
                "actions": ["evaluate_existing_representation", "consider_schema_membership"],
                "candidate_residual_deletion": False,
                "reason": "shadow_mode",
            }
        )
    return sorted(planned, key=lambda item: float(item["priority"]), reverse=True)
