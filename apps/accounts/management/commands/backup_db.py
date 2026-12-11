import sqlite3
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Crea una copia consistente di SQLite, anche con WAL attivo."

    def add_arguments(self, parser) -> None:
        parser.add_argument("destination", type=Path)

    def handle(self, *args, **options) -> None:
        destination = options["destination"].resolve()
        source = Path(connection.settings_dict["NAME"]).resolve()
        if destination == source or not source.is_file():
            raise CommandError("Percorso di origine o destinazione non valido.")
        try:
            with destination.open("xb"):
                pass
        except OSError as error:
            raise CommandError("Non è stato possibile creare il file di backup.") from error
        try:
            with sqlite3.connect(source) as source_db, sqlite3.connect(destination) as backup:
                source_db.backup(backup)
                if backup.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("Verifica del backup fallita.")
        except sqlite3.Error as error:
            destination.unlink(missing_ok=True)
            raise CommandError("Backup SQLite non riuscito.") from error
        self.stdout.write(self.style.SUCCESS("Backup verificato."))
