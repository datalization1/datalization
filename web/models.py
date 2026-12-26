# web/models.py
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _, get_language

class CaseStudy(models.Model):
    title       = models.CharField(max_length=160)
    category    = models.CharField(max_length=80, blank=True)
    slug        = models.SlugField(unique=True, blank=True)
    summary     = models.TextField(_("Solution (DE)"), blank=True,
        help_text=_("Deutsche Version des Lösungstexts."))
    summary_en  = models.TextField(_("Solution (EN)"), blank=True,
        help_text=_("English version of the solution text."))

    # ✨ NEU: Struktur à la Kreativstorm
    client_brief   = models.TextField(_("Client"), blank=True,
        help_text=_("Kurzbeschreibung des Kunden (keine Namen)."))
    problem_brief    = models.TextField(_("Problem (DE)"), blank=True,
        help_text=_("Deutsche Version: Welches Problem/Engpass bestand?"))
    problem_brief_en = models.TextField(_("Problem (EN)"), blank=True,
        help_text=_("English version of the challenge description."))
    result_points    = models.TextField(_("Result Bullet points (DE)"), blank=True,
        help_text=_("Deutsche Aufzählung, je Zeile ein Punkt."))
    result_points_en = models.TextField(_("Result Bullet points (EN)"), blank=True,
        help_text=_("English bullet points, one per line."))

    preview_animation = models.FileField(upload_to="cases/previews/", blank=True, null=True)
    image       = models.ImageField(upload_to="cases/", blank=True, null=True)
    date        = models.DateField()
    published   = models.BooleanField(
        _("Aktiv"),
        default=True,
        help_text=_("Steuert, ob diese Case Study auf der Website angezeigt wird."),
    )

    # Optional: vorhandene Felder beibehalten
    kpis        = models.JSONField(blank=True, null=True)
    tech_stack  = models.CharField(max_length=255, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:50]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("web:case_detail", kwargs={"slug": self.slug})


    def _pick(self, de_value, en_value):
        lang = (get_language() or "").split("-")[0]
        if lang == "en" and en_value:
            return en_value
        return de_value

    @property
    def problem_localized(self):
        return self._pick(self.problem_brief, self.problem_brief_en)

    @property
    def summary_localized(self):
        return self._pick(self.summary, self.summary_en)

    def result_list(self):
        """Resultat-Zeilen als Liste (für Bullets), sprachabhängig."""
        source = self._pick(self.result_points, self.result_points_en)
        if not source:
            return []
        return [ln.strip() for ln in source.splitlines() if ln.strip()]

    @property
    def safe_image_url(self):
        if not self.image or not getattr(self.image, "name", ""):
            return ""
        try:
            if not self.image.storage.exists(self.image.name):
                return ""
            return self.image.url
        except Exception:
            return ""

    @property
    def safe_preview_animation_url(self):
        if not self.preview_animation or not getattr(self.preview_animation, "name", ""):
            return ""
        try:
            if not self.preview_animation.storage.exists(self.preview_animation.name):
                return ""
            return self.preview_animation.url
        except Exception:
            return ""

    class Meta:
        ordering = ["-date"]


class AttributionFields(models.Model):
    """Herkunft einer Website-Anfrage (siehe web/attribution.py). Wird beim Absenden
    aus versteckten Formularfeldern übernommen – kein Cookie, nur für diese Anfrage."""
    source = models.CharField(_("Herkunft"), max_length=80, blank=True,
                              help_text=_("z. B. Google Ads, Google (organisch), LinkedIn, Direkt"))
    landing_page = models.CharField(_("Einstiegsseite"), max_length=300, blank=True)
    referrer = models.CharField(_("Verweisende Seite"), max_length=300, blank=True)
    utm = models.CharField(_("Kampagnen-Parameter"), max_length=300, blank=True)

    class Meta:
        abstract = True


