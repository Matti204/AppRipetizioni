from datetime import datetime, time, timedelta
from pathlib import Path

import pytest
from django.utils import timezone
from playwright.sync_api import Locator, Page, expect, sync_playwright

from apps.clients.models import Client
from apps.lessons.models import Lesson

pytestmark = pytest.mark.skipif(
    not Path("static/vendor/bootstrap.css").exists(), reason="Compilare le risorse con npm run build",
)


def test_mobile_client_flow(live_server, django_user_model):
    tutor = django_user_model.objects.create_user(username="tutor", password="browser-test-password")
    client = Client.objects.create(owner=tutor, first_name="Lia", last_name="Verdi",
                                   hourly_rate=25, rate_90=32, default_minutes=45)
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    for day, hour, minutes, subject in (
        (today, 17, 60, "Fisica"), (today, 10, 60, "Matematica"), (tomorrow, 11, 45, "Inglese"),
    ):
        start = timezone.make_aware(datetime.combine(day, time(hour)))
        Lesson.objects.create(owner=tutor, client=client, subject=subject, start=start,
                              end=start + timedelta(minutes=minutes), rate=25, amount=25)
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
    agenda.get_by_role("button", name="Settimana", exact=True).click()
    week = agenda.locator(".agenda-days")
    expect(week.get_by_role("button")).to_have_count(7)
    today_cell = week.locator(f'[data-date="{today}"]')
    expect(today_cell).to_have_attribute("data-count", "2")
    expect(today_cell).to_have_attribute("aria-current", "date")
    agenda.get_by_role("button", name="Settimana successiva").click()
    expect(today_cell).to_have_count(0)
    agenda.get_by_role("button", name="Settimana precedente").click()
    expect(today_cell).to_have_attribute("aria-pressed", "true")

    agenda.get_by_role("button", name="Mese", exact=True).click()
    count = week.get_by_role("button").count()
    assert count in (28, 35, 42)
    expect(today_cell.get_by_text("2", exact=True)).to_be_visible()
    agenda.get_by_role("button", name="Mese successivo").click()
    agenda.get_by_role("button", name="Oggi", exact=True).click()
    expect(today_cell).to_have_attribute("aria-pressed", "true")
    another_day = week.locator('.agenda-day:not([aria-pressed="true"]):not(.agenda-day-outside)').first
    day = another_day.get_attribute("data-date")
    another_day.click()
    expect(agenda.locator(".day-header h3 time")).to_have_attribute("datetime", day)
    agenda.get_by_role("button", name="Oggi", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    agenda.get_by_role("button", name="Giorno", exact=True).click()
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
    expect(editor.get_by_label("Materia", exact=True)).to_have_count(0)
    editor.get_by_label("Inizio").fill("09:30")
    expect(editor.get_by_label("Fine")).to_have_value("10:15")
    editor.get_by_role("button", name="1 ora e mezza").click()
    expect(editor.get_by_label("Fine")).to_have_value("11:00")
    editor.get_by_role("button", name="Salva").click()
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Lia Verdi", "Inglese"])
    assert_agenda_alignment(agenda)
    page.set_viewport_size({"width": 1280, "height": 900})
    assert_agenda_alignment(agenda)
    page.set_viewport_size({"width": 360, "height": 780})
    page.get_by_role("button", name="Oggi", exact=True).click()
    expect(agenda.locator(".day-title time")).to_have_attribute("datetime", today)

    agenda.get_by_role("button", name="Matematica", exact=False).click()
    actions = page.get_by_role("dialog")
    assert_centered(actions, page)
    actions.get_by_role("button", name="Completata", exact=True).click()
    expect(actions.get_by_text("Completata", exact=False).filter(has_text="Da pagare")).to_be_visible()
    actions.get_by_role("button", name="Saldata", exact=True).click()
    actions.get_by_label("Metodo di pagamento").select_option(label="Bonifico")
    actions.get_by_role("button", name="Registra pagamento").click()
    expect(actions).to_be_hidden()
    expect(agenda.get_by_role("button", name="Matematica", exact=False).get_by_text("Saldata")).to_be_visible()

    agenda.get_by_role("button", name="Fisica", exact=False).click()
    edit_button = actions.get_by_role("button", name="Modifica", exact=True)
    expect(edit_button).to_have_class("btn btn-warning tap-target")
    expect(edit_button).to_have_css("touch-action", "manipulation")
    edit_button.click()
    expect(editor.get_by_label("Inizio")).to_have_value("17:00")
    editor.get_by_role("button", name="Chiudi", exact=True).click()
    agenda.get_by_role("button", name="Fisica", exact=False).click()
    page.once("dialog", lambda confirm: confirm.accept())
    actions.get_by_role("button", name="Elimina", exact=True).click()
    expect(agenda.locator(".lesson-entry strong")).to_have_text(["Matematica"])

    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Impostazioni", exact=True).click()
    page.get_by_label("Avvisami prima della lezione").select_option("60")
    expect(page.get_by_role("status").filter(has_text="Anticipo salvato")).to_be_visible()
    page.reload()
    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Impostazioni", exact=True).click()
    expect(page.get_by_label("Avvisami prima della lezione")).to_have_value("60")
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
    form.get_by_label("Tariffa oraria", exact=False).fill("25")
    form.get_by_label("Prezzo per 90 minuti", exact=False).fill("35")
    for label in ("Email", "Materie", "Contatto genitore"):
        expect(form.get_by_label(label, exact=True)).to_have_count(0)
    assert_centered(form, page)
    page.route("**/api/clients/", lambda route: route.fulfill(
        status=500, content_type="text/html", body="<h1>Server error</h1>",
    ), times=1)
    form.get_by_role("button", name="Salva").click()
    expect(form.get_by_role("alert")).to_have_text("Il server non ha completato la richiesta (HTTP 500).")
    expect(form.get_by_label("Tariffa oraria", exact=False)).to_have_value("25")
    form.get_by_role("button", name="Salva").click()
    expect(page.get_by_role("heading", name="Ada Rossi")).to_be_visible()
    ada = page.locator("#clients-panel article").filter(has_text="Ada Rossi")
    ada.get_by_role("button", name="Dettaglio").click()
    assert_centered(page.get_by_role("dialog"), page)
    page.get_by_role("dialog").get_by_role("button", name="Chiudi").click()
    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Calendario", exact=True).click()
    expect(page.locator(".fc")).to_be_visible()
    page.locator(".fc-event").filter(has_text="Matematica").click()
    expect(actions.get_by_role("heading", name="Matematica", exact=True)).to_be_visible()
    actions.get_by_role("button", name="Chiudi", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors

    expect(page.locator("script[src*='workspace.js?v=']")).to_have_count(1)
    page.route("**/api/statistics/?*", lambda route: route.fulfill(
        status=500, content_type="text/html", body="<h1>Server error</h1>",
    ), times=1)
    page.get_by_role("button", name="Apri menu").click()
    page.get_by_role("button", name="Dashboard", exact=True).click()
    report_error = page.get_by_role("alert").filter(has_text="HTTP 500")
    expect(report_error).to_be_visible()
    report_error.get_by_role("button", name="Riprova").click()
    expect(report_error).to_be_hidden()
    expect(page.locator("canvas[aria-label='Grafico degli incassi']")).to_be_visible()
    assert not errors

    manifest = page.request.get(url + "/static/manifest.webmanifest")
    assert manifest.json()["display"] == "standalone"
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    page.context.set_offline(True)
    page.reload()
    expect(page.get_by_role("heading", name="Connessione assente")).to_be_visible()

def assert_agenda_alignment(agenda: Locator) -> None:
    def bounds(locator: Locator) -> tuple[float, float]:
        box = locator.bounding_box()
        assert box is not None
        return box["y"], box["y"] + box["height"]

    def hour_line(hour: int) -> float:
        header = agenda.get_by_role("rowheader", name=f"{hour:02}:00")
        top, bottom = bounds(header.locator("span"))
        line = bounds(header.locator("..").locator(".agenda-hour"))[0]
        assert (top + bottom) / 2 == pytest.approx(line, abs=1)
        return line

    nine, ten, eleven, noon = map(hour_line, range(9, 13))
    assert eleven - ten == pytest.approx(ten - nine, abs=1)
    assert noon - eleven == pytest.approx(ten - nine, abs=1)
    start, end = bounds(agenda.get_by_role("button", name="09:30"))
    assert start == pytest.approx((nine + ten) / 2, abs=1)
    assert end == pytest.approx(eleven, abs=1)
    start, end = bounds(agenda.get_by_role("button", name="Inglese"))
    assert start == pytest.approx(eleven, abs=1)
    assert end == pytest.approx(eleven + (noon - eleven) * 0.75, abs=1)


def assert_centered(dialog, page: Page) -> None:
    expect(dialog).to_be_visible()
    box = dialog.bounding_box()
    viewport = page.viewport_size
    assert box is not None and viewport is not None
    assert abs(box["x"] + box["width"] / 2 - viewport["width"] / 2) <= 2
    assert abs(box["y"] + box["height"] / 2 - viewport["height"] / 2) <= 2
