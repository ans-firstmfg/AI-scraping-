"""Vehicle photo analysis with Cloudflare Workers AI."""

from __future__ import annotations

import base64
import json
import logging
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageOps
from services.body_inspection import CONDITIONS, PARTS, photo_inspection
from services.llm_router import VISION_MODEL, complete

_log = logging.getLogger(__name__)


def encode_image_to_base64(image: Image.Image, max_size: Tuple[int, int] = (1024, 1024), quality: int = 85) -> str:
    """Encode PIL Image to base64 JPEG with optional resizing for efficiency."""
    image = ImageOps.exif_transpose(image)
    # Resize if too large (maintaining aspect ratio)
    if image.size[0] > max_size[0] or image.size[1] > max_size[1]:
        image.thumbnail(max_size, Image.Resampling.LANCZOS)

    # Convert to RGB if necessary (jpeg doesn't support transparency)
    if image.mode in ("RGBA", "LA", "P"):
        rgb_image = Image.new("RGB", image.size, (255, 255, 255))
        rgb_image.paste(image, mask=image.split()[-1] if image.mode == "RGBA" else None)
        image = rgb_image

    # Encode to JPEG
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True)
    img_bytes = buffer.getvalue()

    return base64.b64encode(img_bytes).decode("utf-8")


async def analyze_car_photos(
    images: List[Image.Image],
    user_hint: Optional[str] = None,
    max_images: int = 4
) -> Dict[str, Any]:
    """
    Analyze car photos to extract vehicle metadata using Workers AI.

    Args:
        images: List of PIL Images of the car
        user_hint: Optional user-provided hint (e.g., "Honda City 2018 Gujranwala")
        max_images: Maximum number of images to process (for cost/performance)

    Returns:
        Dictionary containing extracted car metadata with confidence scores
    """
    if not images:
        raise ValueError("No images provided for analysis")

    # Limit number of images for efficiency
    images_to_process = images[:max_images]

    # Prepare images as base64
    image_contents = []
    for img in images_to_process:
        try:
            base64_image = encode_image_to_base64(img)
            image_contents.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
            })
        except Exception as e:
            raise ValueError("Unable to process a photo.") from e
            continue

    if not image_contents:
        raise ValueError("No valid images could be processed")

    # Build the prompt for car analysis
    prompt_text = (
        "You are an expert vehicle analyst specializing in Pakistani car market. "
        "Analyze these car photos and extract detailed vehicle information. "
        "Respond with VALID JSON only, no markdown formatting, no explanations. "
        "If uncertain about any field, provide null and indicate low confidence. "
        "Consider common Pakistani vehicle models and market conditions.\n\n"
        "Extract the following information:\n"
        "- make: Vehicle manufacturer (e.g., Toyota, Honda, Suzuki)\n"
        "- model: Specific model name (e.g., Corolla, Civic, Alto)\n"
        "- variant: Trim level or variant (e.g., GLI, VTi, LXI)\n"
        "- model_year: Year of manufacture (YYYY format)\n"
        "- body_type: Sedan, hatchback, SUV, coupe, etc.\n"
        "- color_exterior: Exterior color\n"
        "- transmission_guess: Automatic or Manual (based on visual cues)\n"
        "- fuel_guess: Petrol, Diesel, Hybrid, Electric, CNG\n"
        "- mileage_km: Odometer reading in kilometers, null unless visible or provided\n"
        "- condition_summary: Brief condition assessment (excellent, good, fair, poor)\n"
        "- confidence: Object with confidence scores (0-1) for each field\n"
        "- missing_info: List of fields that couldn't be determined\n"
        "- suggested_title: Optimized title for listing\n"
        "- suggested_description: Compelling description for listing\n"
    )

    prompt_text += (
        "\nInclude body_parts as an object with one entry for each key below. "
        "Use vehicle left and right as seen from the driver facing forward. "
        'Each entry must be {"condition": "dent", "photo": 2, "note": "Small dent near handle"}. '
        "Photo is the 1-based index of the clearest supporting image. Use only observable evidence, "
        "never infer damage or repairs from a hint. Use not_visible with null photo and empty note "
        "for hidden parts or uncertain orientation. Use unclear for a partial or blurry view. "
        "Use clear only for a sufficiently visible part with no visible damage. "
        "Leave not_applicable for manual review. "
        "Give the most significant issue and a short localized note for damage. "
        f"Allowed conditions: {', '.join(CONDITIONS)}. Parts: {json.dumps(PARTS)}. "
        "Include inspection_comments summarizing visible issues and missing angles in one sentence."
    )

    if user_hint:
        prompt_text += f"\nUser hint: {user_hint}. Use this to improve accuracy where possible."

    # Build messages for vision model
    messages = [
        {
            "role": "system",
            "content": prompt_text
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "Analyze these car photos and return the requested metadata as JSON."
                }
            ] + image_contents
        }
    ]

    content = await complete(messages, model=VISION_MODEL, temperature=0.1, max_tokens=4096)
    try:
        if content.startswith("```"):
            content = content.partition("\n")[2].rsplit("```", 1)[0].strip()
        result = json.loads(content)
        if not isinstance(result, dict):
            raise ValueError("Expected a vehicle object")
        parts = result.pop("body_parts", None)
        comments = result.pop("inspection_comments", "")
        normalized = _normalize_vision_result(result)
        inspection = photo_inspection(parts, len(image_contents))
        if isinstance(comments, str) and any(part["photo"] for part in inspection["parts"].values()):
            inspection["comments"] = comments.strip()[:1500]
        normalized["inspection"] = inspection
        return normalized
    except ValueError as exc:
        raise RuntimeError("Cloudflare returned invalid vehicle details.") from exc


