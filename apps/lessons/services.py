from datetime import timedelta, timezone as utc_timezone

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Lesson, lesson_price


def prepare_lesson(owner, attrs: dict, previous: Lesson | None = None) -> dict:
    def value(key: str, default=None):
        return attrs.get(key, getattr(previous, key, default))

    start, end = (value(key).astimezone(utc_timezone.utc) for key in ("start", "end"))
    client = value("client")
    status = value("status", Lesson.Status.SCHEDULED)
    if end <= start or end - start > timedelta(hours=24):
        raise ValidationError({"end": "La durata deve essere positiva e non superare 24 ore."})
    if client.archived and (not previous or previous.client_id != client.pk):
        raise ValidationError({"client": "Il cliente è archiviato."})
    overlapping = Lesson.objects.filter(owner=owner, start__lt=end, end__gt=start).exclude(
        status=Lesson.Status.CANCELLED
    )
    if previous:
        overlapping = overlapping.exclude(pk=previous.pk)
    if status != Lesson.Status.CANCELLED and overlapping.exists():
        raise ValidationError({"start": "L'orario si sovrappone a un'altra lezione."})
    rate = value("rate", client.hourly_rate)
    rate_90 = previous.rate_90 if previous else client.rate_90
    if "rate" in attrs and (attrs["rate"] != previous.rate if previous else rate != client.hourly_rate):
        rate_90 = None
    amount = lesson_price(start, end, rate, value("fixed_price"), rate_90)
    if previous:
        allocations = list(previous.allocations.values_list("amount", flat=True))
        if allocations and (client.pk != previous.client_id or status == Lesson.Status.CANCELLED or
                            amount < sum(allocations)):
            raise ValidationError("Correggi prima le allocazioni dei pagamenti associati.")
    return {**attrs, "start": start, "end": end, "rate": rate, "rate_90": rate_90, "amount": amount}


def create_series(owner, data: dict, count: int, interval: int) -> Lesson:
    from uuid import uuid4

    series = uuid4() if count > 1 else None
    local_start = timezone.localtime(data["start"])
    local_end = timezone.localtime(data["end"])
    first = None
    for index in range(count):
        delta = timedelta(weeks=index * interval)
        payload = {**data, "start": local_start + delta, "end": local_end + delta}
        if index:
            payload.pop("id", None)
        lesson = Lesson.objects.create(owner=owner, series=series, **prepare_lesson(owner, payload))
        if first is None:
            first = lesson
    return first
