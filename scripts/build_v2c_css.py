"""Erzeugt web/static/v3/css/v2c.css aus web/static/css/v2.css.

Die 13 Seiten ohne Entwurf im Scroll-Relaunch (v3) behalten ihre v2-Bausteine (Reise, Showcase,
Vergleichstabelle, Formulare, FAQ …). Damit diese Bausteine im v3-Rahmen funktionieren, ohne mit
Menü/Fusszeile/Grundstilen von v3 zu kollidieren, wird jede Regel auf den Inhalts-Wrapper `.v2c`
begrenzt. Menü, Fusszeile, Loader, Skip-Link, body/html und @font-face entfallen; Keyframes erhalten
das Präfix `v2c-`. Die Anpassung an das v3-Kleid steht in v3/css/v2c-theme.css.

Neu erzeugen nach Änderungen an v2.css:  python scripts/build_v2c_css.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "web/static/css/v2.css"
DST = ROOT / "web/static/v3/css/v2c.css"

# Selektoren (erstes einfaches Element), die zu Menü/Fusszeile/Seitenrahmen von v2 gehören
DROP = re.compile(r"^(html|body|\.nav\b|\.links\b|\.has-dropdown\b|\.caret\b|\.dropdown|\.nav-right\b|\.lang\b|\.menu-btn\b|"
                  r"\.brand\b|\.mark\b|\.word\b|\.skip-link\b|\.v2-loader\b|\.foot\b|\.foot-|\.subnav\b)")


def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def parse(css, i=0):
    """Liefert Liste von (prelude, body|list) bis zur schliessenden Klammer."""
    out = []
    n = len(css)
    while i < n:
        j = css.find("{", i)
        k = css.find("}", i)
        if k != -1 and (j == -1 or k < j):
            return out, k + 1
        if j == -1:
            break
        prelude = css[i:j].strip()
        if prelude.startswith("@media") or prelude.startswith("@supports"):
            inner, i = parse(css, j + 1)
            out.append((prelude, inner))
        else:
            depth, m = 1, j + 1
            while depth and m < n:
                if css[m] == "{":
                    depth += 1
                elif css[m] == "}":
                    depth -= 1
                m += 1
            out.append((prelude, css[j + 1:m - 1].strip()))
            i = m
    return out, i


def scope_selector(sel):
    sel = sel.strip()
    if not sel:
        return None
    js = ""
    if sel.startswith(".js ") or sel.startswith(".no-js "):
        js, sel = sel.split(" ", 1)
        js += " "
    if sel == ".dl" or sel.startswith(".dl ") or sel.startswith(".dl:") or sel.startswith(".dl."):
        rest = sel[3:]
        return js + ".v2c" + rest
    if DROP.match(sel):
        return None
    if sel.startswith(":root"):
        return js + ".v2c" + sel[5:]
    return js + ".v2c " + sel


def render(rules, keyframes):
    out = []
    for prelude, body in rules:
        if isinstance(body, list):
            inner = render(body, keyframes)
            if inner.strip():
                out.append(f"{prelude} {{\n{inner}}}\n")
            continue
        if prelude.startswith("@font-face") or prelude.startswith("@import") or prelude.startswith("@charset"):
            continue
        if prelude.startswith("@keyframes") or prelude.startswith("@-webkit-keyframes"):
            name = prelude.split()[1]
            out.append(f"@keyframes v2c-{name} {{{body}}}\n")
            continue
        sels = [scope_selector(s) for s in prelude.split(",")]
        sels = [s for s in sels if s]
        if not sels:
            continue
        for name in keyframes:
            body = re.sub(r"(animation(?:-name)?\s*:[^;]*?)\b" + re.escape(name) + r"\b", r"\1v2c-" + name, body)
        out.append(", ".join(sels) + " { " + body + " }\n")
    return "".join(out)


def main():
    css = strip_comments(SRC.read_text(encoding="utf-8"))
    keyframes = sorted(set(re.findall(r"@keyframes\s+([\w-]+)", css)), key=len, reverse=True)
    rules, _ = parse(css)
    head = ("/* AUTOMATISCH ERZEUGT aus web/static/css/v2.css durch scripts/build_v2c_css.py – nicht von Hand bearbeiten.\n"
            "   v2-Bausteine für die v3-Seiten ohne eigenen Entwurf, begrenzt auf den Wrapper .v2c. */\n")
    DST.write_text(head + render(rules, keyframes), encoding="utf-8")
    print(DST, DST.stat().st_size, "Bytes,", len(keyframes), "Keyframes")


if __name__ == "__main__":
    main()
