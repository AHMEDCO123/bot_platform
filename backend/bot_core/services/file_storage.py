"""Portable storage for uploaded knowledge documents.

Local filesystem storage remains the default for Docker/self-hosted deployments.
S3-compatible object storage can be enabled for Railway, AWS, or other platforms
where web and Celery processes do not share a persistent filesystem.
"""

import os
import uuid
from pathlib import Path
from urllib.parse import urlparse

import boto3
from django.conf import settings


def _s3_client():
    options = {
        "service_name": "s3",
        "region_name": settings.OBJECT_STORAGE_REGION or None,
        "aws_access_key_id": settings.OBJECT_STORAGE_ACCESS_KEY_ID or None,
        "aws_secret_access_key": settings.OBJECT_STORAGE_SECRET_ACCESS_KEY or None,
    }
    if settings.OBJECT_STORAGE_ENDPOINT_URL:
        options["endpoint_url"] = settings.OBJECT_STORAGE_ENDPOINT_URL
    return boto3.client(**options)


def save_knowledge_upload(uploaded_file, tenant_id: str, safe_name: str) -> str:
    """Persist an uploaded file and return its durable URI/path for the database."""
    bucket = settings.OBJECT_STORAGE_BUCKET
    object_key = f"knowledge/{tenant_id}/{uuid.uuid4()}_{safe_name}"

    if bucket:
        uploaded_file.seek(0)
        _s3_client().upload_fileobj(uploaded_file, bucket, object_key)
        return f"s3://{bucket}/{object_key}"

    tenant_dir = Path(settings.UPLOAD_DIR) / str(tenant_id)
    tenant_dir.mkdir(parents=True, exist_ok=True)
    local_path = tenant_dir / f"{uuid.uuid4()}_{safe_name}"
    uploaded_file.seek(0)
    with local_path.open("wb") as output:
        for chunk in uploaded_file.chunks():
            output.write(chunk)
    return str(local_path)


def localize_storage_uri(source_uri: str):
    """Return a local path and cleanup callback for a local path or s3:// URI."""
    parsed = urlparse(source_uri)
    if parsed.scheme != "s3":
        return source_uri, lambda: None

    import tempfile

    bucket = parsed.netloc
    key = parsed.path.lstrip("/")
    suffix = Path(key).suffix or ".pdf"
    handle = tempfile.NamedTemporaryFile(prefix="bot-platform-", suffix=suffix, delete=False)
    handle.close()
    try:
        _s3_client().download_file(bucket, key, handle.name)
    except Exception:
        Path(handle.name).unlink(missing_ok=True)
        raise

    def cleanup():
        Path(handle.name).unlink(missing_ok=True)

    return handle.name, cleanup
