"""Führt die lokale Lead-Liste der SHAB-Neugründungen fort (Excel statt Odoo).

Die Liste wird NICHT neu erzeugt, sondern fortgeschrieben:
  - neue Firmen werden unten angehängt,
  - leere Kontaktfelder bestehender Zeilen werden ergänzt (Telefon, E-Mail,
    Website … kommen oft erst Wochen nach der Gründung dazu),
  - die Arbeitsspalten (Status, Kontaktiert am, Kanal, Notiz, Nächster Kontakt)
    und von Hand geänderte Werte bleiben unangetastet.
Spalten werden über die Überschrift gefunden – Reihenfolge ändern, Spalten
ergänzen, filtern und sortieren ist also erlaubt. Zuordnung über «Lead-ID».

    python manage.py update_lead_list                  # reports/Leads_Neugruendungen.xlsx
    python manage.py update_lead_list --out ~/Desktop/Leads.xlsx
    python manage.py update_lead_list --dry-run
"""
import os
import shutil

from django.conf import settings
from django.core.management.base import BaseCommand

from leadgen.management.commands.export_newcompanies import contact_risk, _d
from leadgen.models import NewCompany

SHEET = "Leads"
KEY = "Lead-ID"
DEFAULT_OUT = os.path.join("reports", "Leads_Neugruendungen.xlsx")

# Arbeitsspalten: gehören dir, werden nur bei neuen Zeilen vorbelegt.
WORK_COLS = ["Status", "Kontaktiert am", "Kanal", "Notiz", "Nächster Kontakt"]
STATUS_LABELS = {k: str(v) for k, v in NewCompany.STATUS_CHOICES}


def _street(r):
    return " ".join(x for x in [r.street, r.house_number] if x)


# Datenspalten: werden bei bestehenden Zeilen nur ergänzt, wenn die Zelle leer ist.
DATA_COLS = [
    ("In Liste seit", lambda r: _d(r.created_at)),
    ("Gründung", lambda r: _d(r.founded_on)),
    ("Firma", lambda r: r.name),
    ("Rechtsform", lambda r: r.legal_form),
    ("Ort", lambda r: r.town),
    ("Kanton", lambda r: r.canton),
    ("Kontakt-Risiko", contact_risk),
    ("Telefon", lambda r: r.phone),
    ("E-Mail", lambda r: r.email),
    ("Website", lambda r: r.website),
    ("Kontaktperson", lambda r: r.contact_person),
    ("Strasse", _street),
    ("PLZ", lambda r: r.zip_code),
    ("Zweck", lambda r: (r.purpose or "")[:300]),
    ("Brief versendet am", lambda r: _d(r.letter_sent_at)),
    ("UID", lambda r: r.uid),
    ("Zefix", lambda r: r.zefix_url),
]
# Diese Spalten spiegeln immer den aktuellen Stand (keine Handarbeit darin).
ALWAYS_UPDATE = {"Register-Status", "Kontakt-Risiko"}
TAIL_COLS = [("Register-Status", lambda r: r.zefix_status), (KEY, lambda r: r.shab_id)]
DATE_COLS = {"In Liste seit", "Gründung", "Brief versendet am", "Kontaktiert am",
             "Nächster Kontakt"}
WIDTHS = {"Firma": 34, "Notiz": 40, "Zweck": 50, "E-Mail": 30, "Website": 30,
          "Zefix": 30, "Strasse": 26, "Kontakt-Risiko": 18, "Status": 14}

ALL_DATA = DATA_COLS + TAIL_COLS
HEADERS = WORK_COLS + [h for h, _ in ALL_DATA]


def _records():
    """Alle echten SHAB-Neugründungen (ohne Zefix-Ist-Bestand), älteste zuerst."""
    return (NewCompany.objects.exclude(shab_id__startswith="zefix:")
            .order_by("created_at", "pk"))


def _empty(v):
    return v is None or (isinstance(v, str) and not v.strip())


class Command(BaseCommand):
    help = "Schreibt die lokale Lead-Liste (Excel) der SHAB-Neugründungen fort."

    def add_arguments(self, parser):
        parser.add_argument("--out", default="", help=f"Zielpfad (Standard: {DEFAULT_OUT}).")
        parser.add_argument("--dry-run", action="store_true", help="Nur zählen, nichts speichern.")

    def handle(self, *args, **opts):
        from openpyxl import Workbook, load_workbook
        from openpyxl.styles import Font

        out = os.path.expanduser(opts["out"]) or os.path.join(settings.BASE_DIR, DEFAULT_OUT)
        exists = os.path.exists(out)
        if exists:
            wb = load_workbook(out)
            ws = wb[SHEET] if SHEET in wb.sheetnames else wb.active
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = SHEET
            ws.append(HEADERS)
            for cell in ws[1]:
                cell.font = Font(bold=True)
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions

        # Spalten über die Überschrift finden; fehlende hinten anfügen.
        col = {}
        for c in ws[1]:
            if c.value:
                col[str(c.value).strip()] = c.column
        for h in HEADERS:
            if h not in col:
                idx = ws.max_column + 1
                ws.cell(row=1, column=idx, value=h).font = Font(bold=True)
                col[h] = idx

        rows_by_key = {}
        for row in range(2, ws.max_row + 1):
            key = ws.cell(row=row, column=col[KEY]).value
            if key:
                rows_by_key[str(key)] = row

        added = filled = 0
        for r in _records():
            row = rows_by_key.get(r.shab_id)
            if row is None:
                if r.zefix_status not in ("", "ACTIVE"):
                    continue  # schon gelöschte Firma nicht mehr neu aufnehmen
                row = ws.max_row + 1
                rows_by_key[r.shab_id] = row
                added += 1
                ws.cell(row=row, column=col["Status"], value=STATUS_LABELS.get(r.status, ""))
                for h, fn in ALL_DATA:
                    val = fn(r)
                    if not _empty(val):
                        ws.cell(row=row, column=col[h], value=val)
            else:
                changed = False
                for h, fn in ALL_DATA:
                    val = fn(r)
                    if _empty(val):
                        continue
                    cell = ws.cell(row=row, column=col[h])
                    if _empty(cell.value) or (h in ALWAYS_UPDATE and cell.value != val):
                        cell.value = val
                        changed = True
                filled += changed

        for h in DATE_COLS:
            for row in range(2, ws.max_row + 1):
                ws.cell(row=row, column=col[h]).number_format = "DD.MM.YYYY"
        if not exists:
            from openpyxl.utils import get_column_letter
            for h, idx in col.items():
                ws.column_dimensions[get_column_letter(idx)].width = WIDTHS.get(h, max(len(h) + 2, 12))
            ws.auto_filter.ref = ws.dimensions

        msg = f"Lead-Liste: {added} neu, {filled} ergänzt, {ws.max_row - 1} total → {out}"
        if opts["dry_run"]:
            self.stdout.write(f"[dry-run] {msg}")
            return
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        if exists:
            shutil.copy2(out, out[:-5] + "_vorher.xlsx")   # eine Sicherung des letzten Stands
        wb.save(out)
        self.stdout.write(self.style.SUCCESS(msg))
        self.added, self.total, self.path = added, ws.max_row - 1, out
