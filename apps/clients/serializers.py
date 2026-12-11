from rest_framework import serializers

from apps.accounts.api import OwnedSerializer
from .models import Client


class ClientSerializer(OwnedSerializer):
    online_rate = serializers.DecimalField(max_digits=9, decimal_places=2, min_value=0)
    home_rate = serializers.DecimalField(max_digits=9, decimal_places=2, min_value=0)
    default_minutes = serializers.IntegerField(min_value=1, max_value=1440, required=False)

    class Meta:
        model = Client
        fields = (
            "id", "first_name", "last_name", "phone", "email", "address", "place_id",
            "parent_contact", "subjects", "online_rate", "home_rate", "default_minutes",
            "preferred_mode", "notes", "archived", "created_at", "updated_at", "version",
        )
