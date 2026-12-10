"""Pydantic schemas for AWS S3 pre-signed media uploads."""

from typing import Literal

from pydantic import BaseModel, Field


class PresignedUrlRequest(BaseModel):
    """Request parameters to generate an S3 PUT pre-signed URL."""

    media_type: Literal["image", "video"]
    content_type: str = Field(min_length=5, max_length=100)
    file_size_bytes: int = Field(gt=0)


class PresignedUrlResponse(BaseModel):
    """Returned S3 pre-signed upload instructions and final CDN/S3 URL."""

    upload_url: str
    object_key: str
    public_url: str
    expires_in: int
    required_headers: dict[str, str]
