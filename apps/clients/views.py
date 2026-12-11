from django.db.models import ProtectedError
from rest_framework.filters import OrderingFilter, SearchFilter

from apps.accounts.api import Conflict, OwnedViewSet
from .models import Client
from .serializers import ClientSerializer


class ClientViewSet(OwnedViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["first_name", "last_name", "phone", "email", "subjects"]
    ordering_fields = ["first_name", "last_name", "created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        archived = self.request.query_params.get("archived")
        return queryset.filter(archived=archived == "true") if archived in {"true", "false"} else queryset

    def perform_destroy(self, instance: Client) -> None:
        try:
            instance.delete()
        except ProtectedError:
            raise Conflict("Questo cliente ha uno storico. Archivialo per conservarlo.") from None
