"""Holt Website-Kontakt- und Terminanfragen nach, die noch nicht im Odoo-CRM gelandet sind.

Normalfall: Der Push passiert direkt beim Absenden (siehe web/odoo_sync.py).
Falls Odoo dabei nicht erreichbar war, bleibt odoo_lead_id leer – dieser Befehl
pusht solche Anfragen nachträglich. Ideal als kleiner Cron (z. B. stündlich).

    python manage.py push_unsynced_contacts            # letzte 7 Tage
    python manage.py push_unsynced_contacts --days 30
    python manage.py push_unsynced_contacts --all
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from web.models import ContactMessage, StartRequest
from web.odoo_sync import push_booking, push_contact
from leadgen import odoo_crm


class Command(BaseCommand):
    help = "Pusht noch nicht synchronisierte Website-Kontaktanfragen ins Odoo-CRM."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7,
                            help="Nur Anfragen der letzten N Tage (Default 7).")
        parser.add_argument("--all", action="store_true",
                            help="Alle offenen Anfragen, ohne Zeitgrenze.")

    def handle(self, *args, **opts):
        if not odoo_crm.enabled():
            self.stdout.write(self.style.WARNING(
                "Odoo nicht konfiguriert (ODOO_URL/DB/USERNAME/API_KEY fehlen) – nichts getan."))
            return

        since = None if opts["all"] else timezone.now() - timedelta(days=opts["days"])
        items = []
        for model, push in ((ContactMessage, push_contact), (StartRequest, push_booking)):
            qs = model.objects.filter(odoo_lead_id__isnull=True)
            if since:
                qs = qs.filter(created__gte=since)
            items += [(obj, push) for obj in qs]
        items.sort(key=lambda t: t[0].created)

        total = len(items)
        if not total:
            self.stdout.write("Keine offenen Anfragen – alles synchron.")
            return

        ok = fail = 0
        for msg, push in items:
            try:
                lead_id = push(msg)
                if lead_id:
                    ok += 1
                    self.stdout.write(f"  ✓ {msg.email} → Odoo-Lead {lead_id}")
                else:
                    fail += 1
            except Exception as exc:  # pragma: no cover - Netz/Odoo-Fehler
                fail += 1
                self.stdout.write(self.style.ERROR(f"  ✗ {msg.email}: {exc}"))

        self.stdout.write(self.style.SUCCESS(
            f"Fertig: {ok} gepusht, {fail} offen (von {total})."))
