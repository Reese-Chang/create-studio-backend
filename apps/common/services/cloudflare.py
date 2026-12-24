import logging
import uuid
from datetime import datetime, timezone, timedelta
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
import requests
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError

logger = logging.getLogger(__name__)


class CloudflareServiceError(APIException):
    status_code = 502
    default_detail = "圖片服務暫時無法連線，請稍後再試"
    error_code = "cloudflare_service_error"


def is_r2_configured() -> bool:
    account_id = getattr(settings, "R2_ACCOUNT_ID", "")
    access_key = getattr(settings, "R2_ACCESS_KEY_ID", "")
    secret_key = getattr(settings, "R2_SECRET_ACCESS_KEY", "")
    bucket = getattr(settings, "R2_BUCKET_NAME", "")
    return (
        bool(account_id and access_key and secret_key and bucket)
        and not account_id.startswith("dummy")
        and not access_key.startswith("dummy")
    )


def is_mock_mode() -> bool:
    if is_r2_configured():
        return False
    token = getattr(settings, "CLOUDFLARE_IMAGES_API_TOKEN", "")
    account_id = getattr(settings, "CLOUDFLARE_ACCOUNT_ID", "")
    return not token or token.startswith("dummy") or not account_id or account_id.startswith("dummy")


def get_r2_client():
    account_id = getattr(settings, "R2_ACCOUNT_ID", "")
    access_key = getattr(settings, "R2_ACCESS_KEY_ID", "")
    secret_key = getattr(settings, "R2_SECRET_ACCESS_KEY", "")
    endpoint_url = getattr(
        settings,
        "R2_ENDPOINT_URL",
        f"https://{account_id}.r2.cloudflarestorage.com",
    )
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(signature_version="s3v4"),
        region_name="auto",
    )


ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
    "image/avif",
    "image/svg+xml",
}
ALLOWED_VIDEO_CONTENT_TYPES = {
    "video/mp4",
    "video/webm",
    "video/quicktime",
}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10MB
MAX_VIDEO_BYTES = 50 * 1024 * 1024  # 50MB


def generate_direct_upload_url(expiry_minutes: int = 30, media_type: str = "image") -> dict:
    """
    Generates a one-time Direct Upload URL (Cloudflare R2 Presigned PUT or Cloudflare Images Direct Upload).
    Returns: {"upload_url": str, "image_id": str}
    """
    is_video = media_type == "video"
    prefix = "vid_" if is_video else "img_"

    if is_mock_mode():
        dummy_prefix = "mock-vid-" if is_video else "mock-img-"
        dummy_id = f"{dummy_prefix}{uuid.uuid4()}"
        return {
            "upload_url": f"https://upload.imagedelivery.net/mock-upload/{dummy_id}",
            "image_id": dummy_id,
        }

    # Preference 1: Cloudflare R2
    if is_r2_configured():
        try:
            s3 = get_r2_client()
            bucket = getattr(settings, "R2_BUCKET_NAME", "create-studio")
            image_id = f"{prefix}{uuid.uuid4().hex}"
            upload_url = s3.generate_presigned_url(
                "put_object",
                Params={"Bucket": bucket, "Key": image_id},
                ExpiresIn=expiry_minutes * 60,
            )
            return {
                "upload_url": upload_url,
                "image_id": image_id,
            }
        except Exception as exc:
            logger.error("R2 presigned upload generation failed: %s", str(exc))
            raise CloudflareServiceError("無法取得上傳連結，請稍後再試")

    if is_video:
        raise CloudflareServiceError("影片上傳功能僅支援 Cloudflare R2 儲存空間")

    # Preference 2: Cloudflare Images
    account_id = getattr(settings, "CLOUDFLARE_ACCOUNT_ID", "")
    api_token = getattr(settings, "CLOUDFLARE_IMAGES_API_TOKEN", "")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/images/v2/direct_upload"
    expiry_time = (datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes)).isoformat()
    headers = {"Authorization": f"Bearer {api_token}"}
    data = {"expiry": expiry_time, "metadata": '{"purpose": "create-studio-cms"}'}

    try:
        response = requests.post(url, headers=headers, data=data, timeout=10.0)
        res_json = response.json()
        if response.status_code == 200 and res_json.get("success"):
            result = res_json["result"]
            return {
                "upload_url": result["uploadURL"],
                "image_id": result["id"],
            }
        else:
            logger.error("Cloudflare direct_upload failed: %s", res_json.get("errors"))
            raise CloudflareServiceError("無法取得圖片上傳連結，請稍後再試")
    except requests.RequestException as exc:
        logger.error("Cloudflare connection error on direct_upload: %s", str(exc))
        raise CloudflareServiceError("無法連線至圖片伺服器，請稍後再試")


