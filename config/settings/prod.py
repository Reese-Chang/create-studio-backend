import os
from .base import *

# MUST M6: Production must force DEBUG=False and minimal error disclosure
DEBUG = False

raw_hosts = os.environ.get("ALLOWED_HOSTS", "")
ALLOWED_HOSTS = [h.strip() for h in raw_hosts.split(",") if h.strip()]

if not ALLOWED_HOSTS:
    raise ValueError("ALLOWED_HOSTS must be set and non-empty in production!")

if not SECRET_KEY or SECRET_KEY == "insecure-default-change-me":
    raise ValueError("DJANGO_SECRET_KEY must be properly configured in production!")

# HTTPS and Proxy configurations
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Security Headers (MUST M8)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Production strictly returns only JSON
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
    "rest_framework.renderers.JSONRenderer",
]
