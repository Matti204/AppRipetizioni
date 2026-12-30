import json
import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from pywebpush import WebPushException, webpush
from requests.exceptions import RequestException

from apps.lessons.models import Lesson
from .models import NotificationPreference, PushSubscription, SentReminder

logger = logging.getLogger(__name__)


def send_due_reminders() -> None:
    now = timezone.now()
    for preference in NotificationPreference.objects.select_related("owner").filter(owner__is_active=True):
        due = now + timedelta(minutes=preference.minutes_before)
        lessons = Lesson.objects.filter(owner=preference.owner, status=Lesson.Status.SCHEDULED,
                                        start__gt=now, start__lte=due).select_related("client")
        for lesson in lessons:
            for subscription in PushSubscription.objects.filter(owner=preference.owner):
                if SentReminder.objects.filter(subscription=subscription, lesson=lesson, start=lesson.start).exists():
                    continue
                try:
                    webpush(
                        subscription_info={"endpoint": subscription.endpoint,
                                           "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth}},
                        data=json.dumps({"title": "Promemoria lezione",
                                         "body": f"Ripetizioni {lesson.client.first_name} alle {timezone.localtime(lesson.start):%H:%M}",
                                         "url": "/"}),
                        vapid_private_key=settings.VAPID_PRIVATE_KEY,
                        vapid_claims={"sub": settings.VAPID_SUBJECT},
                        ttl=max(0, int((lesson.start - now).total_seconds())),
                        timeout=10,
                    )
                except WebPushException as exc:
                    if exc.response is not None and exc.response.status_code in (404, 410):
                        subscription.delete()
                    else:
                        logger.warning("Invio notifica non riuscito; verrà ritentato.")
                except RequestException:
                    logger.warning("Servizio notifiche non raggiungibile; l'invio verrà ritentato.")
                else:
                    SentReminder.objects.get_or_create(subscription=subscription, lesson=lesson, start=lesson.start)