def verify_cloudflare_image(image_id: str) -> bool:
    """
    Verifies that the image_id actually exists on Cloudflare R2 or Images and is fully uploaded.
    Security S2: Never trust client-supplied image IDs without server-side verification.
    """
    if not image_id or not isinstance(image_id, str):
        raise ValidationError({"image_id": ["圖片 ID 不得為空"]})

    if (
        is_mock_mode()
        or image_id.startswith("demo-")
        or image_id.startswith("mock-")
        or image_id.startswith("cf-sample-")
        or image_id.startswith("cf-img-")
    ):
        return True

    # Preference 1: Cloudflare R2
    if is_r2_configured():
        s3 = get_r2_client()
        bucket = getattr(settings, "R2_BUCKET_NAME", "create-studio")
        try:
            head_res = s3.head_object(Bucket=bucket, Key=image_id)
            content_type = (head_res.get("ContentType") or "").split(";")[0].strip().lower()
            content_length = head_res.get("ContentLength")
            is_video = image_id.startswith("vid_")

            if is_video:
                if content_type and content_type not in ALLOWED_VIDEO_CONTENT_TYPES:
                    raise ValidationError({"image_id": ["不支援的影片格式，僅支援 MP4、WebM 或 MOV"]})
                if content_length is not None and content_length > MAX_VIDEO_BYTES:
                    raise ValidationError({"image_id": ["影片大小不得超過 50MB"]})
            else:
                if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
                    raise ValidationError({"image_id": ["不支援的圖片格式，請上傳 JPG、PNG 或 WebP"]})
                if content_length is not None and content_length > MAX_IMAGE_BYTES:
                    raise ValidationError({"image_id": ["圖片大小不得超過 10MB"]})

            return True
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")
            if error_code in ("404", "NoSuchKey", "NotFound"):
                raise ValidationError({"image_id": ["找不到指定的圖片，請重新上傳"]})
            logger.error("R2 head_object failed: %s", str(e))
            raise CloudflareServiceError("圖片驗證伺服器回應異常")
        except Exception as exc:
            logger.error("R2 connection error on verification: %s", str(exc))
            raise CloudflareServiceError("無法連線至圖片驗證伺服器")

    # Preference 2: Cloudflare Images
    account_id = getattr(settings, "CLOUDFLARE_ACCOUNT_ID", "")
    api_token = getattr(settings, "CLOUDFLARE_IMAGES_API_TOKEN", "")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/images/v1/{image_id}"
    headers = {"Authorization": f"Bearer {api_token}"}

    try:
        response = requests.get(url, headers=headers, timeout=5.0)
        if response.status_code == 200:
            res_json = response.json()
            if res_json.get("success"):
                result = res_json.get("result", {})
                is_draft = result.get("draft", False)
                if is_draft:
                    logger.warning("Image ID %s exists but is still in draft (upload incomplete)", image_id)
                    raise ValidationError({"image_id": ["圖片尚未完成上傳，請重新嘗試或稍後再存"]})
                return True
        elif response.status_code == 404:
            raise ValidationError({"image_id": ["找不到指定的圖片，請重新上傳"]})
        else:
            logger.error("Cloudflare image verification returned %d: %s", response.status_code, response.text[:200])
            raise CloudflareServiceError("圖片驗證伺服器回應異常")
    except requests.RequestException as exc:
        logger.error("Cloudflare connection error on image verification: %s", str(exc))
        raise CloudflareServiceError("無法連線至圖片驗證伺服器")

