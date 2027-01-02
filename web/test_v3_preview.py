"""Scroll-Relaunch (v3) nach dem Umschalten: alle 24 Seiten am Root in v3-Gestaltung, indexierbar
(ausser Danke-Seite), alte Vorschau-Adressen /<lang>/v3/… leiten per 301 auf den Root.
Siehe Design/Scroll-Relaunch/UEBERGABE.md, Schritt 12."""
import re

from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from web import urls_v2
from web.test_it_pages import NO_MANIFEST

# Alle Seiten (ohne den reinen POST-Endpunkt des Termin-Formulars).
PAGES = [p.name for p in urls_v2.urlpatterns if p.name != "booking_submit"]
# Alle Seiten haben ein eigenes v3-Template (Szenen-Seiten, Textseiten, Seiten ohne Entwurf im v2c-Kleid).
V3_TEMPLATES = PAGES
SCENE_PAGES = {"home": "home", "odoo": "odoo", "it_fuer_kmu": "it", "monekey": "mk", "data_analytics": "daten",
               "digitalisierung": "dig", "softwareentwicklung": "sw", "it_projektleitung": "pl", "it_support": "sup",
               "ueber_datalization": "ueber"}


@NO_MANIFEST
class V3LiveTests(TestCase):
    def test_24_pages(self):
        self.assertEqual(len(PAGES), 25)

    def test_all_pages_200_v3_and_indexable_de_en(self):
        for name in PAGES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    url = reverse(f"v2:{name}")
                self.assertNotIn("/v3/", url)
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200, f"{name} [{lang}]")
                self.assertContains(resp, "v3/css/v3.css", msg_prefix=f"{name} [{lang}]")
                if name in ("booking_thanks", "kontakt_thanks"):
                    self.assertContains(resp, 'name="robots" content="noindex')
                else:
                    self.assertNotContains(resp, 'name="robots"', msg_prefix=f"{name} [{lang}]")

    def test_root_redirect_keeps_click_id(self):
        for src, dst in {"/": "/de/", "/?gclid=abc&utm_source=google": "/de/?gclid=abc&utm_source=google"}.items():
            resp = self.client.get(src)
            self.assertEqual(resp.status_code, 301)
            self.assertEqual(resp["Location"], dst)

    def test_old_preview_urls_redirect_permanently(self):
        cases = {"/de/v3/": "/de/", "/en/v3/": "/en/", "/de/v3/odoo/": "/de/odoo/",
                 "/en/v3/it-support-microsoft-365/": "/en/it-support-microsoft-365/",
                 "/de/v3/odoo/wieso-odoo/?foto=1": "/de/odoo/wieso-odoo/?foto=1"}
        for src, dst in cases.items():
            resp = self.client.get(src)
            self.assertEqual(resp.status_code, 301, src)
            self.assertEqual(resp["Location"], dst, src)

    def test_no_template_syntax_leaks_into_pages(self):
        """Mehrzeilige {# … #}-Kommentare o. Ä. dürfen nie als Text erscheinen."""
        from web.models import CaseStudy
        CaseStudy.objects.create(title="Leak-Test", category="K", published=True, date="2026-12-01", slug="leak")
        for name in PAGES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    html = self.client.get(reverse(f"v2:{name}")).content.decode()
                import re
                html = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", html, flags=re.S)   # JSON-LD enthält legitim }}
                for marker in ("{#", "#}", "{%", "%}", "{{", "}}"):
                    self.assertNotIn(marker, html, f"{name} [{lang}]: {marker}")

    def test_v3_templates_used_and_links_stay_on_root(self):
        for name in V3_TEMPLATES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    url = reverse(f"v2:{name}")
                resp = self.client.get(url)
                self.assertContains(resp, "v3/css/v3.css", msg_prefix=f"{name} [{lang}]")
                self.assertContains(resp, 'id="v3-assets"')
                html = resp.content.decode()
                # Interne Links zeigen auf den Root, nirgends mehr auf die alte Vorschau.
                self.assertIn(f'href="/{lang}/kontakt/"', html)
                self.assertNotIn("/v3/", re.sub(r"/static/v3/", "", html), f"{name} [{lang}]")
                self.assertNotIn('href="https://www.datalization.ch/', html, f"{name} [{lang}]")
                # Sprachumschalter/hreflang zeigen auf die englische Root-Seite
                self.assertIn('href="/en/', html)
                # nur der Odoo-Partnerlink öffnet einen neuen Tab
                for m in __import__("re").finditer(r'<a [^>]*target="_blank"[^>]*>', html):
                    self.assertTrue("odoo.com" in m.group(0) or "linkedin.com" in m.group(0), f"{name}: {m.group(0)}")

    def test_scene_pages_have_page_key_and_translated_scene_texts(self):
        for name, key in SCENE_PAGES.items():
            with translation.override("en"):
                resp = self.client.get(reverse(f"v2:{name}"))
            self.assertContains(resp, f'data-page="{key}"', msg_prefix=name)
            html = resp.content.decode()
            for german in ("Noch {n}", "Zeile {n}", "Scrollen Sie", "Startseite</a>"):
                self.assertNotIn(german, html, f"{name}: {german}")

    def test_home_projects_come_from_database(self):
        from web.models import CaseStudy
        CaseStudy.objects.create(title="Testprojekt aus der DB", category="Test", published=True, date="2026-12-01",
                                 result_points="Punkt eins\nPunkt zwei")
        resp = self.client.get(reverse("v2:home"))
        self.assertContains(resp, "Testprojekt aus der DB")
        self.assertContains(resp, "Punkt zwei")

    def _case(self, title, day, **kw):
        from web.models import CaseStudy
        return CaseStudy.objects.create(title=title, category="Kat", published=kw.pop("published", True),
                                        date=f"2026-12-{day:02d}", slug=f"case-{day}", **kw)

    def test_projects_register_four_tabs_and_panels(self):
        """Vier Referenzen → vier Register + vier Blätter; leere Felder entfallen; unveröffentlichte fehlen."""
        self._case("Projekt Alpha", 1, client_brief="KMU (Schweiz)", problem_brief="Vorher mühsam",
                   summary="Die Lösung", result_points="R1\nR2\nR3\nR4\nR5\nR6", tech_stack="Django, , Azure")
        self._case("Projekt Beta", 2, result_points="Nur ein Punkt")          # ohne Kunde/Technik
        self._case("Projekt Gamma", 3)
        self._case("Projekt Delta", 4)
        self._case("Projekt Versteckt", 5, published=False)
        with translation.override("de"):
            resp = self.client.get(reverse("v2:home"))
        html = resp.content.decode()
        self.assertEqual(html.count('class="pj-tab'), 4)
        self.assertEqual(html.count('role="region" id="pj-p'), 4)
        self.assertNotIn("Projekt Versteckt", html)
        # neueste zuerst: Delta ist das erste, gewählte Register
        self.assertRegex(html, r'id="pj-t0"[^>]*aria-expanded="true"[^>]*>.*?Projekt Delta')
        # Alpha: alle Blöcke, max. 5 Resultate, Tech-Liste ohne leere Einträge
        alpha = html.split("Projekt Alpha", 1)[1].split('class="pj-tab', 1)[0]
        for needle in ("Kunde", "KMU (Schweiz)", "Ausgangslage", "Vorher mühsam", "Lösung", "Die Lösung",
                       "Ergebnis", "<li>R5</li>", "Technik", "<span>Django</span>", "<span>Azure</span>"):
            self.assertIn(needle, alpha)
        self.assertNotIn("<li>R6</li>", alpha)
        self.assertNotIn("<span></span>", alpha)
        # Beta: ohne Tech-Stack keine Zeile «Technik», ohne Kunde keine Zeile «Kunde»
        beta = html.split("Projekt Beta", 1)[1].split('class="pj-tab', 1)[0]
        self.assertNotIn("Technik", beta)
        self.assertNotIn("pj-client", beta)
        self.assertIn("<li>Nur ein Punkt</li>", beta)

    def test_odoo_scene_texts_translated(self):
        with translation.override("en"):
            resp = self.client.get(reverse("v2:odoo"))
        self.assertContains(resp, 'data-tally-full="6 tools for 6 jobs"')
        self.assertContains(resp, "Tell us how your business works today")
        self.assertNotContains(resp, "Erzählen Sie uns")

    def test_google_tag_only_after_consent(self):
        """Google-Tag wird nicht mehr direkt geladen, sondern erst nach Zustimmung im Cookie-Banner."""
        from django.test import override_settings
        with override_settings(DEBUG=False, GOOGLE_TAG_ID="GTM-TEST123"):
            for name in ("home", "booking_thanks", "datenschutz"):
                html = self.client.get(reverse(f"v2:{name}")).content.decode()
                self.assertEqual(html.count('id="dlConsent"'), 1, name)
                self.assertIn("data-consent-open", html, name)            # Footer-Link
                self.assertNotIn('src="https://www.googletagmanager.com', html, name)   # kein direktes Laden
                self.assertIn("GTM\\u002DTEST123", html, name)           # ID im Consent-Skript
        with override_settings(DEBUG=True, TRACKING_IN_DEBUG=False, GOOGLE_TAG_ID="GTM-TEST123"):
            self.assertNotContains(self.client.get(reverse("v2:home")), "dlConsent")
        with override_settings(DEBUG=False, GOOGLE_TAG_ID="", GOOGLE_GA4_ID="", CLARITY_ID=""):
            html = self.client.get(reverse("v2:home")).content.decode()
            self.assertNotIn("dlConsent", html)
            self.assertNotIn("googletagmanager", html)

    def test_conversion_flag_once_after_booking(self):
        from unittest.mock import patch
        from django.test import override_settings
        data = {"first_name": "E", "last_name": "B", "email": "e@example.com", "branches": "odoo",
                "start_mode": "morning", "language": "de", "website": ""}
        with override_settings(DEBUG=False, GOOGLE_TAG_ID="GTM-TEST123", GOOGLE_ADS_ID="AW-1",
                               GOOGLE_ADS_LABEL_BOOKING="bk", TURNSTILE_ENABLED=False,
                               EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"), \
                patch("web.views._validate_turnstile", return_value=True):
            resp = self.client.post(reverse("v2:booking_submit"), data, follow=True)
            self.assertContains(resp, 'KIND = "booking"')
            self.assertContains(resp, 'CONVERSION = "AW\\u002D1/bk"')
            again = self.client.get(reverse("v2:booking_thanks"))
            self.assertContains(again, 'KIND = ""')

    def test_contact_redirects_to_thanks_page_with_conversion_once(self):
        from unittest.mock import patch
        from django.test import override_settings
        data = {"first_name": "E", "last_name": "B", "email": "e@example.com", "service": "Odoo", "website": ""}
        for lang in ("de", "en"):
            with translation.override(lang):
                contact, thanks = reverse("v2:kontakt"), reverse("v2:kontakt_thanks")
            self.assertEqual(thanks, f"/{lang}/kontakt/danke/")
            with override_settings(DEBUG=False, GOOGLE_TAG_ID="GTM-TEST123", TURNSTILE_ENABLED=False,
                                   EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"), \
                    patch("web.views._validate_turnstile", return_value=True), \
                    patch("web.views.CONTACT_FORM_MIN_SECONDS", 0):
                token = self.client.get(contact).context["contact_form_token"]
                resp = self.client.post(contact, {**data, "message": f"Wir brauchen Hilfe bei der Einrichtung ({lang}).",
                                                  "contact_form_token": token}, follow=True)
                self.assertRedirects(resp, thanks)
                self.assertContains(resp, 'KIND = "contact"')
                self.assertContains(resp, "noindex")
                self.assertContains(self.client.get(thanks), 'KIND = ""')

    def test_privacy_policy_mentions_google_ads(self):
        for lang, needle in (("de", "Google Ads und Conversion-Tracking"), ("en", "Google Ads and conversion tracking")):
            with translation.override(lang):
                self.assertContains(self.client.get(reverse("v2:datenschutz")), needle)

    def test_services_scene_tablet_with_six_tiles(self):
        """Leistungs-Szene: Tablet mit sechs Kacheln, Zähler-Texte übersetzt."""
        for lang, needles in (("de", ("Ihr System", "Noch {n} Stapel", "Kundenportal")),
                              ("en", ("Your system", "{n} piles left", "Customer portal"))):
            with translation.override(lang):
                html = self.client.get(reverse("v2:home")).content.decode()
            self.assertEqual(html.count('class="svc-tile"'), 6, lang)
            self.assertIn("v3/scene/tablet", html)
            for n in needles:
                self.assertIn(n, html, f"{lang}: {n}")

    def test_no_negative_it_department_wording(self):
        """«ohne eigene IT-Abteilung» ersetzt durch «ein Ansprechpartner für Ihre ganze IT» (Rückmeldung 20.12.)."""
        for name in PAGES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    html = self.client.get(reverse(f"v2:{name}")).content.decode()
                for bad in ("eigene IT-Abteilung", "keine eigene Informatik", "own IT department", "in-house IT department"):
                    self.assertNotIn(bad, html, f"{name} [{lang}]")
        with translation.override("de"):
            self.assertContains(self.client.get(reverse("v2:it_fuer_kmu")), "ein Ansprechpartner für Ihre ganze")

    def test_no_fixed_price_advertising(self):
        """Keine Festpreis-Werbung mehr (Rückmeldung 20.12.2026): weder im Text noch in Titel,
        Beschreibung oder strukturierten Daten – in beiden Sprachen."""
        bad = re.compile(r"festpreis|fixpreis|pauschal|fixed[- ]price|fixed fee|flat fee", re.I)
        for name in PAGES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    html = self.client.get(reverse(f"v2:{name}")).content.decode()
                self.assertIsNone(bad.search(html), f"{name} [{lang}]: {bad.search(html) and bad.search(html).group(0)}")
        with translation.override("de"):
            self.assertContains(self.client.get(reverse("v2:odoo")), "transparente Offerte")
        with translation.override("en"):
            self.assertContains(self.client.get(reverse("v2:odoo")), "transparent quote")

    def test_robots_and_sitemap_without_preview(self):
        resp = self.client.get("/robots.txt")
        self.assertNotContains(resp, "/v3/")
        self.assertContains(resp, "Sitemap:")
        sm = self.client.get("/sitemap.xml").content.decode()
        self.assertNotIn("/v3/", sm)
        self.assertIn("/de/odoo/", sm)

    def test_titles_and_descriptions_fit_search_results(self):
        """SEO-Paket 1 (21.12.2026): Titel höchstens 60 Zeichen, Beschreibung höchstens 155 – sonst schneidet
        Google ab. Der gesuchte Begriff steht in Titel und Überschrift der wichtigsten Seiten."""
        import html as htmllib

        def parts(name, lang):
            with translation.override(lang):
                page = self.client.get(reverse(f"v2:{name}")).content.decode()
            pick = lambda rx: htmllib.unescape(re.sub(r"<[^>]+>", "", (re.search(rx, page, re.S) or [None, ""])[1])).strip()
            return pick(r"<title>(.*?)</title>"), pick(r'<meta name="description" content="([^"]*)"'), pick(r"<h1[^>]*>(.*?)</h1>")

        for name in PAGES:
            for lang in ("de", "en"):
                title, desc, _ = parts(name, lang)
                self.assertLessEqual(len(title), 60, f"{name} [{lang}] Titel: {title}")
                self.assertLessEqual(len(desc), 155, f"{name} [{lang}] Beschreibung: {desc}")
                if lang == "de":
                    self.assertNotIn("kleine Betriebe", desc, name)
                    self.assertNotIn("Kleinbetriebe", title + desc, name)
        for name, in_title, in_h1 in (("odoo_einfuehrung", "Odoo-Einführung", "Odoo-Einführung"),
                                      ("digitalisierung", "Digitalisierung für KMU", "Digitalisierung für KMU"),
                                      ("it_projektleitung", "IT-Projektleitung für KMU", "IT-Projektleitung für KMU"),
                                      ("seo_handwerk", "Odoo für Handwerker", "Handwerker"),
                                      ("seo_buchhaltung", "Buchhaltungssoftware für KMU", "Buchhaltungssoftware für KMU"),
                                      ("seo_treuhand", "Treuhandsoftware", "Treuhänder"),
                                      ("seo_erp_kmu", "Geschäftssoftware", "Geschäftssoftware für KMU")):
            title, _, h1 = parts(name, "de")
            self.assertIn(in_title, title, name)
            self.assertIn(in_h1, h1.replace("\xa0", " "), name)

    def test_sitemap_lists_every_content_page(self):
        """Alle Inhaltsseiten stehen in der Sitemap (die drei IT-Seiten fehlten bis 21.12.2026).
        Ausgenommen: Formular- und Danke-Seiten."""
        sm = self.client.get("/sitemap.xml").content.decode()
        for name in PAGES:
            if name in ("booking", "booking_thanks", "kontakt_thanks"):
                continue
            for lang in ("de", "en"):
                with translation.override(lang):
                    url = reverse(f"v2:{name}")
                self.assertIn(f"{url}</loc>", sm, f"{name} [{lang}] fehlt in der Sitemap")

    def test_structured_data_valid_without_street_address(self):
        """KI-Sichtbarkeit (21.12.2026): JSON-LD ist auf allen Seiten gültig; die Firmenangaben nennen KMU und die
        Leistungen, aber keine Strasse (kein Kundenstandort, Home-Office)."""
        import json
        for name in PAGES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    page = self.client.get(reverse(f"v2:{name}")).content.decode()
                blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
                self.assertTrue(blocks, f"{name} [{lang}] ohne JSON-LD")
                data = [json.loads(b) for b in blocks]          # wirft bei ungültigem JSON
                org = next(d for d in data if d.get("@type") == "ProfessionalService")
                self.assertNotIn("streetAddress", org["address"], f"{name} [{lang}]")
                self.assertNotIn("Bärengasse", json.dumps(org, ensure_ascii=False), f"{name} [{lang}]")
                self.assertEqual(org["address"]["addressLocality"], "Zofingen")
                self.assertIn("KMU" if lang == "de" else "SMEs", org["description"])
                offers = org["hasOfferCatalog"]["itemListElement"]
                self.assertEqual(len(offers), 9)
                for o in offers:
                    self.assertRegex(o["itemOffered"]["url"], rf"^https?://[^/]+/{lang}/.+/$")

    def test_llms_txt_fact_sheet(self):
        resp = self.client.get("/llms.txt")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp["Content-Type"].startswith("text/plain"))
        body = resp.content.decode()
        for needle in ("# Datalization", "Odoo Learning-Partner", "/de/odoo/einfuehrung/", "/de/booking/", "KMU", "kein Ladenlokal"):
            self.assertIn(needle, body)
        for bad in ("Bärengasse", "Festpreis", "eigene IT-Abteilung", "@"):
            self.assertNotIn(bad, body)

    def test_robots_allows_ai_assistants_and_blocks_scrapers(self):
        body = self.client.get("/robots.txt").content.decode()
        groups = [g for g in body.split("\n\n") if g.strip()]
        allowed = next(g for g in groups if "User-agent: GPTBot" in g)
        for ua in ("OAI-SearchBot", "ClaudeBot", "Claude-SearchBot", "Google-Extended", "PerplexityBot"):
            self.assertIn(f"User-agent: {ua}\n", allowed)
        self.assertIn("Allow: /\n", allowed)
        self.assertNotIn("Disallow: /\n", allowed)
        blocked = next(g for g in groups if "User-agent: Bytespider" in g)
        self.assertIn("User-agent: CCBot\n", blocked)
        self.assertTrue(blocked.rstrip().endswith("Disallow: /"))
        self.assertIn("User-agent: *\nAllow: /\nDisallow: /custom-admin/", body)

    def test_bing_verification_meta_and_file(self):
        """Bing Webmaster Tools: Meta-Tag auf jeder Seite genau einmal und Datei /BingSiteAuth.xml; ohne Code beides weg."""
        from django.test import override_settings
        with override_settings(BING_SITE_VERIFICATION="ABC123DEF"):
            for name in ("home", "odoo", "impressum"):
                for lang in ("de", "en"):
                    with translation.override(lang):
                        page = self.client.get(reverse(f"v2:{name}")).content.decode()
                    self.assertEqual(page.count('<meta name="msvalidate.01" content="ABC123DEF">'), 1, f"{name} [{lang}]")
            resp = self.client.get("/BingSiteAuth.xml")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "application/xml")
            self.assertIn("<user>ABC123DEF</user>", resp.content.decode())
        with override_settings(BING_SITE_VERIFICATION=""):
            self.assertNotContains(self.client.get(reverse("v2:home")), "msvalidate")
            self.assertEqual(self.client.get("/BingSiteAuth.xml").status_code, 404)
