from rest_framework import serializers

from apps.accounts.api import OwnedSerializer
from .models import Client


class ClientSerializer(OwnedSerializer):
    hourly_rate = serializers.DecimalField(max_digits=9, decimal_places=2, min_value=0)
    rate_90 = serializers.DecimalField(
        max_digits=9, decimal_places=2, min_value=0, required=False, allow_null=True,
    )
    default_minutes = serializers.IntegerField(min_value=1, max_value=1440, required=False)

    class Meta:
        model = Client
        fields = (
            "id", "first_name", "last_name", "phone", "address", "place_id",
            "hourly_rate", "rate_90", "default_minutes",
            "preferred_mode", "notes", "archived", "created_at", "updated_at", "version",
        )
