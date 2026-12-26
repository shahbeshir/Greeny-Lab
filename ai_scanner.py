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
    """Load the first non-empty key from the process, `.env`, or `.env.api`."""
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
        payload["health_status"] = "\u015e\u0259kild\u0259 bitkinin v\u0259ziyy\u0259tini yoxlamaq \u00fc\u00e7\u00fcn kifay\u0259t q\u0259d\u0259r detal g\u00f6r\u00fcnm\u00fcr."
    if not payload["tip"]:
        payload["tip"] = "Yarpaqlar\u0131 v\u0259 g\u00f6vd\u0259ni daha yax\u0131ndan, i\u015f\u0131ql\u0131 yerd\u0259 \u00e7\u0259k."
    return payload


def scan_image(image: bytes | str | Path, *, api_key: str | None = None) -> dict[str, Any]:
    """Recognize Aloe Vera, Tomato, or Rose and return the requested JSON fields.

    `image` may be Flet-uploaded bytes or a local path for desktop scripts.
    The API key is read only when a scan starts and is never persisted.
    """
    key = (api_key or load_gemini_api_key()).strip()
    if not key:
        raise MissingAPIKeyError(
            "Gemini foto tan\\u0131ma haz\\u0131r deyil. GEMINI_API_KEY \\u0259lav\\u0259 et v\\u0259 ya oflayn qulluq b\\u0259l\\u0259d\\u00e7isind\\u0259n istifad\\u0259 et.".encode("ascii").decode("unicode_escape")
        )
    if genai is None or types is None or BaseModel is None:
        raise ScannerUnavailableError("Gemini scanner packages are missing. Install requirements.txt and try again.")

    try:
        image_bytes = Path(image).read_bytes() if isinstance(image, (str, Path)) else image
    except OSError as exc:
        raise InvalidImageError("We couldn't open that photo. Please choose it again.") from exc
    if not isinstance(image_bytes, bytes):
        raise InvalidImageError("We couldn't read that photo. Please choose a JPG or PNG image.")
    optimized_image = prepare_image(image_bytes)

    prompt = """Bu \\u015f\\u0259kli diqq\\u0259tl\\u0259 analiz et. Greeny Lab yaln\\u0131z bu 3 bitkini tan\\u0131y\\u0131r:
- Aloe Vera (Aloye)
- Tomato (Pomidor)
- Rose (Q\\u0131z\\u0131lg\\u00fcl)

\\u015e\\u0259kild\\u0259 bu \\u00fc\\u00e7 bitkid\\u0259n biri ayd\\u0131n g\\u00f6r\\u00fcn\\u00fcrs\\u0259 is_valid=true et v\\u0259 name sah\\u0259sind\\u0259 uy\\u011fun ad\\u0131 yaz.
Ba\\u015fqa bitkidirs\\u0259, bitki yoxdursa v\\u0259 ya \\u015f\\u0259kil bulan\\u0131qd\\u0131rsa is_valid=false et v\\u0259 name sah\\u0259sin\\u0259 Nam\\u0259lum yaz.
confidence 0.0 il\\u0259 1.0 aras\\u0131nda olsun; d\\u0259qiq tan\\u0131mad\\u0131qda 0.65-d\\u0259n a\\u015fa\\u011f\\u0131 ver.
health_status sah\\u0259sind\\u0259 yaln\\u0131z g\\u00f6r\\u00fcn\\u0259n \\u0259lam\\u0259tl\\u0259ri q\\u0131sa v\\u0259 ehtiyatl\\u0131 \\u015f\\u0259kild\\u0259 Az\\u0259rbaycan dilind\\u0259 yaz; \\u015f\\u0259kil bitkinin tam sa\\u011flam oldu\\u011funu s\\u00fcb\\u00fct etmir.
tip sah\\u0259sind\\u0259 bir q\\u0131sa, t\\u0259hl\\u00fck\\u0259siz v\\u0259 u\\u015faqlar \\u00fc\\u00e7\\u00fcn uy\\u011fun qulluq t\\u00f6vsiy\\u0259si ver.
Kimy\\u0259vi madd\\u0259, iti al\\u0259t, bitkini dadmaq v\\u0259 ya b\\u00f6y\\u00fcks\\u00fcz t\\u0259hl\\u00fck\\u0259li i\\u015f g\\u00f6rm\\u0259yi t\\u00f6vsiy\\u0259 etm\\u0259.
Yaln\\u0131z t\\u0259l\\u0259b olunan JSON sah\\u0259l\\u0259rini qaytar.""".encode("ascii").decode("unicode_escape")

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
