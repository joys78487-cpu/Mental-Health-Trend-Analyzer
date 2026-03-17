from django.db import models


class DatasetUpload(models.Model):
    """
    Stores metadata for each uploaded CSV dataset.
    The SQLite DB (db.sqlite3) will contain this table so users can inspect uploads
    using Django Admin or DB Browser for SQLite.
    """

    file = models.FileField(upload_to="uploads/")
    original_filename = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    # Snapshot metrics (useful for browsing without re-running analysis)
    rows = models.PositiveIntegerField(default=0)
    avg_stress = models.FloatField(null=True, blank=True)
    avg_anxiety = models.FloatField(null=True, blank=True)

    # Detected/normalized column mapping (requires SQLite JSON support in Django; stored as text in SQLite)
    detected_columns = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return f"DatasetUpload #{self.pk} ({self.original_filename or 'dataset'})"

