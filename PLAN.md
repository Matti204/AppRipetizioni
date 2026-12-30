# Piano di realizzazione

Stato iniziale: progetto Django generato, privo delle applicazioni funzionali. Docker non disponibile nell'ambiente rilevato.

## Architettura e dati

Monolite Django con API DRF e template server-side; ogni dato personale è associato all'utente proprietario. SQLite è la fonte autorevole; IndexedDB conserva copie e operazioni offline per utente. I servizi gestiscono scritture transazionali e invarianti, i selector le letture. Scheduler APScheduler in processo separato con eventi persistenti e identificatori idempotenti.

Entità previste: Client (UUID, owner, contatti, tariffe e archiviazione); Lesson (UUID, owner, cliente, intervallo, tariffa storica, stato, versione e ricorrenza); Payment (UUID, owner, cliente, importo e data); PaymentAllocation (pagamento, lezione, importo); Trip (tratte, origine, destinazione, stime e valori effettivi, parametri di costo storici); Preferences (utente, veicolo, sede e preferenze); PushSubscription e ScheduledNotification; SyncOperation (utente, UUID operazione, risultato) e tombstone per eliminazioni. Tutte le operazioni monetarie usano Decimal. Le allocazioni sono validate atomicamente contro pagamento e lezione.

## Fasi e criteri di accettazione

- [ ] Fondazioni: configurazione per ambiente, dipendenze, autenticazione, separazione utenti, migrazioni e sicurezza; test autorizzazioni.
- [ ] Clienti e lezioni: CRUD, archiviazione, ricorrenze ed eccezioni, calendario, conflitti, tariffe storiche; test di dominio e API.
- [ ] Pagamenti: allocazioni parziali e multiple, anticipi e credito; test invarianti e concorrenza.
- [ ] Spostamenti: integrazioni Google configurabili, inserimento manuale, tratte senza doppio conteggio e costi storici; test con provider simulato.
- [ ] Dashboard e analisi: periodi, distinzione incassi/ricavi, grafici ed esportazione CSV; test dei calcoli.
- [ ] PWA e offline: manifest, service worker, Dexie, coda persistente per utente, idempotenza, conflitti e cancellazioni; test browser online/offline e isolamento al logout.
- [ ] Notifiche: VAPID, sottoscrizioni multiple, scheduler persistente separato, riprogrammazione e deduplicazione; test con invio simulato.
- [ ] Interfaccia italiana responsive, tema e impostazioni; test Playwright e verifica su iPhone fisico.
- [ ] Deployment: Compose ARM64, migrazioni, statici, health check, backup e ripristino; verifica effettiva Docker quando disponibile.
- [ ] Esecuzione completa dei test, migrazioni, avvio e documentazione; registrare separatamente verifiche eseguite e impedimenti.

## Avanzamento verificato

- Testo del promemoria con nome del cliente e ora locale, senza cognome. Verificato con test di invio simulato.

- Promemoria Web Push configurabili per utente, sottoscrizioni per dispositivo e processo separato per l'invio. Verificati con invio simulato isolamento, anticipo, deduplicazione, modifica e annullamento della lezione. La ricezione effettiva su iPhone e l'avvio del servizio in Docker restano da verificare.

- Cambio della propria password nelle impostazioni per tutti gli utenti autenticati, con verifica della password precedente e conservazione della sessione corrente. Test Django verificano validazione, CSRF e accesso con la nuova password.

- Gestione account nelle impostazioni riservata allo staff: elenco, creazione di utenti ordinari, attivazione, disattivazione e cambio password. Gli account staff e superuser sono protetti dalle modifiche tramite questa interfaccia. Verificati autorizzazioni, CSRF, password e accesso dopo la disattivazione con test Django; resa su dispositivo mobile fisico non verificata.

- Configurazione Django 5.2, DRF e SQLite WAL, login/logout, CSRF, isolamento tra utenti e migrazioni locali verificati. La verifica di produzione via HTTPS resta aperta.
- Clienti con ricerca, filtro, archiviazione e dettaglio con storico. Lezioni con calendario, CRUD, ricorrenze settimanali finite, eccezioni sulle singole occorrenze, sovrapposizioni e tariffa storica. I test API coprono le regole di dominio; il test browser copre creazione cliente e apertura calendario.
- Pagamenti con allocazioni, parziali, anticipi e credito residuo. Verificata la distinzione tra incassi e ricavi e il rifiuto delle allocazioni eccedenti.
- Dashboard e report di base con periodo, grafico e CSV degli incassi. Restano aggregazioni, confronti e indicatori di viaggio.
- Manifest, icone, service worker e fallback offline verificati in Chromium. Restano IndexedDB, coda e sincronizzazione e collaudo su iPhone.
- Build delle risorse, controlli Django, migrazioni e backup SQLite verificati. Compose web e migrazioni predisposto; avvio Docker e ARM64 non provati. Scheduler, Maps, spostamenti, push e pagina impostazioni ancora da implementare.
- Ultima esecuzione completa di pytest: 5 test superati, di cui uno Playwright su Chromium a 390 px con rete disattivata per la verifica del fallback.

- Aggiornamento mobile: Bootstrap 5.3, agenda giornaliera iniziale con navigazione per data, inserimento lezione dal pulsante + e menu superiore.

- Accesso PWA verificato a livello Django: opzione di sessione persistente per 30 giorni su dispositivo personale, scadenza alla chiusura senza opzione e revoca al logout. Ultima suite locale: 8 test superati. Riapertura della PWA su iPhone fisico da verificare.

- Moduli semplificati e modali centrati su telefono. Tariffa unica, prezzo per 90 minuti e creazione lezioni senza materia verificati con migrazioni locali e test API e Chromium.

- Agenda con viste Giorno, Settimana e Mese, indicatori delle lezioni e selezione delle date. Verificate navigazione e resa a 360 px in Chromium; 9 test superati.

- Agenda giornaliera con righe orarie uniformi e lezioni posizionate in base ai minuti di inizio e fine. Verificato in Chromium a 360 e 1280 px l’allineamento delle etichette e delle lezioni consecutive 09:30–11:00 e 11:00–11:45. Controlli Django senza errori e 12 test superati.
