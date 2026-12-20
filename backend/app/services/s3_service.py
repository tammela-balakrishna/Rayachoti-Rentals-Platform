"""AWS S3 pre-signed URL generator and local development upload storage."""

import asyncio
import mimetypes
from pathlib import Path
import uuid

from fastapi import HTTPException, status

from app.config import settings
from app.constants import (
    ALLOWED_IMAGE_MIME_TYPES,
    ALLOWED_VIDEO_MIME_TYPES,
    MAX_IMAGE_SIZE_BYTES,
    MAX_VIDEO_SIZE_BYTES,
)
from app.schemas.media import PresignedUrlRequest, PresignedUrlResponse

LOCAL_UPLOAD_ROOT = Path(__file__).resolve().parent.parent.parent / "uploads"

MIME_EXTENSIONS: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
}


def validate_media_constraints(
    media_type: str, content_type: str, file_size_bytes: int
) -> str:
    """Validate media type, MIME allowlist, and maximum file size, returning extension."""
    normalized_type = content_type.lower().strip()
    if media_type == "image":
        if normalized_type not in ALLOWED_IMAGE_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image format. Allowed: JPEG, PNG, WebP.",
            )
        if file_size_bytes <= 0 or file_size_bytes > MAX_IMAGE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image must be between 1 byte and 5 MB.",
            )
    elif media_type == "video":
        if normalized_type not in ALLOWED_VIDEO_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported video format. Allowed: MP4, WebM, MOV.",
            )
        if file_size_bytes <= 0 or file_size_bytes > MAX_VIDEO_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Walkthrough video must be between 1 byte and 50 MB.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported media_type. Must be 'image' or 'video'.",
        )

    return MIME_EXTENSIONS.get(
        normalized_type, mimetypes.guess_extension(normalized_type) or ""
    )


async def generate_presigned_upload_url(
    user_id: uuid.UUID, payload: PresignedUrlRequest
) -> PresignedUrlResponse:
    """Generate an S3 pre-signed PUT URL scoped to the requesting user."""
    extension = validate_media_constraints(
        payload.media_type, payload.content_type, payload.file_size_bytes
    )
    folder = "images" if payload.media_type == "image" else "videos"
    object_key = f"properties/{user_id}/{folder}/{uuid.uuid4().hex}{extension}"
    content_type = payload.content_type.lower().strip()

    def _sign_url() -> str:
        # The live platform uses Cloudinary. Only load the legacy AWS SDK when
        # an S3 presign request actually needs it, and keep the work off the event loop.
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

        client_kwargs: dict = {"region_name": settings.AWS_REGION}
        if settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
            client_kwargs["aws_access_key_id"] = settings.AWS_ACCESS_KEY_ID
            client_kwargs["aws_secret_access_key"] = settings.AWS_SECRET_ACCESS_KEY
        try:
            s3_client = boto3.client("s3", **client_kwargs)
            return s3_client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": settings.S3_BUCKET_NAME,
                    "Key": object_key,
                    "ContentType": content_type,
                    "ContentLength": payload.file_size_bytes,
                },
                ExpiresIn=settings.PRESIGNED_URL_EXPIRY_SECONDS,
            )
        except (NoCredentialsError, ClientError, BotoCoreError) as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AWS S3 credentials are not configured or unavailable.",
            ) from exc

    upload_url = await asyncio.to_thread(_sign_url)

    public_url = f"{settings.s3_public_base_url}/{object_key}"
    return PresignedUrlResponse(
        upload_url=upload_url,
        object_key=object_key,
        public_url=public_url,
        expires_in=settings.PRESIGNED_URL_EXPIRY_SECONDS,
        required_headers={
            "Content-Type": content_type,
            "Content-Length": str(payload.file_size_bytes),
        },
    )


async def save_local_media_file(
    user_id: uuid.UUID,
    media_type: str,
    content_type: str,
    raw_bytes: bytes,
    public_base_url: str,
) -> dict[str, str]:
    """Save uploaded media to local disk in development when S3 keys are absent."""
    if settings.ENVIRONMENT != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local media uploads are disabled outside development.",
        )

    extension = validate_media_constraints(media_type, content_type, len(raw_bytes))
    folder = "images" if media_type == "image" else "videos"
    object_key = f"properties/{user_id}/{folder}/{uuid.uuid4().hex}{extension}"
    target_path = LOCAL_UPLOAD_ROOT / object_key

    def _write_bytes() -> None:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(raw_bytes)

    await asyncio.to_thread(_write_bytes)

    base = public_base_url.rstrip("/")
    return {
        "object_key": object_key,
        "public_url": f"{base}/uploads/{object_key}",
    }
