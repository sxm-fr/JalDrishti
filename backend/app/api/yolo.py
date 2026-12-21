"""
API routes for JalDrishti YOLOv11 Computer Vision Inspection, Inference & Resource Control.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List, Optional
import anyio
from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..core.supabase import verify_bearer_token
from ..services.yolo_service import (
    MAX_IMAGE_BYTES,
    YOLOConfigurationError,
    YOLOInferenceError,
    YOLOWeightsNotFoundError,
    yolo_manager,
)
from ..services.satellite_providers import SatelliteProviderError

router = APIRouter(prefix="/api/yolo", tags=["YOLOv11 Computer Vision"])

_MAX_CONCURRENT_INFERENCE = max(1, int(os.getenv("MAX_CONCURRENT_INFERENCE", "2")))
_inference_semaphore: Optional[asyncio.Semaphore] = None


def _get_inference_semaphore() -> asyncio.Semaphore:
    global _inference_semaphore
    if _inference_semaphore is None:
        _inference_semaphore = asyncio.Semaphore(_MAX_CONCURRENT_INFERENCE)
    return _inference_semaphore


def _require_optional_auth(authorization: Optional[str]) -> None:
    require_auth = os.getenv("SUPABASE_REQUIRE_AUTH", "false").lower() in ("1", "true", "yes")
    if authorization:
        info = verify_bearer_token(authorization)
        if not info["authenticated"]:
            raise HTTPException(
                status_code=401,
                detail=f"Unauthorized: {info.get('reason') or 'Invalid Bearer token.'}",
            )
        return
    if require_auth:
        raise HTTPException(
            status_code=401,
            detail="Authentication required: supply Authorization: Bearer <supabase_jwt>.",
        )


class YoloDetectRequest(BaseModel):
    imageBase64: Optional[str] = Field(None, description="Base64-encoded field image or GeoTIFF data URL")
    satelliteProvider: Optional[str] = Field(None, description="Optional satellite provider ID ('sentinel2', 'esri_wayback', 'copernicus_cdse')")
    lat: Optional[float] = Field(None, ge=-90.0, le=90.0)
    lng: Optional[float] = Field(None, ge=-180.0, le=180.0)
    bbox: Optional[List[float]] = Field(None, description="Optional WGS84 [west, south, east, north]")
    date: Optional[str] = Field(None, description="Optional satellite target date (YYYY-MM-DD)")
    gps: Optional[str] = Field(None, description="Field GPS string 'lat, lng'")
    confThreshold: Optional[float] = Field(None, ge=0.01, le=0.99, description="Confidence threshold (0.01-0.99)")
    iouThreshold: float = Field(0.45, ge=0.05, le=0.95, description="NMS IoU threshold")
    requestedClasses: Optional[List[str]] = Field(None, description="Optional target class filter keys")


def _handle_yolo_error(err: Exception):
    if isinstance(err, YOLOWeightsNotFoundError):
        status = yolo_manager.get_status()
        return JSONResponse(
            status_code=503,
            content={
                "status": "model_weights_missing",
                "detail": str(err),
                "modelLoaded": False,
                "weightsAvailable": False,
                "classCoverage": status["classCoverage"],
                "compute": status["compute"],
                "detections": [],
            },
        )
    if isinstance(err, YOLOConfigurationError):
        raise HTTPException(status_code=400, detail=str(err))
    if isinstance(err, SatelliteProviderError):
        raise HTTPException(status_code=502, detail=str(err))
    if isinstance(err, YOLOInferenceError):
        raise HTTPException(status_code=500, detail=str(err))
    raise HTTPException(status_code=500, detail=f"YOLOv11 detection error: {str(err)}")


@router.get(
    "/status",
    summary="Inspect YOLOv11 weights, architecture, compute device, and trained class mappings",
)
def get_yolo_status() -> Dict[str, Any]:
    """Return actual dataset/weight inspection status without fabricating unsupported classes."""
    return yolo_manager.get_status()


@router.post(
    "/detect",
    summary="Run YOLOv11 detection on an uploaded base64 image or satellite tile",
)
async def detect_with_yolo(req: YoloDetectRequest):
    """Run YOLOv11 inference with georeferencing, bounded concurrency, and confidence filtering."""
    try:
        async with _get_inference_semaphore():
            return await anyio.to_thread.run_sync(
                lambda: yolo_manager.run_detection(
                    image_base64=req.imageBase64,
                    satellite_provider=req.satelliteProvider,
                    lat=req.lat,
                    lng=req.lng,
                    bbox=req.bbox,
                    date=req.date,
                    gps=req.gps,
                    conf_threshold=req.confThreshold,
                    iou_threshold=req.iouThreshold,
                    requested_classes=req.requestedClasses,
                )
            )
    except Exception as exc:
        return _handle_yolo_error(exc)


@router.post(
    "/detect-file",
    summary="Run YOLOv11 detection on raw uploaded image/GeoTIFF binary bytes",
)
async def detect_raw_file_with_yolo(
    request: Request,
    gps: Optional[str] = Query(None),
    lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    lng: Optional[float] = Query(None, ge=-180.0, le=180.0),
    bbox: Optional[str] = Query(None),
    conf_threshold: Optional[float] = Query(None, ge=0.01, le=0.99),
    iou_threshold: float = Query(0.45, ge=0.05, le=0.95),
):
    """Accept raw JPEG/PNG/GeoTIFF binary payload and run YOLOv11 detection."""
    try:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_IMAGE_BYTES:
                    raise HTTPException(status_code=413, detail="Uploaded image exceeds 20 MB limit.")
            except ValueError:
                pass
        raw_bytes = await request.body()
        if len(raw_bytes) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded image exceeds 20 MB limit.")
        parsed_bbox = [float(v.strip()) for v in bbox.split(",") if v.strip()] if bbox else None
        async with _get_inference_semaphore():
            return await anyio.to_thread.run_sync(
                lambda: yolo_manager.run_detection(
                    image_bytes=raw_bytes,
                    lat=lat,
                    lng=lng,
                    bbox=parsed_bbox,
                    gps=gps,
                    conf_threshold=conf_threshold,
                    iou_threshold=iou_threshold,
                )
            )
    except HTTPException:
        raise
    except Exception as exc:
        return _handle_yolo_error(exc)


@router.get(
    "/detections",
    summary="List recorded YOLOv11 detections and dynamically aggregated category counts",
)
def get_yolo_detections(
    category: Optional[str] = Query(None, description="Optional category filter key (water_bodies, garbage_waste, encroachment, vegetation, drainage_systems)"),
) -> Dict[str, Any]:
    """Return actual inference runs and category summaries without hardcoded or fabricated counts."""
    return yolo_manager.get_detections_summary(category_filter=category)


@router.delete(
    "/detections",
    summary="Clear recorded YOLOv11 detection session history",
)
def clear_yolo_detections(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    _require_optional_auth(authorization)
    return yolo_manager.clear_detections()


@router.post(
    "/release",
    summary="Release loaded YOLOv11 model weights and accelerator memory",
)
def release_yolo_resources(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    _require_optional_auth(authorization)
    return yolo_manager.release()
