const dateFormat = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome", dateStyle: "short", timeStyle: "short",
});
const dayFormat = new Intl.DateTimeFormat("it-IT", {
  timeZone: "UTC", weekday: "long", day: "numeric", month: "long", year: "numeric",
});
const monthFormat = new Intl.DateTimeFormat("it-IT", {
  timeZone: "UTC", month: "long", year: "numeric",
});
const weekFormat = new Intl.DateTimeFormat("it-IT", {
  timeZone: "UTC", day: "numeric", month: "short", year: "numeric",
});
const agendaViews = { day: "Giorno", week: "Settimana", month: "Mese" };
const weekdays = [["Lun", "Luned?"], ["Mar", "Marted?"], ["Mer", "Mercoled?"],
  ["Gio", "Gioved?"], ["Ven", "Venerd?"], ["Sab", "Sabato"], ["Dom", "Domenica"]];

function calendarDate(day) {
  return new Date(day + "T12:00:00Z");
}

function isoDay(date) {
  return date.toISOString().slice(0, 10);
}

function minutesOfDay(local) {
  return Number(local.slice(11, 13)) * 60 + Number(local.slice(14, 16));
}

const currency = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" });
const modes = [["online", "Online"], ["home", "A domicilio"]];
const statuses = [["scheduled", "Programmata"], ["completed", "Completata"], ["cancelled", "Annullata"]];
const paymentMethods = [["cash", "Contanti"], ["transfer", "Bonifico"], ["other", "Altro"]];
const note = ["notes", "Note", "textarea"];
let calendar;
let chart;

