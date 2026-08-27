from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .schemas import replay_plan
from .storage import PhantomStore


def verification_cycle(store: PhantomStore) -> dict[str, Any]:
    store.initialize()
    errors = store.integrity_check()
    replay = replay_plan(store)
    return {
        "schema": "phantom.scheduler_cycle.v1",
        "ran_at": datetime.now(UTC).isoformat(),
        "status": "passed" if not errors else "failed",
        "integrity_errors": errors,
        "replay_candidates": len(replay),
        "candidate_residual_deletions": 0,
        "storage": store.storage_accounting(),
    }


def run_scheduler(
    store: PhantomStore,
    *,
    interval_seconds: int,
    iterations: int,
    log_path: Path,
    sleep: Callable[[float], None] = time.sleep,
) -> list[dict[str, Any]]:
    if interval_seconds < 60 and iterations != 1:
        raise ValueError("Recurring scheduler interval must be at least 60 seconds")
    if iterations < 0:
        raise ValueError("Scheduler iterations cannot be negative")
    results: list[dict[str, Any]] = []
    count = 0
    while iterations == 0 or count < iterations:
        result = verification_cycle(store)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(result, sort_keys=True) + "\n")
        results.append(result)
        count += 1
        if iterations == 0 or count < iterations:
            sleep(interval_seconds)
    return results
