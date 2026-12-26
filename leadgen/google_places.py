"""Google Places API (New) – Telefon/Website-Anreicherung per Textsuche.

Aktiv, sobald GOOGLE_PLACES_API_KEY gesetzt ist. Liefert kein E-Mail.
"""
import requests
from django.conf import settings

URL = "https://places.googleapis.com/v1/places:searchText"
FIELDS = ("places.displayName,places.nationalPhoneNumber,"
          "places.internationalPhoneNumber,places.websiteUri,places.formattedAddress")


def enabled():
    return bool(getattr(settings, "GOOGLE_PLACES_API_KEY", ""))


def lookup(query, timeout=20):
    """Erste passende Firma zu einer Textsuche. Gibt dict oder None."""
    key = getattr(settings, "GOOGLE_PLACES_API_KEY", "")
    if not key or not query:
        return None
    headers = {"Content-Type": "application/json", "X-Goog-Api-Key": key,
               "X-Goog-FieldMask": FIELDS}
    body = {"textQuery": query, "regionCode": "CH", "languageCode": "de",
            "maxResultCount": 1}
    try:
        r = requests.post(URL, json=body, headers=headers, timeout=timeout)
        if r.status_code != 200:
            return {"error": f"{r.status_code}: {r.text[:200]}"}
        places = r.json().get("places") or []
        if not places:
            return None
        p = places[0]
        return {
            "name": (p.get("displayName") or {}).get("text", ""),
            "phone": p.get("nationalPhoneNumber") or p.get("internationalPhoneNumber") or "",
            "website": p.get("websiteUri") or "",
            "address": p.get("formattedAddress", ""),
        }
    except Exception as e:
        return {"error": str(e)[:200]}


# ---------------------------------------------------------------------------
# Namensprüfung: Google liefert zur Textsuche oft eine ANDERE Firma am gleichen
# Ort (gleiches Gebäude, Nachbar). Ohne diese Prüfung landen fremde Telefon-
# nummern/Websites (und davon gescrapte E-Mails) beim Lead.
import re as _re
import unicodedata as _ud
from difflib import SequenceMatcher as _SM

_STOP = {"ag", "gmbh", "sa", "sarl", "klg", "kig", "inh", "inhaber", "und", "the", "de", "la",
         "le", "du", "des", "von", "der", "die", "das", "fur", "fuer", "schweiz", "suisse",
         "swiss", "holding", "group", "gruppe", "services", "service", "company", "co", "ltd",
         "inc", "in", "liquidation", "gesellschaft", "zweigniederlassung", "filiale"}


def _variants(s):
    s = s.lower().replace("ß", "ss")
    a = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    b = "".join(c for c in _ud.normalize("NFKD", s) if not _ud.combining(c))
    return {a, b}


def _tokens(s):
    out = set()
    for v in _variants(s or ""):
        out |= {t for t in _re.split(r"[^a-z0-9]+", v) if len(t) >= 3 and t not in _STOP}
    return out


_DF = None
_NDOCS = 1


def _df():
    """Wie viele Firmennamen ein Wort enthalten (für die Gewichtung)."""
    global _DF, _NDOCS
    if _DF is None:
        from collections import Counter
        from leadgen.models import NewCompany
        c = Counter()
        names = list(NewCompany.objects.values_list("name", flat=True))
        for n in names:
            c.update(_tokens(n))
        _DF, _NDOCS = c, max(len(names), 1)
    return _DF


def _idf(t):
    import math
    return math.log((_NDOCS + 1) / (_df().get(t, 0) + 1)) + 0.5


def _compact(s):
    v = sorted(_variants(s or ""))[0]
    return "".join(t for t in _re.split(r"[^a-z0-9]+", v) if t and t not in _STOP)


def _groups(s):
    """Ein Eintrag pro Wort: (kanonische Form, Menge der Schreibvarianten ä→ae/a)."""
    s = (s or "").lower().replace("ß", "ss")
    out = {}
    for w in _re.split(r"[^a-zäöüàâéèêëïîôùûç0-9]+", s):
        if not w:
            continue
        vs = _variants(w)
        canon = w.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
        canon = "".join(c for c in _ud.normalize("NFKD", canon) if not _ud.combining(c))
        if len(canon) < 3 or canon in _STOP or any(v in _STOP for v in vs):
            continue
        out[canon] = vs | {canon}
    return out


def name_scores(company_name, other):
    """Gegenseitige Deckung (0–1) der beiden Namen, seltene Wörter gewichtet."""
    a, b = _groups(company_name), _groups(other)
    if not a or not b:
        return 0.0, 0.0
    _df()
    pool_b = set().union(*b.values()); pool_a = set().union(*a.values())

    def hit(vs, pool):
        return bool(vs & pool) or any(len(x) >= 5 and len(y) >= 5 and (x[:5] in y or y[:5] in x)
                                      for x in vs for y in pool)

    wa = sum(_idf(t) for t in a); wb = sum(_idf(t) for t in b)
    cov_a = sum(_idf(t) for t, vs in a.items() if hit(vs, pool_b)) / wa
    cov_b = sum(_idf(t) for t, vs in b.items() if hit(vs, pool_a)) / wb
    return cov_a, cov_b


def name_matches(company_name, other):
    """True, wenn `other` (Google-Name oder Domain) erkennbar zur Firma gehört.

    Seltene Wörter (Familien-/Fantasienamen) zählen viel, häufige („Bau",
    „Garage", „Immobilien", Ortsnamen) wenig; beide Namen müssen sich
    gegenseitig zu mindestens 60 % decken. Zusammengeschriebene Namen
    („EreaGroup" = „Erea Group") gelten ebenfalls als Treffer.
    """
    if not other:
        return False
    ca, cb = _compact(company_name), _compact(other)
    if len(ca) >= 4 and len(cb) >= 4 and (ca in cb or cb in ca):
        return True
    cov_a, cov_b = name_scores(company_name, other)
    return min(cov_a, cov_b) >= 0.6
