"""Website-Kontakt- und Terminanfragen direkt ins Odoo-CRM pushen.

Eine Anfrage über datalization.ch landet damit sofort als Chance (crm.lead,
type=opportunity) im Team „Datalization – Neu-Akquise", Phase „Neu".

Robust gedacht: Schlägt der Push fehl (Odoo nicht erreichbar, keine Zugangsdaten
auf dem Server), wird NICHTS geworfen – die Anfrage ist bereits lokal gespeichert
und per Mail raus. Nicht gepushte Anfragen holt der Befehl
``push_unsynced_contacts`` später nach.
"""
from django.utils import timezone

from leadgen import odoo_crm

DATALIZATION_TEAM = 1          # crm.team „Datalization – Neu-Akquise"
STAGE_NEU = 1                  # crm.stage „Neu"


def _origin_lines(obj):
    """Herkunft der Anfrage (web/attribution.py) als Textzeilen."""
    lines = []
    if getattr(obj, "source", ""):
        lines.append(f"Herkunft: {obj.source}")
    if getattr(obj, "landing_page", ""):
        lines.append(f"Einstiegsseite: {obj.landing_page}")
    if getattr(obj, "utm", ""):
        lines.append(f"Kampagne: {obj.utm}")
    return lines


def _base_values(obj, title, lines):
    name = (obj.company or f"{obj.first_name} {obj.last_name}").strip()
    return {
        "name": f"{title}: {name}",
        "type": "opportunity",
        "contact_name": f"{obj.first_name} {obj.last_name}".strip(),
        "partner_name": obj.company or False,
        "email_from": obj.email or False,
        "phone": obj.phone or False,
        "team_id": DATALIZATION_TEAM,
        "stage_id": STAGE_NEU,
        "description": "\n".join(lines).strip(),
    }


def _lead_values(msg):
    lines = ["Quelle: Website-Kontaktformular (datalization.ch)"]
    if msg.service:
        lines.append(f"Anliegen: {msg.service}")
    lines += _origin_lines(msg)
    lines += ["", msg.message or ""]
    return _base_values(msg, "Website-Anfrage", lines)


def _booking_values(req):
    from .views_v2 import _booking_labels   # lesbares Thema / Wunschzeit (lazy: kein Zirkelimport)
    labels = _booking_labels(req)
    lines = ["Quelle: Website – Erstgespräch-Buchung (datalization.ch)"]
    if labels.get("topic_display"):
        lines.append(f"Thema: {labels['topic_display']}")
    if labels.get("date_display"):
        lines.append(f"Wunschdatum: {labels['date_display']}")
    if labels.get("time_display"):
        lines.append(f"Wunschzeit: {labels['time_display']}")
    lines += _origin_lines(req)
    lines += ["", req.notes or ""]
    return _base_values(req, "Terminanfrage", lines)


def _push(obj, values_fn):
    """Legt eine Odoo-Chance an und merkt sich die Lead-ID am Objekt.
    Gibt die Lead-ID zurück oder None (wenn Odoo aus/nicht erreichbar). Idempotent:
    bereits gepushte Anfragen (odoo_lead_id gesetzt) werden übersprungen."""
    if obj.odoo_lead_id:
        return obj.odoo_lead_id
    if not odoo_crm.enabled():
        return None
    # Kurzes Timeout: ein langsames/abwesendes Odoo darf das Formular nicht blockieren.
    client = odoo_crm.OdooClient(timeout=6)
    lead_id = client._execute("crm.lead", "create", values_fn(obj))
    obj.odoo_lead_id = lead_id
    obj.odoo_synced_at = timezone.now()
    obj.save(update_fields=["odoo_lead_id", "odoo_synced_at"])
    return lead_id


def push_contact(msg):
    """ContactMessage → Odoo-Chance „Website-Anfrage: …"."""
    return _push(msg, _lead_values)


def push_booking(req):
    """StartRequest (Erstgespräch-Buchung) → Odoo-Chance „Terminanfrage: …"."""
    return _push(req, _booking_values)
