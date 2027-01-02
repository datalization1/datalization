"""
URL configuration for datalization_site project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
import json
from pathlib import Path

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns
from django.contrib.sitemaps.views import sitemap
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect
from django.utils.translation import get_language
from django.views.generic import RedirectView

from web.sitemaps import StaticViewSitemap

sitemaps = {"static": StaticViewSitemap}
ICON_DIR = Path(__file__).resolve().parent.parent / "web" / "static" / "img"

# KI-Assistenten (Entscheid 21.12.2026): Die Crawler von ChatGPT, Claude, Gemini und Perplexity dürfen die Website
# lesen – für die Live-Suche und fürs Training –, damit Datalization in deren Antworten vorkommen kann.
# Reine Datensammler ohne Nutzen für die Sichtbarkeit bleiben ausgesperrt.
# Achtung: Solange Cloudflare eine eigene «verwaltete robots.txt» davorsetzt, gelten zusätzlich deren Sperren.
AI_ALLOWED = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User",                              # OpenAI
    "ClaudeBot", "Claude-SearchBot", "Claude-User", "anthropic-ai", "Claude-Web",   # Anthropic
    "Google-Extended",                                                      # Gemini
    "PerplexityBot", "Perplexity-User",                                     # Perplexity
]
AI_BLOCKED = [
    "Amazonbot", "Applebot-Extended", "Bytespider", "CCBot", "Diffbot", "omgili", "cohere-ai", "MistralAI-Training",
    "meta-externalagent", "GoogleOther", "Google-CloudVertexBot", "PetalBot", "KimiBot", "ICC-Crawler",
    "SemrushBot-SWA", "magpie-crawler",
]
# Interne v1-Admin-Oberfläche nicht indexieren lassen.
ROBOTS_COMMON = "Allow: /\nDisallow: /custom-admin/\nDisallow: /*/custom-admin/\n"


def robots_txt(request):
    # Die Sitemap-Zeile muss laut Spezifikation eine absolute URL sein.
    sitemap_url = request.build_absolute_uri("/sitemap.xml")
    allowed = "".join(f"User-agent: {ua}\n" for ua in AI_ALLOWED) + ROBOTS_COMMON
    blocked = "".join(f"User-agent: {ua}\n" for ua in AI_BLOCKED) + "Disallow: /\n"
    return HttpResponse(
        f"{allowed}\n{blocked}\nUser-agent: *\n{ROBOTS_COMMON}Sitemap: {sitemap_url}\n",
        content_type="text/plain",
    )


def bing_site_auth(_request):
    """Zweite Bestätigungsart der Bing Webmaster Tools: Datei mit dem Code unter fester Adresse (ohne Weiterleitung)."""
    code = "".join(ch for ch in getattr(settings, "BING_SITE_VERIFICATION", "") if ch.isalnum())
    if not code:
        raise Http404("Bing-Bestätigung ist nicht eingerichtet")
    return HttpResponse(f'<?xml version="1.0"?>\n<users>\n\t<user>{code}</user>\n</users>\n', content_type="application/xml")


def llms_txt(request):
    """Faktenblatt für KI-Assistenten (Konvention llms.txt, kein offizieller Standard): wer, was, wo, für wen.
    Ohne Strassenadresse (kein Kundenstandort), ohne E-Mail-Adresse, ohne Preisversprechen, ohne Kundennamen."""
    from django.urls import reverse
    from django.utils import translation

    base = request.build_absolute_uri("/").rstrip("/")
    with translation.override("de"):
        u = lambda name: base + reverse(f"v2:{name}")  # noqa: E731
        links = [
            ("Odoo für KMU", "odoo", "Offerten, Rechnungen, Lager, Projekte und Buchhaltung in einem System."),
            ("Odoo-Einführung", "odoo_einfuehrung", "Ablauf: Digitalisierungs-Check, Einrichtung, Datenübernahme, Schulung, Betreuung."),
            ("Wieso Odoo?", "odoo_wieso", "Vorteile von Odoo als ERP für KMU, häufige Fragen."),
            ("Odoo im Vergleich", "odoo_vergleich", "Odoo neben Excel-Listen, grossen Standard-ERPs und Eigenentwicklung."),
            ("Geschäftssoftware und ERP für KMU", "seo_erp_kmu", "Ein System statt fünf Programme."),
            ("Buchhaltungssoftware für KMU", "seo_buchhaltung", "Rechnungen, Zahlungen, MwSt und Abschluss, mit Bankabgleich und Treuhänder-Zugang."),
            ("Odoo für Handwerker und Gewerbe", "seo_handwerk", "Offerte, Rapport, Material und Rechnung in einem System."),
            ("Software für Treuhandbüros", "seo_treuhand", "Mandanten, Belege und Abläufe mit Odoo und dem Dokumentenportal Monekey."),
            ("Digitalisierung und Datenübernahme", "digitalisierung", "Daten sauber aus Altsystemen übernehmen, Abläufe automatisieren."),
            ("Individuelle Softwareentwicklung", "softwareentwicklung", "Webanwendungen, Kundenportale, Schnittstellen, Odoo-Erweiterungen."),
            ("Datenanalyse und Dashboards", "data_analytics", "Kennzahlen auf einen Blick mit Power BI und Microsoft Fabric."),
            ("IT für KMU", "it_fuer_kmu", "Ein Ansprechpartner für die ganze IT."),
            ("IT-Projektleitung", "it_projektleitung", "Anforderungen klären, Anbieter wählen, koordinieren bis zum Go-live."),
            ("IT-Support und Microsoft 365", "it_support", "Lizenzen, Geräte, E-Mail und Sicherheit."),
            ("Monekey", "monekey", "Dokumentenportal für Immobilienverwaltungen, Treuhänder und Broker."),
        ]
        services = "\n".join(f"- [{t}]({u(n)}): {d}" for t, n, d in links)
        body = (
            "# Datalization\n\n"
            "> Datalization ist ein IT-Unternehmen aus Zofingen (Kanton Aargau, Schweiz). Es führt die Geschäftssoftware Odoo "
            "für KMU ein und bietet Digitalisierung, Softwareentwicklung, Datenanalyse, IT-Projektleitung und IT-Support mit "
            "Microsoft 365 aus einer Hand. Leitsatz: Einfache Lösungen schaffen.\n\n"
            "## Fakten\n"
            "- Zielgruppe: KMU (kleine und mittlere Unternehmen), u. a. Handwerk und Gewerbe, Treuhandbüros, Immobilienverwaltungen\n"
            "- Einzugsgebiet: Region Zofingen, Olten, Aarau, Sursee, Langenthal und Kanton Aargau; Zusammenarbeit auch remote\n"
            "- Arbeitsweise: ein Ansprechpartner für die ganze IT; Einsätze beim Kunden oder online, kein Ladenlokal\n"
            "- Partnerstatus: Odoo Learning-Partner\n"
            "- Erstgespräch: kostenlos und unverbindlich, 30 Minuten\n"
            "- Sprachen: Deutsch, Englisch\n"
            f"- Erstgespräch anfragen: {u('booking')}\n"
            f"- Kontakt: {u('kontakt')}\n\n"
            "## Leistungen\n"
            f"{services}\n\n"
            "## Über das Unternehmen\n"
            f"- [Über Datalization]({u('ueber_datalization')}): Werte und Ansatz\n"
            f"- [Odoo-Partner in der Region Zofingen]({u('odoo_partner')})\n"
            f"- [English version]({base}/en/)\n"
        )
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def serve_icon(filename, content_type):
    path = ICON_DIR / filename
    if not path.exists():
        raise Http404(f"{filename} not found")
    return FileResponse(path.open("rb"), content_type=content_type)


def favicon_ico(_):
    return serve_icon("favicon.ico", "image/x-icon")


def favicon_png(_):
    return serve_icon("favicon-48.png", "image/png")


def site_icon_svg(_):
    return serve_icon("site-icon.svg", "image/svg+xml")


def apple_touch_icon(_):
    return serve_icon("apple-touch-icon.png", "image/png")


def icon_192(_):
    return serve_icon("icon-192.png", "image/png")


def icon_512(_):
    return serve_icon("icon-512.png", "image/png")


def site_webmanifest(_):
    manifest = {
        "name": "datalization",
        "short_name": "datalization",
        "lang": "de-CH",
        "start_url": "/de/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#ffffff",
        "icons": [
            {
                "src": "/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
            },
            {
                "src": "/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
            },
        ],
    }
    return HttpResponse(
        json.dumps(manifest),
        content_type="application/manifest+json",
    )

# Root ohne Sprachpräfix -> dauerhaft (301) auf die Standardsprache umleiten,
# damit Google die /de/-Startseite eindeutig als kanonisch konsolidiert.
# Ein 301 muss stabil sein -> feste Standardsprache statt der je Request
# wechselnden get_language()-Fassung verwenden.
# Query-String bleibt erhalten, sonst gehen Google-Click-ID (gclid) und UTM-Angaben verloren.
def redirect_to_lang_root(request):
    target = f"/{settings.LANGUAGE_CODE}/"
    if request.META.get("QUERY_STRING"):
        target += "?" + request.META["QUERY_STRING"]
    return redirect(target, permanent=True)


# Alte /v2/-Vorschaulinks und /cases/<slug>/ dauerhaft auf den neuen Root
# (v2:home) umleiten. Eigene Funktion statt RedirectView, damit der gefangene
# Rest-Pfad bzw. slug NICHT an reverse('v2:home') weitergereicht wird – das
# würde NoReverseMatch (HTTP 500) auslösen.
def redirect_v2_legacy(request, **kwargs):
    return redirect("v2:home", permanent=True)


# Vorschau-Links des Scroll-Relaunchs (/<lang>/v3/<rest>) → gleiche Seite am Root (301),
# Query-String bleibt erhalten. Die Sprache kommt aus dem i18n-Präfix der Anfrage.
def redirect_v3_preview(request, rest=""):
    target = f"/{get_language() or settings.LANGUAGE_CODE}/{rest}"
    if request.META.get("QUERY_STRING"):
        target += "?" + request.META["QUERY_STRING"]
    return redirect(target, permanent=True)

urlpatterns = [
    path("", redirect_to_lang_root, name="root"),                 # <— Fix für 404 auf /
    path("robots.txt", robots_txt),
    path("llms.txt", llms_txt),
    path("BingSiteAuth.xml", bing_site_auth),
    path("favicon.ico", favicon_ico, name="favicon_ico"),
    path("favicon-48.png", favicon_png, name="favicon_png"),
    path("site-icon.svg", site_icon_svg, name="site_icon_svg"),
    path("apple-touch-icon.png", apple_touch_icon, name="apple_touch_icon"),
    path("icon-192.png", icon_192, name="icon_192"),
    path("icon-512.png", icon_512, name="icon_512"),
    path("site.webmanifest", site_webmanifest, name="site_webmanifest"),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("i18n/", include("django.conf.urls.i18n")),             # set_language etc.
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += i18n_patterns(
    # Frühere Vorschau des Scroll-Relaunchs: /<lang>/v3/… dauerhaft auf dieselbe Seite am Root.
    path("v3/", redirect_v3_preview),
    path("v3/<path:rest>", redirect_v3_preview),

    # Produktive Seite am Root (URL-Namen "v2:…", Gestaltung v3 seit dem Scroll-Relaunch).
    path("", include(("web.urls_v2", "v2"), namespace="v2")),

    # 301-Weiterleitungen der abgelösten v1-Seiten auf das passende v2-Pendant.
    path("about/", RedirectView.as_view(pattern_name="v2:ueber_datalization", permanent=True)),
    path("contact/", RedirectView.as_view(pattern_name="v2:kontakt", permanent=True)),
    path("services/", RedirectView.as_view(pattern_name="v2:home", permanent=True)),
    path("services/it-support/", RedirectView.as_view(pattern_name="v2:digitalisierung", permanent=True)),
    path("services/data-analytics/", RedirectView.as_view(pattern_name="v2:data_analytics", permanent=True)),
    path("services/softwareentwicklung/", RedirectView.as_view(pattern_name="v2:digitalisierung", permanent=True)),
    path("services/digitalisierung/", RedirectView.as_view(pattern_name="v2:digitalisierung", permanent=True)),
    path("services/beratung-strategie/", RedirectView.as_view(pattern_name="v2:home", permanent=True)),
    path("start/", RedirectView.as_view(pattern_name="v2:kontakt", permanent=True)),
    path("match/", RedirectView.as_view(pattern_name="v2:home", permanent=True)),
    path("cases/", RedirectView.as_view(pattern_name="v2:home", permanent=True)),
    # <slug> bewusst an redirect_v2_legacy (verwirft den slug) statt RedirectView:
    path("cases/<slug:slug>/", redirect_v2_legacy),

    # Alte /v2/-Vorschaulinks dauerhaft auf den neuen Root umleiten.
    path("v2/", redirect_v2_legacy),
    path("v2/<path:rest>", redirect_v2_legacy),

    # v1 bleibt eingehängt für das interne custom_admin + web:-Namespace-Reverses;
    # die öffentlichen Alt-Seiten sind oben bereits per 301 abgefangen.
    path("", include(("web.urls", "web"), namespace="web")),

    # Django-Admin deaktiviert – es gibt nur noch die eigenständige Admin unter
    # /custom-admin/. (Registrierungen in web/admin.py bleiben folgenlos.)
    # path("admin/", admin.site.urls),
)