def _normalize_vision_result(result: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize and validate the vision model result."""
    # Define expected fields with defaults
    expected_fields = {
        "make": None,
        "model": None,
        "variant": None,
        "model_year": None,
        "body_type": None,
        "color_exterior": None,
        "transmission_guess": None,
        "fuel_guess": None,
        "mileage_km": None,
        "condition_summary": None,
        "confidence": {},
        "missing_info": [],
        "suggested_title": "",
        "suggested_description": ""
    }

    # Start with expected fields
    normalized = expected_fields.copy()

    # Update with provided values, ensuring correct types
    for key, value in result.items():
        if key in normalized:
            normalized[key] = value
        else:
            # Store unexpected fields in missing_info for transparency
            if isinstance(normalized["missing_info"], list):
                normalized["missing_info"].append(f"unexpected_field:{key}")

    # Ensure confidence is a dict
    if not isinstance(normalized["confidence"], dict):
        normalized["confidence"] = {}

    # Ensure missing_info is a list
    if not isinstance(normalized["missing_info"], list):
        normalized["missing_info"] = [str(normalized["missing_info"])] if normalized["missing_info"] else []

    # Ensure string fields are strings
    string_fields = ["make", "model", "variant", "body_type", "color_exterior",
                     "transmission_guess", "fuel_guess", "condition_summary",
                     "suggested_title", "suggested_description"]
    for field in string_fields:
        if normalized[field] is not None and not isinstance(normalized[field], str):
            normalized[field] = str(normalized[field])

    # Ensure model_year is integer or null
    if normalized["model_year"] is not None:
        try:
            normalized["model_year"] = int(normalized["model_year"])
        except (ValueError, TypeError):
            normalized["model_year"] = None
            if isinstance(normalized["confidence"], dict):
                normalized["confidence"]["model_year"] = 0.0

    # Ensure mileage_km is integer or null
    if normalized["mileage_km"] is not None:
        try:
            normalized["mileage_km"] = int(normalized["mileage_km"])
        except (ValueError, TypeError):
            normalized["mileage_km"] = None
            if isinstance(normalized["confidence"], dict):
                normalized["confidence"]["mileage_km"] = 0.0

    return normalized


# Convenience function for single image analysis
async def analyze_single_car_image(
    image: Image.Image,
    user_hint: Optional[str] = None
) -> Dict[str, Any]:
    """Analyze a single car image."""
    return await analyze_car_photos([image], user_hint=user_hint, max_images=1)