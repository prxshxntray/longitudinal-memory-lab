from pathlib import Path

from phantom.scheduler import run_scheduler
from phantom.storage import PhantomStore


def test_scheduler_cycle_is_safe_and_logged(tmp_path: Path) -> None:
    store = PhantomStore(tmp_path / "store")
    log = tmp_path / "cycles.jsonl"

    results = run_scheduler(
        store,
        interval_seconds=1,
        iterations=1,
        log_path=log,
    )

    assert results[0]["status"] == "passed"
    assert results[0]["candidate_residual_deletions"] == 0
    assert log.is_file()
