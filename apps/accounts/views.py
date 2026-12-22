from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm, SetPasswordForm
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.views import LoginView
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles.finders import find
from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.views.decorators.http import require_POST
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


@lru_cache(maxsize=1)
def workspace_script_version() -> str:
    script = find("js/workspace.js")
    return sha256(Path(script).read_bytes()).hexdigest()[:12] if script else ""


@login_required
@never_cache
@ensure_csrf_cookie
def workspace(request: HttpRequest) -> HttpResponse:
    return render(request, "workspace.html", {"workspace_script_version": workspace_script_version()})


def require_staff(request: HttpRequest) -> None:
    if not request.user.is_authenticated or not request.user.is_active or not request.user.is_staff:
        raise PermissionDenied


@never_cache
def account_list(request: HttpRequest) -> HttpResponse:
    require_staff(request)
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Account creato.")
        return redirect("account_list")
    return render(request, "accounts/list.html", {
        "form": form, "accounts": get_user_model().objects.order_by("username"),
    })


def ordinary_account(pk: int):
    return get_object_or_404(get_user_model(), pk=pk, is_staff=False, is_superuser=False)


@require_POST
@never_cache
def account_status(request: HttpRequest, pk: int) -> HttpResponse:
    require_staff(request)
    account = ordinary_account(pk)
    status = request.POST.get("status")
    if status not in ("active", "inactive"):
        raise PermissionDenied
    account.is_active = status == "active"
    account.save(update_fields=["is_active"])
    messages.success(request, "Stato dell'account aggiornato.")
    return redirect("account_list")


@never_cache
def account_password(request: HttpRequest, pk: int) -> HttpResponse:
    require_staff(request)
    account = ordinary_account(pk)
    form = SetPasswordForm(account, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Password aggiornata.")
        return redirect("account_list")
    return render(request, "accounts/password.html", {"form": form, "account": account})


@login_required
@never_cache
def change_own_password(request: HttpRequest) -> HttpResponse:
    form = PasswordChangeForm(request.user, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password aggiornata correttamente.")
        return redirect("change_own_password")
    return render(request, "accounts/password.html", {"form": form, "own_password": True})


def health(request: HttpRequest) -> JsonResponse:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})

def service_worker(request: HttpRequest) -> HttpResponse:
    from django.http import FileResponse

    return FileResponse(open(find("js/sw.js"), "rb"), content_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})


def offline(request: HttpRequest) -> HttpResponse:
    return render(request, "offline.html")
