"""Sell car functionality with photo analysis using vision models."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from PIL import Image

from routes.auth.deps import get_current_user
from services.llm_router import VISION_MODEL
from services.body_inspection import PARTS, CONDITIONS, photo_inspection
from services.image_service import ImageService
from services.vision_analysis import analyze_car_photos

_log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sell", tags=["sell"])

# Configuration
MAX_FILE_SIZE = int(os.environ.get("SELL_MAX_FILE_SIZE_MB", "10")) * 1024 * 1024  # 10 MB default
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGES_PER_UPLOAD = int(os.environ.get("SELL_MAX_IMAGES_PER_UPLOAD", "6"))

# Initialize image service
image_service = ImageService(
    upload_dir=str(Path(__file__).resolve().parents[1] / "static/uploads/cars"),
    max_size_mb=MAX_FILE_SIZE // (1024 * 1024),
)

@router.post("/analyze-photos", dependencies=[Depends(get_current_user)])
async def analyze_car_photos_endpoint(
    files: List[UploadFile] = File(...),
    user_hint: Optional[str] = Form(None),
    max_images: Optional[int] = Form(None),
    allow_manual: bool = Form(False)
):
    """
    Analyze uploaded car photos to extract vehicle metadata.

    Returns structured data about the car including make, model, year, etc.
    with confidence scores for each field.
    """
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files provided"
        )

    # Limit number of images
    max_allowed = min(max_images or MAX_IMAGES_PER_UPLOAD, MAX_IMAGES_PER_UPLOAD, 6)
    if len(files) > max_allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Too many images. Maximum {max_allowed} allowed per request"
        )

    pil_images = [image_service.process_image_for_analysis(upload) for upload in files]
    saved_images: List[Tuple[str, str]] = []

    try:
        errors = []
        try:
            result = await analyze_car_photos(images=pil_images, user_hint=user_hint, max_images=max_allowed)
        except RuntimeError:
            if not allow_manual:
                raise
            errors.append("Photo analysis unavailable. Review each part manually.")
            result = {"inspection": photo_inspection(None, 0)}
        for upload in files:
            saved_images.append(image_service.save_image(upload))

        # Add processing metadata including saved image info
        result["_processing_info"] = {
            "images_processed": 0 if errors else len(pil_images),
            "total_images_received": len(files),
            "errors": errors,
            "saved_images": saved_images,
            "model_used": None if errors else VISION_MODEL
        }

        return JSONResponse(content=result)

    except Exception as e:
        for filename, _ in saved_images:
            image_service.delete_image(filename)
        if isinstance(e, HTTPException):
            raise
        if isinstance(e, ValueError):
            raise HTTPException(400, detail=str(e)) from e
        if isinstance(e, RuntimeError):
            raise HTTPException(503, detail=str(e)) from e
        _log.exception("Photo analysis failed")
        raise HTTPException(500, detail="Photo analysis service temporarily unavailable") from e

@router.get("/config")
async def get_sell_config():
    """Get sell functionality configuration."""
    return {
        "vision_model": VISION_MODEL,
        "inspection": {"parts": PARTS, "conditions": CONDITIONS},
        "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024),
        "allowed_extensions": sorted(list(ALLOWED_EXTENSIONS)),
        "max_images_per_upload": min(MAX_IMAGES_PER_UPLOAD, 6),
        "supported_features": [
            "make_model_detection",
            "year_estimation",
            "color_identification",
            "transmission_guess",
            "fuel_type_guess",
            "condition_assessment",
            "body_part_inspection",
            "metadata_extraction"
        ]
    }
