from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Protocol, cast

from .models import detect_device


class ImageSemanticEvaluator(Protocol):
    model_id: str
    model_revision: str
    overhead_bytes: int

    def similarity(self, original: bytes, reconstruction: bytes) -> float: ...


class DinoV2Evaluator:
    """Independent local DINOv2 embedding evaluator loaded from an audited snapshot."""

    def __init__(self, model_directory: Path) -> None:
        try:
            import torch
            from transformers import AutoImageProcessor, AutoModel
        except ImportError as error:
            raise OSError("DINOv2 evaluation requires the ml and image extras") from error

        manifest_path = model_directory / "download-manifest.json"
        if not manifest_path.is_file():
            raise OSError("DINOv2 download manifest is missing")
        manifest = cast(dict[str, Any], json.loads(manifest_path.read_text(encoding="utf-8")))
        if manifest.get("model_id") != "dinov2-base":
            raise ValueError("Evaluator directory is not the audited dinov2-base snapshot")
        files = cast(list[dict[str, Any]], manifest.get("files", []))
        self.model_id = str(manifest["model_id"])
        self.model_revision = str(manifest["revision"])
        self.overhead_bytes = sum(int(item["size_bytes"]) for item in files)
        self._torch = torch
        self._device = str(detect_device()["device"])
        try:
            self._processor = AutoImageProcessor.from_pretrained(
                model_directory,
                local_files_only=True,
                trust_remote_code=False,
            )
            self._model = AutoModel.from_pretrained(
                model_directory,
                local_files_only=True,
                trust_remote_code=False,
            ).to(self._device)
        except (ImportError, RuntimeError, ValueError) as error:
            raise OSError(f"Failed to load audited DINOv2 evaluator: {error}") from error
        self._model.eval()

    def _embedding(self, payload: bytes) -> Any:
        from PIL import Image

        image = Image.open(io.BytesIO(payload)).convert("RGB")
        inputs = self._processor(images=image, return_tensors="pt")
        inputs = {name: value.to(self._device) for name, value in inputs.items()}
        with self._torch.inference_mode():
            outputs = self._model(**inputs)
        if getattr(outputs, "pooler_output", None) is not None:
            embedding = outputs.pooler_output
        else:
            embedding = outputs.last_hidden_state[:, 0]
        return self._torch.nn.functional.normalize(embedding, dim=-1)

    def similarity(self, original: bytes, reconstruction: bytes) -> float:
        original_embedding = self._embedding(original)
        reconstructed_embedding = self._embedding(reconstruction)
        score = (original_embedding * reconstructed_embedding).sum(dim=-1)
        return float(score.detach().cpu().item())


def load_image_evaluator(model_id: str, model_root: Path) -> ImageSemanticEvaluator:
    if model_id != "dinov2-base":
        raise ValueError(f"Unsupported evaluator: {model_id}")
    return DinoV2Evaluator(model_root / model_id)
