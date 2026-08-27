from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .codec import PacketCodec
from .dashboard import serve
from .evaluation import load_image_evaluator
from .experiment import run_experiment
from .ingest import ingest_path
from .models import audit_registry, detect_device, load_registry, sync_model
from .scheduler import run_scheduler
from .schemas import build_schemas, replay_plan
from .storage import PhantomStore
from .training import run_training
from .types import Reconstruction


def store_from(value: str) -> PhantomStore:
    return PhantomStore(Path(value))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="phantom", description="Longitudinal memory lab")
    parser.add_argument("--store", default=".", help="Store root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init")
    ingest = sub.add_parser("ingest")
    ingest.add_argument("path")
    ingest.add_argument("--recursive", action="store_true")
    ingest.add_argument("--limit", type=int)

    inspect = sub.add_parser("inspect")
    inspect.add_argument("memory_id")

    query = sub.add_parser("query")
    query.add_argument("text")

    reconstruct = sub.add_parser("reconstruct")
    reconstruct.add_argument("memory_id")
    reconstruct.add_argument("--retained-fraction", type=float, default=1.0)
    reconstruct.add_argument("--output", required=True)

    forget = sub.add_parser("forget")
    forget.add_argument("memory_id")
    forget.add_argument("--target-bytes", type=int, required=True)
    forget.add_argument("--apply", action="store_true")

    experiment = sub.add_parser("experiment")
    experiment.add_argument("path")
    experiment.add_argument("--recursive", action="store_true")
    experiment.add_argument("--sample", type=int)
    experiment.add_argument("--timewarp", default="1y")
    experiment.add_argument("--step", default="30d")
    experiment.add_argument("--keep-originals", action="store_true", default=True)
    experiment.add_argument("--output", required=True)
    experiment.add_argument("--semantic-evaluator")
    experiment.add_argument("--model-root", default=".models")

    timewarp = sub.add_parser("timewarp")
    timewarp.add_argument("path")
    timewarp.add_argument("--years", type=float, required=True)
    timewarp.add_argument("--step", default="30d")
    timewarp.add_argument("--keep-originals", action="store_true", default=True)
    timewarp.add_argument("--output", required=True)
    timewarp.add_argument("--semantic-evaluator")
    timewarp.add_argument("--model-root", default=".models")

    benchmark = sub.add_parser("benchmark")
    benchmark.add_argument("--source", default="tests/fixtures")
    benchmark.add_argument("--output", default="runs/benchmark-smoke")
    benchmark.add_argument("--semantic-evaluator")
    benchmark.add_argument("--model-root", default=".models")
    report = sub.add_parser("report")
    report.add_argument("experiment_path")

    models = sub.add_parser("models")
    models.add_argument("action", choices=["list", "audit", "device", "sync"])
    models.add_argument("model_id", nargs="?")
    models.add_argument("--registry", default="models/registry.json")
    models.add_argument("--model-root", default=".models")
    models.add_argument("--apply", action="store_true")

    scheduler = sub.add_parser("scheduler")
    scheduler.add_argument("action", choices=["start"])
    scheduler.add_argument("--once", action="store_true")
    scheduler.add_argument("--interval-seconds", type=int, default=3600)
    scheduler.add_argument("--iterations", type=int, default=0)
    scheduler.add_argument("--log", default="runs/scheduler/cycles.jsonl")

    dashboard = sub.add_parser("dashboard")
    dashboard.add_argument("--host", default="127.0.0.1")
    dashboard.add_argument("--port", type=int, default=8765)

    sub.add_parser("replay")
    train = sub.add_parser("train")
    train.add_argument("--config", default="configs/training.json")
    train.add_argument("--data", required=True)
    train.add_argument("--dataset-manifest", required=True)
    train.add_argument("--output", default="runs/training")
    train.add_argument("--steps", type=int, default=100)
    train.add_argument("--seed", type=int, default=7)
    train.add_argument("--apply", action="store_true")
    schemas = sub.add_parser("schemas")
    schemas.add_argument("action", choices=["build"])
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = store_from(args.store)
    try:
        if args.command == "init":
            store.initialize()
            print(json.dumps({"status": "initialized", "store": str(store.root)}))
        elif args.command == "ingest":
            memories = ingest_path(
                Path(args.path), store, recursive=args.recursive, limit=args.limit
            )
            print(json.dumps({"ingested": len(memories), "memory_ids": [m.id for m in memories]}))
        elif args.command == "inspect":
            print(json.dumps(store.load_memory(args.memory_id).to_dict(), indent=2, sort_keys=True))
        elif args.command == "query":
            print(json.dumps([m.to_dict() for m in store.query(args.text)], indent=2))
        elif args.command == "reconstruct":
            memory = store.load_memory(args.memory_id)
            data, state, media_type = PacketCodec().decode(
                memory, store, retained_fraction=args.retained_fraction
            )
            output = Path(args.output).resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
            reconstruction_record = Reconstruction.now(
                memory_id=memory.id,
                output_path=str(output),
                state=state,
                original_sha256=memory.original_sha256,
                exact_original_available=memory.exact_original_available,
                decoder=memory.decoder_id,
                decoder_revision=memory.decoder_revision,
            )
            print(json.dumps({**asdict(reconstruction_record), "media_type": media_type}, indent=2))
        elif args.command == "forget":
            if args.target_bytes < 0:
                raise ValueError("target-bytes cannot be negative")
            memory = store.load_memory(args.memory_id)
            current = sum(ref.size_bytes for ref in memory.residual_packets)
            forget_result = {
                "memory_id": memory.id,
                "dry_run": not args.apply,
                "current_residual_bytes": current,
                "target_bytes": args.target_bytes,
                "would_remove_bytes": max(0, current - args.target_bytes),
                "original_would_be_deleted": False,
            }
            if args.apply:
                if not memory.destructive_forgetting_allowed:
                    raise PermissionError("Policy forbids destructive forgetting; no data changed")
                raise NotImplementedError("Transactional apply remains disabled in shadow mode")
            print(json.dumps(forget_result, indent=2))
        elif args.command in {"experiment", "timewarp"}:
            timewarp = args.timewarp if args.command == "experiment" else f"{args.years}y"
            evaluator = (
                load_image_evaluator(args.semantic_evaluator, Path(args.model_root))
                if args.semantic_evaluator
                else None
            )
            summary = run_experiment(
                source=Path(args.path),
                store=store,
                output=Path(args.output),
                recursive=args.recursive if args.command == "experiment" else True,
                sample=args.sample if args.command == "experiment" else None,
                timewarp=timewarp,
                step=args.step,
                evaluator=evaluator,
            )
            print(json.dumps(summary, indent=2))
        elif args.command == "benchmark":
            evaluator = (
                load_image_evaluator(args.semantic_evaluator, Path(args.model_root))
                if args.semantic_evaluator
                else None
            )
            summary = run_experiment(
                source=Path(args.source),
                store=store,
                output=Path(args.output),
                recursive=True,
                sample=None,
                timewarp="1y",
                step="90d",
                evaluator=evaluator,
            )
            print(json.dumps(summary, indent=2))
        elif args.command == "report":
            path = Path(args.experiment_path)
            print((path / "report.md").read_text(encoding="utf-8"))
        elif args.command == "models":
            registry = Path(args.registry)
            if args.action == "list":
                print(json.dumps(load_registry(registry), indent=2))
            elif args.action == "audit":
                print(json.dumps(audit_registry(registry, Path(args.model_root)), indent=2))
            elif args.action == "device":
                print(json.dumps(detect_device(), indent=2))
            else:
                if not args.model_id:
                    raise ValueError("models sync requires a model_id")
                print(
                    json.dumps(
                        sync_model(
                            registry,
                            Path(args.model_root),
                            args.model_id,
                            apply=args.apply,
                        ),
                        indent=2,
                    )
                )
        elif args.command == "scheduler":
            iterations = 1 if args.once else args.iterations
            results = run_scheduler(
                store,
                interval_seconds=args.interval_seconds,
                iterations=iterations,
                log_path=Path(args.log),
            )
            print(json.dumps({"cycles": results}, indent=2))
        elif args.command == "dashboard":
            serve(store, args.host, args.port)
        elif args.command == "replay":
            print(json.dumps({"mode": "shadow", "plan": replay_plan(store)}, indent=2))
        elif args.command == "schemas":
            print(json.dumps({"schemas": build_schemas(store)}, indent=2))
        elif args.command == "train":
            config = Path(args.config)
            if not config.is_file():
                raise ValueError(f"Training config not found: {config}")
            print(
                json.dumps(
                    run_training(
                        Path(args.data),
                        Path(args.dataset_manifest),
                        output=Path(args.output),
                        steps=args.steps,
                        seed=args.seed,
                        apply=args.apply,
                    ),
                    indent=2,
                )
            )
        return 0
    except (KeyError, OSError, PermissionError, ValueError, NotImplementedError) as error:
        print(json.dumps({"status": "error", "error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
