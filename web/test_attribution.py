"""Herkunft von Website-Anfragen (web/attribution.py) und Speicherung bei Kontakt/Booking."""
from unittest.mock import patch

from django.core import mail
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from web.attribution import classify, parse_utm
from web.models import ContactMessage, StartRequest


class ClassifyTests(SimpleTestCase):
    def test_sources(self):
        cases = [
            ("", "?gclid=abc", "Google Ads"),
            ("", "?utm_source=google&utm_medium=cpc", "Google Ads"),
            ("", "?msclkid=x", "Microsoft Ads"),
            ("", "?utm_source=brief&utm_medium=qr", "brief / qr"),
            ("https://www.google.ch/", "", "Google (organisch)"),
            ("https://www.bing.com/search?q=odoo", "", "Bing (organisch)"),
            ("https://www.linkedin.com/feed/", "", "LinkedIn"),
            ("https://chatgpt.com/", "", "ChatGPT"),
            ("https://www.beispiel.ch/links", "", "Verweis: beispiel.ch"),
            ("https://datalization.ch/de/odoo/", "", "Direkt / unbekannt"),
            ("", "", "Direkt / unbekannt"),
        ]
        for ref, qs, expected in cases:
            self.assertEqual(classify(ref, parse_utm(qs)), expected, (ref, qs))

    def test_unknown_params_dropped(self):
        self.assertEqual(parse_utm("?foo=1&utm_campaign=winter&email=a@b.ch"), {"utm_campaign": "winter"})


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", TURNSTILE_ENABLED=False,
                   STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                             "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class StoreAttributionTests(TestCase):
    ATTR = {"dl_landing": "/de/odoo/?gclid=abc123", "dl_referrer": "https://www.google.com/",
            "dl_utm": "?gclid=abc123&utm_campaign=odoo-zofingen&secret=x"}

    def test_booking_stores_source_and_mails_it(self):
        data = {"first_name": "E", "last_name": "B", "email": "e@example.com", "branches": "odoo",
                "start_mode": "morning", "language": "de", "website": "", **self.ATTR}
        with patch("web.views._validate_turnstile", return_value=True):
            self.client.post(reverse("v2:booking_submit"), data)
        req = StartRequest.objects.get()
        self.assertEqual(req.source, "Google Ads")
        self.assertEqual(req.landing_page, "/de/odoo/?gclid=abc123")
        self.assertEqual(req.utm, "gclid=abc123&utm_campaign=odoo-zofingen")
        self.assertIn("Herkunft: Google Ads", mail.outbox[0].body)

    def test_contact_without_fields_is_direct(self):
        with patch("web.views._validate_turnstile", return_value=True), \
                patch("web.views._validate_contact_form_token", return_value=True):
            with translation.override("de"):
                url = reverse("v2:kontakt")
            self.client.post(url, {"first_name": "A", "last_name": "B", "email": "a@example.com",
                                   "message": "Hallo", "service": "Odoo", "website": "", "dl_referrer": "javascript:alert(1)"})
        msg = ContactMessage.objects.get()
        self.assertEqual(msg.source, "Direkt / unbekannt")
        self.assertEqual(msg.referrer, "")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", TURNSTILE_ENABLED=False,
                   STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                             "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class ContactOdooPushTests(TestCase):
    DATA = {"first_name": "A", "last_name": "B", "email": "a@example.com", "message": "Hallo",
            "service": "Odoo", "website": "", "dl_referrer": "https://www.google.ch/"}

    def _post(self):
        with patch("web.views._validate_turnstile", return_value=True), \
                patch("web.views._validate_contact_form_token", return_value=True):
            with translation.override("de"):
                return self.client.post(reverse("v2:kontakt"), self.DATA)

    def test_contact_is_pushed_to_odoo_with_source(self):
        with patch("web.odoo_sync.push_contact") as push:
            resp = self._post()
        self.assertEqual(resp.status_code, 302)
        push.assert_called_once()
        self.assertEqual(push.call_args.args[0].source, "Google (organisch)")

    def test_odoo_failure_does_not_break_request(self):
        with patch("web.odoo_sync.push_contact", side_effect=OSError("odoo down")):
            resp = self._post()
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 2)

    def test_lead_description_contains_source(self):
        from web.odoo_sync import _lead_values
        msg = ContactMessage(first_name="A", last_name="B", email="a@example.com", message="Hi",
                             service="Odoo", source="Google Ads", landing_page="/de/odoo/", utm="gclid=1")
        desc = _lead_values(msg)["description"]
        self.assertIn("Herkunft: Google Ads", desc)
        self.assertIn("Einstiegsseite: /de/odoo/", desc)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", TURNSTILE_ENABLED=False,
                   STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                             "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class BookingOdooPushTests(TestCase):
    DATA = {"first_name": "E", "last_name": "B", "email": "e@example.com", "branches": "odoo",
            "start_mode": "morning", "pains": "2027-01-12", "notes": "Bitte vormittags",
            "language": "de", "website": "", "dl_utm": "?utm_source=brief&utm_medium=qr"}

    def _post(self):
        with patch("web.views._validate_turnstile", return_value=True):
            return self.client.post(reverse("v2:booking_submit"), self.DATA)

    def test_booking_is_pushed(self):
        with patch("web.odoo_sync.push_booking") as push:
            resp = self._post()
        self.assertEqual(resp.status_code, 302)
        push.assert_called_once()

    def test_odoo_failure_does_not_break_booking(self):
        with patch("web.odoo_sync.push_booking", side_effect=OSError("odoo down")):
            resp = self._post()
        self.assertEqual(resp.headers["Location"], reverse("v2:booking_thanks"))
        self.assertEqual(StartRequest.objects.count(), 1)

    def test_booking_lead_values(self):
        from web.odoo_sync import _booking_values
        self._post()   # Odoo ist in Tests gesperrt → kein echter Push
        req = StartRequest.objects.get()
        vals = _booking_values(req)
        self.assertEqual(vals["name"], "Terminanfrage: E B")
        self.assertIn("Wunschdatum: 2027-01-12", vals["description"])
        self.assertIn("Herkunft: brief / qr", vals["description"])
        self.assertIn("Bitte vormittags", vals["description"])
        self.assertIsNone(req.odoo_lead_id)
