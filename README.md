# Ripetizioni

Gestionale privato per clienti, lezioni e pagamenti. L'interfaccia e le date sono configurate per l'Italia. Lo stato di avanzamento e le verifiche ancora da fare sono in [PLAN.md](PLAN.md).

## Avvio locale

Servono Python 3.13 e Node.js. In PowerShell, se l'attivazione dell'ambiente virtuale è disabilitata, usa direttamente `.venv\Scripts\python.exe` e `npm.cmd`.

```sh
python -m venv .venv
pip install -r requirements-dev.txt
npm ci
npm run build
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Esegui i comandi Python e pip nell'ambiente virtuale appena creato. Per mantenere la sessione tra riavvii, copia .env.example in .env e assegna a DJANGO_SECRET_KEY una chiave generata con python -c "import secrets; print(secrets.token_urlsafe(48))". Apri http://127.0.0.1:8000 e accedi con l'account creato. Per creare un utente ordinario, usa `python manage.py shell` e il metodo Django `get_user_model().objects.create_user`. Dopo il login si apre l’agenda di oggi. Usa le frecce per cambiare giorno, il pulsante + per aggiungere una lezione e il menu per aprire anagrafica, calendario completo, pagamenti, statistiche o impostazioni. L’interfaccia usa Bootstrap. La dashboard separa incassi, ricavi maturati e valore programmato. Dal calendario puoi aprire, spostare e modificare una lezione. La tariffa oraria del cliente vale online e a domicilio. Se imposti un prezzo per 90 minuti, questo si applica alle lezioni di quella durata. Per i clienti già presenti, la vecchia tariffa online diventa la tariffa unica. Le lezioni esistenti conservano gli importi. Per una serie, imposta quante occorrenze creare e l'intervallo in settimane. Nei pagamenti puoi distribuire l'importo tra lezioni dello stesso cliente e conservare l'eccedenza come credito.

## Docker Compose

Copia `.env.example` in `.env` e avvia con `docker compose up --build -d`. Crea l'account con `docker compose exec web python manage.py createsuperuser`. Per produzione, usa `DJANGO_DEBUG=0`, imposta una chiave segreta casuale e configura gli host, le origini CSRF HTTPS e il proxy. Includi `localhost` negli host per il controllo interno di salute. Con Cloudflare Tunnel, indirizza il tunnel a `http://web:8000`, imposta `DJANGO_TRUST_PROXY=1` e avvia con `docker compose --profile tunnel up -d`. Usa il profilo tunnel soltanto dopo aver configurato HTTPS e le variabili del proxy.

Gli utenti staff trovano in Impostazioni la gestione degli account: possono creare utenti ordinari, disattivarli, riattivarli e cambiarne la password. Gli account staff e superuser non sono modificabili da questa pagina. I dati dei singoli utenti restano separati.

Crea una copia SQLite locale con `python manage.py backup_db percorso/backup.sqlite3`. In Compose puoi usare `docker compose exec web python manage.py backup_db /data/backup.sqlite3` e poi `docker compose cp web:/data/backup.sqlite3 ./backup.sqlite3`. Conserva il backup fuori dal volume. Per il ripristino, ferma tutti i processi che usano il database, conserva una copia dei file correnti e sostituisci il database con il backup in una directory priva dei vecchi sidecar WAL/SHM. Riavvia e controlla accesso e dati.

## PWA e test

### Promemoria delle lezioni

Le notifiche Web Push richiedono un sito HTTPS e un processo server sempre attivo. Su iPhone occorre iOS 16.4 o successivo, aggiungere l'app alla schermata Home, aprirla dall'icona e premere **Attiva su questo dispositivo** nelle impostazioni. Nella stessa schermata si sceglie quanto tempo prima ricevere il promemoria. Ogni dispositivo deve essere attivato separatamente.

Genera una sola coppia di chiavi con `python manage.py generate_push_keys` in un ambiente privato. Inserisci i valori prodotti in `.env` come `VAPID_PUBLIC_KEY` e `VAPID_PRIVATE_KEY`, insieme a `VAPID_SUBJECT=mailto:indirizzo@example.com` con un indirizzo di contatto reale. Conserva la chiave privata e non pubblicarla. Mantieni le stesse chiavi ai riavvii, poiché cambiarle richiede la nuova registrazione dei dispositivi.

Esegui le migrazioni e avvia una sola istanza di `python manage.py run_reminders` come processo separato sempre attivo. In Docker Compose il servizio `reminders` lo avvia automaticamente dopo le migrazioni. Il processo controlla le lezioni ogni 30 secondi e ritenta gli errori temporanei fino all'inizio della lezione. Le modifiche agli orari e alle preferenze vengono considerate al controllo successivo. Un'eventuale interruzione tra l'invio e la registrazione nel database può causare un duplicato. Il servizio non recupera promemoria di lezioni già iniziate.

Su iPhone, apri il sito HTTPS in Safari e seleziona **Condividi → Aggiungi alla schermata Home**. Apri l'app dall'icona e accedi una prima volta. Su un dispositivo personale, seleziona **Resta connesso su questo dispositivo** per mantenere la sessione per 30 giorni. L'uscita dall'app tramite **Esci** revoca la sessione. La versione attuale mostra una pagina di recupero se manca la rete. Le operazioni offline e la sincronizzazione dei dati sono ancora da implementare.

```sh
python -m playwright install chromium
python -m pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
```

Compila prima le risorse con `npm run build` per eseguire il test browser. Docker, ARM64 e installazione su un iPhone fisico richiedono gli ambienti corrispondenti.
