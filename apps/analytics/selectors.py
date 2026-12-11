from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.utils import timezone

from apps.lessons.models import Lesson
from apps.payments.models import Payment


def report(owner, start: date, end: date) -> dict:
    payments = Payment.objects.filter(owner=owner, date__range=(start, end))
    lessons = Lesson.objects.filter(owner=owner, start__date__range=(start, end)).prefetch_related("allocations")
    receipts = defaultdict(Decimal)
    result = dict.fromkeys(("received", "earned", "expected", "outstanding", "hours", "completed"), Decimal(0))
    for payment in payments:
        receipts[payment.date.isoformat()] += payment.amount
        result["received"] += payment.amount
    for lesson in lessons:
        if lesson.status == Lesson.Status.COMPLETED:
            result["earned"] += lesson.amount
            result["outstanding"] += lesson.amount - sum(row.amount for row in lesson.allocations.all())
            elapsed = lesson.end - lesson.start
            result["hours"] += Decimal(elapsed.days * 86400 + elapsed.seconds) / 3600
            result["completed"] += 1
        elif lesson.status == Lesson.Status.SCHEDULED:
            result["expected"] += lesson.amount
    return {
        **{key: str(value.quantize(Decimal("0.01"))) for key, value in result.items()},
        "receipts": {day: str(amount) for day, amount in sorted(receipts.items())},
    }
