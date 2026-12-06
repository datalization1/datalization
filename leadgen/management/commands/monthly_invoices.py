"""Monats-Abrechnung: erzeugt pro Projekt/Kunde eine ENTWURFS-Rechnung aus den in
Odoo erfassten Timesheets (geliefert, noch nicht verrechnet) plus wiederkehrende
Fixposten (z. B. MS365-Lizenzen). Alles nur als Entwurf – prüfen, buchen, versenden
macht der Mensch. Nichts wird gebucht oder versendet.

    python manage.py monthly_invoices --dry-run      # nur anzeigen, was fakturiert würde
    python manage.py monthly_invoices                # Entwürfe erstellen
    python manage.py monthly_invoices --only replano # nur eine Gruppe

WICHTIG:
- **Einmal pro Monat** laufen lassen. Timesheets sind selbstbegrenzend (nach dem
  Entwurf ist qty_to_invoice = 0), aber die wiederkehrenden Lizenzen werden bei
  jedem Lauf um die Monatsmenge erhöht – zweimal im Monat = doppelte Lizenzmenge.
- Getrennte Rechnungen je Gruppe (replano und PCSC bewusst separat, Userwunsch).
- Mapping unten ist auf die aktuelle Odoo-Struktur (SO-Zeilen-IDs) abgestimmt;
  ändern sich die Verkaufsaufträge, Mapping anpassen. Siehe [[odoo-projekte-zeiterfassung]].
"""
from django.core.management.base import BaseCommand, CommandError

from leadgen import odoo_crm

# (Label, Kunde partner_id, [SO-Zeilen mit Timesheet-Abrechnung])
TIMESHEET_GROUPS = [
    ("Avoltx GmbH",                     47, [11]),
    ("replano (via PaperWar)",          43, [14]),
    ("Groupement PCSC (via PaperWar)",  43, [15]),
    ("PaperWar GmbH",                   43, [12]),
    ("WilsteneApp",                     70, [13]),
]
# Gruppe -> [(SO-Zeile, Monatsmenge)] für wiederkehrende Fixposten (Lizenzen).
RECURRING_LINES = {
    "Groupement PCSC (via PaperWar)": [(16, 1), (17, 3)],  # Exchange 1×, Premium 3×
}


class Command(BaseCommand):
    help = "Erzeugt monatliche Entwurfs-Rechnungen aus Timesheets + wiederkehrenden Fixposten."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="Nur anzeigen, was fakturiert würde – nichts anlegen/ändern.")
        parser.add_argument("--only", default=None,
                            help="Nur Gruppen, deren Label diesen Text enthält.")
        parser.add_argument("--no-licenses", action="store_true",
                            help="Wiederkehrende Lizenz-Posten überspringen.")

    def handle(self, *args, **opts):
        if not odoo_crm.enabled():
            raise CommandError("Odoo ist nicht konfiguriert (ODOO_URL/DB/USERNAME/API_KEY).")
        c = odoo_crm.OdooClient(timeout=90)
        dry, only = opts["dry_run"], (opts["only"] or "").lower()
        total_made, grand = [], 0.0

        for label, partner, tlines in TIMESHEET_GROUPS:
            if only and only not in label.lower():
                continue
            inv_lines, preview = [], []

            # 1) Timesheets: offene (gelieferte) Stunden fakturieren
            for sl in tlines:
                l = c._execute("sale.order.line", "read", [sl],
                               fields=["name", "qty_to_invoice", "product_id", "price_unit"])[0]
                q = l["qty_to_invoice"]
                if q and q > 0:
                    inv_lines.append((0, 0, {
                        "product_id": l["product_id"][0] if l["product_id"] else False,
                        "name": l["name"], "quantity": q, "price_unit": l["price_unit"],
                        "sale_line_ids": [(6, 0, [sl])]}))
                    preview.append(f"{q:g}×{l['price_unit']:g} = {q*l['price_unit']:.2f}  {l['name'][:40]}")

            # 2) Wiederkehrende Lizenzen: SO-Zeile um Monatsmenge erhöhen, dann fakturieren
            if not opts["no_licenses"]:
                for sl, mqty in RECURRING_LINES.get(label, []):
                    l = c._execute("sale.order.line", "read", [sl],
                                   fields=["name", "product_uom_qty", "qty_to_invoice", "product_id", "price_unit"])[0]
                    if not dry:
                        c._execute("sale.order.line", "write", [sl],
                                   {"product_uom_qty": l["product_uom_qty"] + mqty})
                        q = c._execute("sale.order.line", "read", [sl], fields=["qty_to_invoice"])[0]["qty_to_invoice"]
                    else:
                        q = mqty
                    inv_lines.append((0, 0, {
                        "product_id": l["product_id"][0] if l["product_id"] else False,
                        "name": l["name"], "quantity": q, "price_unit": l["price_unit"],
                        "sale_line_ids": [(6, 0, [sl])]}))
                    preview.append(f"{q:g}×{l['price_unit']:g} = {q*l['price_unit']:.2f}  {l['name'][:40]} (Lizenz, mtl.)")

            if not inv_lines:
                continue
            amount = sum(p[2]["quantity"] * p[2]["price_unit"] for p in inv_lines)
            grand += amount
            self.stdout.write(self.style.MIGRATE_HEADING(f"\n{label} → CHF {amount:.2f}"))
            for p in preview:
                self.stdout.write(f"   • {p}")

            if not dry:
                mid = c._execute("account.move", "create",
                                 {"move_type": "out_invoice", "partner_id": partner, "invoice_line_ids": inv_lines})
                total_made.append((label, mid, amount))
                self.stdout.write(self.style.SUCCESS(f"   → Entwurf angelegt: id {mid}"))

        self.stdout.write("")
        if dry:
            self.stdout.write(self.style.WARNING(f"DRY-RUN – nichts angelegt. Summe wäre CHF {grand:.2f}."))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"{len(total_made)} Entwurfs-Rechnung(en) erstellt, Summe CHF {grand:.2f}. "
                f"In Odoo prüfen, buchen, versenden."))
