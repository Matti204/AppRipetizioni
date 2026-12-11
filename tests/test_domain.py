from uuid import uuid4

import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def api(django_user_model):
    owner = django_user_model.objects.create_user(username="tutor")
    client = APIClient()
    client.force_login(owner)
    return client


def student(api):
    response = api.post("/api/clients/", {
        "first_name": "Ada", "last_name": "Rossi", "hourly_rate": "30.00",
    }, format="json")
    assert response.status_code == 201, response.data
    return response.data


def lesson(api, client, **overrides):
    data = {"client": client, "subject": "Matematica", "start": "2027-01-11T15:00:00",
            "end": "2027-01-11T16:30:00", **overrides}
    return api.post("/api/lessons/", data, format="json")


def test_authentication_csrf_and_isolation(api, django_user_model):
    row = student(api)
    anonymous = APIClient()
    assert anonymous.get("/api/clients/").status_code == 403
    assert anonymous.get("/").status_code == 302
    other = django_user_model.objects.create_user(username="other")
    anonymous.force_login(other)
    assert anonymous.get("/api/clients/").data == []
    assert anonymous.get(f"/api/clients/{row['id']}/").status_code == 404
    assert lesson(anonymous, row["id"]).status_code == 400
    csrf_client = APIClient(enforce_csrf_checks=True)
    csrf_client.force_login(other)
    assert csrf_client.post("/api/clients/", {}, format="json").status_code == 403


def test_recurrence_overlap_and_rate_snapshot(api):
    client = student(api)
    cid = client["id"]
    result = lesson(api, cid, repeat_count=3)
    assert result.status_code == 201, result.data
    first = result.data
    assert first["amount"] == "45.00"
    assert first["series"]
    assert lesson(api, cid).status_code == 400
    assert api.patch(f"/api/clients/{cid}/", {"hourly_rate": "60.00"}, format="json").status_code == 200
    updated = api.patch(f"/api/lessons/{first['id']}/", {"notes": "Esercizi", "version": 1}, format="json")
    assert updated.data["rate"] == "30.00"
    assert updated.data["version"] == 2
    assert api.patch(f"/api/lessons/{first['id']}/", {"version": 1}, format="json").status_code == 409
    records = api.get("/api/lessons/").data
    assert [row["start"][0:10] for row in records] == ["2027-01-11", "2027-01-18", "2027-01-25"]
    assert len({row["series"] for row in records}) == 1
    assert api.delete(f"/api/lessons/{first['id']}/?version=2").status_code == 204
    assert api.delete(f"/api/clients/{cid}/").status_code == 409
    assert api.patch(f"/api/clients/{cid}/", {"archived": True}, format="json").data["archived"]
    assert len(api.get("/api/lessons/").data) == 2


def test_payment_allocations_and_statistics(api):
    cid = student(api)["id"]
    assert lesson(api, cid, repeat_count=2, status="completed").status_code == 201
    first, second = api.get("/api/lessons/").data
    data = {
        "client": cid, "amount": "80.00", "method": "cash", "date": "2027-01-20",
        "allocations": [{"lesson": first["id"], "amount": "45.00"}, {"lesson": second["id"], "amount": "25.00"}],
    }
    payment = api.post("/api/payments/", data, format="json")
    assert payment.status_code == 201, payment.data
    assert payment.data["credit"] == "10.00"
    assert api.post("/api/payments/", data, format="json").status_code == 400
    assert api.get(f"/api/lessons/{second['id']}/").data["payment_status"] == "partial"
    assert api.delete(f"/api/lessons/{first['id']}/").status_code == 409
    report = api.get("/api/statistics/?start=2027-01-01&end=2027-01-31").data
    assert {key: report[key] for key in ("received", "earned", "expected", "outstanding", "hours")} == {
        "received": "80.00", "earned": "90.00", "expected": "0.00", "outstanding": "20.00", "hours": "3.00",
    }
    edited = api.patch(f"/api/payments/{payment.data['id']}/", {"amount": "60"}, format="json")
    assert edited.status_code == 400