function localInput(date) {
  const values = Object.fromEntries(new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(new Date(date)).map(part => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`;
}

function explain(value) {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(explain).join(" ");
  return Object.values(value ?? {}).map(explain).join(" ");
}

document.addEventListener("alpine:init", () => Alpine.data("workspace", () => ({
  tabs: {
    agenda: "Agenda", clients: "Anagrafica clienti", lessons: "Calendario",
    payments: "Pagamenti", dashboard: "Dashboard", analytics: "Statistiche", settings: "Impostazioni",
  },
  metrics: { received: "Incassato", earned: "Ricavi maturati", expected: "Valore programmato",
    outstanding: "Da incassare", hours: "Ore di lezione", completed: "Lezioni completate" },
  fields: {
    clients: [
      ["first_name", "Nome", "text", null, true], ["last_name", "Cognome", "text", null, true],
      ["phone", "Telefono", "tel"], ["address", "Indirizzo", "text"],
      ["hourly_rate", "Tariffa oraria (\u20ac)", "number", null, true],
      ["rate_90", "Prezzo per 90 minuti (\u20ac)", "number"],
      ["default_minutes", "Durata abituale (min)", "number", null, true],
      ["preferred_mode", "Modalit\xe0 preferita", "select", modes, true], note,
    ],
    lessons: [
      ["lessonDay", "Giorno", "date", null, true],
      ["lessonStart", "Inizio", "time", null, true], ["lessonEnd", "Fine", "time", null, true],
      ["client", "Cliente", "select", "clients", true],
      ["mode", "Modalit\u00e0", "select", modes, true],
    ],
    payments: [
      ["client", "Cliente", "select", "clients", true], ["amount", "Importo (\u20ac)", "number", null, true],
      ["date", "Data", "date", null, true],
      ["method", "Metodo", "select", paymentMethods, true],
      note,
    ],
  },
  lessonExtras: [
    ["status", "Stato", "select", statuses], ["address", "Indirizzo alternativo", "text"],
    ["rate", "Tariffa (\u20ac / ora)", "number"], ["fixed_price", "Prezzo fisso (\u20ac)", "number"],
    ["repeat_count", "Numero di lezioni nella serie", "number"],
    ["repeat_interval", "Intervallo in settimane", "number"], note,
  ],
  page: "agenda", menuOpen: false, selectedDay: localInput(new Date()).slice(0, 10), kind: "", records: { clients: [], lessons: [], payments: [] },
  agendaView: "day", agendaViews, weekdays,
  stats: {}, period: "month", start: "", end: "", busy: false, saving: false, error: "",
  notice: "", reportError: "", formError: "", query: "", archived: false, draft: {}, allocations: {}, detail: null,
  dark: localStorage.getItem("ripetizioni-theme") === "dark",
  paymentMethods, activeLessonId: null, settling: false, settlementMethod: "cash",
  lessonActionBusy: false, lessonActionError: "",
  paymentLabels: { paid: "Pagata", partial: "Pagata in parte", unpaid: "Da pagare" },
  reminderMinutes: 30, pushMessage: "", pushSettings: null,

  async init() {
    this.setTheme();
    try { await this.loadPushSettings(); } catch { /* Settings can be retried on opening. */ }
    await this.refresh();
  },
  async loadPushSettings() {
    this.pushSettings = await this.api("/api/notification-preferences/");
    this.reminderMinutes = this.pushSettings.minutes_before;
  },
  async saveReminder() {
    try {
      this.pushSettings = await this.api("/api/notification-preferences/", "PUT", { minutes_before: this.reminderMinutes });
      this.pushMessage = "Anticipo salvato.";
    } catch (error) { this.pushMessage = error.message; }
  },
  async enablePush() {
    try {
      if (!("serviceWorker" in navigator) || !("PushManager" in window) || !window.isSecureContext)
        throw new Error("Notifiche non disponibili. Usa HTTPS e, su iPhone, apri l'app dalla schermata Home.");
      if (!this.pushSettings?.configured) throw new Error("Le notifiche devono essere configurate sul server.");
      const permission = await Notification.requestPermission();
      if (permission !== "granted") throw new Error("Permesso notifiche non concesso.");
      const registration = await navigator.serviceWorker.ready;
      const key = this.pushSettings.public_key.replace(/-/g, "+").replace(/_/g, "/");
      const bytes = Uint8Array.from(atob(key + "=".repeat((4 - key.length % 4) % 4)), char => char.charCodeAt(0));
      const existing = await registration.pushManager.getSubscription();
      const subscription = existing || await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes });
      await this.api("/api/push-subscription/", "POST", subscription.toJSON());
      this.pushMessage = "Notifiche attivate su questo dispositivo.";
    } catch (error) { this.pushMessage = error.message; }
  },
  async disablePush() {
    try {
      if (!("serviceWorker" in navigator) || !("PushManager" in window)) throw new Error("Notifiche non disponibili su questo dispositivo.");
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.getSubscription();
      if (subscription) {
        await this.api("/api/push-subscription/", "DELETE", { endpoint: subscription.endpoint });
        await subscription.unsubscribe();
      }
      this.pushMessage = "Notifiche disattivate su questo dispositivo.";
    } catch (error) { this.pushMessage = error.message; }
  },
  setTheme() {
    document.documentElement.dataset.bsTheme = this.dark ? "dark" : "light";
    localStorage.setItem("ripetizioni-theme", document.documentElement.dataset.bsTheme);
  },
  euro(value) { return value == null ? "\u2014" : currency.format(Number(value)); },
  number(value) { return value == null ? "\u2014" : Number(value).toLocaleString("it-IT"); },
  today() { return localInput(new Date()).slice(0, 10); },
  dayLabel(day) {
    const label = dayFormat.format(new Date(day + "T12:00:00Z"));
    return label[0].toLocaleUpperCase("it") + label.slice(1);
  },
  timeLabel(value) { return localInput(value).slice(11); },
  get activeLesson() {
    return this.records.lessons.find(row => row.id === this.activeLessonId);
  },
  get lessonBalance() {
    if (!this.activeLesson) return 0;
    const cents = amount => Math.round(Number(amount) * 100);
    return Math.max(0, cents(this.activeLesson.amount) - cents(this.activeLesson.paid)) / 100;
  },
  lessonTitle(row) { return row?.subject || row?.client_name || "Lezione"; },
  lessonStatusLabel(value) { return statuses.find(([status]) => status === value)?.[1] || ""; },
  modeLabel(value) { return modes.find(([mode]) => mode === value)?.[1] || ""; },
  offsetDay(day, offset) {
    const date = calendarDate(day);
    date.setUTCDate(date.getUTCDate() + offset);
    return isoDay(date);
  },
  weekStart(day) {
    const weekday = calendarDate(day).getUTCDay();
    return this.offsetDay(day, -((weekday + 6) % 7));
  },
  shiftAgenda(offset) {
    if (this.agendaView === "month") {
      const current = calendarDate(this.selectedDay);
      const target = new Date(Date.UTC(current.getUTCFullYear(), current.getUTCMonth() + offset, 1, 12));
      const last = new Date(target);
      last.setUTCMonth(last.getUTCMonth() + 1, 0);
      target.setUTCDate(Math.min(current.getUTCDate(), last.getUTCDate()));
      this.selectedDay = isoDay(target);
      return;
    }
    this.selectedDay = this.offsetDay(this.selectedDay, offset * (this.agendaView === "week" ? 7 : 1));
  },
  get agendaPeriodLabel() {
    const date = calendarDate(this.selectedDay);
    if (this.agendaView === "month") {
      const label = monthFormat.format(date);
      return label[0].toLocaleUpperCase("it") + label.slice(1);
    }
    const start = this.weekStart(this.selectedDay);
    const from = calendarDate(start);
    const to = calendarDate(this.offsetDay(start, 6));
    if (typeof weekFormat.formatRange === "function") return weekFormat.formatRange(from, to);
    return weekFormat.format(from) + " ? " + weekFormat.format(to);
  },
  agendaArrowLabel(direction) {
    const labels = {
      day: ["Giorno precedente", "Giorno successivo"],
      week: ["Settimana precedente", "Settimana successiva"],
      month: ["Mese precedente", "Mese successivo"],
    };
    return labels[this.agendaView][direction > 0 ? 1 : 0];
  },
  get lessonsByDay() {
    const groups = new Map();
    for (const lesson of this.records.lessons) {
      const day = localInput(lesson.start).slice(0, 10);
      if (!groups.has(day)) groups.set(day, []);
      groups.get(day).push(lesson);
    }
    return groups;
  },
  get agendaDays() {
    if (this.agendaView === "day") return [];
    const month = this.selectedDay.slice(0, 7);
    const first = this.agendaView === "week" ? this.selectedDay : month + "-01";
    const start = this.weekStart(first);
    const groups = this.lessonsByDay;
    const today = this.today();
    let size = 7;
    if (this.agendaView === "month") {
      const last = calendarDate(first);
      last.setUTCMonth(last.getUTCMonth() + 1, 0);
      const end = this.offsetDay(this.weekStart(isoDay(last)), 6);
      size = (calendarDate(end) - calendarDate(start)) / 86400000 + 1;
    }
    return Array.from({ length: size }, (_, index) => {
      const day = this.offsetDay(start, index);
      const count = (groups.get(day) || []).filter(lesson => lesson.status !== "cancelled").length;
      return {
        day, count, number: Number(day.slice(-2)), today: day === today,
        outside: this.agendaView === "month" && !day.startsWith(month),
        label: this.dayLabel(day) + ", " + this.lessonCountLabel(count),
      };
    });
  },
  lessonCountLabel(count) {
    if (!count) return "Nessuna lezione";
    return count + (count === 1 ? " lezione" : " lezioni");
  },
  get dayLessons() {
    return (this.lessonsByDay.get(this.selectedDay) || []).sort((left, right) => new Date(left.start) - new Date(right.start));
  },
  get hourSlots() {
    const byHour = new Map();
    let columns = [];
    let lastEnd = 0;
    for (const lesson of this.dayLessons) {
      const start = minutesOfDay(localInput(lesson.start));
      const finish = localInput(lesson.end);
      const end = finish.startsWith(this.selectedDay) ? minutesOfDay(finish) : 24 * 60;
      const hour = Math.floor(start / 60);
      // Keep short buttons tappable and place overlapping cards (including cancellations) side by side.
      const duration = Math.max(1, end - start);
      if (start >= lastEnd) columns = [];
      let column = columns.findIndex(until => until <= start);
      if (column === -1) column = columns.length;
      columns[column] = start + Math.max(30, duration);
      lastEnd = Math.max(lastEnd, columns[column]);
      if (!byHour.has(hour)) byHour.set(hour, []);
      byHour.get(hour).push({ lesson, layout: { offset: start % 60, duration, column, columns } });
    }
    const first = byHour.size ? Math.max(0, Math.min(...byHour.keys()) - 1) : 8;
    const last = byHour.size ? Math.min(23, Math.max(first + 3, Math.ceil(lastEnd / 60))) : 20;
    return Array.from({ length: last - first + 1 }, (_, index) => {
      const hour = index + first;
      return { hour, lessons: byHour.get(hour) || [] };
    });
  },
  lessonStyle({ offset, duration, column, columns }) {
    return {
      top: `${offset / 60 * 100}%`, height: `${duration / 60 * 100}%`,
      left: `${column / columns.length * 100}%`, width: `${100 / columns.length}%`,
    };
  },
  newLesson() {
    this.edit("lessons", null, `${this.selectedDay}T15:00`, `${this.selectedDay}T16:00`);
  },
  dateTime(value) { return dateFormat.format(new Date(value)); },
  dateOnly(value) { return value.split("-").reverse().join("/"); },
  get visibleClients() {
    const query = this.query.trim().toLocaleLowerCase("it");
    return this.records.clients.filter(row => row.archived === this.archived &&
      [row.first_name, row.last_name, row.phone, row.address].join(" ").toLocaleLowerCase("it").includes(query));
  },
  get upcoming() {
    const today = localInput(new Date()).slice(0, 10);
    return this.records.lessons.filter(row => row.status !== "cancelled" &&
      (localInput(row.start).startsWith(today) || (row.status === "scheduled" && new Date(row.start) > new Date()))).slice(0, 10);
  },
  get clientOptions() {
    return this.records.clients.filter(row => !row.archived || row.id === this.draft.client)
      .map(row => [row.id, row.first_name + " " + row.last_name]);
  },
  get eligibleLessons() {
    return this.records.lessons.filter(row => row.client === this.draft.client && row.status !== "cancelled");
  },
  get formTitle() {
    const titles = { clients: "cliente", lessons: "lezione", payments: "pagamento" };
    return (this.draft.id ? "Modifica " : "Crea ") + (titles[this.kind] || "");
  },
  async api(path, method = "GET", data) {
    const headers = { Accept: "application/json" };
    if (method !== "GET") headers["X-CSRFToken"] = document.querySelector("[name=csrfmiddlewaretoken]").value;
    if (data) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(path, { method, headers, body: data ? JSON.stringify(data) : undefined, cache: "no-store" });
    } catch {
      throw new Error("Impossibile raggiungere il server. Controlla la connessione e riprova.");
    }
    if (response.status === 204) return null;
    const type = response.headers.get("content-type") || "";
    const serverError = `Il server non ha completato la richiesta (HTTP ${response.status}).`;
    if (!type.includes("application/json") || response.redirected) {
      if (response.status === 403 || new URL(response.url, location.href).pathname === "/login/") {
        throw new Error("Ricarica la pagina e accedi di nuovo se richiesto.");
      }
      throw new Error(serverError);
    }
    let result;
    try {
      result = await response.json();
    } catch {
      throw new Error(serverError);
    }
    if (!response.ok) throw new Error(explain(result) || serverError);
    return result;
  },
  async refresh() {
    this.busy = true;
    try {
      const entries = await Promise.all(Object.keys(this.records).map(async key => [key, await this.api("/api/" + key + "/")]));
      this.records = Object.fromEntries(entries);
      this.error = "";
      calendar?.refetchEvents();
    } catch (error) {
      this.error = error.message;
    } finally { this.busy = false; }
  },
  statsUrl() { return "/api/statistics/?start=" + this.start + "&end=" + this.end; },
  async setPeriod() {
    if (this.period === "custom") return;
    const today = localInput(new Date()).slice(0, 10);
    const from = new Date(today + "T12:00:00Z");
    const until = new Date(from);
    if (this.period === "week") {
      from.setUTCDate(from.getUTCDate() - ((from.getUTCDay() + 6) % 7));
      until.setTime(from.getTime() + 6 * 86400000);
    }
    if (this.period === "month") {
      from.setUTCDate(1);
      until.setUTCMonth(until.getUTCMonth() + 1, 0);
    }
    if (this.period === "year") {
      from.setUTCMonth(0, 1);
      until.setUTCMonth(11, 31);
    }
    this.start = from.toISOString().slice(0, 10);
    this.end = until.toISOString().slice(0, 10);
    await this.refreshReport();
  },
  async refreshReport() {
    const url = this.statsUrl();
    let stats;
    try {
      stats = await this.api(url);
    } catch (error) {
      if (url === this.statsUrl()) this.reportError = error.message;
      return;
    }
    if (url !== this.statsUrl()) return;
    this.stats = stats;
    this.reportError = "";
    try {
      const entries = Object.entries(stats.receipts);
      chart?.destroy();
      chart = new Chart(this.$refs.chart, {
        type: "bar",
        data: { labels: entries.map(([day]) => this.dateOnly(day)), datasets: [{
          label: "Incassi", data: entries.map(([, value]) => Number(value)), backgroundColor: "#6976ea", borderRadius: 4,
        }] },
        options: { maintainAspectRatio: false, plugins: { legend: { display: false } },
          scales: { y: { beginAtZero: true, ticks: { callback: value => this.euro(value) } } } },
      });
    } catch {
      this.reportError = "Il grafico degli incassi non si ? caricato. Puoi riprovare.";
    }
  },
  navigate(page) {
    this.menuOpen = false;
    this.page = page;
    if (page === "settings") this.loadPushSettings().catch(error => { this.pushMessage = error.message; });
    if (page === "lessons") this.$nextTick(() => this.showCalendar());
    if (page === "dashboard" || page === "analytics") {
      this.$nextTick(() => this.start ? this.refreshReport() : this.setPeriod());
    }
  },
  showCalendar() {
    if (calendar) { calendar.updateSize(); return; }
    calendar = new FullCalendar.Calendar(this.$refs.calendar, {
      locale: "it", timeZone: "Europe/Rome", initialView: "listWeek", height: "auto",
      headerToolbar: { left: "prev,next", center: "title", right: "today" },
      footerToolbar: { center: "timeGridDay,timeGridWeek,dayGridMonth,listWeek" },
      editable: true, selectable: true, nowIndicator: true,
      events: (_info, success) => success(this.records.lessons.map(row => ({
        id: row.id, title: row.subject ? row.subject + " \xb7 " + row.client_name : row.client_name,
        start: localInput(row.start), end: localInput(row.end), editable: row.status !== "cancelled",
        color: row.status === "cancelled" ? "#64748b" : row.status === "completed" ? "#087f67" : "#3948c9",
      }))),
      eventClick: ({ event }) => this.openLessonActions(this.records.lessons.find(row => row.id === event.id)),
      select: ({ startStr, endStr, allDay }) => {
        this.edit("lessons", null,
          allDay ? startStr + "T15:00" : startStr.slice(0, 16),
          allDay ? startStr + "T16:00" : endStr.slice(0, 16));
        calendar.unselect();
      },
      eventDrop: info => this.move(info), eventResize: info => this.move(info),
    });
    calendar.render();
  },
  openLessonActions(row) {
    if (!row) return;
    this.activeLessonId = row.id;
    this.settling = false;
    this.settlementMethod = "cash";
    this.lessonActionError = "";
    this.$refs.lessonActions.showModal();
  },
  editActiveLesson() {
    const row = this.activeLesson;
    if (!row) return;
    this.$refs.lessonActions.close();
    this.edit("lessons", row);
  },
  async runLessonAction(path, method, data, message, close = false) {
    if (this.lessonActionBusy) return;
    this.lessonActionBusy = true;
    this.lessonActionError = "";
    try {
      await this.api(path, method, data);
      this.settling = false;
      if (close) this.$refs.lessonActions.close();
      this.notice = message;
      await this.refresh();
      if (this.start) await this.refreshReport();
    } catch (error) {
      this.lessonActionError = error.message;
    } finally {
      this.lessonActionBusy = false;
    }
  },
  completeLesson() {
    const row = this.activeLesson;
    if (row?.status !== "scheduled") return;
    return this.runLessonAction("/api/lessons/" + row.id + "/", "PATCH",
      { status: "completed", version: row.version }, "Lezione completata.");
  },
  settleLesson() {
    const row = this.activeLesson;
    if (!row || row.status === "cancelled" || !this.lessonBalance) return;
    return this.runLessonAction("/api/lessons/" + row.id + "/settle/", "POST",
      { method: this.settlementMethod, amount: this.lessonBalance.toFixed(2) }, "Pagamento registrato.", true);
  },
  deleteLesson() {
    const row = this.activeLesson;
    if (!row || !confirm("Eliminare definitivamente questa lezione?")) return;
    return this.runLessonAction(this.deleteUrl("lessons", row), "DELETE", null, "Lezione eliminata.", true);
  },
  deleteUrl(kind, row) {
    return "/api/" + kind + "/" + row.id + "/?version=" + row.version;
  },
  async move(info) {
    const row = this.records.lessons.find(item => item.id === info.event.id);
    try {
      await this.api("/api/lessons/" + row.id + "/", "PATCH", {
        version: row.version, start: info.event.startStr.slice(0, 16), end: info.event.endStr.slice(0, 16),
      });
      await this.refresh();
      await this.refreshReport();
    } catch (error) { info.revert(); this.error = error.message; }
  },
  edit(kind, row = null, start = null, end = null) {
    const now = new Date();
    const defaults = {
      clients: { default_minutes: 60, preferred_mode: "online" },
      lessons: { mode: "online", status: "scheduled", start: localInput(now),
        end: localInput(new Date(now.getTime() + 3600000)), repeat_count: 1, repeat_interval: 1 },
      payments: { date: localInput(now).slice(0, 10), method: "cash" },
    };
    this.kind = kind;
    this.draft = row ? { ...row } : defaults[kind];
    this.allocations = Object.fromEntries((row?.allocations || []).map(item => [item.lesson, item.amount]));
    if (kind === "lessons") {
      const localStart = row ? localInput(row.start) : start || this.draft.start;
      const localEnd = row ? localInput(row.end) : end || this.draft.end;
      this.draft.lessonDay = localStart.slice(0, 10);
      this.draft.lessonStart = localStart.slice(11);
      this.draft.lessonEnd = localEnd.slice(11);
      this.draft.endsNextDay = localEnd.slice(0, 10) !== this.draft.lessonDay;
    }
    this.formError = "";
    this.$nextTick(() => {
      const advanced = this.$refs.editor.querySelector("details");
      if (advanced) advanced.open = false;
      if (!this.$refs.editor.open) this.$refs.editor.showModal();
    });
  },
  showClient(row) { this.detail = row; this.$refs.detail.showModal(); },
  fieldChanged(key) {
    if (key === "client" && this.kind === "payments") this.allocations = {};
    if (this.kind === "lessons" && key === "lessonEnd") this.draft.endsNextDay = false;
    if (this.kind === "lessons" && key === "lessonStart" && !this.draft.id) {
      this.suggestEnd(this.records.clients.find(row => row.id === this.draft.client)?.default_minutes || 60);
    }
    if (this.kind !== "lessons" || this.draft.id || key !== "client") return;
    const client = this.records.clients.find(row => row.id === this.draft.client);
    if (!client) return;
    this.draft.mode = client.preferred_mode;
    this.suggestEnd(client.default_minutes);
  },
  suggestEnd(minutes) {
    if (!this.draft.lessonDay || !this.draft.lessonStart) return;
    const start = new Date(`${this.draft.lessonDay}T${this.draft.lessonStart}:00Z`);
    const end = new Date(start.getTime() + minutes * 60000).toISOString();
    this.draft.lessonEnd = end.slice(11, 16);
    this.draft.endsNextDay = end.slice(0, 10) !== this.draft.lessonDay;
  },
  payload() {
    const fields = this.kind === "lessons" ? [...this.fields.lessons, ...this.lessonExtras] : this.fields[this.kind];
    const data = Object.fromEntries(fields
      .filter(([key]) => this.draft[key] !== undefined && (!this.draft.id || !key.startsWith("repeat_")))
      .map(([key]) => [key, this.draft[key]]));
    for (const key of ["rate", "repeat_count", "repeat_interval"]) {
      if (data[key] === "") delete data[key];
    }
    if (this.kind === "lessons") {
      const { lessonDay, lessonStart, lessonEnd } = data;
      if (!lessonDay || !lessonStart || !lessonEnd) throw new Error("Indica giorno, inizio e fine della lezione.");
      const endDay = this.draft.endsNextDay ? this.offsetDay(lessonDay, 1) : lessonDay;
      data.start = `${lessonDay}T${lessonStart}`;
      data.end = `${endDay}T${lessonEnd}`;
      if (data.end <= data.start) throw new Error("L’orario di fine deve seguire quello di inizio.");
      delete data.lessonDay;
      delete data.lessonStart;
      delete data.lessonEnd;
    }
    for (const key of ["fixed_price", "rate_90"]) {
      if (data[key] === "") data[key] = null;
    }
    if (this.kind === "payments") data.allocations = Object.entries(this.allocations)
      .filter(([, amount]) => Number(amount) > 0).map(([lesson, amount]) => ({ lesson, amount: String(amount) }));
    if (this.draft.id) data.version = this.draft.version;
    return data;
  },
  async save(data = null) {
    if (this.saving) return;
    this.saving = true;
    this.formError = "";
    try {
      const base = "/api/" + this.kind + "/";
      const saved = await this.api(this.draft.id ? base + this.draft.id + "/" : base,
        this.draft.id ? "PATCH" : "POST", data ?? this.payload());
      this.$refs.editor.close();
      this.notice = "Modifica salvata.";
      if (this.kind === "lessons" && this.page === "agenda") {
        this.selectedDay = localInput(saved.start).slice(0, 10);
      }
      await this.refresh();
      if (this.start) await this.refreshReport();
    } catch (error) { this.formError = error.message; }
    finally { this.saving = false; }
  },
  archive() {
    if (this.draft.archived || confirm("Archiviare questo cliente?")) {
      this.save({ archived: !this.draft.archived, version: this.draft.version });
    }
  },
  complete() { this.save({ status: "completed", version: this.draft.version }); },
  duplicate() {
    const { id, version, ...copy } = this.draft;
    this.draft = { ...copy, status: "scheduled", repeat_count: 1, repeat_interval: 1 };
  },
  async remove() {
    if (!confirm("Eliminare definitivamente questo record?")) return;
    try {
      await this.api(this.deleteUrl(this.kind, this.draft), "DELETE");
      this.$refs.editor.close();
      this.notice = "Record eliminato.";
      await this.refresh();
      if (this.start) await this.refreshReport();
    } catch (error) { this.formError = error.message; }
  },
})));