class ContactMessage(AttributionFields):
    created = models.DateTimeField(auto_now_add=True)
    
    first_name = models.CharField(_("First name"), max_length=80)
    last_name = models.CharField(_("Last name"), max_length=80)
    company = models.CharField(_("Company"), max_length=150, blank=True, null=True)
    
    email = models.EmailField(_("Email"))
    phone = models.CharField(_("Phone"), max_length=50, blank=True, null=True)
    service = models.CharField(
        _("Requested service"), max_length=60, blank=True,
        help_text=_("Auswahl aus dem Kontaktformular."),
    )
    message = models.TextField(_("Message"))
    language = models.CharField(_("Language"), max_length=5, default="de")

    handled = models.BooleanField(_("Processed"), default=False)

    # Direkt-Push ins Odoo-CRM (Website-Anfrage → crm.lead). Für Nachverfolgung
    # und Retry, falls Odoo beim Absenden nicht erreichbar war.
    odoo_lead_id = models.IntegerField(_("Odoo lead id"), null=True, blank=True)
    odoo_synced_at = models.DateTimeField(_("Odoo synced at"), null=True, blank=True)

    class Meta:
        ordering = ["-created"]
        verbose_name = _("Contact message")
        verbose_name_plural = _("Contact messages")

    def __str__(self):
        company_str = f" ({self.company})" if self.company else ""
        return f"{self.first_name} {self.last_name}{company_str} – {self.created:%Y-%m-%d}"


class StartRequest(AttributionFields):
    created = models.DateTimeField(auto_now_add=True)
    first_name = models.CharField(_("First name"), max_length=80)
    last_name = models.CharField(_("Last name"), max_length=80)
    company = models.CharField(_("Company"), max_length=150, blank=True, null=True)
    email = models.EmailField(_("Email"))
    phone = models.CharField(_("Phone"), max_length=50, blank=True, null=True)
    branches = models.CharField(_("Branches"), max_length=255, blank=True, null=True)
    pains = models.CharField(_("Challenges"), max_length=255, blank=True, null=True)
    start_mode = models.CharField(_("Start mode"), max_length=80, blank=True, null=True)
    notes = models.TextField(_("Notes"), blank=True, null=True)
    language = models.CharField(_("Language"), max_length=5, default="de")

    handled = models.BooleanField(_("Processed"), default=False)

    # Direkt-Push ins Odoo-CRM (Terminanfrage → crm.lead), wie bei ContactMessage.
    odoo_lead_id = models.IntegerField(_("Odoo lead id"), null=True, blank=True)
    odoo_synced_at = models.DateTimeField(_("Odoo synced at"), null=True, blank=True)

    class Meta:
        ordering = ["-created"]
        verbose_name = _("Start request")
        verbose_name_plural = _("Start requests")

    def __str__(self):
        company_str = f" ({self.company})" if self.company else ""
        return f"{self.first_name} {self.last_name}{company_str} – {self.created:%Y-%m-%d}"
        
class Page(models.Model):
    slug = models.SlugField(primary_key=True)
    title_de = models.CharField(max_length=160)
    title_en = models.CharField(max_length=160)
    body_de  = models.TextField(blank=True)
    body_en  = models.TextField(blank=True)


class ContentBlock(models.Model):
    """Generisch editierbarer Inhalts-Block (CMS-lite).

    Templates holen ihn über {% content_block "schluessel" %}. So lassen sich
    einzelne Homepage-Texte/Bilder in der Admin pflegen, ohne pro Sektion ein
    eigenes Modell zu bauen. Anbindung an die (neue) Homepage via Template-Tag.
    """
    key = models.SlugField(_("Schlüssel"), unique=True,
                           help_text=_("Technischer Name, z. B. home_hero_title."))
    label = models.CharField(_("Bezeichnung"), max_length=160, blank=True,
                             help_text=_("Für dich: wo/was ist dieser Block?"))
    text_de = models.TextField(_("Text (DE)"), blank=True)
    text_en = models.TextField(_("Text (EN)"), blank=True)
    image = models.ImageField(_("Bild"), upload_to="content/", blank=True, null=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]
        verbose_name = _("Inhalts-Block")
        verbose_name_plural = _("Inhalts-Blöcke")

    def __str__(self):
        return self.label or self.key

    def localized(self):
        lang = (get_language() or "").split("-")[0]
        if lang == "en" and self.text_en:
            return self.text_en
        return self.text_de


# Die Lead-Gen-/CRM-Models (NewCompany, RealEstateLead, AcquisitionLead) wohnen
# seit dem App-Split (10.11.2026) in der App `leadgen` → leadgen/models.py.
