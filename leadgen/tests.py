import os
import tempfile

from django.core.management import call_command
from django.test import TestCase
from openpyxl import load_workbook

from leadgen.models import NewCompany


class LeadListTests(TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.out = os.path.join(self.dir, "Leads.xlsx")
        NewCompany.objects.create(shab_id="shab-1", name="Alpha GmbH", town="Zofingen",
                                  zefix_status="ACTIVE")
        NewCompany.objects.create(shab_id="zefix:CHE1", name="Bestand AG", zefix_status="ACTIVE")
        NewCompany.objects.create(shab_id="shab-2", name="Weg AG", zefix_status="CANCELLED")

    def _sheet(self):
        ws = load_workbook(self.out)["Leads"]
        head = [c.value for c in ws[1]]
        rows = [dict(zip(head, [c.value for c in r])) for r in ws.iter_rows(min_row=2)]
        return ws, head, rows

    def _run(self):
        call_command("update_lead_list", out=self.out, stdout=open(os.devnull, "w"))

    def test_creates_list_without_bestand_and_cancelled(self):
        self._run()
        _, _, rows = self._sheet()
        self.assertEqual([r["Firma"] for r in rows], ["Alpha GmbH"])
        self.assertEqual(rows[0]["Status"], "Neu")

    def test_keeps_manual_work_and_fills_gaps(self):
        self._run()
        wb = load_workbook(self.out)
        ws = wb["Leads"]
        head = [c.value for c in ws[1]]
        ws.cell(row=2, column=head.index("Notiz") + 1, value="Rückruf Montag")
        ws.cell(row=2, column=head.index("Status") + 1, value="Kontaktiert")
        ws.cell(row=2, column=head.index("Ort") + 1, value="Zofingen AG")   # von Hand korrigiert
        wb.save(self.out)

        NewCompany.objects.filter(shab_id="shab-1").update(phone="062 000 00 00", town="Oftringen")
        NewCompany.objects.create(shab_id="shab-3", name="Gamma KLG", zefix_status="ACTIVE")
        self._run()

        _, _, rows = self._sheet()
        self.assertEqual([r["Firma"] for r in rows], ["Alpha GmbH", "Gamma KLG"])
        a = rows[0]
        self.assertEqual(a["Notiz"], "Rückruf Montag")
        self.assertEqual(a["Status"], "Kontaktiert")
        self.assertEqual(a["Ort"], "Zofingen AG")
        self.assertEqual(a["Telefon"], "062 000 00 00")
        self.assertTrue(os.path.exists(os.path.join(self.dir, "Leads_vorher.xlsx")))

    def test_finds_columns_by_header_after_reorder(self):
        self._run()
        wb = load_workbook(self.out)
        ws = wb["Leads"]
        ws.insert_cols(1)
        ws.cell(row=1, column=1, value="Eigene Spalte")
        wb.save(self.out)
        NewCompany.objects.filter(shab_id="shab-1").update(email="info@alpha.ch")
        self._run()
        _, head, rows = self._sheet()
        self.assertEqual(head[0], "Eigene Spalte")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["E-Mail"], "info@alpha.ch")
