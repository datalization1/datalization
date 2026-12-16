"""Grundlegende Website-Tests (Icons, Alt-Weiterleitungen, Spam-Schutz des Kontaktformulars).

Ursprünglich für v1 geschrieben (Django-Admin, /cases/, JSON-Antworten des alten Kontaktformulars);
am 16.12.2026 auf die heutige Struktur umgestellt: v2 am Root, v3-Vorschau unter /<lang>/v3/,
Kontaktformular v2_kontakt (Redirect bei Erfolg, Formularfehler sonst).
"""
import json
from datetime import date
from unittest.mock import Mock, patch

from django.core import mail, signing
from django.test import TestCase
from django.test.utils import override_settings
from django.urls import reverse
from django.utils import timezone, translation

from . import views
from .models import CaseStudy, ContactMessage
from .test_it_pages import NO_MANIFEST


class SiteIconRoutesTests(TestCase):
    def test_favicon_route_serves_ico(self):
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/x-icon")

    def test_apple_touch_icon_route_serves_png_file(self):
        response = self.client.get("/apple-touch-icon.png")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

    def test_manifest_route_returns_json_payload(self):
        response = self.client.get("/site.webmanifest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        payload = response.json()
        self.assertEqual(payload["name"], "datalization")
        self.assertEqual(payload["icons"][0]["sizes"], "192x192")
        self.assertEqual(payload["icons"][0]["src"], "/icon-192.png")

    @NO_MANIFEST
    def test_homepage_includes_favicon_links(self):
        for url in ("/de/", "/de/v3/"):
            response = self.client.get(url)
            html = response.content.decode("utf-8")
            self.assertEqual(response.status_code, 200, url)
            self.assertIn('rel="icon" type="image/svg+xml"', html)
            self.assertIn("/static/v2/brand/icon.svg", html)
            self.assertIn("/static/v2/brand/icon-32.png", html)
            self.assertIn("/static/v2/brand/apple-touch-icon.png", html)


class LegacyRedirectTests(TestCase):
    """Die abgelösten v1-Fallstudien-Seiten leiten dauerhaft auf die Startseite (früher: Bild-Rendering-Test)."""

    def test_cases_pages_redirect_to_home(self):
        CaseStudy.objects.create(title="Alt", slug="alt-case", summary="x", date=date(2026, 1, 1), published=True)
        for url in ("/de/cases/", "/de/cases/alt-case/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 301, url)
            self.assertEqual(response["Location"], "/de/")

    def test_old_contact_page_redirects(self):
        response = self.client.get("/de/contact/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/de/kontakt/")


@NO_MANIFEST
@override_settings(TURNSTILE_ENABLED=False)   # unabhängig von der lokalen .env; Turnstile-Tests schalten es gezielt ein
class ContactFormProtectionTests(TestCase):
    """Honeypot, Mindest-Ausfüllzeit und Cloudflare Turnstile am heutigen Kontaktformular (v2 + v3-Vorschau)."""

    def _url(self, ns="v2"):
        with translation.override("de"):
            return reverse(f"{ns}:kontakt")

    def _payload(self, url, age_seconds=10, **extra):
        token = signing.dumps({"path": url, "ts": timezone.now().timestamp() - age_seconds},
                              salt=views.CONTACT_FORM_TOKEN_SALT)
        data = {
            "first_name": "Max", "last_name": "Tester", "company": "Datalization", "email": "max@example.com",
            "phone": "+41 79 123 45 67", "service": "Odoo",
            "message": "Wir brauchen Hilfe beim Automatisieren unseres Workflows.",
            "contact_form_token": token, "website": "",
        }
        data.update(extra)
        return data

    @staticmethod
    def _turnstile(success):
        resp = Mock()
        resp.read.return_value = json.dumps({"success": success}).encode("utf-8")
        ctx = Mock()
        ctx.__enter__ = Mock(return_value=resp)
        ctx.__exit__ = Mock(return_value=False)
        return patch("web.views.urllib_request.urlopen", return_value=ctx)

    def test_valid_submission_saves_and_redirects(self):
        url = self._url()
        response = self.client.post(url, self._payload(url))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], url)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 2)   # Eingangsmail + Bestätigung

    def test_preview_submission_redirects_within_preview(self):
        url = self._url("v3")
        self.assertTrue(url.startswith("/de/v3/"))
        response = self.client.post(url, self._payload(url))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], url)
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_honeypot_submission_is_rejected(self):
        url = self._url()
        response = self.client.post(url, self._payload(url, website="https://spam.invalid"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_too_fast_submission_is_rejected(self):
        url = self._url()
        response = self.client.post(url, self._payload(url, age_seconds=0))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    @override_settings(TURNSTILE_ENABLED=True, TURNSTILE_SITE_KEY="site-key", TURNSTILE_SECRET_KEY="secret-key")
    def test_invalid_turnstile_token_is_rejected(self):
        url = self._url()
        with self._turnstile(False):
            response = self.client.post(url, self._payload(url, **{"cf-turnstile-response": "invalid"}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    @override_settings(TURNSTILE_ENABLED=True, TURNSTILE_SITE_KEY="site-key", TURNSTILE_SECRET_KEY="secret-key")
    def test_valid_turnstile_token_is_accepted(self):
        url = self._url()
        with self._turnstile(True):
            response = self.client.post(url, self._payload(url, **{"cf-turnstile-response": "valid"}))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)

    @override_settings(TURNSTILE_ENABLED=True, TURNSTILE_SITE_KEY="site-key", TURNSTILE_SECRET_KEY="secret-key")
    def test_contact_page_renders_turnstile_widget_when_enabled(self):
        for ns in ("v2", "v3"):
            response = self.client.get(self._url(ns))
            html = response.content.decode("utf-8")
            self.assertEqual(response.status_code, 200, ns)
            self.assertIn("cf-turnstile", html)
            self.assertIn("site-key", html)
