import csv
from datetime import date

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .selectors import report


@api_view(["GET"])
def statistics(request):
    today = timezone.localdate()
    try:
        start = date.fromisoformat(request.query_params.get("start", today.replace(day=1).isoformat()))
        end = date.fromisoformat(request.query_params.get("end", today.isoformat()))
        if start > end:
            raise ValueError()
    except ValueError:
        raise ValidationError("Intervallo di date non valido.") from None
    data = report(request.user, start, end)
    if request.query_params.get("format_csv") == "1":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="incassi.csv"'
        writer = csv.writer(response, delimiter=";")
        writer.writerow(["Data", "Incassi EUR"])
        writer.writerows((day, value.replace(".", ",")) for day, value in data["receipts"].items())
        return response
    return Response(data)
