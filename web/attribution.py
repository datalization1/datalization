"""Herkunft von Website-Anfragen (Lead-Attribution) – ohne Cookie, ohne Drittanbieter.

Ein kleines Skript in v3/base.html merkt sich beim ersten Seitenaufruf einer Sitzung
(sessionStorage) Einstiegsseite, verweisende Seite und Kampagnen-Parameter und hängt
sie beim Absenden eines Formulars als versteckte Felder an (dl_landing, dl_referrer,
dl_utm). Hier wird daraus serverseitig eine lesbare Herkunft bestimmt – den Werten
aus dem Browser wird dabei nicht blind vertraut (gekürzt, nur bekannte Parameter).
"""
from urllib.parse import parse_qsl, urlsplit

UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
            "gclid", "gbraid", "wbraid", "msclkid", "fbclid", "li_fat_id")

# Verweisende Domain → Herkunft (Teilstring der Domain).
REFERRERS = (
    ("google.", "Google (organisch)"),
    ("bing.", "Bing (organisch)"),
    ("duckduckgo.", "DuckDuckGo"),
    ("ecosia.", "Ecosia"),
    ("yahoo.", "Yahoo"),
    ("search.ch", "search.ch"),
    ("local.ch", "local.ch"),
    ("linkedin.", "LinkedIn"),
    ("lnkd.in", "LinkedIn"),
    ("facebook.", "Facebook"),
    ("instagram.", "Instagram"),
    ("chatgpt.com", "ChatGPT"),
    ("openai.com", "ChatGPT"),
    ("perplexity.", "Perplexity"),
    ("claude.ai", "Claude"),
    ("gemini.google", "Gemini"),
    ("copilot.microsoft", "Copilot"),
    ("odoo.com", "Odoo"),
    ("gryps.ch", "Gryps"),
)
OWN_HOSTS = ("datalization.ch", "localhost", "127.0.0.1", "herokuapp.com")


def _clip(value, n=300):
    return (value or "").strip()[:n]


def parse_utm(raw):
    """Nur bekannte Kampagnen-Parameter behalten → dict."""
    pairs = parse_qsl((raw or "").lstrip("?"), keep_blank_values=False)
    return {k: v[:100] for k, v in pairs if k in UTM_KEYS}


def classify(referrer, utm):
    """Lesbare Herkunft aus verweisender Seite und Kampagnen-Parametern."""
    src = (utm.get("utm_source") or "").lower()
    medium = (utm.get("utm_medium") or "").lower()
    if any(k in utm for k in ("gclid", "gbraid", "wbraid")) or (src == "google" and medium in ("cpc", "ppc", "paid")):
        return "Google Ads"
    if "msclkid" in utm or (src == "bing" and medium in ("cpc", "ppc", "paid")):
        return "Microsoft Ads"
    if "fbclid" in utm:
        return "Facebook"
    if "li_fat_id" in utm:
        return "LinkedIn"
    if src:
        label = utm.get("utm_source")
        return f"{label} / {utm['utm_medium']}" if utm.get("utm_medium") else label

    host = (urlsplit(referrer).hostname or "").lower() if referrer else ""
    if host and not any(host == h or host.endswith("." + h) for h in OWN_HOSTS):
        for needle, label in REFERRERS:
            if needle in host:
                return label
        return f"Verweis: {host.removeprefix('www.')}"
    return "Direkt / unbekannt"


def apply_attribution(obj, data):
    """Herkunftsfelder eines Modells (AttributionFields) aus POST-Daten füllen."""
    referrer = _clip(data.get("dl_referrer"))
    if referrer and not referrer.startswith(("http://", "https://")):
        referrer = ""
    utm = parse_utm(data.get("dl_utm"))
    obj.landing_page = _clip(data.get("dl_landing"))
    obj.referrer = referrer
    obj.utm = _clip("&".join(f"{k}={v}" for k, v in utm.items()))
    obj.source = classify(referrer, utm)[:80]
    return obj
