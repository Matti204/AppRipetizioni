from decimal import Decimal

from rest_framework import serializers

from apps.accounts.api import OwnedSerializer
from apps.clients.models import Client
from .models import Payment
from .services import save_payment


class AllocationSerializer(serializers.Serializer):
    lesson = serializers.UUIDField(source="lesson_id")
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))


class PaymentSerializer(OwnedSerializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    allocations = AllocationSerializer(many=True, required=False)
    credit = serializers.SerializerMethodField()
    client_name = serializers.CharField(source="client.__str__", read_only=True)

    def get_fields(self) -> dict:
        fields = super().get_fields()
        fields["client"].queryset = Client.objects.filter(owner=self.context["request"].user)
        return fields

    def get_credit(self, payment: Payment) -> str:
        return str(payment.amount - sum((row.amount for row in payment.allocations.all()), Decimal(0)))

    def create(self, validated_data: dict) -> Payment:
        return save_payment(
            validated_data.pop("owner"), validated_data, validated_data.pop("allocations", None),
        )

    def update(self, instance: Payment, validated_data: dict) -> Payment:
        return save_payment(
            instance.owner, validated_data, validated_data.pop("allocations", None), instance,
        )

    class Meta:
        model = Payment
        fields = (
            "id", "client", "client_name", "amount", "date", "method", "notes", "allocations",
            "credit", "created_at", "updated_at", "version",
        )


class SettlementSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
