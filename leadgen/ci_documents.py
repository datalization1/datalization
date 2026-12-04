"""CI-Dokumente (Offerte/Rechnung) in exakt derselben Vorlage wie die Briefe.

Kopf (Logo + Slogan●) und Fuss stammen 1:1 aus generate_letters – damit sind
Briefe, Offerten und Rechnungen optisch identisch. Rendern passiert lokal
(HTML→PDF via Chrome), komplett ausserhalb von Odoo → keine Odoo-Zusatzkosten.
"""
from leadgen.management.commands.generate_letters import (
    PAGE_CSS, _LOGO, DOT, MONTHS, _render_pdf,
)

OFFER_CSS = """
.doc-body{position:absolute;top:84mm;left:25mm;right:20mm;font-size:10.5pt;line-height:1.5;color:#0A0A0A;}
.doc-title{font-size:13pt;font-weight:700;letter-spacing:-0.01em;margin:0 0 1mm;}
.doc-meta{color:#4F4F4F;font-size:9pt;margin-bottom:6mm;}
.doc-intro{margin:0 0 4mm;}
table.doc{width:100%;border-collapse:collapse;margin:0 0 5mm;font-size:9.5pt;}
table.doc th{text-align:left;border-bottom:0.4mm solid #0A0A0A;padding:1.6mm 1mm;font-weight:700;}
table.doc td{padding:1.6mm 1mm;border-bottom:0.2mm solid #E4E4E0;vertical-align:top;}
table.doc td.r,table.doc th.r{text-align:right;white-space:nowrap;}
table.doc tr.section td{font-weight:700;border-bottom:none;padding-top:3mm;}
table.doc tr.note td{color:#4F4F4F;border-bottom:none;font-size:9pt;}
.doc-sum{width:64mm;margin-left:auto;font-size:9.5pt;}
.doc-sum div{display:flex;justify-content:space-between;padding:1mm 1mm;}
.doc-sum .tot{border-top:0.4mm solid #0A0A0A;font-weight:700;font-size:11pt;margin-top:1mm;}
.doc-note{margin:5mm 0 0;color:#4F4F4F;font-size:9pt;}
.doc-gruss{margin-top:6mm;}
.doc-sign{margin-top:10mm;font-weight:700;}
.doc-sign span{font-weight:400;}
"""

FOOTER_HTML = ('<div class="dl-footer"><strong>Datalization</strong>'
               '<span class="dl-sep">&#183;</span>B&#228;rengasse 3'
               '<span class="dl-sep">&#183;</span>4800 Zofingen'
               '<span class="dl-sep">&#183;</span>+41765630608'
               '<span class="dl-sep">&#183;</span>tihomir@datalization.ch'
               '<span class="dl-sep">&#183;</span>www.datalization.ch</div>')


def esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def strip_html(s):
    """Odoo-HTML-Felder (z. B. sale.order.note) → Klartext."""
    import re
    if not s:
        return ""
    s = re.sub(r"<br\s*/?>", "\n", str(s), flags=re.I)
    s = re.sub(r"</p>|</div>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = (s.replace("&nbsp;", " ").replace("&amp;", "&")
          .replace("&lt;", "<").replace("&gt;", ">"))
    return "\n".join(line.strip() for line in s.splitlines()).strip()


def chf(x):
    """Schweizer Betragsformat: 6'360.00."""
    try:
        s = f"{float(x):,.2f}"
    except (TypeError, ValueError):
        return esc(x)
    return s.replace(",", "'")


def de_date(d):
    """date/ISO → '4. Dezember 2026'."""
    if not d:
        return ""
    try:
        return f"{d.day}. {MONTHS[d.month]} {d.year}"
    except AttributeError:
        p = str(d).split("-")
        return f"{int(p[2][:2])}. {MONTHS[int(p[1])]} {p[0]}" if len(p) == 3 else str(d)


def _header_addr(recipient):
    r = recipient
    rec = "<br/>".join(esc(x) for x in [
        r.get("name"), r.get("street"), f"{r.get('zip','')} {r.get('city','')}".strip(),
    ] if x and str(x).strip())
    return f"""  <div class="dl-header">
    <img class="dl-logo" src="{_LOGO}" alt="Datalization"/>
    <span class="dl-slogan">Einfache L&#246;sungen schaffen{DOT}</span>
  </div>
  <div class="dl-addr">
    <span class="dl-sender">Datalization &#183; B&#228;rengasse 3 &#183; 4800 Zofingen</span>
    <div class="dl-recipient">{rec}</div>
  </div>"""


def _rows(lines):
    out = []
    for ln in lines:
        if ln.get("is_section"):
            out.append(f'<tr class="section"><td colspan="5">{esc(ln["name"])}</td></tr>')
        elif ln.get("is_note"):
            out.append(f'<tr class="note"><td colspan="5">{esc(ln["name"])}</td></tr>')
        else:
            out.append(
                f'<tr><td>{esc(ln.get("pos",""))}</td><td>{esc(ln["name"])}</td>'
                f'<td class="r">{ln.get("qty","")}</td>'
                f'<td class="r">{chf(ln["price_unit"])}</td>'
                f'<td class="r">{chf(ln["subtotal"])}</td></tr>')
    return "".join(out)


def render_document(data):
    """Rendert Offerte ODER Rechnung (gleiche Vorlage). `data` siehe generate_offer."""
    cur = data.get("currency", "CHF")
    sums = [("Zwischensumme", chf(data["amount_untaxed"]))]
    if data.get("amount_tax"):
        sums.append((data.get("tax_label", "MwSt"), chf(data["amount_tax"])))
    sum_rows = "".join(f'<div><span>{esc(a)}</span><span>{b}</span></div>' for a, b in sums)

    intro = data.get("intro") or "Sehr geehrte Damen und Herren"
    note = data.get("note", "")
    qr = data.get("qr_html", "")  # für Rechnungen (QR-Einzahlteil), sonst leer

    body = f"""  <div class="doc-body">
    <div class="doc-title">{esc(data['title'])}</div>
    <div class="doc-meta">Zofingen, {de_date(data.get('date'))}{(' &#183; ' + esc(data['meta_extra'])) if data.get('meta_extra') else ''}</div>
    <p class="doc-intro">{intro}</p>
    <table class="doc">
      <thead><tr><th>Pos.</th><th>Leistung</th><th class="r">Menge</th>
        <th class="r">Einzelpreis</th><th class="r">Total {esc(cur)}</th></tr></thead>
      <tbody>{_rows(data['lines'])}</tbody>
    </table>
    <div class="doc-sum">{sum_rows}
      <div class="tot"><span>Total {esc(cur)}</span><span>{chf(data['amount_total'])}</span></div>
    </div>
    {f'<p class="doc-note">{esc(note)}</p>' if note else ''}
    <p class="doc-gruss">Freundliche Gr&#252;sse</p>
    <p class="doc-sign">Tihomir Danesic<br/><span>Inhaber</span></p>
  </div>"""

    return (f"<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'>"
            f"<title>{esc(data['title'])}</title><style>{PAGE_CSS}{OFFER_CSS}</style></head>"
            f"<body><div class='page'>{_header_addr(data['recipient'])}{body}{qr}{FOOTER_HTML}</div></body></html>")


def render_to_pdf(html, out_path):
    """Schreibt HTML und rendert ein PDF daneben (Chrome). Gibt den PDF-Pfad zurück."""
    import os
    out_path = os.path.expanduser(out_path)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return _render_pdf(out_path)
