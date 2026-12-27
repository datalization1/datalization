"""Zefix REST API (Handelsregister-Index) – Lookup/Anreicherung.

Aktiv, sobald ZEFIX_USERNAME/ZEFIX_PASSWORD gesetzt sind. Liefert offizielle
Firmendaten (Status, Rechtsform, Kanton, Zefix-Link, HR-Auszug-Link).
Kein Telefon/keine E-Mail (nicht im Handelsregister enthalten).
"""
import requests
from requests.auth import HTTPBasicAuth
from django.conf import settings

BASE = "https://www.zefix.admin.ch/ZefixPublicREST/api/v1"


def _auth():
    u = getattr(settings, "ZEFIX_USERNAME", "")
    p = getattr(settings, "ZEFIX_PASSWORD", "")
    return HTTPBasicAuth(u, p) if u and p else None


def enabled():
    return _auth() is not None


def _norm_uid(uid):
    return (uid or "").upper().replace("CHE-", "CHE").replace(".", "").replace("-", "").replace(" ", "")


def by_uid(uid, timeout=20):
    """Firmendetails per UID. Gibt ein dict zurück oder None."""
    auth = _auth()
    if not auth or not uid:
        return None
    try:
        r = requests.get(f"{BASE}/company/uid/{_norm_uid(uid)}", auth=auth, timeout=timeout)
        if r.status_code != 200:
            return None
        d = r.json()
        rec = d[0] if isinstance(d, list) and d else (d if isinstance(d, dict) else None)
        if not rec:
            return None
        lf = rec.get("legalForm") or {}
        # Gründungsdatum = Tagesregister-Datum der Neueintragung (sonst ältester Eintrag)
        pubs = [p for p in rec.get("sogcPub") or [] if p.get("registryOfCommerceJournalDate")]
        neu = [p for p in pubs if "(Neueintragung)" in (p.get("message") or "")]
        first = min(neu or pubs, key=lambda p: p["registryOfCommerceJournalDate"], default=None)
        addr = rec.get("address") or {}
        return {
            "street": addr.get("street") or "",
            "house_number": addr.get("houseNumber") or "",
            "zip_code": str(addr.get("swissZipCode") or ""),
            "town": addr.get("town") or addr.get("city") or "",
            "address_addon": addr.get("addon") or addr.get("careOf") or "",
            "purpose": rec.get("purpose") or "",
            "name": rec.get("name", ""),
            "status": rec.get("status", ""),
            "canton": rec.get("canton", ""),
            "legal_form_short": (lf.get("shortName") or {}).get("de", ""),
            "zefix_url": (rec.get("zefixDetailWeb") or {}).get("de", ""),
            "excerpt_url": rec.get("cantonalExcerptWeb", ""),
            "founded_on": first["registryOfCommerceJournalDate"] if first else None,
        }
    except Exception:
        return None
