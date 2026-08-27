from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast


def load_registry(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def audit_registry(path: Path, model_root: Path) -> list[dict[str, str]]:
    registry = load_registry(path)
    results: list[dict[str, str]] = []
    for model in registry.get("models", []):
        model_id = model["id"]
        status = str(model.get("integration_status", ""))
        if status not in {"approved", "license_approved_not_downloaded"}:
            results.append({"id": model_id, "status": "not_integrated"})
            continue
        if not model.get("revision") or not model.get("license"):
            results.append({"id": model_id, "status": "invalid_registry_entry"})
            continue
        manifest_path = model_root / model_id / "download-manifest.json"
        if not manifest_path.exists():
            results.append({"id": model_id, "status": "not_downloaded"})
            continue
        manifest = cast(
            dict[str, Any], json.loads(manifest_path.read_text(encoding="utf-8"))
        )
        if manifest.get("repository") != model.get("repository") or manifest.get(
            "revision"
        ) != model.get("revision"):
            results.append({"id": model_id, "status": "revision_mismatch"})
            continue
        file_records = manifest.get("files", [])
        invalid = not isinstance(file_records, list) or not file_records
        for file_record in file_records if isinstance(file_records, list) else []:
            local_file = model_root / model_id / str(file_record["path"])
            if not local_file.is_file():
                invalid = True
                break
            actual = hashlib.sha256(local_file.read_bytes()).hexdigest()
            if actual != file_record.get("sha256"):
                invalid = True
                break
        expected_weight = model.get("weight_sha256")
        if expected_weight and isinstance(file_records, list):
            weight_records = [
                item for item in file_records if item.get("path") == "model.safetensors"
            ]
            if not weight_records or weight_records[0].get("sha256") != expected_weight:
                invalid = True
        results.append({"id": model_id, "status": "hash_mismatch" if invalid else "ok"})
    return results


def _approved_model(registry_path: Path, model_id: str) -> dict[str, Any]:
    registry = load_registry(registry_path)
    matches = [model for model in registry.get("models", []) if model.get("id") == model_id]
    if not matches:
        raise ValueError(f"Unknown model id: {model_id}")
    model = cast(dict[str, Any], matches[0])
    if model.get("integration_status") not in {
        "approved",
        "license_approved_not_downloaded",
    }:
        raise PermissionError(f"Model {model_id} has not passed the license gate")
    if not model.get("license") or not model.get("license_source"):
        raise PermissionError(f"Model {model_id} has no recorded license evidence")
    revision = str(model.get("revision", ""))
    if len(revision) != 40 or any(character not in "0123456789abcdef" for character in revision):
        raise ValueError(f"Model {model_id} does not have an immutable commit revision")
    return model


def sync_model(
    registry_path: Path,
    model_root: Path,
    model_id: str,
    *,
    apply: bool = False,
) -> dict[str, Any]:
    """Plan or perform a pinned Hugging Face download through the official hf CLI."""
    model = _approved_model(registry_path, model_id)
    environment_hf = Path(sys.executable).with_name("hf")
    hf = str(environment_hf) if environment_hf.is_file() else shutil.which("hf")
    if hf is None:
        raise OSError("The current Hugging Face `hf` CLI is not installed")
    destination = model_root / model_id
    command = [
        hf,
        "download",
        str(model["repository"]),
        "--revision",
        str(model["revision"]),
        "--local-dir",
        str(destination),
    ]
    include = model.get("download_include")
    if isinstance(include, list) and include:
        for pattern in include:
            command.extend(["--include", str(pattern)])
    if not apply:
        command.extend(["--dry-run", "--format", "json"])
    completed = subprocess.run(  # noqa: S603 - executable and args are registry-gated
        command, check=False, capture_output=True, text=True
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise OSError(f"hf download failed: {detail}")
    result: dict[str, Any] = {
        "model_id": model_id,
        "repository": model["repository"],
        "revision": model["revision"],
        "license": model["license"],
        "dry_run": not apply,
        "destination": str(destination),
    }
    if not apply:
        raw_plan = completed.stdout.strip()
        try:
            result["hf_plan"] = json.loads(raw_plan)
        except json.JSONDecodeError:
            result["hf_plan"] = raw_plan
        return result

    files: list[dict[str, Any]] = []
    for local_file in sorted(destination.rglob("*")):
        if not local_file.is_file() or local_file.name == "download-manifest.json":
            continue
        files.append(
            {
                "path": str(local_file.relative_to(destination)),
                "size_bytes": local_file.stat().st_size,
                "sha256": hashlib.sha256(local_file.read_bytes()).hexdigest(),
            }
        )
    manifest = {
        "schema": "phantom.model_download.v1",
        "model_id": model_id,
        "repository": model["repository"],
        "revision": model["revision"],
        "license": model["license"],
        "license_source": model["license_source"],
        "files": files,
    }
    destination.mkdir(parents=True, exist_ok=True)
    manifest_path = destination / "download-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    result.update({"files": len(files), "bytes": sum(item["size_bytes"] for item in files)})
    return result


def detect_device() -> dict[str, str | bool]:
    try:
        import torch
    except ImportError:
        return {"device": "cpu", "torch_available": False, "reason": "torch_not_installed"}
    if torch.cuda.is_available():
        return {"device": "cuda", "torch_available": True, "reason": "cuda_available"}
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return {"device": "mps", "torch_available": True, "reason": "mps_available"}
    return {"device": "cpu", "torch_available": True, "reason": "accelerator_unavailable"}
