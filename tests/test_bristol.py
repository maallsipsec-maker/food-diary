import json, os, sqlite3, subprocess, sys, tempfile, time, urllib.request, urllib.error, datetime as dt
from playwright.sync_api import sync_playwright
from kozos import OPEN_FOLDS

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
DB = T + "/t.db"
B = "http://127.0.0.1:18089"
d = (dt.date.today() - dt.timedelta(days=1)).isoformat()

# Régi formátumú adatbázis: a Bristol-érték tünetbejegyzésben van (ezt kell az induláskor átalakítani)
c = sqlite3.connect(DB)
c.execute("CREATE TABLE entries(id TEXT PRIMARY KEY, at TEXT NOT NULL, by TEXT, created INTEGER NOT NULL, data TEXT NOT NULL)")
c.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
old = [("a" * 16, d + "T07:00", {"type": "symptom", "at": d + "T07:00", "tags": [], "other": "", "severity": 1, "bristol": 3, "notes": "reggel"}),
       ("b" * 16, d + "T07:30", {"type": "symptom", "at": d + "T07:30", "tags": ["Hasfájás"], "other": "", "severity": 2, "bristol": 7, "notes": ""})]
for i, at, data in old:
    c.execute("INSERT INTO entries VALUES(?,?,?,?,?)", (i, at, "anna", 1, json.dumps(data)))
c.commit(); c.close()

env = dict(os.environ, DB_PATH=DB, PORT="18089", HOST="127.0.0.1"); env.pop("AUTH_USERS", None)


def start():
    p = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    return p


def call(path, data=None, method="POST"):
    r = urllib.request.Request(B + path, json.dumps(data).encode() if data is not None else None,
                               {"Content-Type": "application/json"}, method=method)
    try:
        resp = urllib.request.urlopen(r)
        return resp.status, (json.load(resp) if resp.status != 204 else None)
    except urllib.error.HTTPError as e:
        return e.code, None


