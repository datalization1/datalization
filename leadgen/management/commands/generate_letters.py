"""Erzeugt druckfertige Serienbriefe (A4, Schweizer Fensterkuvert) für
Neugründungen OHNE E-Mail – zum Ausdrucken, von Hand unterschreiben und mit
beigelegter Visitenkarte versenden.

Verwendet die offizielle Datalization-Briefvorlage (Logo links, Slogan rechts,
Empfänger rechts fürs Fensterkuvert, Inter-Schrift eingebettet, Blocksatz) – das
Design des früheren Odoo-Erstkontakt-Briefs, jetzt lokal und self-contained.

Ausgabe: EINE HTML-Datei (ein Brief pro A4-Seite) UND – wenn Chrome vorhanden –
direkt ein PDF daneben. Sonst HTML im Browser mit ⌘P als PDF sichern.

Markiert die erzeugte Charge automatisch in Odoo (wenn konfiguriert): genau die
im PDF enthaltenen Firmen bekommen den Tag 'Brief-Kandidat' und eine
'Brief'-Nachfass-Aktivität (+7 Tage). So bleiben PDF und CRM synchron und die
Charge ist in CRM → Leads über den Tag filterbar. Opt-out mit --no-tag.
Nach dem physischen Versand die Charge mit --mark (Tag 'Brief versendet')
abschliessen, damit sie beim nächsten Lauf übersprungen wird.

    python manage.py generate_letters
    python manage.py generate_letters --bezirk-zofingen
    python manage.py generate_letters --limit 3   # Testlauf
    python manage.py generate_letters --no-tag    # ohne Odoo-Markierung
"""
import base64
import os
import shutil
import subprocess
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from leadgen import odoo_crm
from leadgen.models import NewCompany

SENT_TAG = "Brief versendet"
CAND_TAG = "Brief-Kandidat"            # markiert die vorbereitete Brief-Charge
BRIEF_ACTIVITY = "Brief"              # mail.activity.type
CRM_LEAD_MODEL_ID = 2655
LEGAL_RANK = [("aktien", 3), ("gmbh", 2), ("kollektiv", 2)]  # Rest = 1

