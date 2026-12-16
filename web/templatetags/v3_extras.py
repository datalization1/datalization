"""
Template-Tags für die Vorschau des Scroll-Relaunchs (v3).

v3_assets: Das Szenen-Skript (static/v3/js/v3.js) setzt Bild- und Videonamen selbst
zusammen. Mit CompressedManifestStaticFilesStorage heissen die Dateien nach
`collectstatic` aber `knife.<hash>.webp`. Dieses Tag schreibt für eine Namensliste die
endgültigen Adressen als JSON in die Seite; das Skript liest sie über
`document.getElementById('v3-assets')`.

    {% v3_assets "scene/knife.webp scene/t1.webp" %}
"""
import json

from django import template
from django.contrib.staticfiles.storage import staticfiles_storage
from django.utils.safestring import mark_safe

register = template.Library()

PREFIX = "v3/"


@register.simple_tag
def v3_assets(names):
    urls = {}
    for name in (names or "").split():
        urls[name] = staticfiles_storage.url(PREFIX + name)
    data = json.dumps(urls, separators=(",", ":"))
    # JSON in <script> sicher machen (kein </script>-Ausbruch möglich).
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return mark_safe(f'<script id="v3-assets" type="application/json">{data}</script>')
