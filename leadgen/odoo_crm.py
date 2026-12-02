"""Odoo-CRM-Anbindung (optional): Neugründungen als crm.lead nach Odoo pushen.

Nutzt die externe Odoo-API via XML-RPC. Aktiv, sobald ODOO_URL, ODOO_DB,
ODOO_USERNAME und ODOO_API_KEY in den Settings/der .env gesetzt sind.
"""
import xmlrpc.client

from django.conf import settings
from django.utils import timezone


def _config():
    return (
        getattr(settings, "ODOO_URL", "").rstrip("/"),
        getattr(settings, "ODOO_DB", ""),
        getattr(settings, "ODOO_USERNAME", ""),
        getattr(settings, "ODOO_API_KEY", ""),
    )


def enabled():
    return all(_config())


class _TimeoutTransport(xmlrpc.client.Transport):
    def __init__(self, timeout=None, **kw):
        super().__init__(**kw)
        self._timeout = timeout

    def make_connection(self, host):
        conn = super().make_connection(host)
        if self._timeout is not None:
            conn.timeout = self._timeout
        return conn


class _TimeoutSafeTransport(xmlrpc.client.SafeTransport):
    def __init__(self, timeout=None, **kw):
        super().__init__(**kw)
        self._timeout = timeout

    def make_connection(self, host):
        conn = super().make_connection(host)
        if self._timeout is not None:
            conn.timeout = self._timeout
        return conn


class OdooClient:
    """Dünner XML-RPC-Wrapper; authentifiziert einmal pro Instanz.

    `timeout` (Sekunden) begrenzt jeden API-Call – wichtig für synchrone Aufrufe
    aus einem Web-Request (öffentliches Formular darf nie an Odoo hängen bleiben).
    """

    def __init__(self, timeout=None):
        self.url, self.db, self.user, self.key = _config()
        if not all((self.url, self.db, self.user, self.key)):
            raise RuntimeError("Odoo ist nicht konfiguriert (ODOO_URL/DB/USERNAME/API_KEY).")
        tcls = _TimeoutSafeTransport if self.url.startswith("https") else _TimeoutTransport
        common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common", allow_none=True,
                                           transport=tcls(timeout=timeout))
        self.uid = common.authenticate(self.db, self.user, self.key, {})
        if not self.uid:
            raise RuntimeError("Odoo-Authentifizierung fehlgeschlagen (Login/API-Key prüfen).")
        self.models = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object", allow_none=True,
                                                transport=tcls(timeout=timeout))
        self._country_ch = None
        self._tags = {}
        self._teams = {}

    def _execute(self, model, method, *args, **kw):
        return self.models.execute_kw(self.db, self.uid, self.key, model, method, list(args), kw)

    def country_ch_id(self):
        if self._country_ch is None:
            res = self._execute("res.country", "search", [["code", "=", "CH"]], limit=1)
            self._country_ch = res[0] if res else False
        return self._country_ch

    def tag_id(self, name):
        """ID eines crm.tag (wird bei Bedarf angelegt)."""
        if name in self._tags:
            return self._tags[name]
        res = self._execute("crm.tag", "search", [["name", "=", name]], limit=1)
        tid = res[0] if res else self._execute("crm.tag", "create", {"name": name})
        self._tags[name] = tid
        return tid

    def team_id(self, name):
        """ID eines crm.team (Verkaufsteam; wird bei Bedarf angelegt)."""
        if name in self._teams:
            return self._teams[name]
        res = self._execute("crm.team", "search", [["name", "=", name]], limit=1)
        tid = res[0] if res else self._execute("crm.team", "create", {"name": name})
        self._teams[name] = tid
        return tid

    def create_many(self, vals_list):
        """Legt mehrere crm.leads in einem API-Call an, gibt die ID-Liste zurück."""
        if not vals_list:
            return []
        ids = self._execute("crm.lead", "create", vals_list)
        return ids if isinstance(ids, (list, tuple)) else [ids]

    def broker_vals(self, company):
        """crm.lead-Werte aus einer RealEstateLead-Instanz (Monekey)."""
        desc = "\n".join(x for x in [
            f"Website: {company.website}" if company.website else "",
            f"Quelle: {company.source_url}" if company.source_url else "",
            f"Marktplatz: {company.marketplace}" if company.marketplace else "",
        ] if x)
        return {
            "name": f"{company.name} – Immobilien (Monekey)",
            "type": "lead",
            "partner_name": company.name,
            "street": company.street or False,
            "zip": company.zip_code or False,
            "city": company.city or False,
            "country_id": self.country_ch_id() or False,
            "phone": company.phone or False,
            "email_from": company.email or False,
            "website": company.website or False,
            "description": desc or False,
            "tag_ids": [(6, 0, [self.tag_id("Monekey")])],
        }

    def create_broker_lead(self, company):
        return self._execute("crm.lead", "create", self.broker_vals(company))

    def acq_vals(self, company):
        """crm.lead-Werte aus einer AcquisitionLead-Instanz.

        Tag richtet sich nach der Prio (A/B/C → Datalization, sonst
        Monekey/Partner). Odoo-Priorität wird aus A/B/C abgeleitet.
        """
        prio = (company.priority or "").strip().lower()
        tag = {"monekey": "Monekey", "partner": "Partner"}.get(prio, "Datalization")
        odoo_prio = {"a": "3", "b": "2", "c": "1"}.get(prio, "0")
        street = company.address.rsplit(",", 1)[0].strip() if company.address else ""
        desc = "\n".join(x for x in [
            f"Segment: {company.segment}" if company.segment else "",
            f"Grösse: {company.size_note}" if company.size_note else "",
            f"Mitarbeitende: {company.employees}" if company.employees else "",
            f"Priorität: {company.priority}" if company.priority else "",
            f"Gesprächseinstieg: {company.approach}" if company.approach else "",
            f"Notizen: {company.notes}" if company.notes else "",
        ] if x)
        return {
            "name": f"{company.name} – {company.city}".strip(" –"),
            "type": "lead",
            "partner_name": company.name,
            "street": (street or company.address) or False,
            "city": company.city or False,
            "country_id": self.country_ch_id() or False,
            "phone": company.phone or False,
            "priority": odoo_prio,
            "description": desc or False,
            "tag_ids": [(6, 0, [self.tag_id(tag)])],
        }

    def create_acquisition_lead(self, company):
        return self._execute("crm.lead", "create", self.acq_vals(company))

    @staticmethod
    def _fmt_date(d):
        """Datum als TT.MM.JJJJ – akzeptiert date-Objekt oder ISO-String."""
        if not d:
            return ""
        try:
            return d.strftime("%d.%m.%Y")
        except AttributeError:
            s = str(d)
            parts = s.split("-")
            return f"{parts[2]}.{parts[1]}.{parts[0]}" if len(parts) == 3 else s

    def shab_vals(self, company):
        """crm.lead-Werte aus einer NewCompany-Instanz (SHAB-Neugründung)."""
        street = " ".join(x for x in [company.street, company.house_number] if x).strip()
        desc = "\n".join(x for x in [
            f"Rechtsform: {company.legal_form}" if company.legal_form else "",
            f"UID: {company.uid}" if company.uid else "",
            f"Kontaktperson: {company.contact_person}" if getattr(company, "contact_person", "") else "",
            f"Sitz: {company.seat} ({company.canton})" if company.seat else "",
            f"Gründungsdatum: {self._fmt_date(company.publication_date)}" if company.publication_date else "",
            f"Zweck: {company.purpose}" if company.purpose else "",
            f"Register-Status: {company.zefix_status}" if getattr(company, "zefix_status", "") else "",
            f"Zefix: {company.zefix_url}" if getattr(company, "zefix_url", "") else "",
            f"HR-Auszug: {company.zefix_excerpt_url}" if getattr(company, "zefix_excerpt_url", "") else "",
            f"SHAB: {company.shab_url}" if company.shab_url else "",
        ] if x)
        return {
            "name": f"{company.name} – Neugründung {company.town}".strip(),
            "type": "lead",
            "partner_name": company.name,
            "street": street or False,
            "zip": company.zip_code or False,
            "city": company.town or False,
            "country_id": self.country_ch_id() or False,
            "phone": company.phone or False,
            "email_from": company.email or False,
            "website": company.website or False,
            "description": desc or False,
            "tag_ids": [(6, 0, [self.tag_id("Datalization")])],
        }

    def region_vals(self, company):
        """crm.lead-Werte für eine Bestandsfirma der Region (Team 'Regionale
        Akquise', Tag 'Region Zofingen' – KEIN Datalization-Tag, eigener Strom)."""
        street = " ".join(x for x in [company.street, company.house_number] if x).strip()
        desc = "\n".join(x for x in [
            f"Rechtsform: {company.legal_form}" if company.legal_form else "",
            f"UID: {company.uid}" if company.uid else "",
            f"Sitz: {company.seat} ({company.canton})" if company.seat else "",
            f"Zweck: {company.purpose}" if company.purpose else "",
            f"Register-Status: {company.zefix_status}" if getattr(company, "zefix_status", "") else "",
            f"Zefix: {company.zefix_url}" if getattr(company, "zefix_url", "") else "",
        ] if x)
        return {
            "name": f"{company.name} – {company.town}".strip(),
            "type": "lead",
            "partner_name": company.name,
            "street": street or False,
            "zip": company.zip_code or False,
            "city": company.town or False,
            "country_id": self.country_ch_id() or False,
            "phone": company.phone or False,
            "email_from": company.email or False,
            "website": company.website or False,
            "description": desc or False,
            "team_id": self.team_id("Regionale Akquise"),
            "tag_ids": [(6, 0, [self.tag_id("Region Zofingen")])],
        }

    def create_lead(self, company):
        return self._execute("crm.lead", "create", self.shab_vals(company))


