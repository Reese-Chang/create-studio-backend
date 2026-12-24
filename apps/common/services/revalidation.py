import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def send_revalidation_request(tags: list[str]) -> bool:
    """
    Sends an HTTP POST request to Next.js /api/revalidate.
    Retries once on network failure or non-200 response.
    Never raises an exception (MUST NOT break database transaction).
    """
    revalidate_url = getattr(settings, "NEXT_REVALIDATE_URL", "")
    secret = getattr(settings, "REVALIDATE_SECRET", "")

    if not revalidate_url:
        logger.info("NEXT_REVALIDATE_URL not configured. Skipping cache revalidation for tags: %s", tags)
        return True

    payload = {"tags": tags}
    headers = {
        "Content-Type": "application/json",
        "X-Revalidate-Secret": secret,
        "Authorization": f"Bearer {secret}",
    }

    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.post(
                revalidate_url,
                json=payload,
                headers=headers,
                timeout=5.0,
            )
            if response.status_code == 200:
                logger.info("Successfully revalidated cache tags: %s (attempt %d)", tags, attempt)
                return True
            else:
                logger.warning(
                    "Revalidation attempt %d failed with status %d: %s",
                    attempt,
                    response.status_code,
                    response.text[:200],
                )
        except requests.RequestException as exc:
            logger.warning("Revalidation attempt %d encountered network error: %s", attempt, str(exc))

    logger.error("All %d attempts to revalidate cache tags %s failed.", max_attempts, tags)
    return False
