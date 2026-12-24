import uuid
from django.db import models


class BannerSlide(models.Model):
    """
    Homepage banner slide model (docs/admin-plan.md §3.2).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=30, verbose_name="大標題")
    caption = models.CharField(max_length=60, blank=True, default="", verbose_name="小字說明")
    image_id = models.CharField(max_length=128, verbose_name="Cloudflare Image ID")
    image_alt = models.CharField(max_length=100, verbose_name="圖片替代文字")
    sort_order = models.PositiveIntegerField(default=0, db_index=True, verbose_name="排序順序")
    is_active = models.BooleanField(default=False, db_index=True, verbose_name="是否啟用")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "banner_slides"
        ordering = ["sort_order", "created_at"]
        verbose_name = "首頁輪播圖"
        verbose_name_plural = "首頁輪播圖列表"

    def __str__(self):
        return f"{self.title} (active={self.is_active}, order={self.sort_order})"


class HeroSettings(models.Model):
    """
    Homepage hero visual copy settings (brand name, subtitle).
    Singleton pattern model (id=1).
    """
    brand_name = models.TextField(
        default="創造美學\nCreate Studio",
        verbose_name="品牌名稱",
        help_text="首頁第一屏大標題，支援換行",
    )
    subtitle = models.TextField(
        default="在日常的流動裡，為自己留一段安靜的時光。我們以細緻的手法與專注的陪伴，讓每一次的停留，都成為照顧自己的溫柔起點。",
        blank=True,
        verbose_name="附言",
        help_text="品牌核心理念或簡介",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hero_settings"
        verbose_name = "首頁主視覺文案"
        verbose_name_plural = "首頁主視覺文案"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(
            id=1,
            defaults={
                "brand_name": "創造美學\nCreate Studio",
                "subtitle": "在日常的流動裡，為自己留一段安靜的時光。我們以細緻的手法與專注的陪伴，讓每一次的停留，都成為照顧自己的溫柔起點。",
            },
        )
        return obj

    def __str__(self):
        return f"HeroSettings (updated={self.updated_at})"

