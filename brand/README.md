# Logo-Paket (kanonisch)

Dies ist die **einzige** Logo-Quelle für Datalization. Alle anderen
Logo-Varianten wurden am 26.11.2026 entfernt — bitte nur noch die Dateien hier
verwenden.

## Schreibweise

- **Firmenname im Text:** Datalization (gross)
- **Im Logo-Schriftzug:** datalization (klein) — Absicht, nicht angleichen.

## Ein Design: das offene „d" mit orangem Punkt

Es gibt genau **ein** Logo-Design. Schwarz auf hellem Grund, weiss auf dunklem
Grund. Die **dunkle Kachel** ist ausschliesslich das Favicon/App-Icon — nicht
in Nav, Footer, Briefkopf oder Signatur verwenden.

## Dateien

### Favicon & App-Icons (dunkle Kachel)
| Datei | Zweck |
|---|---|
| `favicon.ico` | Browser-Favicon |
| `datalization-icon.svg` | Favicon als Vektor |
| `datalization-icon-16/32/48/180/192/512/1024.png` | App-/Touch-Icons in allen Grössen |

### Marke — offenes „d" ohne Kachel
| Datei | Marke | Hintergrund | Einsatz |
|---|---|---|---|
| `datalization-mark-dark-1024.png` | schwarz | transparent | Auf hellem Grund (z. B. Odoo-Dokumentenlogo) |
| `datalization-mark-white.svg` / `-white-1024.png` | weiss | transparent | Auf dunklem Grund |

### Horizontale Wortmarke für Dokumente
| Datei | Marke | Hintergrund | Einsatz |
|---|---|---|---|
| `datalization-logo-odoo.png` | schwarz | transparent | **Briefkopf (verbindlich).** Gerundete Wortmarke, „d"-Marke mit orangem Punkt oben rechts, Schriftzug ganz schwarz. Das ist das Referenzdesign aus „Brief (Datalization).pdf" – `generate_letters` nutzt genau diese Datei (`_LOGO`). |
| `datalization-horizontal.svg` / `.png` | schwarz | transparent | Alternative Horizontal-Wortmarke (kantiger). Aktuell NICHT im Briefkopf. |

> Historie Briefkopf-Logo: Inter-Lockup (orange i-Punkte) war zu unruhig →
> kurz auf `datalization-horizontal` zurück → am 01.12.2026 auf das Referenz-/
> Odoo-Logo `datalization-logo-odoo.png` festgelegt, damit der Brief exakt wie
> die gewohnte Vorlage aussieht.

### Wortmarken-Lockups mit Kachel (Alternativen, Vektor)
`datalization-lockup-inter.svg` · `-poppins.svg` · `-quicksand.svg`
— Reserve für Fälle, in denen Kachel + Schriftzug zusammen gewünscht sind.
Standard ist **inter**.

### Loader / Ladeanimation
`datalization-loader-dark.svg` (heller Grund) · `datalization-loader-white.svg` (dunkler Grund)

### Google-Unternehmensprofil
`google-profil/logo-1024.png`, `google-profil/titelbild-1024x576.png`,
`google-profil/titelbild-1024x576-slogan.png` — manuell bei Google hochladen.

## Wo das Logo im Projekt verwendet wird

| Ort | Datei |
|---|---|
| **Website v2** (Favicon, Icons, Nav/Footer-Marke) | `web/static/v2/brand/*` — Kopie dieses Pakets |
| **Briefe** (`generate_letters`) | `brand/datalization-horizontal.png` |
| **Odoo-Dokumentenlayout** (ruht, Kosten) | `brand/datalization-mark-dark-1024.png` |
| **E-Mail-Signatur / Mail-Vorlagen** | `web/static/email/datalization-email-logo.png` |

## Regeln

- **Nicht verzerren** — Seitenverhältnis beibehalten.
- **Der Punkt bleibt orange** (`#F48B2D`) auf jedem Untergrund.
- **Schriftzug nicht neu setzen** — er liegt als Pfad vor (Inter SemiBold).
- **Keinen Rahmen, keinen Schatten.** Dunkle Kachel nur als Favicon/App-Icon.

## Farben

| | Hex | RGB |
|---|---|---|
| Marke schwarz | `#0A0A0A` | 10 / 10 / 10 |
| Punkt orange | `#F48B2D` | 244 / 139 / 45 |
| Marke weiss | `#FFFFFF` | 255 / 255 / 255 |

Schriftzug: **Inter SemiBold** — dieselbe Schrift wie auf der Website (SIL Open
Font License; Umwandlung in Pfade zulässig).
