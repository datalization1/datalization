"""Erzeugt aus einer Odoo-Offerte (sale.order) eine CI-PDF im Datalization-Layout
(gleicher Kopf/Fuss wie die Briefe). Lokal gerendert → keine Odoo-Zusatzkosten.

    python manage.py generate_offer 42
    python manage.py generate_offer 42 --out ~/Downloads/Offerte.html

Die Buchung/Nummerierung bleibt in Odoo; dieses Command macht NUR die hübsche
PDF-Ausgabe. Odoo-Daten werden nur gelesen.
"""
from django.core.management.base import BaseCommand, CommandError

from leadgen import odoo_crm
from leadgen import ci_documents as ci


class Command(BaseCommand):
    help = "Rendert eine Odoo-Offerte (sale.order) als CI-PDF."

    def add_arguments(self, parser):
        parser.add_argument("order_id", type=int, help="ID der Odoo-Offerte (sale.order).")
        parser.add_argument("--out", default="~/Downloads/Offerte.html",
                            help="Zielpfad (HTML; PDF wird daneben erzeugt).")
        parser.add_argument("--intro", default=None, help="Eigener Einleitungssatz.")

    def handle(self, *args, **opts):
        if not odoo_crm.enabled():
            raise CommandError("Odoo ist nicht konfiguriert (ODOO_URL/DB/USERNAME/API_KEY).")
        c = odoo_crm.OdooClient(timeout=30)
        oid = opts["order_id"]

        so = c._execute("sale.order", "read", [oid], fields=[
            "name", "partner_id", "date_order", "validity_date", "note",
            "amount_untaxed", "amount_tax", "amount_total", "order_line", "currency_id",
        ])
        if not so:
            raise CommandError(f"Keine sale.order mit ID {oid} gefunden.")
        so = so[0]

        partner = c._execute("res.partner", "read", [so["partner_id"][0]],
                             fields=["name", "street", "street2", "zip", "city"])[0]

        lines, pos = [], 0
        if so["order_line"]:
            for ln in c._execute("sale.order.line", "read", so["order_line"], fields=[
                "name", "product_uom_qty", "price_unit", "price_subtotal", "display_type",
            ]):
                dt = ln.get("display_type")
                if dt == "line_section":
                    lines.append({"name": ln["name"], "is_section": True})
                elif dt == "line_note":
                    lines.append({"name": ln["name"], "is_note": True})
                else:
                    pos += 1
                    qty = ln["product_uom_qty"]
                    qty = int(qty) if float(qty).is_integer() else qty
                    lines.append({
                        "pos": pos, "name": ln["name"], "qty": qty,
                        "price_unit": ln["price_unit"], "subtotal": ln["price_subtotal"],
                    })

        cur = (so["currency_id"][1] if so.get("currency_id") else "CHF")
        validity = ci.de_date(so.get("validity_date")) if so.get("validity_date") else None
        data = {
            "title": f"Offerte {so['name']}",
            "date": so.get("date_order"),
            "meta_extra": f"gültig bis {validity}" if validity else None,
            "recipient": {"name": partner.get("name"), "street": partner.get("street"),
                          "zip": partner.get("zip"), "city": partner.get("city")},
            "intro": opts["intro"] or ("Sehr geehrte Damen und Herren<br/>gerne unterbreiten "
                                        "wir Ihnen folgendes Angebot:"),
            "lines": lines,
            "amount_untaxed": so["amount_untaxed"],
            "amount_tax": so["amount_tax"],
            "tax_label": "MwSt",
            "amount_total": so["amount_total"],
            "currency": cur,
            "note": ci.strip_html(so.get("note")) or
                    "Dieses Angebot ist unverbindlich. Wir freuen uns auf die Zusammenarbeit.",
        }

        html = ci.render_document(data)
        pdf = ci.render_to_pdf(html, opts["out"])
        self.stdout.write(self.style.SUCCESS(
            f"Offerte {so['name']} für {partner.get('name')} → {pdf or opts['out']}"))
