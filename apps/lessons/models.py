import uuid
from decimal import ROUND_HALF_UP, Decimal
from datetime import datetime, timedelta

from django.db import models

from apps.accounts.models import LessonMode, OwnedRecord, money_constraint

CENT = Decimal("0.01")


def lesson_price(
    start: datetime, end: datetime, rate: Decimal, fixed: Decimal | None, rate_90: Decimal | None = None,
) -> Decimal:
    if fixed is not None:
        return fixed
    elapsed = end - start
    if rate_90 is not None and elapsed == timedelta(minutes=90):
        return rate_90
    seconds = elapsed.days * 86400 + elapsed.seconds
    return (rate * Decimal(seconds) / 3600).quantize(CENT, rounding=ROUND_HALF_UP)


class Lesson(OwnedRecord):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Programmata"
        COMPLETED = "completed", "Completata"
        CANCELLED = "cancelled", "Annullata"

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="lessons")
    subject = models.CharField(max_length=150, blank=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    mode = models.CharField(max_length=6, choices=LessonMode, default=LessonMode.ONLINE)
    address = models.CharField(max_length=300, blank=True)
    rate = models.DecimalField(max_digits=9, decimal_places=2)
    rate_90 = models.DecimalField(max_digits=9, decimal_places=2, null=True, editable=False)
    fixed_price = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.SCHEDULED)
    series = models.UUIDField(null=True, editable=False, default=None, db_index=True)

    class Meta:
        ordering = ["start", "id"]
        indexes = [models.Index(fields=["owner", "start"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(end__gt=models.F("start")), name="lesson_positive_duration"),
            models.CheckConstraint(
                condition=money_constraint("rate") & money_constraint("amount") &
                          (models.Q(fixed_price__isnull=True) | money_constraint("fixed_price")),
                name="lesson_nonnegative_prices",
            ),
        ]
