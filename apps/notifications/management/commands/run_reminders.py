import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.notifications.services import send_due_reminders


class Command(BaseCommand):
    help = "Invia i promemoria delle lezioni. Avviare una sola istanza."

    def handle(self, *args, **options) -> None:
        if not (settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY and settings.VAPID_SUBJECT):
            raise CommandError("Configurare VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY e VAPID_SUBJECT.")
        while True:
            send_due_reminders()
            time.sleep(30)