def test_uuid_collision_preserves_record(api):
    payload = {"id": str(uuid4()), "first_name": "Anna", "last_name": "Rossi",
               "hourly_rate": "30.00"}
    assert api.post("/api/clients/", payload, format="json").status_code == 201
    assert api.post("/api/clients/", payload, format="json").status_code == 409
    assert len(api.get("/api/clients/").data) == 1


def test_settle_lesson_records_only_the_remaining_balance(api, django_user_model):
    cid = student(api)["id"]
    row = lesson(api, cid).data
    lesson_id = row["id"]
    url = f"/api/lessons/{lesson_id}/settle/"
    payment = api.post("/api/payments/", {
        "client": cid, "amount": "10.00", "method": "cash",
        "allocations": [{"lesson": lesson_id, "amount": "10.00"}],
    }, format="json")
    assert payment.status_code == 201
    assert api.post(url, {"method": "transfer", "amount": "45.00"}, format="json").status_code == 400
    other = APIClient()
    other.force_login(django_user_model.objects.create_user(username="other-tutor"))
    assert other.post(url, {"method": "transfer", "amount": "35.00"}, format="json").status_code == 404

    payload = {"method": "transfer", "amount": "35.00"}
    settled = api.post(url, payload, format="json")
    assert settled.status_code == 201, settled.data
    assert settled.data["amount"] == "35.00"
    assert settled.data["allocations"] == [{"lesson": str(lesson_id), "amount": "35.00"}]
    assert api.post(url, payload, format="json").status_code == 204
    assert len(api.get("/api/payments/").data) == 2
    updated = api.get(f"/api/lessons/{lesson_id}/").data
    assert updated["payment_status"] == "paid"
    assert updated["status"] == "scheduled"


@pytest.mark.parametrize("remember", [False, True])
def test_login_session_persistence(client, django_user_model, settings, remember):
    from django.test import Client

    django_user_model.objects.create_user(username="pwa-tutor", password="pwa-test-password")
    credentials = {"username": "pwa-tutor", "password": "pwa-test-password"}
    if remember:
        credentials["remember"] = "on"
    response = client.post("/login/", credentials)
    assert response.status_code == 302
    cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["httponly"]
    assert cookie["max-age"] == (30 * 24 * 60 * 60 if remember else "")
    assert client.get("/").status_code == 200
    if remember:
        reopened = Client()
        reopened.cookies[settings.SESSION_COOKIE_NAME] = cookie.value
        assert reopened.get("/").status_code == 200
        assert client.post("/logout/").status_code == 302
        assert reopened.get("/").status_code == 302


def test_single_hourly_rate_and_ninety_minute_price(api):
    client = student(api)
    cid = client["id"]
    assert not {"email", "subjects", "parent_contact", "home_rate"}.intersection(client)
    assert api.patch(f"/api/clients/{cid}/", {"rate_90": "40.00"}, format="json").status_code == 200
    base = {"client": cid, "start": "2027-01-11T15:00:00", "end": "2027-01-11T16:30:00"}
    for mode in ("online", "home"):
        scheduled = api.post("/api/lessons/", {**base, "mode": mode}, format="json")
        assert scheduled.status_code == 201, scheduled.data
        assert scheduled.data["subject"] == ""
        assert scheduled.data["rate"] == "30.00"
        assert scheduled.data["amount"] == "40.00"
        if mode == "online":
            assert api.delete(f"/api/lessons/{scheduled.data['id']}/").status_code == 204

    url = f"/api/lessons/{scheduled.data['id']}/"
    assert api.patch(f"/api/clients/{cid}/", {"hourly_rate": "60", "rate_90": "70"}, format="json").status_code == 200
    assert api.patch(url, {"notes": "Nota"}, format="json").data["amount"] == "40.00"
    assert api.patch(url, {"end": "2027-01-11T16:00:00"}, format="json").data["amount"] == "30.00"
    assert api.patch(url, {"end": base["end"], "fixed_price": "55"}, format="json").data["amount"] == "55.00"
