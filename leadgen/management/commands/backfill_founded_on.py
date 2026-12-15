"""Trägt das Gründungsdatum (HR-Tagesregister) aus Zefix nach, wo es fehlt.

Nur echte SHAB-Neugründungen (ohne Zefix-Ist-Bestand). Idempotent – läuft im
Wochenlauf vor dem FC-Report mit, damit auch Firmen ein Datum bekommen, die
Zefix beim SHAB-Pull noch nicht kannte.

    python manage.py backfill_founded_on
    python manage.py backfill_founded_on --dry-run
"""
import time

from django.core.management.base import BaseCommand

from leadgen import zefix
from leadgen.models import NewCompany


class Command(BaseCommand):
    help = "Gründungsdatum (HR-Eintrag) aus Zefix für Neugründungen nachtragen."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **o):
        if not zefix.enabled():
            self.stderr.write("Zefix nicht konfiguriert (ZEFIX_USERNAME/PASSWORD).")
            return
        qs = (NewCompany.objects.exclude(shab_id__startswith="zefix:")
              .filter(founded_on__isnull=True).exclude(uid=""))
        done = miss = 0
        for nc in qs.iterator():
            info = zefix.by_uid(nc.uid) or {}
            if not info.get("founded_on"):
                miss += 1
                continue
            if not o["dry_run"]:
                nc.founded_on = info["founded_on"]
                nc.save(update_fields=["founded_on"])
            done += 1
            time.sleep(0.2)
        self.stdout.write(self.style.SUCCESS(
            f"Gründungsdatum nachgetragen: {done}, ohne Zefix-Datum: {miss}"
            + (" (dry-run)" if o["dry_run"] else "")))
