"""Smoke-Test der eigenen Datalization-Admin (/custom-admin/, Passwort-Login).

Ersetzt die früheren Tests der Django-Admin, die in datalization_site/urls.py abgeschaltet ist.
"""
from datetime import date

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from .models import CaseStudy, ContactMessage, StartRequest
from .test_it_pages import NO_MANIFEST


def _url(name, *args):
    with translation.override("de"):
        return reverse(f"web:{name}", args=args)


@NO_MANIFEST
@override_settings(ADMIN_PASSWORD="geheim-123")
class CustomAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ContactMessage.objects.create(first_name="Max", last_name="Muster", email="max@example.com",
                                      service="Odoo", message="Hallo")
        StartRequest.objects.create(first_name="Erika", last_name="Beispiel", email="erika@example.com",
                                    branches="odoo", language="de")
        cls.case = CaseStudy.objects.create(title="Referenz", slug="referenz", summary="x",
                                            date=date(2026, 1, 1), published=True)

    def _login(self):
        return self.client.post(_url("admin_login"), {"password": "geheim-123"})

    def test_login_page_uses_datalization_branding(self):
        resp = self.client.get(_url("admin_login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Datalization")

    def test_pages_require_login(self):
        resp = self.client.get(_url("custom_admin"))
        self.assertRedirects(resp, _url("admin_login"), fetch_redirect_response=False)

    def test_wrong_password_is_rejected(self):
        resp = self.client.post(_url("admin_login"), {"password": "falsch"})
        self.assertEqual(resp.status_code, 200)
        self.assertNotEqual(self.client.session.get("custom_admin"), True)

    def test_index_lists_and_forms_render(self):
        self.assertRedirects(self._login(), _url("custom_admin"), fetch_redirect_response=False)
        for url in (_url("custom_admin"), _url("admin_contacts"), _url("admin_bookings"), _url("admin_cases"),
                    _url("admin_case_new"), _url("admin_case_edit", self.case.pk), _url("admin_content")):
            self.assertEqual(self.client.get(url).status_code, 200, url)
