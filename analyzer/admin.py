from django.contrib import admin

from .models import DatasetUpload


@admin.register(DatasetUpload)
class DatasetUploadAdmin(admin.ModelAdmin):
    list_display = ("id", "original_filename", "uploaded_at", "rows", "avg_stress", "avg_anxiety")
    list_filter = ("uploaded_at",)
    search_fields = ("original_filename",)
    readonly_fields = ("uploaded_at",)
