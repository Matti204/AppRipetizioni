from django.db import models
from django.utils import timezone

from apps.accounts.models import OwnedRecord


class Payment(OwnedRecord):
    class Method(models.TextChoices):
        CASH = "cash", "Contanti"
        TRANSFER = "transfer", "Bonifico"
        OTHER = "other", "Altro"

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=8, choices=Method)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        indexes = [models.Index(fields=["owner", "date"])]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_positive")]


class PaymentAllocation(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="allocations")
    lesson = models.ForeignKey("lessons.Lesson", on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["payment", "lesson"], name="one_allocation_per_lesson"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="allocation_positive"),
        ]
