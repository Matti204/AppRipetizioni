import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class OwnedRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class LessonMode(models.TextChoices):
    ONLINE = "online", "Online"
    HOME = "home", "A domicilio"


def money_constraint(field: str) -> Q:
    return Q(**{f"{field}__gte": 0})