def push_company(company, client=None):
    """Pusht eine NewCompany nach Odoo (sofern noch nicht gepusht).

    Gibt die Odoo-Lead-ID zurück oder None. Fehler werden nach oben geworfen,
    damit der Aufrufer sie je nach Kontext behandeln/loggen kann.
    """
    if company.odoo_lead_id:
        return company.odoo_lead_id
    client = client or OdooClient()
    lead_id = client.create_lead(company)
    company.odoo_lead_id = lead_id
    company.odoo_synced_at = timezone.now()
    company.save(update_fields=["odoo_lead_id", "odoo_synced_at"])
    return lead_id


def push_broker(company, client=None):
    """Pusht eine RealEstateLead (Monekey) nach Odoo, sofern noch nicht gepusht."""
    if company.odoo_lead_id:
        return company.odoo_lead_id
    client = client or OdooClient()
    lead_id = client.create_broker_lead(company)
    company.odoo_lead_id = lead_id
    company.odoo_synced_at = timezone.now()
    company.save(update_fields=["odoo_lead_id", "odoo_synced_at"])
    return lead_id


def push_acquisition(company, client=None):
    """Pusht einen AcquisitionLead nach Odoo, sofern noch nicht gepusht."""
    if company.odoo_lead_id:
        return company.odoo_lead_id
    client = client or OdooClient()
    lead_id = client.create_acquisition_lead(company)
    company.odoo_lead_id = lead_id
    company.odoo_synced_at = timezone.now()
    company.save(update_fields=["odoo_lead_id", "odoo_synced_at"])
    return lead_id
