import pytest
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_staff_manages_ordinary_accounts(client, django_user_model):
    staff = django_user_model.objects.create_user(username="staff", password="a-strong-password-123", is_staff=True)
    client.force_login(staff)
    url = reverse("account_list")
    response = client.get(url)
    assert response.status_code == 200
    assert "Utenti registrati" in response.content.decode()
    assert b"Gestisci account" in client.get("/").content
    assert client.post(url, {"username": "alice", "password1": "Test-password-123!", "password2": "Test-password-123!", "is_staff": "on"}).status_code == 302
    alice = django_user_model.objects.get(username="alice")
    assert not alice.is_staff
    assert alice.check_password("Test-password-123!")
    assert client.post(url, {"username": "alice", "password1": "short", "password2": "short"}).status_code == 200
    status_url = reverse("account_status", args=[alice.pk])
    assert client.post(status_url, {"status": "inactive"}).status_code == 302
    alice.refresh_from_db()
    assert not alice.is_active
    assert not Client().login(username="alice", password="Test-password-123!")
    assert client.post(status_url, {"status": "active"}).status_code == 302
    assert Client().login(username="alice", password="Test-password-123!")
    password_url = reverse("account_password", args=[alice.pk])
    assert client.get(password_url).status_code == 200
    assert client.post(password_url, {"new_password1": "New-password-456!", "new_password2": "New-password-456!"}).status_code == 302
    alice.refresh_from_db()
    assert alice.check_password("New-password-456!")
    assert client.post(reverse("account_status", args=[staff.pk]), {"status": "inactive"}).status_code == 404
    assert client.post(reverse("account_password", args=[staff.pk]), {}).status_code == 404


def test_account_management_requires_staff_and_csrf(client, django_user_model):
    user = django_user_model.objects.create_user(username="ordinary")
    for url in (reverse("account_list"), reverse("account_status", args=[user.pk]), reverse("account_password", args=[user.pk])):
        assert client.get(url).status_code in (403, 405)
        client.force_login(user)
        assert client.post(url, {}).status_code == 403
        client.logout()
    client.force_login(user)
    assert b"Gestisci account" not in client.get("/").content
    staff = django_user_model.objects.create_user(username="staff", is_staff=True)
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(staff)
    assert csrf_client.post(reverse("account_status", args=[user.pk]), {"status": "inactive"}).status_code == 403
