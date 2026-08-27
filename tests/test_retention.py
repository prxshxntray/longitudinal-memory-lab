from phantom.retention import retained_fraction, retention_strength
from phantom.types import MemoryObject


def memory() -> MemoryObject:
    return MemoryObject(
        id="test",
        source_path="/fixture",
        original_sha256="0" * 64,
        original_size_bytes=1,
        mime_type="text/plain",
        created_at=None,
        ingested_at="2026-01-01T00:00:00+00:00",
    )


def test_retention_decreases_with_age() -> None:
    item = memory()
    assert retention_strength(item, 0) > retention_strength(item, 36500)


def test_retained_fraction_is_monotone() -> None:
    strengths = [index / 100 for index in range(101)]
    fractions = [retained_fraction(value) for value in strengths]
    assert fractions == sorted(fractions)
