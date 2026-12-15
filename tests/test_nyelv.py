# Többnyelvűség: a böngésző nyelve szerint indul, a választóval váltható és megmarad; a tárolt (magyar) értékek
# fordítva jelennek meg, de magyarul mentődnek; többes szám; minden szótár teljes; nincs hiányzó kulcs a konzolban.
import json, os, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18110", HOST="127.0.0.1")
env.pop("AUTH_USERS", None)
B = "http://127.0.0.1:18110"


def post(path, data):
    r = urllib.request.Request(B + path, json.dumps(data).encode(), {"Content-Type": "application/json"}, method="POST")
    return json.load(urllib.request.urlopen(r))


for lang in ("en", "de", "es", "fr", "pl", "pt", "zh"):
    r = subprocess.run([sys.executable, PROJ + "/tools/i18n_check.py", lang], capture_output=True, text=True)
    assert r.returncode == 0 and "Felesleges kulcs (0)" in r.stdout, r.stdout

srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)
    import datetime as dt
    today = dt.date.today().isoformat()
    m = post("/api/entries", {"type": "meal", "at": today + "T08:00", "food": "Joghurt", "allergens": ["Tej"], "prep": "főtt"})
    post("/api/entries", {"type": "symptom", "at": today + "T08:40", "tags": ["Hasfájás"], "severity": 2, "mealId": m["id"]})

    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(locale="en-US", viewport={"width": 400, "height": 900})
        pg = ctx.new_page()
        warns = []
        pg.on("pageerror", lambda e: warns.append(str(e)))
        pg.on("console", lambda msg: warns.append(msg.text) if msg.type in ("error", "warning") else None)
        pg.goto(B + "/#naplo")
        pg.wait_for_selector("#log article")
        assert pg.evaluate("document.documentElement.lang") == "en"
        assert pg.inner_text("#tabLog") == "Diary" and pg.title() == "Food & Symptom Diary"
        head = pg.inner_text("#log details.day summary")
        assert "1 meal" in head and "1 symptom" in head and "meals" not in head, head      # többes szám
        body = pg.inner_text("#log")
        assert "Milk" in body and "Abdominal pain" in body and "MODERATE" in body.upper() and "boiled" in body, body
        assert "approx. 40 min after eating" in body, body

        # új bejegyzés angol felületről: a tárolt érték magyar marad
        pg.click("#addMeal"); pg.fill("#fFood", "Toast")
        pg.click("#algBox label:has-text('Gluten')")
        pg.select_option("#fPrep", label="raw")
        pg.click("#saveBtn"); pg.wait_for_selector("#sheet", state="hidden")
        st = json.load(urllib.request.urlopen(B + "/api/state"))
        toast = [e for e in st["entries"] if e.get("food") == "Toast"][0]
        assert toast["allergens"] == ["Glutén"] and toast["prep"] == "nyers", toast

        # váltás németre: újratöltés után is német
        pg.select_option("#langSel", "de")
        pg.wait_for_function("document.documentElement.lang==='de'")
        pg.wait_for_selector("#log article")
        assert pg.inner_text("#tabLog") == "Tagebuch"
        pg.reload(); pg.wait_for_selector("#log article")
        assert pg.inner_text("#tabLog") == "Tagebuch" and pg.input_value("#langSel") == "de"
        pg.goto(B + "/#riport"); pg.wait_for_selector("#repDoc h1")
        assert "Ernährungs- und Symptomtagebuch" in pg.inner_text("#repDoc")
        # a riportban is váltható (ott a fejléc rejtve van), és a riport nézet marad
        assert pg.is_visible("#rLang") and pg.is_hidden("#langSel")
        pg.select_option("#rLang", "en")
        pg.wait_for_function("document.documentElement.lang==='en'"); pg.wait_for_selector("#repDoc h1")
        assert "Food & Symptom Diary" in pg.inner_text("#repDoc") and "#riport" in pg.url
        # megosztó link (orvos): ott is van választó
        sh = post("/api/shares", {"days": 1, "profile": st["profiles"][0]["id"]})
        doc = ctx.new_page(); doc.goto(B + "/r/" + sh["token"]); doc.wait_for_selector("#repDoc h1")
        doc.select_option("#rLang", "es")
        doc.wait_for_function("document.documentElement.lang==='es'"); doc.wait_for_selector("#repDoc h1")
        assert "Diario de comidas y síntomas" in doc.inner_text("#repDoc") and "/r/" in doc.url
        doc.close()
        pg.goto(B + "/#naplo"); pg.select_option("#langSel", "de")
        pg.wait_for_function("document.documentElement.lang==='de'"); pg.wait_for_selector("#log article")

        # spanyol, majd vissza magyarra
        pg.goto(B + "/#naplo"); pg.select_option("#langSel", "es")
        pg.wait_for_function("document.documentElement.lang==='es'"); pg.wait_for_selector("#log article")
        assert pg.inner_text("#tabLog") == "Diario"
        pg.select_option("#langSel", "hu")
        pg.wait_for_function("document.documentElement.lang==='hu'"); pg.wait_for_selector("#log article")
        assert pg.inner_text("#tabLog") == "Napló"
        assert not warns, warns
        br.close()
    print("ok: nyelvek (böngésző szerinti indulás, váltás, megmaradás, tárolt értékek, többes szám, teljes szótárak) rendben")
finally:
    srv.terminate()
