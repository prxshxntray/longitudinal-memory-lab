from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any, Protocol, cast

from .models import detect_device


class TrainingBackend(Protocol):
    def train(
        self,
        files: list[Path],
        *,
        output: Path,
        steps: int,
        seed: int,
        device: str,
    ) -> dict[str, Any]: ...


def validate_dataset(root: Path, manifest_path: Path) -> tuple[list[Path], dict[str, Any]]:
    manifest = cast(dict[str, Any], json.loads(manifest_path.read_text(encoding="utf-8")))
    if manifest.get("contains_personal_media") is not False:
        raise PermissionError("Training requires contains_personal_media=false in dataset manifest")
    if not manifest.get("license"):
        raise PermissionError("Training requires a recorded dataset license")
    files = [
        path
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.resolve() != manifest_path.resolve()
    ]
    if not files:
        raise ValueError("Training dataset has no files")
    return files, manifest


def plan_training(
    data: Path,
    manifest_path: Path,
    *,
    output: Path,
    steps: int,
    seed: int,
) -> dict[str, Any]:
    files, manifest = validate_dataset(data, manifest_path)
    return {
        "schema": "phantom.training_plan.v1",
        "status": "planned",
        "dry_run": True,
        "dataset_root": str(data.resolve()),
        "dataset_license": manifest["license"],
        "files": len(files),
        "bytes": sum(path.stat().st_size for path in files),
        "steps": steps,
        "seed": seed,
        "device": detect_device(),
        "output": str(output.resolve()),
        "destructive_forgetting": False,
    }


class TorchProgressiveTrainer:
    """Tiny reference trainer proving progressive prefix truncation on byte histograms."""

    def train(
        self,
        files: list[Path],
        *,
        output: Path,
        steps: int,
        seed: int,
        device: str,
    ) -> dict[str, Any]:
        try:
            import torch
        except ImportError as error:
            raise OSError(
                "PyTorch is required for --apply training; install the ml extra"
            ) from error

        random.seed(seed)
        torch.manual_seed(seed)
        vectors = []
        for path in files:
            values = torch.tensor(list(path.read_bytes()), dtype=torch.int64)
            counts = torch.bincount(values, minlength=256)
            vector = counts.float()
            vectors.append(vector / vector.sum().clamp_min(1.0))
        samples = torch.stack(vectors).to(device)

        class ProgressiveAutoencoder(torch.nn.Module):  # type: ignore[misc]
            def __init__(self) -> None:
                super().__init__()
                self.encoder = torch.nn.Sequential(torch.nn.Linear(256, 128), torch.nn.GELU())
                self.decoder = torch.nn.Sequential(torch.nn.Linear(128, 256), torch.nn.Softplus())

            def forward(self, batch: Any, retained: int) -> tuple[Any, Any]:
                latent = self.encoder(batch)
                mask = torch.zeros_like(latent)
                mask[:, :retained] = 1
                return self.decoder(latent * mask), latent

        model = ProgressiveAutoencoder().to(device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=3e-3)
        losses: list[float] = []
        retained_widths: list[int] = []
        model.train()
        for _ in range(steps):
            retained = random.randint(8, 128)  # noqa: S311 - deterministic research sampling
            prediction, latent = model(samples, retained)
            reconstruction_loss = torch.nn.functional.mse_loss(prediction, samples)
            rate_proxy = latent[:, :retained].abs().mean()
            loss = reconstruction_loss + 1e-3 * rate_proxy
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach().cpu()))
            retained_widths.append(retained)

        output.mkdir(parents=True, exist_ok=True)
        checkpoint = output / "progressive-byte-autoencoder.pt"
        torch.save(
            {
                "model_state_dict": model.state_dict(),
                "architecture": "byte-histogram-progressive-autoencoder-v1",
                "seed": seed,
                "steps": steps,
            },
            checkpoint,
        )
        checkpoint_sha256 = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        input_files = [
            {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            for path in files
        ]
        report: dict[str, Any] = {
            "schema": "phantom.training_report.v1",
            "status": "complete",
            "device": device,
            "files": len(files),
            "steps": steps,
            "seed": seed,
            "initial_loss": losses[0],
            "final_loss": losses[-1],
            "mean_retained_width": sum(retained_widths) / len(retained_widths),
            "checkpoint": str(checkpoint),
            "checkpoint_bytes": checkpoint.stat().st_size,
            "checkpoint_sha256": checkpoint_sha256,
            "input_files": input_files,
            "limitations": [
                "reference trainer uses byte histograms, not pixels or semantic embeddings",
                "checkpoint is not integrated into reconstruction",
                "no semantic or perceptual quality claim is made",
            ],
        }
        (output / "training-report.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        return report


def run_training(
    data: Path,
    manifest_path: Path,
    *,
    output: Path,
    steps: int,
    seed: int,
    apply: bool,
) -> dict[str, Any]:
    plan = plan_training(data, manifest_path, output=output, steps=steps, seed=seed)
    if not apply:
        return plan
    files, _ = validate_dataset(data, manifest_path)
    device = str(detect_device()["device"])
    return TorchProgressiveTrainer().train(
        files,
        output=output,
        steps=steps,
        seed=seed,
        device=device,
    )
