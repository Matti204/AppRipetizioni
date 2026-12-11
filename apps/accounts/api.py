from django.db import transaction
from django.db.models import Model, QuerySet
from rest_framework import serializers, viewsets
from rest_framework.exceptions import APIException
from rest_framework.request import Request
from rest_framework.response import Response


class Conflict(APIException):
    status_code = 409
    default_detail = "Il record è stato modificato. Ricarica i dati prima di riprovare."


class OwnedSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(required=False)
    version = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs: dict) -> dict:
        requested_id = attrs.pop("id", None)
        version = attrs.pop("version", None)
        if self.instance:
            if requested_id is not None and requested_id != self.instance.pk:
                raise serializers.ValidationError({"id": "Identificativo immutabile."})
            if version is not None and version != self.instance.version:
                raise Conflict()
            attrs["version"] = self.instance.version + 1
        elif requested_id is not None:
            if self.Meta.model.objects.filter(pk=requested_id).exists():
                raise Conflict("Identificativo già utilizzato.")
            attrs["id"] = requested_id
        return attrs


class OwnedViewSet(viewsets.ModelViewSet):
    def get_queryset(self) -> QuerySet:
        return super().get_queryset().filter(owner=self.request.user)

    def perform_create(self, serializer: OwnedSerializer) -> None:
        serializer.save(owner=self.request.user)

    @transaction.atomic
    def create(self, request: Request, *args, **kwargs) -> Response:
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def update(self, request: Request, *args, **kwargs) -> Response:
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request: Request, *args, **kwargs) -> Response:
        instance: Model = self.get_object()
        version = request.query_params.get("version")
        if version is not None and version != str(instance.version):
            raise Conflict()
        return super().destroy(request, *args, **kwargs)
