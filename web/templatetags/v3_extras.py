"""
Template-Tags für die Vorschau des Scroll-Relaunchs (v3).

v3_assets: Das Szenen-Skript (static/v3/js/v3.js) setzt Bild-, Video- und Maskennamen selbst
zusammen. Mit CompressedManifestStaticFilesStorage heissen die Dateien nach
`collectstatic` aber `knife.<hash>.webp`. Dieses Tag schreibt für eine Namensliste die
endgültigen Adressen als JSON in die Seite; das Skript liest sie über
`document.getElementById('v3-assets')`.

    {% v3_assets "scene/knife.webp scene/t1.webp" %}
    {% v3_assets "scene/* loops/* masks/*" %}      {# * = alle Dateien des Ordners #}
"""
import json
import os
from functools import lru_cache

from django import template
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage
from django.utils.safestring import mark_safe

register = template.Library()

PREFIX = "v3/"


@lru_cache(maxsize=None)
def _folder(folder):
    path = finders.find(PREFIX + folder)
    if not path or not os.path.isdir(path):
        return ()
    return tuple(sorted(f"{folder}/{f}" for f in os.listdir(path) if not f.startswith(".")))


def _expand(names):
    for name in (names or "").split():
        if name.endswith("/*"):
            yield from _folder(name[:-2])
        else:
            yield name


@register.simple_tag
def bing_verification():
    """Meta-Tag zur Bestätigung in den Bing Webmaster Tools (settings.BING_SITE_VERIFICATION)."""
    from django.conf import settings
    code = "".join(ch for ch in getattr(settings, "BING_SITE_VERIFICATION", "") if ch.isalnum())
    return mark_safe(f'<meta name="msvalidate.01" content="{code}">') if code else ""


@register.simple_tag
def google_tag():
    """Google-Tag für Google Ads (Conversion-Tracking). Nur auf der Live-Seite (DEBUG aus) und nur,
    wenn settings.GOOGLE_TAG_ID gesetzt ist. Gehört direkt hinter <head>, einmal pro Seite."""
    from django.conf import settings
    tag_id = getattr(settings, "GOOGLE_TAG_ID", "")
    if settings.DEBUG or not tag_id:
        return ""
    tag_id = "".join(ch for ch in tag_id if ch.isalnum() or ch == "-")   # nur gültige ID-Zeichen
    # Snippet exakt wie von Google Ads vorgegeben (Google-Tag-Container GTM-…, Dez. 2026).
    return mark_safe(
        f'<script async src="https://www.googletagmanager.com/gtm.js?id={tag_id}"></script>\n'
        "  <script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
        "gtag('js',new Date());</script>"
    )


@register.simple_tag
def v3_assets(names):
    urls = {name: staticfiles_storage.url(PREFIX + name) for name in _expand(names)}
    data = json.dumps(urls, separators=(",", ":"))
    # JSON in <script> sicher machen (kein </script>-Ausbruch möglich).
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return mark_safe(f'<script id="v3-assets" type="application/json">{data}</script>')
