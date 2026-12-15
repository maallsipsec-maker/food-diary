import json, os, sqlite3, subprocess, sys, tempfile, time, urllib.request, urllib.error, datetime as dt
from playwright.sync_api import sync_playwright
from kozos import OPEN_FOLDS

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
DB = T + "/t.db"
B = "http://127.0.0.1:18093"
d = (dt.date.today() - dt.timedelta(days=1)).isoformat()

# Profilok előtti adatbázis: becenév a meta táblában, bejegyzések és egy megosztó link profil nélkül
c = sqlite3.connect(DB)
c.execute("CREATE TABLE entries(id TEXT PRIMARY KEY, at TEXT NOT NULL, by TEXT, created INTEGER NOT NULL, data TEXT NOT NULL)")
c.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
c.execute("CREATE TABLE shares(id TEXT PRIMARY KEY, th TEXT NOT NULL UNIQUE, exp INTEGER NOT NULL, created INTEGER NOT NULL, by TEXT)")
c.execute("INSERT INTO meta VALUES('child','Bori')")
c.execute("INSERT INTO meta VALUES('migr_stool','0')")
c.execute("INSERT INTO entries VALUES(?,?,?,?,?)", ("a" * 16, d + "T08:00", "anna", 1,
          json.dumps({"type": "meal", "at": d + "T08:00", "food": "Joghurt", "allergens": ["Tej"]})))
c.commit(); c.close()

env = dict(os.environ, DB_PATH=DB, PORT="18093", HOST="127.0.0.1"); env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def call(path, data=None, method="GET"):
    r = urllib.request.Request(B + path, json.dumps(data).encode() if data is not None else None,
                               {"Content-Type": "application/json"}, method=method)
    try:
        resp = urllib.request.urlopen(r)
        return resp.status, (json.load(resp) if resp.status != 204 else None)
    except urllib.error.HTTPError as e:
        return e.code, None


def until(cond, what):
    for _ in range(50):
        if cond(): return
        time.sleep(0.1)
    raise AssertionError("nem teljesült: " + what)


try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    # átalakítás: a régi becenévvel létrejön az első profil, a bejegyzés hozzá kerül
    _, st = call("/api/state")
    assert [p["name"] for p in st["profiles"]] == ["Bori"], st["profiles"]
    bori = st["profiles"][0]["id"]
    assert st["entries"][0]["profile"] == bori

    # API: új profil, átnevezés, üres név tilos
    assert call("/api/profiles", {"name": "  "}, "POST")[0] == 400
    _, r = call("/api/profiles", {"name": "Peti"}, "POST"); peti = r["id"]
    assert call("/api/profiles/" + peti, {"name": "Petike"}, "PUT")[0] == 200
    assert call("/api/entries", {"type": "meal", "at": d + "T09:00", "food": "Tojás", "allergens": ["Tojás"], "profile": peti}, "POST")[0] == 201
    assert call("/api/entries", {"type": "stool", "at": d + "T12:00", "bristol": 6, "profile": peti}, "POST")[0] == 201
    # profil nélküli kérés (régi kliens) az első profilba kerül
    assert call("/api/entries", {"type": "meal", "at": d + "T10:00", "food": "Rizs"}, "POST")[0] == 201
    # törlés: bejegyzéses profil nem, üres igen, utolsó nem
    assert call("/api/profiles/" + peti, method="DELETE")[0] == 409
    _, r = call("/api/profiles", {"name": "Üres"}, "POST")
    assert call("/api/profiles/" + r["id"], method="DELETE")[0] == 204
    # megosztó link: profil kötelező, és csak annak a gyereknek az adatát adja
    assert call("/api/shares", {"days": 1}, "POST")[0] == 400
    _, sh = call("/api/shares", {"days": 1, "profile": peti}, "POST")
    _, pub = call("/api/shared/" + sh["token"])
    assert pub["child"] == "Petike" and sorted(e.get("food", "") for e in pub["entries"]) == ["", "Tojás"], pub
    assert [s["profileName"] for s in call("/api/shares")[1]["shares"]] == ["Petike"]

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 400, "height": 900})
        pg.add_init_script(OPEN_FOLDS)   # az összesítő kártyái nyitva
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(B + "/"); pg.wait_for_selector(".entry")
        # alapból az első profil (Bori): csak az ő bejegyzései
        assert pg.locator("#profSel option").all_inner_texts() == ["Bori", "Petike"]
        log = pg.inner_text("#log"); assert "Joghurt" in log and "Rizs" in log and "Tojás" not in log, log
        assert not pg.evaluate("document.documentElement.scrollWidth > innerWidth")
        # váltás Petikére: napló, összesítő, riport mind az övé
        pg.select_option("#profSel", peti)
        log = pg.inner_text("#log"); assert "Tojás" in log and "Joghurt" not in log, log
        pg.goto(B + "/#osszesito"); pg.reload(); pg.wait_for_selector("#foodTable .frow")
        assert pg.input_value("#profSel") == peti, "a választás megmarad újratöltés után"
        ft = pg.inner_text("#foodTable"); assert "Tojás" in ft and "Joghurt" not in ft, ft
        pg.goto(B + "/#riport"); pg.reload(); pg.wait_for_selector("#repDoc h1")
        assert "Riport · Petike" in pg.inner_text("#repDoc")
        # új bejegyzés a kiválasztott profilba kerül
        pg.goto(B + "/#naplo"); pg.reload(); pg.wait_for_selector("#addMeal")
        pg.click("#addMeal"); pg.fill("#fFood", "Banán"); pg.click("#saveBtn")
        pg.wait_for_selector("text=Banán")
        _, st = call("/api/state")
        assert next(e for e in st["entries"] if e.get("food") == "Banán")["profile"] == peti
        # új profil a felületről, üres -> törölhető
        pg.click("#profNew"); pg.fill("#profName", "Teszt"); pg.click("#profForm button[type=submit]")
        until(lambda: "Teszt" in pg.locator("#profSel option").all_inner_texts() and pg.locator("#profSel option:checked").inner_text() == "Teszt", "új profil kiválasztva")
        assert pg.locator("#profDel").is_visible() and "Még nincs bejegyzés" in pg.inner_text("#log")
        pg.click("#profDel")
        until(lambda: "Teszt" not in pg.locator("#profSel option").all_inner_texts(), "profil törölve")
        # átnevezés
        pg.select_option("#profSel", bori)
        assert not pg.locator("#profDel").is_visible()          # van bejegyzése
        pg.click("#profRename"); assert pg.input_value("#profName") == "Bori"
        pg.fill("#profName", "Borka"); pg.click("#profForm button[type=submit]")
        until(lambda: "Borka" in pg.locator("#profSel option").all_inner_texts(), "átnevezés")
        # megosztó linkes oldal: nincs profilválasztó, csak Petike adata
        pg.goto(B + "/r/" + sh["token"]); pg.wait_for_selector("#repDoc h1")
        rep = pg.inner_text("#repDoc")
        assert "Riport · Petike" in rep and "Joghurt" not in rep and "Tojás" in rep
        assert not pg.locator("#profileBox").is_visible()
        br.close()
    assert not errors, errors
    print("ok: profilok (átalakítás, váltás, új, átnevezés, törlés, megosztás profilonként) rendben")
finally:
    srv.terminate()
