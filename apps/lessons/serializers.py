from decimal import Decimal

from rest_framework import serializers

from apps.accounts.api import OwnedSerializer
from apps.clients.models import Client
from .models import Lesson
from .services import create_series, prepare_lesson


class LessonSerializer(OwnedSerializer):
    rate = serializers.DecimalField(max_digits=9, decimal_places=2, min_value=0, required=False)
    fixed_price = serializers.DecimalField(
        max_digits=9, decimal_places=2, min_value=0, required=False, allow_null=True,
    )
    repeat_count = serializers.IntegerField(min_value=1, max_value=52, required=False, write_only=True)
    repeat_interval = serializers.IntegerField(min_value=1, max_value=12, required=False, write_only=True)
    paid = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()
    client_name = serializers.CharField(source="client.__str__", read_only=True)

    def get_fields(self) -> dict:
        fields = super().get_fields()
        fields["client"].queryset = Client.objects.filter(owner=self.context["request"].user)
        return fields

    def get_paid(self, lesson: Lesson) -> str:
        return str(sum((allocation.amount for allocation in lesson.allocations.all()), Decimal("0.00")))

    def get_payment_status(self, lesson: Lesson) -> str:
        paid = Decimal(self.get_paid(lesson))
        if paid >= lesson.amount:
            return "paid"
        return "partial" if paid else "unpaid"

    def create(self, validated_data: dict) -> Lesson:
        owner = validated_data.pop("owner")
        count = validated_data.pop("repeat_count", 1)
        interval = validated_data.pop("repeat_interval", 1)
        return create_series(owner, validated_data, count, interval)

    def update(self, instance: Lesson, validated_data: dict) -> Lesson:
        if {"repeat_count", "repeat_interval"} & validated_data.keys():
            raise serializers.ValidationError("La ricorrenza si imposta alla creazione.")
        return super().update(instance, prepare_lesson(instance.owner, validated_data, instance))

    class Meta:
        model = Lesson
        fields = (
            "id", "client", "client_name", "subject", "start", "end", "mode", "address", "rate",
            "fixed_price", "amount", "notes", "status", "payment_status", "paid", "series",
            "repeat_count", "repeat_interval", "created_at", "updated_at", "version",
        )
