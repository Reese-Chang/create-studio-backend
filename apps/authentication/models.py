import uuid
import hashlib
import secrets
from datetime import timedelta
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class AdminSession(models.Model):
    """
    Opaque Session model for single-admin authentication (ADR 0001).
    Stores only the SHA-256 hash of the session token.
    Plain token is returned only once at login to Next.js BFF.
    """
    IDLE_TIMEOUT = timedelta(hours=2)
    ABSOLUTE_LIFETIME = timedelta(days=7)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admin_sessions")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "admin_sessions"
        ordering = ["-created_at"]

    @classmethod
    def hash_token(cls, raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @classmethod
    def create_session(cls, user: User) -> tuple["AdminSession", str]:
        raw_token = secrets.token_urlsafe(32)
        token_hash = cls.hash_token(raw_token)
        now = timezone.now()
        expires_at = now + cls.ABSOLUTE_LIFETIME
        session = cls.objects.create(
            user=user,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        return session, raw_token

    def is_active(self) -> bool:
        if self.revoked_at is not None:
            return False
        now = timezone.now()
        if now >= self.expires_at:
            return False
        if now - self.last_used_at > self.IDLE_TIMEOUT:
            return False
        return True

    def revoke(self) -> None:
        if self.revoked_at is None:
            self.revoked_at = timezone.now()
            self.save(update_fields=["revoked_at"])
