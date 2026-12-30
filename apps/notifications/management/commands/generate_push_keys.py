import base64

from cryptography.hazmat.primitives import serialization
from django.core.management.base import BaseCommand
from py_vapid import Vapid


class Command(BaseCommand):
    help = "Genera una coppia di chiavi VAPID da conservare nella configurazione privata."

    def handle(self, *args, **options) -> None:
        vapid = Vapid()
        vapid.generate_keys()
        private = vapid.private_key.private_numbers().private_value.to_bytes(32, "big")
        public = vapid.public_key.public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        encode = lambda value: base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")
        self.stdout.write("VAPID_PUBLIC_KEY=" + encode(public))
        self.stdout.write("VAPID_PRIVATE_KEY=" + encode(private))
