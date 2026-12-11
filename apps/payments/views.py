from uuid import UUID

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.api import OwnedViewSet
from .models import Payment
from .serializers import PaymentSerializer, SettlementSerializer
from .services import settle_lesson


class PaymentViewSet(OwnedViewSet):
    queryset = Payment.objects.select_related("client").prefetch_related("allocations")
    serializer_class = PaymentSerializer


@api_view(["POST"])
@transaction.atomic
def settle(request: Request, lesson_id: UUID) -> Response:
    serializer = SettlementSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    payment = settle_lesson(request.user, lesson_id, data["method"], data["amount"])
    if payment is None:
        return Response(status=204)
    return Response(PaymentSerializer(payment, context={"request": request}).data, status=201)
