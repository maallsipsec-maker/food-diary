#!/usr/bin/env python3
"""Android-app szótárai: android/app/src/main/assets/i18n/<nyelv>.json

A webes szótárakból (static/js/lang/*.js) és az Android-specifikus szövegekből (android/i18n-android.json)
állítja elő. Használat a projekt gyökeréből:  python3 tools/android_i18n.py
Ellenőrzés (pl. tesztben): python3 tools/android_i18n.py --check  -> hibakód, ha a generált fájl elavult
vagy egy nyelvből hiányzik Android-szöveg.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANG_DIR = ROOT / "static" / "js" / "lang"
EXTRA = ROOT / "android" / "i18n-android.json"
OUT = ROOT / "android" / "app" / "src" / "main" / "assets" / "i18n"
I18N_JS = ROOT / "static" / "js" / "i18n.js"


def load_js_dict(path):
    """A szótárfájl (export default {...}) JSON-ként: megjegyzéssorok és záró vesszők nélkül."""
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("//")]
    text = "\n".join(lines)
    text = text[text.index("{"): text.rindex("}") + 1]
    text = re.sub(r",(\s*})", r"\1", text)
    return json.loads(text)


def langs():
    """Nyelvek és nevük a webes i18n.js LANGS sorából, ugyanabban a sorrendben."""
    m = re.search(r"export const LANGS=\{(.*?)\};", I18N_JS.read_text(encoding="utf-8"))
    return re.findall(r"(\w+):'([^']*)'", m.group(1))


def build():
    extra = json.loads(EXTRA.read_text(encoding="utf-8"))
    base_keys = set(extra["hu"])
    out, problems = {}, []
    for code, name in langs():
        d = load_js_dict(LANG_DIR / (code + ".js"))
        add = extra.get(code, {})
        missing = sorted(base_keys - set(add))
        if missing:
            problems.append("%s: hiányzó Android-szöveg: %s" % (code, ", ".join(missing)))
        d.update(add)
        d["_name"] = name
        out[code] = d
    index = {"langs": [[c, n] for c, n in langs()]}
    return out, index, problems


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=0, sort_keys=True) + "\n"


def main():
    check = "--check" in sys.argv
    out, index, problems = build()
    files = {OUT / (c + ".json"): dump(d) for c, d in out.items()}
    files[OUT / "index.json"] = dump(index)
    stale = [p for p, txt in files.items() if not p.exists() or p.read_text(encoding="utf-8") != txt]
    extra_files = [p for p in OUT.glob("*.json") if p not in files] if OUT.exists() else []
    if check:
        for p in stale:
            problems.append("elavult: %s (futtasd: python3 tools/android_i18n.py)" % p.relative_to(ROOT))
        for p in extra_files:
            problems.append("felesleges: %s" % p.relative_to(ROOT))
        print("\n".join(problems) or "ok")
        sys.exit(1 if problems else 0)
    OUT.mkdir(parents=True, exist_ok=True)
    for p, txt in files.items():
        p.write_text(txt, encoding="utf-8")
    for p in extra_files:
        p.unlink()
    print("\n".join(problems) or "ok: %d nyelv" % len(out))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
