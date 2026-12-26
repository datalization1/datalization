"""Postadresse (Strasse, Nr., PLZ) und Firmenzweck aus Zefix nachtragen, wo sie fehlen.

Der Zefix-Ist-Bestand (Okt. 2026) wurde ohne Adresse importiert. Dieser Befehl
holt sie pro UID über die Zefix-REST-API (gratis) und überschreibt nichts,
was schon gesetzt ist.

    python manage.py backfill_addresses              # alle ohne Strasse
    python manage.py backfill_addresses --limit 20
"""
from concurrent.futures import ThreadPoolExecutor, as_completed

from django.core.management.base import BaseCommand, CommandError

from leadgen import zefix
from leadgen.models import NewCompany


class Command(BaseCommand):
    help = "Trägt fehlende Postadressen aus Zefix (per UID) nach."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=0)
        parser.add_argument("--workers", type=int, default=6)

    def handle(self, *args, **opts):
        if not zefix.enabled():
            raise CommandError("ZEFIX_USERNAME/ZEFIX_PASSWORD fehlen in der .env.")
        from django.db.models import Q
        qs = NewCompany.objects.filter(Q(street="") | Q(purpose="")).exclude(uid="").order_by("pk")
        if opts["limit"]:
            qs = qs[:opts["limit"]]
        recs = list(qs)
        total = len(recs)
        self.stdout.write(f"{total} Firmen ohne Adresse …")
        done = found = 0
        batch = []
        fields = ["street", "house_number", "zip_code", "purpose"]
        with ThreadPoolExecutor(max_workers=opts["workers"]) as ex:
            futs = {ex.submit(zefix.by_uid, r.uid): r for r in recs}
            for fut in as_completed(futs):
                r = futs[fut]
                done += 1
                d = fut.result() or {}
                if d.get("street") or d.get("zip_code") or d.get("purpose"):
                    r.purpose = r.purpose or d.get("purpose", "")
                    r.street = r.street or d.get("street", "")[:160]
                    r.house_number = r.house_number or d.get("house_number", "")[:20]
                    r.zip_code = r.zip_code or d.get("zip_code", "")[:10]
                    batch.append(r)
                    found += 1
                if len(batch) >= 100:
                    NewCompany.objects.bulk_update(batch, fields)
                    batch = []
                if done % 100 == 0:
                    self.stdout.write(f"  … {done}/{total}, Adresse {found}")
        if batch:
            NewCompany.objects.bulk_update(batch, fields)
        self.stdout.write(self.style.SUCCESS(f"Adresse nachgetragen: {found}/{total}"))
