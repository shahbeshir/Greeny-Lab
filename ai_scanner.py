"""Gemini Vision image scanning for Greeny Lab.

Flet's desktop and browser pickers provide bytes rather than a portable local
path, so this service accepts either bytes or a path and normalizes the image
before sending it to Gemini.
"""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any
try:
    from google import genai
    from google.genai import types
except ImportError:  # Keep app startup available if requirements are not installed yet.
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

try:
    from PIL import Image, ImageOps
except ImportError:  # Report a scanner setup message instead of failing app startup.
    Image = None  # type: ignore[assignment,misc]
    ImageOps = None  # type: ignore[assignment,misc]

try:
    from pydantic import BaseModel, Field
except ImportError:  # google-genai normally brings Pydantic; keep app startup graceful without it.
    BaseModel = None  # type: ignore[assignment,misc]
    Field = None  # type: ignore[assignment,misc]


MODEL_NAME = "gemini-3.5-flash-lite"
MAX_IMAGE_EDGE = 800
MAX_UPLOAD_BYTES = 32 * 1024 * 1024


class PlantScanError(Exception):
    """Base class for expected, user-facing scanner errors."""


class MissingAPIKeyError(PlantScanError):
    """Raised when Gemini is not configured for this installation."""


class ScannerUnavailableError(PlantScanError):
    """Raised when a required scanner package is unavailable."""


class InvalidImageError(PlantScanError):
    """Raised when a selected upload is not a usable image."""


class GeminiRequestError(PlantScanError):
    """Raised for network, API, or invalid model response errors."""


def load_gemini_api_key() -> str:
    """Load a non-empty key from the process environment, .env, or .env.api."""
    current = os.getenv("GEMINI_API_KEY", "").strip()
    if current:
        return current
    try:
        from dotenv import dotenv_values
    except ImportError:
        return ""

    app_dir = Path(__file__).resolve().parent
    for filename in (".env", ".env.api"):
        try:
            values = dotenv_values(app_dir / filename)
        except (OSError, UnicodeError):
            continue
        candidate = str(values.get("GEMINI_API_KEY") or "").strip()
        if candidate:
            os.environ["GEMINI_API_KEY"] = candidate
            return candidate
    return ""


load_gemini_api_key()


if BaseModel is not None and Field is not None:
    class ScanResult(BaseModel):
        """Strict structured response returned by Gemini Vision."""

        is_valid: bool
        name: str
        confidence: float = Field(ge=0.0, le=1.0)
        health_status: str
        tip: str
else:
    class ScanResult:  # type: ignore[no-redef]
        """Placeholder used only so the app can start without optional packages."""


def prepare_image(image_bytes: bytes) -> bytes:
    """Return an oriented RGB JPEG with each edge at most 800 pixels."""
    if not image_bytes:
        raise InvalidImageError("That photo is empty. Please choose another image.")
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise InvalidImageError("That photo is very large. Please choose a smaller image.")
    if Image is None or ImageOps is None:
        raise ScannerUnavailableError("Photo resizing is unavailable. Install the app requirements and try again.")

    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source)
            if image.width * image.height > 50_000_000:
                raise InvalidImageError("That photo is too large to scan. Please choose a smaller image.")
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, "white")
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
            image.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=84, optimize=True, progressive=True)
            return output.getvalue()
    except InvalidImageError:
        raise
    except Exception as exc:
        raise InvalidImageError("We couldn't read that image. Please choose a clear JPG or PNG photo.") from exc


def _validated_result(raw_json: str) -> dict[str, Any]:
    if BaseModel is None:
        raise ScannerUnavailableError("The Pydantic package is missing. Install requirements.txt and try again.")
    try:
        if hasattr(ScanResult, "model_validate_json"):
            result = ScanResult.model_validate_json(raw_json)
            payload = result.model_dump()
        else:  # Compatibility with Pydantic 1 installations.
            payload = ScanResult.parse_raw(raw_json).dict()
    except Exception as exc:
        raise GeminiRequestError("Gemini returned an unreadable scan result. Please try again.") from exc

    payload["name"] = " ".join(str(payload.get("name", "")).split())[:100]
    payload["health_status"] = " ".join(str(payload.get("health_status", "")).split())[:240]
    payload["tip"] = " ".join(str(payload.get("tip", "")).split())[:240]
    payload["confidence"] = max(0.0, min(1.0, float(payload.get("confidence", 0.0))))
    if not payload["health_status"]:
        payload["health_status"] = "The photo does not show enough detail to assess the plant."
    if not payload["tip"]:
        payload["tip"] = "Take a bright, close photo of the leaves and stem."
    return payload


def scan_image(image: bytes | str | Path, *, api_key: str | None = None) -> dict[str, Any]:
    """Recognize Aloe Vera, Tomato, or Rose and return the requested JSON fields.

    `image` may be Flet-uploaded bytes or a local path for desktop scripts.
    The API key is read only when a scan starts and is never persisted.
    """
    key = (api_key or load_gemini_api_key()).strip()
    if not key:
        raise MissingAPIKeyError("Gemini photo recognition is unavailable. Set GEMINI_API_KEY or use the offline plant guide.")
    if genai is None or types is None or BaseModel is None:
        raise ScannerUnavailableError("Gemini scanner packages are missing. Install requirements.txt and try again.")

    try:
        image_bytes = Path(image).read_bytes() if isinstance(image, (str, Path)) else image
    except OSError as exc:
        raise InvalidImageError("We couldn't open that photo. Please choose it again.") from exc
    if not isinstance(image_bytes, bytes):
        raise InvalidImageError("We couldn't read that photo. Please choose a JPG or PNG image.")
    optimized_image = prepare_image(image_bytes)

    prompt = """Analyze the photo carefully. Greeny Lab supports only these plants: Aloe vera, Tomato, and Rose.
Set is_valid to true only when one of those three plants is clearly visible. Use the matching English name in name.
If the image is not one of those plants, is not a plant, or is too blurry, set is_valid to false and name to Unknown.
Set confidence to a number from 0.0 to 1.0. Use a value below 0.65 when identification is uncertain.
Write health_status as one short, cautious English sentence describing visible clues only. A photo cannot prove that a plant is fully healthy.
Write tip as one short, safe, actionable English care suggestion for a child.
Never recommend chemicals, sharp tools, tasting plants, or unsafe tasks without an adult.
Return only the requested JSON fields."""

    try:
        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[
                types.Part.from_bytes(data=optimized_image, mime_type="image/jpeg"),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ScanResult,
                temperature=0.2,
            ),
        )
        if not response.text:
            raise GeminiRequestError("Gemini couldn't read enough detail in that photo. Please try another image.")
        return _validated_result(response.text)
    except PlantScanError:
        raise
    except Exception as exc:
        raise GeminiRequestError("We couldn't reach Gemini right now. Check your connection and try the scan again.") from exc
