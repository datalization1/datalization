"""Website-Kontaktanfragen direkt ins Odoo-CRM pushen.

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


def _lead_values(msg):
    name = (msg.company or f"{msg.first_name} {msg.last_name}").strip()
    lines = ["Quelle: Website-Kontaktformular (datalization.ch)"]
    if msg.service:
        lines.append(f"Anliegen: {msg.service}")
    lines += ["", msg.message or ""]
    description = "\n".join(lines).strip()
    return {
        "name": f"Website-Anfrage: {name}",
        "type": "opportunity",
        "contact_name": f"{msg.first_name} {msg.last_name}".strip(),
        "partner_name": msg.company or False,
        "email_from": msg.email or False,
        "phone": msg.phone or False,
        "team_id": DATALIZATION_TEAM,
        "stage_id": STAGE_NEU,
        "description": description,
    }


def push_contact(msg):
    """Legt für eine ContactMessage eine Odoo-Chance an und merkt sich die Lead-ID.
    Gibt die Lead-ID zurück oder None (wenn Odoo aus/nicht erreichbar). Idempotent:
    bereits gepushte Nachrichten (odoo_lead_id gesetzt) werden übersprungen."""
    if msg.odoo_lead_id:
        return msg.odoo_lead_id
    if not odoo_crm.enabled():
        return None
    # Kurzes Timeout: ein langsames/abwesendes Odoo darf das Formular nicht blockieren.
    client = odoo_crm.OdooClient(timeout=6)
    lead_id = client._execute("crm.lead", "create", _lead_values(msg))
    msg.odoo_lead_id = lead_id
    msg.odoo_synced_at = timezone.now()
    msg.save(update_fields=["odoo_lead_id", "odoo_synced_at"])
    return lead_id