srv = start()
try:
    # átalakítás: csak-Bristol tünet -> széklet (megjegyzéssel); tünet+Bristol -> tünet marad + új széklet
    _, st = call("/api/state", method="GET")
    by = {e["id"]: e for e in st["entries"]}
    assert by["a" * 16]["type"] == "stool" and by["a" * 16]["bristol"] == 3 and by["a" * 16]["notes"] == "reggel", by
    assert by["b" * 16]["type"] == "symptom" and "bristol" not in by["b" * 16] and by["b" * 16]["tags"] == ["Hasfájás"]
    new = [e for i, e in by.items() if i not in ("a" * 16, "b" * 16)]
    assert len(new) == 1 and new[0]["type"] == "stool" and new[0]["bristol"] == 7 and new[0]["at"] == d + "T07:30", new
    # újraindítás nem alakít újra (nincs duplikáció)
    srv.terminate(); srv.wait(); srv = start()
    assert len(call("/api/state", method="GET")[1]["entries"]) == 3
    for e in call("/api/state", method="GET")[1]["entries"]:
        call("/api/entries/" + e["id"], method="DELETE")

    # szerver: széklethez kell érvényes Bristol; tünethez továbbra is címke + erősség
    for bad in (None, 0, 8, True, "4"):
        assert call("/api/entries", {"type": "stool", "at": d + "T10:00", "bristol": bad})[0] == 400, bad
    assert call("/api/entries", {"type": "symptom", "at": d + "T10:00", "bristol": 6})[0] == 400
    assert call("/api/entries", {"type": "symptom", "at": d + "T10:00", "tags": ["Hasfájás"]})[0] == 400

    call("/api/entries", {"type": "meal", "at": d + "T08:00", "food": "Zabkása"})
    assert call("/api/entries", {"type": "stool", "at": d + "T09:00", "bristol": 4})[0] == 201          # normál
    call("/api/entries", {"type": "meal", "at": d + "T12:00", "food": "Joghurt", "allergens": ["Tej"]})
    assert call("/api/entries", {"type": "stool", "at": d + "T13:00", "bristol": 6, "notes": "x"})[0] == 201  # kóros

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 400, "height": 900})
        pg.add_init_script(OPEN_FOLDS)   # az összesítő kártyái nyitva
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        # összesítő: a normál (4) nem tünet, a kóros (6) igen, és az időablakban a Joghurthoz tartozik
        pg.goto(B + "/#osszesito"); pg.wait_for_selector("#foodTable .frow")
        stats = dict(zip(pg.locator("#stats dt").all_text_contents(), pg.locator("#stats dd").all_text_contents()))
        assert stats["Tünet"] == "1" and stats["Tünetes nap"] == "1", stats
        jog = pg.locator("#foodTable .frow:has-text('Joghurt')").inner_text()
        assert jog.split()[-3:] == ["1", "/", "1"] and "Bristol 6" in jog, jog   # tünet követte / összes
        assert "Bristol 6" in pg.inner_text("#tagCount") and "Bristol 4" not in pg.inner_text("#tagCount")
        # napló: külön bejegyzés, külön szűrő, három gomb egy sorban elfér
        pg.goto(B + "/#naplo"); pg.reload(); pg.wait_for_selector(".entry.stool")
        log = pg.inner_text("#log")
        assert "2 étkezés · 2 széklet" in log and "Bristol 4 (normál)" in log and "kóros állag" in log, log
        assert not pg.evaluate("document.documentElement.scrollWidth > innerWidth")
        boxes = [pg.locator(s).bounding_box() for s in ("#addMeal", "#addSym", "#addStool")]
        assert all(b and b["width"] > 90 for b in boxes) and len({round(b["y"]) for b in boxes}) == 1, boxes
        pg.screenshot(path=T + "/naplo.png")
        pg.click("#filters [data-f=stool]")
        assert pg.locator(".entry").count() == 2 and pg.locator(".entry.meal").count() == 0
        pg.click("#filters [data-f=all]")
        # riport: Bristol rész eloszlással, a kóros a tünet-eseményekben is
        pg.goto(B + "/#riport"); pg.reload(); pg.wait_for_selector("#repDoc h1")
        rep = pg.inner_text("#repDoc")
        assert "Széklet (Bristol-skála)" in rep and "4 (normál)" in rep and "Széklet: Bristol 6" in rep, rep
        assert pg.locator(".rt.bristol tbody td").all_inner_texts() == ["0×", "0×", "0×", "1×", "0×", "1×", "0×"]
        ev = pg.locator(".rt.ev").inner_text()
        assert "Bristol 6 (pépes)" in ev and "Bristol 4" not in ev, ev
        # űrlap: +Széklet gomb, Bristol kötelező, menthető; tünet űrlapon nincs Bristol
        pg.goto(B + "/#naplo"); pg.reload(); pg.wait_for_selector("#addStool")
        pg.click("#addSym")
        assert not pg.locator("#fBristol").is_visible()
        pg.click("[data-close] >> nth=1")
        pg.click("#addStool")
        assert pg.inner_text("#sheetTitle") == "Széklet rögzítése" and not pg.locator("#fFood").is_visible()
        pg.click("#saveBtn")
        assert "állagát" in pg.inner_text("#formError")
        pg.select_option("#fBristol", "2"); pg.click("#saveBtn")
        pg.wait_for_selector("#sheet", state="hidden")
        pg.locator(".entry.stool:has-text('Bristol 6') >> text=Szerkesztés").click()
        assert pg.input_value("#fBristol") == "6" and pg.inner_text("#sheetTitle") == "Széklet szerkesztése"
        br.close()
    _, st = call("/api/state", method="GET")
    assert sorted(e["bristol"] for e in st["entries"] if e["type"] == "stool") == [2, 4, 6]
    assert not errors, errors
    print("ok: széklet külön típus (átalakítás, számolás, napló, riport, űrlap) rendben")
finally:
    srv.terminate()
