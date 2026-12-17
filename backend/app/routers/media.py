"""Media upload routes generating AWS S3 pre-signed URLs and local dev uploads."""

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.models.user import User, UserRole
from app.schemas.media import PresignedUrlRequest, PresignedUrlResponse
from app.services import s3_service
from app.utils.deps import require_roles

router = APIRouter(prefix="/media", tags=["Media Uploads"])


@router.post(
    "/presigned-url",
    response_model=PresignedUrlResponse,
    summary="Generate an S3 pre-signed PUT URL for property photo or video upload",
)
async def create_presigned_url(
    payload: PresignedUrlRequest,
    current_user: User = Depends(
        require_roles(UserRole.LANDLORD, UserRole.FIELD_AGENT, UserRole.ADMIN)
    ),
) -> PresignedUrlResponse:
    return await s3_service.generate_presigned_upload_url(current_user.id, payload)


@router.post(
    "/upload-local",
    summary="Upload property photo or video to local dev storage when S3 is unconfigured",
)
async def upload_local_media(
    request: Request,
    media_type: Literal["image", "video"] = Form("image"),
    file: UploadFile = File(...),
    current_user: User = Depends(
        require_roles(UserRole.LANDLORD, UserRole.FIELD_AGENT, UserRole.ADMIN)
    ),
) -> dict[str, str]:
    raw_bytes = await file.read()
    content_type = file.content_type or (
        "image/jpeg" if media_type == "image" else "video/mp4"
    )
    base_url = str(request.base_url).rstrip("/")
    return await s3_service.save_local_media_file(
        user_id=current_user.id,
        media_type=media_type,
        content_type=content_type,
        raw_bytes=raw_bytes,
        public_base_url=base_url,
    )


from pydantic import BaseModel, Field
from app.services import cloudinary_service

class ConfirmUpload(BaseModel):
    public_id: str = Field(min_length=1, max_length=255)
    resource_type: Literal["image", "video"]

@router.post("/sign-upload")
async def sign_upload(payload: PresignedUrlRequest, current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.FIELD_AGENT, UserRole.ADMIN))):
    return cloudinary_service.sign_upload(current_user.id, payload)

@router.post("/confirm-upload")
async def confirm_upload(payload: ConfirmUpload, current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.FIELD_AGENT, UserRole.ADMIN))):
    return await cloudinary_service.verify_upload(current_user.id, payload.public_id, payload.resource_type)
