import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.clients.models import Client
from apps.lessons.models import Lesson
from apps.notifications.models import NotificationPreference, PushSubscription, SentReminder
from apps.notifications.services import send_due_reminders

pytestmark = pytest.mark.django_db


@pytest.fixture
def configured(settings):
    settings.VAPID_PUBLIC_KEY = "public"
    settings.VAPID_PRIVATE_KEY = "private"
    settings.VAPID_SUBJECT = "mailto:test@example.com"


def test_subscription_and_preferences_are_user_scoped(django_user_model, configured):
    a = django_user_model.objects.create_user(username="a")
    b = django_user_model.objects.create_user(username="b")
    api = APIClient()
    api.force_login(a)
    data = {"endpoint": "https://web.push.apple.com/test", "keys": {"auth": "abc", "p256dh": "def"}}
    assert api.post("/api/push-subscription/", data, format="json").status_code == 204
    assert api.put("/api/notification-preferences/", {"minutes_before": 60}, format="json").status_code == 200
    assert api.put("/api/notification-preferences/", {"minutes_before": -1}, format="json").status_code == 400
    api.force_login(b)
    assert api.get("/api/notification-preferences/").data["minutes_before"] == 30
    assert api.post("/api/push-subscription/", data, format="json").status_code == 409
    api.delete("/api/push-subscription/", {"endpoint": data["endpoint"]}, format="json")
    assert PushSubscription.objects.filter(owner=a).exists()
    data["endpoint"] = "https://127.0.0.1/test"
    assert api.post("/api/push-subscription/", data, format="json").status_code == 400


def test_reminders_are_deduplicated_and_follow_lesson_changes(django_user_model, configured):
    user = django_user_model.objects.create_user(username="a")
    client = Client.objects.create(owner=user, first_name="Ada", last_name="Rossi", hourly_rate=30)
    NotificationPreference.objects.create(owner=user, minutes_before=30)
    PushSubscription.objects.create(owner=user, endpoint="https://web.push.apple.com/a", p256dh="a", auth="b")
    start = timezone.now() + timedelta(minutes=20)
    lesson = Lesson.objects.create(owner=user, client=client, start=start, end=start + timedelta(hours=1),
                                   rate=30, amount=30)
    with patch("apps.notifications.services.webpush") as send:
        send_due_reminders()
        send_due_reminders()
        assert send.call_count == 1
        message = json.loads(send.call_args.kwargs["data"])
        assert message["body"] == f"Ripetizioni Ada alle {timezone.localtime(start):%H:%M}"
        assert "Rossi" not in json.dumps(message)
        lesson.start += timedelta(minutes=5)
        lesson.save()
        send_due_reminders()
        assert send.call_count == 2
        lesson.start += timedelta(minutes=1)
        lesson.status = Lesson.Status.CANCELLED
        lesson.save()
        send_due_reminders()
        assert send.call_count == 2
    assert SentReminder.objects.count() == 2
