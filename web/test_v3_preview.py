"""Vorschau Scroll-Relaunch (v3) unter /<lang>/v3/: alle Seiten erreichbar, noindex,
Links bleiben in der Vorschau, v2 bleibt unverändert. Siehe Design/Scroll-Relaunch/UEBERGABE.md."""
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
class V3PreviewTests(TestCase):
    def test_24_pages(self):
        self.assertEqual(len(PAGES), 24)

    def test_all_pages_200_with_noindex_de_en(self):
        for name in PAGES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    url = reverse(f"v3:{name}")
                self.assertTrue(url.startswith(f"/{lang}/v3/"), url)
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200, f"{name} [{lang}]")
                self.assertContains(resp, 'name="robots" content="noindex', msg_prefix=f"{name} [{lang}]")

    def test_v2_pages_stay_indexable(self):
        for name in PAGES:
            with translation.override("de"):
                url = reverse(f"v2:{name}")
            self.assertNotIn("/v3/", url)
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, name)
            if name != "booking_thanks":
                self.assertNotContains(resp, 'name="robots"', msg_prefix=name)
            self.assertNotContains(resp, "v3/css/v3.css", msg_prefix=name)

    def test_v3_templates_used_and_links_stay_in_preview(self):
        for name in V3_TEMPLATES:
            for lang in ("de", "en"):
                with translation.override(lang):
                    url = reverse(f"v3:{name}")
                resp = self.client.get(url)
                self.assertContains(resp, "v3/css/v3.css", msg_prefix=f"{name} [{lang}]")
                self.assertContains(resp, 'id="v3-assets"')
                html = resp.content.decode()
                # Interne Links der Seite zeigen in die Vorschau, nicht auf die Live-Seite.
                self.assertIn(f'href="/{lang}/v3/kontakt/"', html)
                self.assertNotIn(f'href="/{lang}/kontakt/"', html, f"{name} [{lang}]")
                self.assertNotIn('href="https://www.datalization.ch/', html, f"{name} [{lang}]")
                # hreflang/Sprachumschalter bleiben in der Vorschau
                self.assertIn('href="/en/v3/', html)
                # nur der Odoo-Partnerlink öffnet einen neuen Tab
                for m in __import__("re").finditer(r'<a [^>]*target="_blank"[^>]*>', html):
                    self.assertTrue("odoo.com" in m.group(0) or "linkedin.com" in m.group(0), f"{name}: {m.group(0)}")

    def test_scene_pages_have_page_key_and_translated_scene_texts(self):
        for name, key in SCENE_PAGES.items():
            with translation.override("en"):
                resp = self.client.get(reverse(f"v3:{name}"))
            self.assertContains(resp, f'data-page="{key}"', msg_prefix=name)
            html = resp.content.decode()
            for german in ("Noch {n}", "Zeile {n}", "Scrollen Sie", "Startseite</a>"):
                self.assertNotIn(german, html, f"{name}: {german}")

    def test_home_projects_come_from_database(self):
        from web.models import CaseStudy
        CaseStudy.objects.create(title="Testprojekt aus der DB", category="Test", published=True, date="2026-12-01",
                                 result_points="Punkt eins\nPunkt zwei")
        resp = self.client.get(reverse("v3:home"))
        self.assertContains(resp, "Testprojekt aus der DB")
        self.assertContains(resp, "Punkt zwei")

    def test_odoo_scene_texts_translated(self):
        with translation.override("en"):
            resp = self.client.get(reverse("v3:odoo"))
        self.assertContains(resp, 'data-tally-full="6 tools for 6 jobs"')
        self.assertContains(resp, "Tell us how your business works today")
        self.assertNotContains(resp, "Erzählen Sie uns")

    def test_robots_blocks_preview(self):
        resp = self.client.get("/robots.txt")
        self.assertContains(resp, "Disallow: /de/v3/")
        self.assertContains(resp, "Disallow: /en/v3/")
