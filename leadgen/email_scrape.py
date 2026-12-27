"""Gemeinsame E-Mail-Scrape-Logik (Impressum/Kontakt einer Firmen-Website)."""
import html
import re
from urllib.parse import unquote, urljoin, urlparse

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
MAILTO_RE = re.compile(r'mailto:([^"\'?>\s]+)', re.I)
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; contact-page-check/1.1)"}
SUBPAGES = ["/impressum", "/kontakt", "/de/impressum", "/de/kontakt",
            "/contact", "/datenschutz", "/ueber-uns"]
BAD = ("example.com", "sentry", "wix.com", "@2x", ".png", ".jpg", ".gif",
       "@sentry.io", "domain.com", "email@", "name@", "mail@mail",
       # Plattformen/Baukästen/Verzeichnisse – nie die Adresse der Firma selbst
       "@datalization.ch", "@webador.", "@webways.ch", "@cloudflare.com", "@local.ch",
       "@search.ch", "@jimdo.", "@squarespace.", "@godaddy.", "@webnode.", "privacy")

# Cloudflare-E-Mail-Schutz
CFEMAIL_RE = re.compile(r'data-cfemail="([0-9a-fA-F]+)"|/cdn-cgi/l/email-protection#([0-9a-fA-F]+)')
# „info [at] firma.ch", „info(at)firma(dot)ch", „info at firma punkt ch"
_AT = r"(?:\[at\]|\(at\)|\{at\}|\[ät\]|\(ät\)|\s+at\s+|\s*@\s*)"
_DOT = r"(?:\.|\[dot\]|\(dot\)|\[punkt\]|\(punkt\)|\s+punkt\s+|\s+dot\s+)"
OBFUSC_RE = re.compile(
    r"([a-zA-Z0-9._%+\-]+)\s*" + _AT + r"\s*([a-zA-Z0-9\-]+(?:\s*" + _DOT + r"\s*[a-zA-Z0-9\-]+)+)",
    re.I)
LINK_RE = re.compile(r'<a\s[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', re.I | re.S)
LINK_WORDS = ("kontakt", "impressum", "contact", "about", "ueber", "über", "team", "standort")
DIRECTORY_HOSTS = ("local.ch", "search.ch", "moneyhouse.ch", "facebook.com", "instagram.com",
                   "linkedin.com", "google.com", "business.site", "zefix.")
TLD_OK = re.compile(r"\.(ch|com|net|swiss|li|de|org|info|biz|at)$")


def domain(url):
    u = re.sub(r"^https?://", "", (url or "").strip().lower())
    u = u.split("/")[0].split("?")[0].split("#")[0]
    return u.removeprefix("www.")


def clean_url(url):
    url = (url or "").strip()
    if url and not url.startswith("http"):
        url = "http://" + url
    return url.rstrip("/")


def _cf_decode(hexstr):
    try:
        key = int(hexstr[:2], 16)
        return "".join(chr(int(hexstr[i:i + 2], 16) ^ key) for i in range(2, len(hexstr), 2))
    except Exception:
        return ""


def _deobfuscate(text):
    out = set()
    for user, dom in OBFUSC_RE.findall(text):
        d = re.sub(r"\s*" + _DOT + r"\s*", ".", dom, flags=re.I)
        d = re.sub(r"\s+", "", d)
        cand = f"{user}@{d}".lower()
        if EMAIL_RE.fullmatch(cand) and TLD_OK.search(cand):
            out.add(cand)
    return out


def _emails_from(page):
    # HTML-Entities dekodieren (Impressum-Verschleierung: &#x7a;&#111;… = zofingen@…)
    page = html.unescape(page)
    found = set()
    for a, b in CFEMAIL_RE.findall(page):
        dec = _cf_decode(a or b)
        if dec:
            found.add(dec.strip().lower())
    for m in MAILTO_RE.findall(page):
        found.add(unquote(m.split("?")[0]).strip().lower())
    for m in EMAIL_RE.findall(page):
        found.add(m.strip().lower())
    found |= _deobfuscate(re.sub(r"<[^>]+>", " ", page))
    return {e for e in found if e and EMAIL_RE.fullmatch(e) and not any(b in e for b in BAD)
            and not e.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"))}


def _best_email(emails, site_domain):
    if not emails:
        return ""
    same = [e for e in emails if e.split("@")[-1] == site_domain]
    pool = same or list(emails)
    for pref in ("info@", "kontakt@", "office@", "mail@", "contact@"):
        for e in pool:
            if e.startswith(pref):
                return e
    return sorted(pool, key=len)[0]


def _get(url, timeout):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    except requests.exceptions.SSLError:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True, verify=False)
    if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
        return None
    return r


def _contact_links(page, base_url):
    """Links der Startseite, die nach Kontakt/Impressum aussehen (gleiche Domain)."""
    host = urlparse(base_url).netloc.lower().removeprefix("www.")
    out = []
    for href, label in LINK_RE.findall(page):
        if href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        txt = (href + " " + re.sub(r"<[^>]+>", " ", label)).lower()
        if not any(w in txt for w in LINK_WORDS):
            continue
        url = urljoin(base_url + "/", href)
        if urlparse(url).netloc.lower().removeprefix("www.") == host and url not in out:
            out.append(url)
    return out[:6]


def scrape_site(site, timeout=8):
    """Durchsucht Startseite, verlinkte Kontakt-/Impressum-Seiten und Standardpfade
    und gibt die beste E-Mail zurück."""
    base = clean_url(site)
    if not base:
        return ""
    dom = domain(base)
    if any(x in dom for x in DIRECTORY_HOSTS):   # Verzeichnis ≠ Firmen-Website
        return ""
    home = None
    for url in [base] + (["https://" + base[7:]] if base.startswith("http://") else []):
        try:
            home = _get(url, timeout)
        except Exception:
            home = None
        if home is not None:
            break
    tried = {base}
    queue = []
    if home is not None:
        dom = domain(home.url) or dom
        email = _best_email(_emails_from(home.text), dom)
        if email:
            return email
        queue += _contact_links(home.text, home.url.rstrip("/"))
        root = re.match(r"https?://[^/]+", home.url).group(0)
    else:
        root = re.match(r"https?://[^/]+", base).group(0)
    queue += [root + sub for sub in SUBPAGES]
    for url in queue:
        if url in tried:
            continue
        tried.add(url)
        try:
            r = _get(url, timeout)
            if r is None:
                continue
            email = _best_email(_emails_from(r.text), dom)
            if email:
                return email
        except Exception:
            continue
    return ""
