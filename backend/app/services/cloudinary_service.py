"""Signed direct uploads; secrets never leave the API."""
import asyncio
import time
import uuid

import cloudinary
import cloudinary.api
import cloudinary.utils
from fastapi import HTTPException
from app.config import settings

FORMATS = {"image": {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"},
           "video": {"video/mp4": "mp4", "video/webm": "webm", "video/quicktime": "mov"}}
LIMITS = {"image": 5 * 1024**2, "video": 50 * 1024**2}

def configure():
    if not all((settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET)):
        raise HTTPException(503, "Media storage is not configured.")
    cloudinary.config(cloud_name=settings.CLOUDINARY_CLOUD_NAME, api_key=settings.CLOUDINARY_API_KEY,
                      api_secret=settings.CLOUDINARY_API_SECRET, secure=True)

def sign_upload(user_id, payload):
    configure()
    kind = payload.media_type
    if payload.content_type not in FORMATS[kind] or payload.file_size_bytes > LIMITS[kind]:
        raise HTTPException(422, "Unsupported media type or size.")
    public_id = f"{settings.CLOUDINARY_FOLDER}/{user_id}/{kind}/{uuid.uuid4().hex}"
    params = {"timestamp": int(time.time()), "public_id": public_id, "overwrite": "false",
              "allowed_formats": ",".join(FORMATS[kind].values())}
    signature = cloudinary.utils.api_sign_request(params, settings.CLOUDINARY_API_SECRET)
    return {"upload_url": f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/{kind}/upload",
            "fields": {**params, "api_key": settings.CLOUDINARY_API_KEY, "signature": signature},
            "public_id": public_id, "resource_type": kind}

async def verify_upload(user_id, public_id, kind):
    configure()
    prefix = f"{settings.CLOUDINARY_FOLDER}/{user_id}/{kind}/"
    if kind not in FORMATS or not public_id.startswith(prefix):
        raise HTTPException(403, "Media does not belong to this account.")
    try:
        asset = await asyncio.to_thread(cloudinary.api.resource, public_id, resource_type=kind, type="upload")
    except cloudinary.exceptions.NotFound:
        raise HTTPException(404, "Uploaded asset not found.")
    if asset.get("bytes", 0) > LIMITS[kind] or asset.get("format") not in FORMATS[kind].values():
        raise HTTPException(422, "Uploaded asset exceeds media restrictions.")
    return {key: asset[key] for key in ("public_id", "secure_url", "resource_type", "format", "bytes")}
