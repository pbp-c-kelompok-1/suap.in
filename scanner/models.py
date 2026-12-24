import base64
import uuid
from datetime import timedelta

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class FoodItem(models.Model):
    name = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=100)
    co2_per_serving_grams = models.FloatField()
    serving_size_description = models.CharField(max_length=100, default="1 porsi sedang")
    source = models.CharField(max_length=200, default="FAO / OurWorldInData")
    is_indonesian = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.co2_per_serving_grams}g CO2)"

    class Meta:
        ordering = ['category', 'name']


class FoodLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='food_logs')
    food_item = models.ForeignKey(FoodItem, on_delete=models.SET_NULL, null=True, blank=True)
    custom_name = models.CharField(max_length=200, blank=True)
    co2_grams = models.FloatField()
    photo = models.ImageField(upload_to='food_scans/', null=True, blank=True)
    ai_raw_response = models.TextField(blank=True)
    scanned_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.custom_name or self.food_item} - {self.scanned_at.date()}"

    class Meta:
        ordering = ['-scanned_at']


class CarbonBudget(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='carbon_budgets')
    date = models.DateField()
    budget_grams = models.FloatField(default=2000.0)
    used_grams = models.FloatField(default=0.0)

    @property
    def remaining_grams(self):
        return self.budget_grams - self.used_grams

    @property
    def percentage_used(self):
        return (self.used_grams / self.budget_grams) * 100

    def __str__(self):
        return f"{self.user.username} - {self.date} - {self.used_grams}/{self.budget_grams}g"

    class Meta:
        unique_together = ['user', 'date']
        ordering = ['-date']


class ScanDraft(models.Model):
    """Foto dan respons mentah AI untuk satu scan yang belum disimpan jadi FoodLog.

    Sebelumnya foto disimpan sebagai string base64 di dalam session Django.
    Session backend default adalah database dan dibaca ulang pada SETIAP request,
    jadi foto 3 MB berarti ~4 MB ditarik dari Postgres lalu di-parse ke memori
    Python tiap kali user membuka halaman apa pun. Container PWS hanya punya
    jatah 244 MiB, jadi itu tidak muat.

    Sekarang session cuma menyimpan `token` (36 karakter), dan isi fotonya baru
    dibaca di dua tempat yang memang membutuhkannya: halaman hasil scan dan
    pembuatan CommunityPost.
    """

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='scan_drafts',
        null=True, blank=True,
    )
    photo_data = models.BinaryField()
    content_type = models.CharField(max_length=64, default='image/jpeg')
    raw_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['created_at'])]

    def __str__(self):
        return f"ScanDraft {self.token} ({self.created_at:%Y-%m-%d %H:%M})"

    @property
    def data_uri(self):
        """Foto sebagai data URI, hanya dipanggil saat merender halaman hasil."""
        encoded = base64.b64encode(bytes(self.photo_data)).decode('ascii')
        return f'data:{self.content_type};base64,{encoded}'

    @classmethod
    def purge_stale(cls, older_than_hours=6):
        """Draft yang ditinggalkan user tidak boleh menumpuk di database."""
        cutoff = timezone.now() - timedelta(hours=older_than_hours)
        cls.objects.filter(created_at__lt=cutoff).delete()
