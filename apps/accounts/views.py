from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie


@login_required
@never_cache
@ensure_csrf_cookie
def workspace(request: HttpRequest) -> HttpResponse:
    return render(request, "workspace.html")


def health(request: HttpRequest) -> JsonResponse:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})

def service_worker(request: HttpRequest) -> HttpResponse:
    from django.contrib.staticfiles.finders import find
    from django.http import FileResponse

    return FileResponse(open(find("js/sw.js"), "rb"), content_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})


def offline(request: HttpRequest) -> HttpResponse:
    return render(request, "offline.html")
