from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.lessons.models import Lesson
from .models import Payment, PaymentAllocation


def save_payment(owner, attrs: dict, allocations: list | None, instance: Payment | None = None) -> Payment:
    client = attrs.get("client", instance.client if instance else None)
    amount = attrs.get("amount", instance.amount if instance else None)
    if allocations is None:
        allocations = list(instance.allocations.values("lesson_id", "amount")) if instance else []
    ids = {row["lesson_id"] for row in allocations}
    if len(ids) != len(allocations):
        raise ValidationError({"allocations": "Inserisci una sola quota per lezione."})
    if sum((row["amount"] for row in allocations), Decimal(0)) > amount:
        raise ValidationError({"allocations": "Le quote superano l'importo del pagamento."})
    lessons = Lesson.objects.filter(owner=owner, client=client, pk__in=ids).exclude(
        status=Lesson.Status.CANCELLED
    ).in_bulk()
    for row in allocations:
        lesson = lessons.get(row["lesson_id"])
        if lesson is None:
            raise ValidationError({"allocations": "Una lezione non appartiene al cliente o è annullata."})
        other_amounts = lesson.allocations.exclude(payment=instance).values_list("amount", flat=True)
        if row["amount"] + sum(other_amounts, Decimal(0)) > lesson.amount:
            raise ValidationError({"allocations": "Una quota supera il saldo della lezione."})
    if instance is None:
        instance = Payment.objects.create(owner=owner, **attrs)
    else:
        for key, value in attrs.items():
            setattr(instance, key, value)
        instance.save()
        instance.allocations.all().delete()
        if hasattr(instance, "_prefetched_objects_cache"):
            instance._prefetched_objects_cache.pop("allocations", None)
    PaymentAllocation.objects.bulk_create(
        PaymentAllocation(payment=instance, **row) for row in allocations
    )
    return instance


def settle_lesson(owner, lesson_id, method: str, expected_amount: Decimal) -> Payment | None:
    """Register the outstanding balance inside the caller's write transaction."""
    lesson = get_object_or_404(Lesson, pk=lesson_id, owner=owner)
    if lesson.status == Lesson.Status.CANCELLED:
        raise ValidationError("Una lezione annullata non può essere saldata.")
    paid = sum(lesson.allocations.values_list("amount", flat=True), Decimal(0))
    balance = lesson.amount - paid
    if balance <= 0:
        return None
    if balance != expected_amount:
        raise ValidationError("Il saldo è cambiato. Chiudi e riapri la lezione per aggiornarlo.")
    return save_payment(
        owner,
        {"client": lesson.client, "amount": balance, "method": method, "date": timezone.localdate()},
        [{"lesson_id": lesson.pk, "amount": balance}],
    )
