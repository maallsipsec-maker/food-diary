# Összesítő: „tünet / összes” forma, „érdemes figyelni” jelzés, a tünet előtti étkezéshez kötés javítása,
# kezelés alatti napok kihagyása, összecsukható kártyák, az étel eredete, és a régi „bolti, kész” átírása.
import datetime as dt, json, os, sqlite3, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
DB = T + "/t.db"
env = dict(os.environ, DB_PATH=DB, PORT="18095", HOST="127.0.0.1")
env.pop("AUTH_USERS", None)
B = "http://127.0.0.1:18095"


def start():
    srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)
    return srv


def post(path, data):
    r = urllib.request.Request(B + path, json.dumps(data).encode(), {"Content-Type": "application/json"}, method="POST")
    return json.load(urllib.request.urlopen(r))


def state():
    return json.load(urllib.request.urlopen(B + "/api/state"))


day = lambda n: (dt.date.today() - dt.timedelta(days=n)).isoformat()   # n nappal ezelőtt
meal = lambda at, food, **kw: post("/api/entries", {"type": "meal", "at": at, "food": food, **kw})["id"]
sym = lambda at, meal_id=None: post("/api/entries", {"type": "symptom", "at": at, "tags": ["Hasfájás"], "severity": 1,
                                                     "mealId": meal_id})["id"]

srv = start()
try:
    # --- szerver: eredet ellenőrzése, a régi „bolti, kész” elkészítés eredetté alakul ---
    meal(day(12) + "T09:00", "Keksz", prep="bolti, kész")
    meal(day(12) + "T10:00", "Alma", source="Nincsilyen")
    by_food = {e["food"]: e for e in state()["entries"] if e.get("food")}
    assert by_food["Keksz"]["prep"] == "" and by_food["Keksz"]["source"] == "Kényelmi étel (bolti, kész)", by_food["Keksz"]
    assert by_food["Alma"]["source"] == "", by_food["Alma"]

    # --- adatok az összesítőhöz (6 órás ablak, 14 nap) ---
    for n in range(1, 11):                                    # 10 sima étkezés, utána nincs tünet
        meal(day(n) + "T07:00", "Rizs")
    for n in range(3, 9):                                     # 6 szezámos, mindegyik után megjelölt tünet
        sid = meal(day(n) + "T15:00", "Szezámszelet", allergens=["Szezámmag"])
        sym(day(n) + "T15:30", sid)
    # a tünet a hozzá kötött étkezés ELŐTT volt: nem az okozta (a tészta nem kaphat tünetet)
    tid = meal(day(9) + "T13:00", "Tészta", allergens=["Tej"], source="Házi")
    sym(day(9) + "T12:59", tid)
    # kezelési szakasz: az alatta lévő nap kimarad a táblákból (ha a kapcsoló be van kapcsolva)
    meal(day(2) + "T12:00", "Leves")
    sym(day(2) + "T12:30")
    post("/api/phases", {"kind": "treat", "subject": "Antibiotikum", "start": day(2), "end": day(2), "profile": state()["profiles"][0]["id"]})

    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 400, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(B + "/#osszesito")
        pg.wait_for_selector("#stats dd")

        # összecsukva indul, a fejlécben egy soros összefoglaló
        assert not pg.eval_on_selector("details[data-fold=alg]", "e=>e.open")
        assert pg.inner_text("#gAlg") == "érdemes figyelni: Szezámmag", pg.inner_text("#gAlg")
        assert pg.inner_text("#gSrc") == "nincs kiemelt eredet (2)", pg.inner_text("#gSrc")
        assert pg.inner_text("#gTrig") == "nincs adat", pg.inner_text("#gTrig")      # minden kártya kap összefoglalót
        assert pg.inner_text("#gPhases") == "1 lezárt", pg.inner_text("#gPhases")   # a szakasz már véget ért
        pg.click("details[data-fold=alg] > summary"); pg.click("details[data-fold=food] > summary")
        row = lambda tbl, name: pg.locator("%s .frow:has-text('%s')" % (tbl, name)).inner_text().split()

        assert row("#algTable", "Szezámmag")[-3:] == ["6", "/", "6"]                     # tünet követte / összes
        assert pg.locator("#algTable .frow:has-text('Szezámmag') .flag").count() == 1
        assert row("#algTable", "Tej")[-3:] == ["0", "/", "1"], row("#algTable", "Tej")  # a később evett tészta nem ok
        assert pg.locator("#algTable .frow.few:has-text('Tej')").count() == 1           # 5 alatt halvány
        assert pg.locator("#algTable .frow.ctl").count() == 1                            # kontrollsor

        # kezelés: alapból kimarad, a kapcsolóval visszakerül
        assert pg.is_checked("#exclTreat") and "Kihagyva (kezelés)" in pg.text_content("#stats")   # text_content: a CSS nagybetűsítése nélkül
        assert pg.locator("#foodTable .frow:has-text('Leves')").count() == 0
        pg.uncheck("#exclTreat")
        assert pg.locator("#foodTable .frow:has-text('Leves')").count() == 1
        assert "Kihagyva" not in pg.text_content("#stats")
        pg.check("#exclTreat")

        # a nyitott kártya újratöltés után is nyitva marad
        pg.reload(); pg.wait_for_selector("#stats dd")
        assert pg.eval_on_selector("details[data-fold=alg]", "e=>e.open")

        # riport: a táblák kihagyják a kezelést, a teljes napló nem
        pg.goto(B + "/#riport"); pg.wait_for_selector("#repDoc h1")
        doc = pg.inner_text("#repDoc")
        assert "kezelés alatti nap" in doc and "Leves" in doc and "6 / 6" in doc and "érdemes figyelni" in doc

        # űrlap: eredet választható, újrakattintva törlődik; nincs már „bolti, kész” elkészítés
        pg.goto(B + "/#naplo"); pg.wait_for_selector("#addMeal")
        pg.click("#addMeal")
        assert "bolti, kész" not in pg.eval_on_selector_all("#fPrep option", "o=>o.map(x=>x.textContent)")
        r = '#srcBox input[value="Ipari konyha / étterem"]'
        pg.click(r); assert pg.is_checked(r)
        pg.click(r); assert not pg.is_checked(r)
        pg.click(r); pg.fill("#fFood", "Menzás ebéd"); pg.click("#saveBtn")
        pg.wait_for_selector(".alg.src")
        assert any(e.get("source") == "Ipari konyha / étterem" for e in state()["entries"])
        assert not errs, errs
        br.close()
finally:
    srv.terminate(); srv.wait()

# --- induláskori átírás: régi adatbázisban tárolt „bolti, kész” ---
c = sqlite3.connect(DB)
rid, data = c.execute("SELECT id, data FROM entries WHERE data LIKE '%Keksz%'").fetchone()
d = json.loads(data); d["prep"] = "bolti, kész"; d.pop("source", None)
c.execute("UPDATE entries SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), rid)); c.commit(); c.close()
srv = start()
try:
    k = next(e for e in state()["entries"] if e.get("food") == "Keksz")
    assert k["prep"] == "" and k["source"] == "Kényelmi étel (bolti, kész)", k
finally:
    srv.terminate()
print("ok: összesítő (arány-forma, jelzés, kötés-javítás, kezelés kihagyása, kártyák, eredet, átírás) rendben")
