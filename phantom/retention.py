from __future__ import annotations

import math

from .types import MemoryObject


def retention_strength(memory: MemoryObject, age_days: float) -> float:
    recency = math.exp(-max(age_days, 0.0) / 3650.0)
    frequency = math.log1p(max(memory.access_frequency, 0.0)) / 5.0
    score = (
        0.30 * memory.importance
        + 0.15 * memory.novelty
        + 0.15 * min(frequency, 1.0)
        + 0.30 * recency
        + 0.10 * (1.0 if memory.metadata.get("pinned") else 0.0)
    )
    return max(0.0, min(1.0, score))


def retained_fraction(strength: float) -> float:
    if strength > 0.90:
        return 1.0
    if strength > 0.75:
        return 0.8
    if strength > 0.55:
        return 0.6
    if strength > 0.35:
        return 0.35
    if strength > 0.15:
        return 0.1
    return 0.0
