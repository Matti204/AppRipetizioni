# Regole di sviluppo

- Conservare la separazione tra modelli, servizi, selector, API e interfaccia; non introdurre dipendenze circolari.
- Isolare ogni dato per utente e validare autorizzazioni e input sul server.
- Usare Decimal per denaro e salvare tariffe e costi storici; applicare invarianti in transazioni brevi.
- Mantenere operazioni offline idempotenti, versionate e persistenti, senza perdere modifiche locali.
- Non inserire segreti nel codice né dati personali nei log.
- Usare type hints, test significativi e documentare le modifiche architetturali.
- Aggiornare PLAN.md con le sole attività effettivamente completate e verificate.
- Non dichiarare superati test non eseguiti né introdurre funzionalità fittizie.
