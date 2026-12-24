import getpass
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone
from apps.authentication.models import AdminSession

User = get_user_model()


class Command(BaseCommand):
    help = "Interactively resets an admin user's password and revokes all active sessions."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("=== 重設 Create Studio 後台管理員密碼 ==="))

        username = input("請輸入欲重設之管理員帳號 (Username): ").strip()
        if not username:
            raise CommandError("帳號不得為空。")

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f"找不到帳號 '{username}'。")

        while True:
            password = getpass.getpass("請輸入新密碼: ")
            if not password:
                self.stderr.write("密碼不得為空。")
                continue

            password_confirm = getpass.getpass("請再次輸入新密碼以確認: ")
            if password != password_confirm:
                self.stderr.write("兩次輸入的密碼不一致，請重新輸入。")
                continue

            try:
                validate_password(password)
                break
            except ValidationError as err:
                for msg in err.messages:
                    self.stderr.write(f"密碼強度不足: {msg}")

        user.set_password(password)
        user.save()

        # Revoke all existing sessions for this user for security
        revoked_count = AdminSession.objects.filter(
            user=user,
            revoked_at__isnull=True,
        ).update(revoked_at=timezone.now())

        self.stdout.write(
            self.style.SUCCESS(
                f"成功更新管理員 '{user.username}' 之密碼，並已撤銷 {revoked_count} 個現有登入 Session。"
            )
        )
