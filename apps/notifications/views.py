from urllib.parse import urlsplit

from django.conf import settings
from django.db import IntegrityError
from rest_framework import serializers, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import NotificationPreference, PushSubscription


class SubscriptionInput(serializers.Serializer):
    endpoint = serializers.URLField(max_length=2048)
    keys = serializers.DictField(child=serializers.CharField(max_length=256))

    def validate(self, attrs: dict) -> dict:
        url = urlsplit(attrs["endpoint"])
        host = url.hostname or ""
        if url.scheme != "https" or url.port not in (None, 443) or url.username or url.password or not (
            host.endswith(".push.apple.com") or host == "fcm.googleapis.com"
            or host.endswith(".push.services.mozilla.com")
        ):
            raise serializers.ValidationError("Servizio di notifiche non supportato.")
        if set(attrs["keys"]) != {"auth", "p256dh"} or not all(attrs["keys"].values()):
            raise serializers.ValidationError("Dati del dispositivo non validi.")
        return attrs


@api_view(["GET", "PUT"])
def preferences(request):
    preference, _ = NotificationPreference.objects.get_or_create(owner=request.user)
    if request.method == "PUT":
        value = request.data.get("minutes_before")
        if isinstance(value, bool) or not isinstance(value, int) or value not in (5, 10, 15, 30, 60, 120, 1440):
            return Response({"detail": "Seleziona un anticipo valido."}, status=400)
        preference.minutes_before = value
        preference.save(update_fields=["minutes_before"])
    return Response({"minutes_before": preference.minutes_before, "public_key": settings.VAPID_PUBLIC_KEY,
                     "configured": bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY and settings.VAPID_SUBJECT)})


@api_view(["POST", "DELETE"])
def subscription(request):
    if request.method == "DELETE":
        PushSubscription.objects.filter(owner=request.user, endpoint=request.data.get("endpoint", "")).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if not (settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY and settings.VAPID_SUBJECT):
        return Response({"detail": "Notifiche non configurate sul server."}, status=503)
    serializer = SubscriptionInput(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        record, created = PushSubscription.objects.get_or_create(
            endpoint=data["endpoint"], defaults={"owner": request.user, **data["keys"]})
    except IntegrityError:
        return Response({"detail": "Dispositivo già registrato."}, status=409)
    if not created:
        if record.owner_id != request.user.pk:
            return Response({"detail": "Dispositivo già registrato per un altro account."}, status=409)
        record.p256dh = data["keys"]["p256dh"]
        record.auth = data["keys"]["auth"]
        record.save(update_fields=["p256dh", "auth"])
    return Response(status=status.HTTP_204_NO_CONTENT)
