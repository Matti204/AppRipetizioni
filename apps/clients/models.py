from django.db import models

from apps.accounts.models import LessonMode, OwnedRecord, money_constraint


class Client(OwnedRecord):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=300, blank=True)
    place_id = models.CharField(max_length=255, blank=True)
    parent_contact = models.CharField(max_length=200, blank=True)
    subjects = models.CharField(max_length=300, blank=True)
    online_rate = models.DecimalField(max_digits=9, decimal_places=2)
    home_rate = models.DecimalField(max_digits=9, decimal_places=2)
    default_minutes = models.PositiveSmallIntegerField(default=60)
    preferred_mode = models.CharField(max_length=6, choices=LessonMode, default=LessonMode.ONLINE)
    notes = models.TextField(blank=True)
    archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["last_name", "first_name", "id"]
        constraints = [
            models.CheckConstraint(
                condition=money_constraint("online_rate") & money_constraint("home_rate"),
                name="client_nonnegative_rates",
            ),
            models.CheckConstraint(condition=models.Q(default_minutes__gte=1), name="client_duration"),
        ]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name}"
