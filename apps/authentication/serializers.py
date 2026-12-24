from rest_framework import serializers
from django.contrib.auth.models import User


class LoginRequestSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, help_text="管理員帳號")
    password = serializers.CharField(write_only=True, help_text="管理員密碼")


class LoginResponseSerializer(serializers.Serializer):
    token = serializers.CharField(help_text="Opaque session token (returned only once to BFF)")
    expires_at = serializers.DateTimeField(help_text="Session absolute expiration time")


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "last_login"]
        read_only_fields = fields


class MessageResponseSerializer(serializers.Serializer):
    message = serializers.CharField(help_text="操作結果訊息")
