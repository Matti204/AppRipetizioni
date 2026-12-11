from django.db.models import ProtectedError

from apps.accounts.api import Conflict, OwnedViewSet
from .models import Lesson
from .serializers import LessonSerializer


class LessonViewSet(OwnedViewSet):
    queryset = Lesson.objects.select_related("client").prefetch_related("allocations")
    serializer_class = LessonSerializer

    def perform_destroy(self, instance: Lesson) -> None:
        try:
            instance.delete()
        except ProtectedError:
            raise Conflict("Rimuovi prima le allocazioni associate a questa lezione.") from None
