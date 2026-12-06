"""Small, dependency-light image editor for CodePilot.

Edits the image(s) attached to a chat message with Pillow and serves the result
through ``/files/{token}``. Storage is in-memory, so files live only while the
server process is awake (the same trade-off as memory and scheduled tasks).
"""

from __future__ import annotations

import base64
import binascii
import io
import threading
import uuid
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

MAX_ITEMS = 40
MAX_OUTPUT_PX = 4000

_STORE: dict[str, tuple[bytes, str]] = {}
_LOCK = threading.Lock()


def save(data: bytes, mime: str = "image/png") -> str:
    token = uuid.uuid4().hex
    with _LOCK:
        _STORE[token] = (data, mime)
        if len(_STORE) > MAX_ITEMS:
            for key in list(_STORE)[: len(_STORE) - MAX_ITEMS]:
                _STORE.pop(key, None)
    return token


def get(token: str) -> tuple[bytes, str] | None:
    with _LOCK:
        return _STORE.get(token)


def _open(item: dict[str, Any]) -> Image.Image:
    raw = item.get("data") or ""
    try:
        data = base64.b64decode(raw)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Attached image is not valid base64: " + str(exc)) from exc
    if not data:
        raise ValueError("Attached image is empty")
    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    return image


def _number(args: dict[str, Any], key: str, default: float, low: float, high: float) -> float:
    try:
        value = float(args.get(key, default))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


def _finish(image: Image.Image) -> dict[str, Any]:
    if image.width > MAX_OUTPUT_PX or image.height > MAX_OUTPUT_PX:
        image.thumbnail((MAX_OUTPUT_PX, MAX_OUTPUT_PX), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    token = save(buffer.getvalue(), "image/png")
    url = "/files/" + token
    return {
        "operation": "done",
        "url": url,
        "markdown": "![Edited image](" + url + ")",
        "width": image.width,
        "height": image.height,
    }


def edit(images: list[dict[str, Any]] | None, args: dict[str, Any]) -> dict[str, Any]:
    """Apply one operation to the first attached image (or first two for compare)."""
    images = images or []
    if not images:
        return {"error": "Attach an image first, then ask for an edit."}
    args = args or {}
    operation = str(args.get("operation", "resize")).strip().lower()

    if operation == "before_after":
        if len(images) < 2:
            return {"error": "before_after needs two attached images (before and after)."}
        left, right = _open(images[0]), _open(images[1])
        height = min(1024, left.height, right.height)
        left.thumbnail((4000, height), Image.LANCZOS)
        right.thumbnail((4000, height), Image.LANCZOS)
        height = max(left.height, right.height)
        canvas = Image.new("RGB", (left.width + right.width, height + 36), "#111111")
        canvas.paste(left.convert("RGB"), (0, 36))
        canvas.paste(right.convert("RGB"), (left.width, 36))
        draw = ImageDraw.Draw(canvas)
        draw.text((10, 10), "BEFORE", fill="#ffffff")
        draw.text((left.width + 10, 10), "AFTER", fill="#ffffff")
        result = _finish(canvas)
        result["operation"] = "before_after"
        return result

    image = _open(images[0])

    if operation == "resize":
        width = _number(args, "width", 0, 64, 3000)
        height = _number(args, "height", 0, 64, 3000)
        if not width and not height:
            return {"error": "resize needs width and/or height."}
        if not width:
            width = image.width * height / image.height
        if not height:
            height = image.height * width / image.width
        size = (max(64, int(width)), max(64, int(height)))
        image = image.resize(size, Image.LANCZOS)

    elif operation == "thumbnail":
        size = int(_number(args, "max_size", 1024, 64, 3000))
        image.thumbnail((size, size), Image.LANCZOS)

    elif operation == "crop":
        x = int(_number(args, "x", 0, 0, image.width - 1))
        y = int(_number(args, "y", 0, 0, image.height - 1))
        w = int(_number(args, "width", image.width - x, 1, image.width - x))
        h = int(_number(args, "height", image.height - y, 1, image.height - y))
        image = image.crop((x, y, x + w, y + h))

    elif operation == "rotate":
        degrees = _number(args, "degrees", 90, -360, 360)
        image = image.rotate(degrees, expand=True)

    elif operation == "mirror":
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    elif operation == "grayscale":
        image = ImageOps.grayscale(image).convert("RGB")

    elif operation == "adjust":
        brightness = _number(args, "brightness", 1.0, 0.0, 3.0)
        contrast = _number(args, "contrast", 1.0, 0.0, 3.0)
        saturation = _number(args, "saturation", 1.0, 0.0, 3.0)
        sharpness = _number(args, "sharpness", 1.0, 0.0, 3.0)
        if brightness != 1.0:
            image = ImageEnhance.Brightness(image).enhance(brightness)
        if contrast != 1.0:
            image = ImageEnhance.Contrast(image).enhance(contrast)
        if saturation != 1.0:
            image = ImageEnhance.Color(image).enhance(saturation)
        if sharpness != 1.0:
            image = ImageEnhance.Sharpness(image).enhance(sharpness)

    else:
        return {
            "error": (
                "Unknown operation: " + operation + ". Use resize, thumbnail, crop, "
                "rotate, mirror, grayscale, adjust or before_after."
            )
        }

    result = _finish(image)
    result["operation"] = operation
    return result
