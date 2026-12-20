"""Legacy S3 compatibility without loading its SDK on ordinary Lambda requests."""
import subprocess
import sys
import uuid
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from app.schemas.media import PresignedUrlRequest
from app.services.s3_service import generate_presigned_upload_url


def test_lambda_import_does_not_load_legacy_aws_sdk():
    result = subprocess.run(
        [sys.executable, "-c", "import sys; import app.lambda_handler; assert 'boto3' not in sys.modules"],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.asyncio
async def test_legacy_presign_contract_and_failures(monkeypatch):
    import boto3
    from botocore.exceptions import NoCredentialsError
    client = Mock()
    client.generate_presigned_url.return_value = "https://example.test/signed"
    monkeypatch.setattr(boto3, "client", Mock(return_value=client))
    owner = uuid.uuid4()
    payload = PresignedUrlRequest(media_type="image", content_type="image/jpeg", file_size_bytes=100)
    result = await generate_presigned_upload_url(owner, payload)
    assert result.upload_url == "https://example.test/signed"
    assert result.object_key.startswith(f"properties/{owner}/images/")
    assert client.generate_presigned_url.call_args.kwargs["Params"]["ContentLength"] == 100
    client.generate_presigned_url.side_effect = NoCredentialsError()
    with pytest.raises(HTTPException) as exc:
        await generate_presigned_upload_url(owner, payload)
    assert exc.value.status_code == 503
