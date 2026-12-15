#!/usr/bin/env python3
"""Fordítás ellenőrzése: python3 tools/i18n_check.py <nyelvkód>   (pl. en)

Kiírja, mely kulcsok hiányoznak a static/js/lang/<kód>.js szótárból a magyarhoz képest, mely tárolt
értékeknek (allergén, tünet, tényező, eredet, elkészítés, tartam, tünetcsoport) nincs még fordítása
(„v.<fajta>.<érték>” kulcs), és melyik kulcs felesleges. Kódként „hu” a teljes értéklistát adja,
másolható sablonnak.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "static" / "js"
KEY_RE = re.compile(r'^\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*:', re.M)


def keys(path):
    out = []
    for m in KEY_RE.finditer(path.read_text(encoding="utf-8")):
        k = m.group(1)
        out.append(json.loads(k) if k[0] == '"' else k[1:-1].replace("\\'", "'"))
    return out


def js_list(src, name):
    m = re.search(r"export const %s=\[(.*?)\];" % name, src, re.S)
    return re.findall(r"'([^']*)'", m.group(1))


def stored_values():
    """A tárolt (magyar) értékek: model.js listái és az index.html választói."""
    model = (JS / "model.js").read_text(encoding="utf-8")
    vals = [("alg", v) for v in js_list(model, "ALLERGENS")]
    vals += [("trig", v) for v in js_list(model, "TRIGGERS")]
    vals += [("source", v) for v in js_list(model, "SOURCES")]
    for g, items in re.findall(r"\{g:'([^']*)'(?:,danger:true)?,items:\[(.*?)\]\}", model):
        vals.append(("tagGroup", g))
        vals += [("tag", v) for v in re.findall(r"'([^']*)'", items)]
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    vals += [(k, v) for v, k in re.findall(r'<option value="([^"]+)" data-i18n-v="(\w+)"', html)]
    return ["v.%s.%s" % kv for kv in vals]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    code = sys.argv[1]
    hu = [k for k in keys(JS / "lang" / "hu.js")]
    values = stored_values()
    if code == "hu":
        for v in values:
            print("  %s: %s," % (json.dumps(v, ensure_ascii=False), json.dumps(v.split(".", 2)[2], ensure_ascii=False)))
        return
    path = JS / "lang" / (code + ".js")
    if not path.exists():
        sys.exit("Nincs ilyen szótár: %s" % path.relative_to(ROOT))
    have = set(keys(path))
    missing = [k for k in hu if k not in have]
    missing_v = [k for k in values if k not in have]
    extra = sorted(have - set(hu) - set(values))
    for title, lst in (("Hiányzó szöveg", missing), ("Hiányzó tárolt érték", missing_v), ("Felesleges kulcs", extra)):
        print("%s (%d):" % (title, len(lst)))
        for k in lst:
            print("  " + k)
    sys.exit(1 if missing or missing_v else 0)


if __name__ == "__main__":
    main()
