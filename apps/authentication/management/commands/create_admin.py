import getpass
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class Command(BaseCommand):
    help = "Interactively creates a new admin user without passing plaintext passwords in CLI arguments."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("=== 建立 Create Studio 後台管理員 ==="))

        username = input("請輸入管理員帳號 (Username): ").strip()
        if not username:
            raise CommandError("帳號不得為空。")

        if User.objects.filter(username=username).exists():
            raise CommandError(f"帳號 '{username}' 已存在。如需重設密碼請使用 reset_admin_password。")

        email = input("請輸入電子信箱 (Email, 選填): ").strip()

        # Prompt password securely
        while True:
            password = getpass.getpass("請輸入密碼: ")
            if not password:
                self.stderr.write("密碼不得為空。")
                continue

            password_confirm = getpass.getpass("請再次輸入密碼以確認: ")
            if password != password_confirm:
                self.stderr.write("兩次輸入的密碼不一致，請重新輸入。")
                continue

            try:
                validate_password(password)
                break
            except ValidationError as err:
                for msg in err.messages:
                    self.stderr.write(f"密碼強度不足: {msg}")

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            is_staff=True,
            is_superuser=True,
        )

        self.stdout.write(self.style.SUCCESS(f"成功建立管理員帳號: {user.username}"))
