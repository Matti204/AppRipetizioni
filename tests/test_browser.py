from datetime import datetime, time, timedelta
from pathlib import Path

import pytest
from django.utils import timezone
from playwright.sync_api import Page, expect, sync_playwright

from apps.clients.models import Client
from apps.lessons.models import Lesson

pytestmark = pytest.mark.skipif(
    not Path("static/vendor/bootstrap.css").exists(), reason="Compilare le risorse con npm run build",
)


def test_mobile_client_flow(live_server, django_user_model):
    tutor = django_user_model.objects.create_user(username="tutor", password="browser-test-password")
    client = Client.objects.create(owner=tutor, first_name="Lia", last_name="Verdi",
                                   online_rate=25, home_rate=35, default_minutes=45)
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    for day, hour, subject in ((today, 17, "Fisica"), (today, 10, "Matematica"), (tomorrow, 11, "Inglese")):
        start = timezone.make_aware(datetime.combine(day, time(hour)))
        Lesson.objects.create(owner=tutor, client=client, subject=subject, start=start,
                              end=start + timedelta(hours=1), rate=25, amount=25)
    with sync_playwright() as playwright:
        with playwright.chromium.launch() as browser:
            exercise_client_flow(browser.new_page(), live_server.url, today.isoformat(), tomorrow.isoformat())


def exercise_client_flow(page: Page, url: str, today: str, tomorrow: str) -> None:
    page.set_default_timeout(5000)
    page.set_viewport_size({"width": 360, "height": 780})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    page.locator("#id_username").fill("tutor")
    page.locator("#id_password").fill("browser-test-password")
    page.get_by_role("button", name="Accedi").click()
    expect(page.get_by_role("heading", name="Agenda", exact=True)).to_be_visible()
    expect(page.locator("#clients-panel")).to_be_hidden()
    expect(page.get_by_role("navigation", include_hidden=True)).to_be_hidden()
    agenda = page.get_by_role("region", name="Agenda giornaliera")
    expect(agenda.locator(".day-title time")).to_have_attribute("datetime", today)
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Matematica", "Fisica"])
    expect(agenda.get_by_role("row", name="10:00", exact=False)).to_contain_text("Matematica")
    page.get_by_role("button", name="Giorno successivo").click()
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Inglese"])
    page.get_by_role("button", name="Giorno precedente").click()
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Matematica", "Fisica"])
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    page.get_by_role("button", name="Giorno successivo").click()
    page.get_by_role("button", name="Aggiungi lezione").click()
    editor = page.get_by_role("dialog")
    expect(editor.get_by_label("Giorno")).to_have_value(tomorrow)
    editor.get_by_label("Cliente", exact=True).select_option(label="Lia Verdi")
    editor.get_by_label("Materia").fill("Chimica")
    editor.get_by_label("Inizio").fill("09:30")
    expect(editor.get_by_label("Fine")).to_have_value("10:15")
    editor.get_by_role("button", name="Salva").click()
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Chimica", "Inglese"])
    page.get_by_role("button", name="Oggi", exact=True).click()
    expect(agenda.locator(".day-title time")).to_have_attribute("datetime", today)

    agenda.get_by_role("button", name="Matematica", exact=False).click()
    actions = page.get_by_role("dialog")
    actions.get_by_role("button", name="Completata", exact=True).click()
    expect(actions.get_by_text("Completata", exact=False).filter(has_text="Da pagare")).to_be_visible()
    actions.get_by_role("button", name="Saldata", exact=True).click()
    actions.get_by_label("Metodo di pagamento").select_option(label="Bonifico")
    actions.get_by_role("button", name="Registra pagamento").click()
    expect(actions.get_by_role("button", name="Saldata", exact=True)).to_be_disabled()
    actions.get_by_role("button", name="Chiudi", exact=True).click()
    expect(agenda.get_by_role("button", name="Matematica", exact=False).get_by_text("Saldata")).to_be_visible()

    agenda.get_by_role("button", name="Fisica", exact=False).click()
    actions.get_by_role("button", name="Modifica", exact=True).click()
    expect(editor.get_by_label("Materia")).to_have_value("Fisica")
    editor.get_by_role("button", name="Chiudi", exact=True).click()
    agenda.get_by_role("button", name="Fisica", exact=False).click()
    page.once("dialog", lambda confirm: confirm.accept())
    actions.get_by_role("button", name="Elimina", exact=True).click()
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Matematica"])

    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Impostazioni", exact=True).click()
    page.get_by_role("checkbox", name="Tema scuro").check()
    expect(page.locator("html")).to_have_attribute("data-bs-theme", "dark")
    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Anagrafica clienti", exact=True).click()
    assert not errors, errors
    expect(page.get_by_role("heading", name="Anagrafica clienti", exact=True)).to_be_visible()
    page.locator("#clients-panel").get_by_role("button", name="Nuovo cliente").click()
    form = page.get_by_role("dialog")
    form.get_by_text("Nome", exact=True).locator("..").locator("input").fill("Ada")
    form.get_by_text("Cognome", exact=True).locator("..").locator("input").fill("Rossi")
    form.get_by_label("Tariffa online", exact=False).fill("25")
    form.get_by_label("Tariffa a domicilio", exact=False).fill("35")
    form.get_by_role("button", name="Salva").click()
    expect(page.get_by_role("heading", name="Ada Rossi")).to_be_visible()
    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Calendario", exact=True).click()
    expect(page.locator(".fc")).to_be_visible()
    page.locator(".fc-event").filter(has_text="Matematica").click()
    expect(actions.get_by_role("heading", name="Matematica", exact=True)).to_be_visible()
    actions.get_by_role("button", name="Chiudi", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors

    manifest = page.request.get(url + "/static/manifest.webmanifest")
    assert manifest.json()["display"] == "standalone"
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    page.context.set_offline(True)
    page.reload()
    expect(page.get_by_role("heading", name="Connessione assente")).to_be_visible()