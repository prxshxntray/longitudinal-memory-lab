from __future__ import annotations

import io
import math
from typing import Any

from .storage import PhantomStore
from .types import MemoryObject


def image_baselines(memory: MemoryObject, store: PhantomStore) -> list[dict[str, Any]]:
    if not memory.mime_type.startswith("image/"):
        return []
    try:
        from PIL import Image
    except ImportError:
        return [{"codec": "pillow", "status": "not_run:pillow_not_installed"}]

    original_bytes = store.get_blob(memory.original_sha256)
    try:
        with Image.open(io.BytesIO(original_bytes)) as opened:
            original = opened.convert("RGB")
    except Exception as error:
        return [{"codec": "pillow", "status": f"not_run:decode_failed:{error}"}]

    results: list[dict[str, Any]] = []
    for codec, format_name, options in (
        ("jpeg", "JPEG", {"quality": 50, "optimize": True}),
        ("webp", "WEBP", {"quality": 50, "method": 6}),
        ("avif", "AVIF", {"quality": 50}),
    ):
        encoded = io.BytesIO()
        try:
            original.save(encoded, format=format_name, **options)
            encoded_bytes = encoded.getvalue()
            with Image.open(io.BytesIO(encoded_bytes)) as decoded_image:
                decoded = decoded_image.convert("RGB")
            psnr = _psnr(original, decoded)
            results.append(
                {
                    "codec": codec,
                    "status": "measured",
                    "bytes": len(encoded_bytes),
                    "original_bytes": len(original_bytes),
                    "compression_ratio": len(original_bytes) / len(encoded_bytes),
                    "psnr_db": psnr,
                    "settings": options,
                }
            )
        except Exception as error:
            results.append({"codec": codec, "status": f"not_run:{type(error).__name__}"})
    return results


def _psnr(original: Any, decoded: Any) -> float | None:
    if original.size != decoded.size:
        return None
    source = original.tobytes()
    target = decoded.tobytes()
    if not source:
        return None
    squared_error = sum(
        (source_value - target_value) ** 2
        for source_value, target_value in zip(source, target, strict=True)
    )
    mse = squared_error / len(source)
    if mse == 0:
        return math.inf
    return 10 * math.log10((255**2) / mse)
