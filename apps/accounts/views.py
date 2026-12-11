from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django import forms
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie


class WorkspaceAuthenticationForm(AuthenticationForm):
    remember = forms.BooleanField(
        label="Resta connesso su questo dispositivo",
        required=False,
        help_text="Su un dispositivo personale, mantieni l'accesso per 30 giorni.",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )


class WorkspaceLoginView(LoginView):
    authentication_form = WorkspaceAuthenticationForm

    def form_valid(self, form: WorkspaceAuthenticationForm) -> HttpResponse:
        response = super().form_valid(form)
        self.request.session.set_expiry(30 * 24 * 60 * 60 if form.cleaned_data["remember"] else 0)
        return response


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