BEZIRK_ZOFINGEN = [
    "Aarburg", "Bottenwil", "Brittnau", "Kirchleerau", "Kölliken", "Moosleerau",
    "Murgenthal", "Oftringen", "Reitnau", "Rothrist", "Safenwil", "Staffelbach",
    "Strengelbach", "Uerkheim", "Vordemwald", "Wiliberg", "Zofingen",
]
MONTHS = ["", "Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]


def _data_uri(path, mime):
    """Datei als base64-Data-URI (self-contained HTML/PDF, offline druckbar)."""
    try:
        with open(path, "rb") as f:
            return f"data:{mime};base64," + base64.b64encode(f.read()).decode()
    except OSError:
        return ""


# Offizielle Briefvorlage (= Odoo-Erstkontakt-Brief 1:1): Logo links, Slogan
# rechts, Empfänger rechts (Fensterkuvert), Inter-Schrift, Blocksatz.
_LOGO = _data_uri(os.path.join(settings.BASE_DIR, "brand", "datalization-horizontal.png"), "image/png")
_INTER = _data_uri(os.path.join(settings.BASE_DIR, "web", "static", "v2", "fonts", "inter-latin.woff2"), "font/woff2")
_FONT_FACE = (f"@font-face{{font-family:'Inter';font-style:normal;font-weight:100 900;"
              f"font-display:swap;src:url({_INTER}) format('woff2');}}" if _INTER else "")
DOT = ('<svg width="1.4mm" height="1.4mm" viewBox="0 0 10 10" '
       'style="margin-left:0.6mm;vertical-align:baseline;"><circle cx="5" cy="5" r="5" fill="#F48B2D"/></svg>')


def esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


PAGE_CSS = _FONT_FACE + """
@page { size: A4; margin: 0; }
*{box-sizing:border-box;}
body{margin:0;}
.letter{position:relative;width:210mm;height:297mm;overflow:hidden;
  padding:0 20mm 0 25mm;font-family:Inter,'Helvetica Neue',Helvetica,Arial,sans-serif;
  color:#0A0A0A;page-break-after:always;}
.letter:last-child{page-break-after:auto;}
.dl-header{position:absolute;top:15mm;left:25mm;right:20mm;}
.dl-header .dl-logo{height:9mm;display:inline-block;vertical-align:middle;}
.dl-header .dl-slogan{float:right;font-size:9.5pt;font-weight:600;
  letter-spacing:-0.01em;color:#0A0A0A;line-height:9mm;}
.dl-addr{position:absolute;top:47mm;left:118mm;width:72mm;}
.dl-addr .dl-sender{font-size:6.5pt;color:#4F4F4F;
  border-bottom:0.2mm solid #BDBDBD;padding-bottom:0.6mm;display:inline-block;}
.dl-addr .dl-recipient{font-size:10.5pt;line-height:1.45;padding-top:1.8mm;}
.dl-body{position:absolute;top:92mm;left:25mm;right:20mm;font-size:10.5pt;line-height:1.5;
  text-align:justify;-webkit-hyphens:auto;hyphens:auto;}
.dl-body .dl-date{margin-bottom:7mm;}
.dl-body .dl-subject{font-size:11pt;font-weight:700;letter-spacing:-0.01em;margin-bottom:7mm;}
.dl-body p{margin:0 0 3.6mm 0;}
.dl-body ul{margin:0 0 3.6mm 0;padding-left:5mm;}
.dl-body li{margin-bottom:0.8mm;}
.dl-body .dl-gruss{margin-top:5mm;margin-bottom:0;}
.dl-body .dl-signspace{height:12mm;}
.dl-body .dl-signer{margin:0;}
.dl-body .dl-enclosure{margin-top:6mm;font-size:9pt;}
.dl-footer{position:absolute;bottom:12mm;left:25mm;right:20mm;
  border-top:0.25mm solid #E4E4E0;padding-top:3mm;text-align:center;
  font-size:7.5pt;color:#4F4F4F;}
.dl-footer strong{color:#0A0A0A;font-weight:600;}
.dl-footer .dl-sep{color:#F48B2D;padding:0 1.4mm;}
"""


def render_letter(r, datum):
    street = " ".join(x for x in [r.street, r.house_number] if x).strip()
    firma = esc(r.name)
    return f"""<div class="letter">
  <div class="dl-header">
    <img class="dl-logo" src="{_LOGO}" alt="Datalization"/>
    <span class="dl-slogan">Einfache Lösungen schaffen{DOT}</span>
  </div>
  <div class="dl-addr">
    <span class="dl-sender">Datalization · Bärengasse 3 · 4800 Zofingen</span>
    <div class="dl-recipient">{firma}<br/>{esc(street)}<br/>{esc(r.zip_code)} {esc(r.town)}</div>
  </div>
  <div class="dl-body">
    <div class="dl-date">Zofingen, {datum}</div>
    <div class="dl-subject">Herzlichen Glückwunsch zur Gründung – und ein Angebot für Ihren Start</div>
    <p>Sehr geehrte Damen und Herren</p>
    <p>herzlichen Glückwunsch zur Gründung von <strong>{firma}</strong>. Wir haben Ihren Eintrag im
       Handelsregister (SHAB) gesehen und wünschen Ihnen einen erfolgreichen Start.</p>
    <p>Wir sind <strong>Datalization</strong> aus Zofingen und bauen für kleine Betriebe die ganze
       digitale Basis auf – von der IT bis zu den Abläufen:</p>
    <ul>
      <li><strong>IT aus einer Hand</strong>: Hardware, Software-Lizenzen, Einrichtung und
          laufender Betrieb</li>
      <li>Offerten, Rechnungen und Buchhaltung ohne Zettelwirtschaft</li>
      <li>Kundenverwaltung (CRM) – häufig mit <strong>Odoo</strong></li>
      <li>wiederkehrende Abläufe automatisieren – mehr Zeit fürs Kerngeschäft</li>
    </ul>
    <p>Gerade am Anfang spart ein durchdachtes Setup später viel Zeit und Ärger. Gerne zeigen wir Ihnen
       in einem <strong>kostenlosen 30-minütigen Erstgespräch</strong> unverbindlich, was für Ihren Betrieb
       sinnvoll ist – rufen Sie uns an (076 563 06 08) oder schreiben Sie an tihomir@datalization.ch.</p>
    <p>Meine Visitenkarte habe ich beigelegt.</p>
    <p class="dl-gruss">Freundliche Grüsse</p>
    <div class="dl-signspace"></div>
    <p class="dl-signer"><strong>Tihomir Danesic</strong><br/>Inhaber</p>
    <p class="dl-enclosure">Beilage: Visitenkarte</p>
  </div>
  <div class="dl-footer">
    <strong>Datalization</strong><span class="dl-sep">·</span>Bärengasse 3<span class="dl-sep">·</span>4800 Zofingen<span class="dl-sep">·</span>+41765630608<span class="dl-sep">·</span>tihomir@datalization.ch<span class="dl-sep">·</span>www.datalization.ch
  </div>
</div>"""


class Command(BaseCommand):
    help = "Serienbriefe (HTML/A4) für Neugründungen ohne E-Mail."

    def add_arguments(self, parser):
        parser.add_argument("--out", default="~/Downloads/Serienbrief_Neugruendungen.html")
        parser.add_argument("--bezirk-zofingen", action="store_true")
        parser.add_argument("--active-only", action="store_true", default=True)
        parser.add_argument("--limit", type=int, default=15, help="Anzahl Briefe (Default 15).")
        parser.add_argument("--mark", action="store_true",
                            help="Die erzeugten Firmen in Odoo mit 'Brief versendet' taggen, "
                                 "damit sie beim nächsten Lauf übersprungen werden.")
        parser.add_argument("--no-tag", action="store_true",
                            help="NICHT automatisch mit 'Brief-Kandidat' taggen / "
                                 "keine Nachfass-Aktivität anlegen (Standard: an, wenn Odoo aktiv).")
        parser.add_argument("--activity-days", type=int, default=7,
                            help="Fälligkeit der Nachfass-Aktivität in Tagen (Default 7).")
        parser.add_argument("--mark-sent", action="store_true",
                            help="Die erzeugte Charge LOKAL als versendet markieren "
                                 "(letter_sent_at), damit sie ohne Odoo nicht wiederkehrt.")

    @staticmethod
    def _rank(r):
        """Priorität: Telefon (Nachfass) → AG/GmbH → Bezirk Zofingen → neuste."""
        lf = (r.legal_form or "").lower()
        legal = next((v for k, v in LEGAL_RANK if k in lf), 1)
        has_phone = 1 if (r.phone or "").strip() else 0
        bezirk = 1 if r.town in BEZIRK_ZOFINGEN else 0
        pub = r.publication_date.toordinal() if hasattr(r.publication_date, "toordinal") else 0
        return (has_phone, legal, bezirk, pub)

    def _tag_candidates(self, client, records, activity_days):
        """Taggt die erzeugten Firmen mit 'Brief-Kandidat' und legt je eine
        'Brief'-Nachfass-Aktivität an (idempotent: keine doppelten Aktivitäten)."""
        ids = [r.odoo_lead_id for r in records if r.odoo_lead_id]
        if not ids:
            self.stdout.write(self.style.WARNING(
                "Keine der erzeugten Firmen hat eine Odoo-Lead-ID – nichts getaggt."))
            return

        cand_tag = client.tag_id(CAND_TAG)
        client._execute("crm.lead", "write", ids, {"tag_ids": [(4, cand_tag)]})

        at = client._execute("mail.activity.type", "search",
                             [["name", "=", BRIEF_ACTIVITY]], limit=1)
        act_type = at[0] if at else client._execute(
            "mail.activity.type", "create", {"name": BRIEF_ACTIVITY})

        deadline = (timezone.localdate() + timedelta(days=activity_days)).isoformat()
        created = 0
        for r in records:
            lead_id = r.odoo_lead_id
            if not lead_id:
                continue
            exists = client._execute("mail.activity", "search",
                                     [["res_model", "=", "crm.lead"],
                                      ["res_id", "=", lead_id],
                                      ["activity_type_id", "=", act_type]], limit=1)
            if exists:
                continue
            client._execute("mail.activity", "create", {
                "activity_type_id": act_type,
                "res_model_id": CRM_LEAD_MODEL_ID,
                "res_id": lead_id,
                "user_id": client.uid,
                "date_deadline": deadline,
                "summary": "Erstkontakt-Brief – nachfassen",
                "note": f"Neugründung {r.town}. Erstkontakt-Brief erzeugt (Stapel-PDF), "
                        f"versenden und danach telefonisch nachfassen"
                        f"{' (' + r.phone + ')' if r.phone else ''}.",
            })
            created += 1
        self.stdout.write(self.style.SUCCESS(
            f"{len(ids)} Firmen in Odoo mit '{CAND_TAG}' getaggt, "
            f"{created} Nachfass-Aktivität(en) angelegt (fällig {deadline})."))

    def handle(self, *args, **opts):
        qs = (NewCompany.objects
              .exclude(shab_id__startswith="zefix:")
              .filter(Q(email="") | Q(email__isnull=True))
              .exclude(Q(street="") | Q(street__isnull=True))
              .exclude(Q(zip_code="") | Q(zip_code__isnull=True))
              .exclude(Q(town="") | Q(town__isnull=True)))
        if opts["active_only"]:
            qs = qs.filter(zefix_status="ACTIVE")
        if opts["bezirk_zofingen"]:
            qs = qs.filter(town__in=BEZIRK_ZOFINGEN)

        # Disqualifizierte überspringen: 'Kein Interesse' (z. B. Filialen/Zweig-
        # niederlassungen grosser Firmen mit eigener Konzern-IT) und bestehende Kunden.
        qs = qs.exclude(status__in=["no_interest", "customer"])

        # Lokal bereits versendete überspringen (funktioniert ohne Odoo).
        qs = qs.filter(letter_sent_at__isnull=True)

        # Zusätzlich: bereits versendete (Odoo-Tag 'Brief versendet') überspringen
        client = None
        sent_tag = None
        if odoo_crm.enabled():
            client = odoo_crm.OdooClient()
            sent_tag = client.tag_id(SENT_TAG)
            sent_ids = client._execute("crm.lead", "search_read",
                                       [["tag_ids", "in", sent_tag]], fields=["id"])
            sent = {x["id"] for x in sent_ids}
            if sent:
                qs = qs.exclude(odoo_lead_id__in=sent)
                self.stdout.write(f"{len(sent)} bereits mit '{SENT_TAG}' getaggt → übersprungen.")

        records = sorted(qs, key=self._rank, reverse=True)[:opts["limit"]]
        if not records:
            self.stdout.write("Keine offenen Briefkandidaten.")
            return

        today = timezone.localdate()
        datum = f"{today.day}. {MONTHS[today.month]} {today.year}"
        letters = [render_letter(r, datum) for r in records]

        self.stdout.write(f"Ausgewählt ({len(records)}):")
        for r in records:
            tel = f"☎ {r.phone}" if r.phone else "(kein Tel.)"
            self.stdout.write(f"  • {r.name[:40]:40} {r.town:14} {r.legal_form[:18]:18} {tel}")

        if opts["mark"] and client:
            ids = [r.odoo_lead_id for r in records if r.odoo_lead_id]
            if ids:
                client._execute("crm.lead", "write", ids, {"tag_ids": [(4, sent_tag)]})
                self.stdout.write(self.style.SUCCESS(
                    f"{len(ids)} Firmen in Odoo mit '{SENT_TAG}' getaggt."))

        # Vorbereitete Charge in Odoo markieren: Tag 'Brief-Kandidat' + Nachfass-
        # Aktivität auf genau den erzeugten Firmen (so bleiben PDF und Odoo synchron).
        if client and not opts["no_tag"]:
            self._tag_candidates(client, records, opts["activity_days"])

        html = (f"<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'>"
                f"<title>Serienbrief Neugründungen</title><style>{PAGE_CSS}</style></head>"
                f"<body>{''.join(letters)}</body></html>")

        # Lokale Versand-Markierung (ersetzt den Odoo-Tag, läuft ohne API).
        if opts["mark_sent"]:
            now = timezone.now()
            for r in records:
                r.letter_sent_at = now
            NewCompany.objects.bulk_update(records, ["letter_sent_at"])
            self.stdout.write(self.style.SUCCESS(
                f"{len(records)} Firmen lokal als versendet markiert (letter_sent_at)."))

        out = os.path.expanduser(opts["out"])
        with open(out, "w", encoding="utf-8") as f:
            f.write(html)
        self.stdout.write(self.style.SUCCESS(f"{len(letters)} Briefe erzeugt → {out}"))

        # Zusätzlich direkt ein PDF rendern (via Chrome headless), wenn verfügbar.
        pdf = _render_pdf(out)
        if pdf:
            self.stdout.write(self.style.SUCCESS(f"PDF erstellt → {pdf}"))
        else:
            self.stdout.write("  (kein Chrome gefunden – HTML im Browser mit ⌘P als PDF sichern)")


def _chrome_bin():
    for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium"):
        if os.path.exists(p):
            return p
    return shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")


def _render_pdf(html_path):
    """HTML → PDF via Chrome headless (A4, Ränder aus dem @page-CSS). None wenn kein Chrome."""
    chrome = _chrome_bin()
    if not chrome:
        return None
    pdf_path = os.path.splitext(html_path)[0] + ".pdf"
    try:
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf_path}", f"file://{html_path}"],
                       check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return pdf_path if os.path.exists(pdf_path) else None
    except (subprocess.SubprocessError, OSError):
        return None
