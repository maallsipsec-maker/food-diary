import datetime as dt, json, os, tempfile, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
from kozos import OPEN_FOLDS

T = tempfile.mkdtemp(prefix="naplo-test-")
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = T + "/e2e/t.db"
shutil.rmtree(T + "/e2e", ignore_errors=True)
env = dict(os.environ, DB_PATH=DB, PORT="18081", HOST="127.0.0.1")
env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18081"
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)

    def post(path, data, method="POST"):
        r = urllib.request.Request(B + path, json.dumps(data).encode(), {"Content-Type": "application/json"}, method=method)
        return json.load(urllib.request.urlopen(r))

    # szerver: érvénytelen allergén kiszűrése
    D1 = (dt.date.today() - dt.timedelta(days=1)).isoformat()   # relatív dátum: maradjon a 14 napos időszakban
    D2 = (dt.date.today() - dt.timedelta(days=2)).isoformat()
    meal = post("/api/entries", {"type": "meal", "at": D1 + "T08:30", "food": "Joghurt",
                                 "allergens": ["Tej", "Nincsilyen", "Tej"], "traces": ["Földimogyoró"]})
    st = json.load(urllib.request.urlopen(B + "/api/state"))
    e = st["entries"][0]
    assert e["allergens"] == ["Tej"] and e["traces"] == ["Földimogyoró"], e
    post("/api/entries", {"type": "symptom", "at": D1 + "T09:05", "tags": ["Fejfájás"], "severity": 2,
                          "mealId": meal["id"], "delayMin": 35})
    post("/api/entries", {"type": "meal", "at": D2 + "T12:00", "food": "Rizs"})  # allergén nélkül, régi formátum
    print("API ok")

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 400, "height": 900})
        pg.add_init_script(OPEN_FOLDS)   # az összesítő kártyái nyitva
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(B + "/")
        pg.wait_for_selector(".entry")
        txt = pg.inner_text("#log")
        assert "Tej" in txt and "Földimogyoró (nyomokban)" in txt and "Fejfájás" in txt, txt
        # nincs vízszintes görgetés
        assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "horizontal overflow"
        # új étkezés allergénnel
        pg.click("#addMeal")
        assert pg.locator("#algBox input").count() == 14 and pg.locator("#trcBox input").count() == 14
        pg.fill("#fFood", "Tojásrántotta")
        pg.locator("#algBox label:has-text('Tojás')").first.click()
        pg.locator("#trcBox").evaluate("e=>e.closest('details').open=true")
        pg.locator("#trcBox label:has-text('Szezámmag')").click()
        pg.click("#saveBtn")
        pg.wait_for_selector("text=Tojásrántotta")
        assert "Szezámmag (nyomokban)" in pg.inner_text("#log")
        # szerkesztés betölti az allergéneket
        pg.locator(".entry:has-text('Tojásrántotta') >> text=Szerkesztés").click()
        assert pg.locator("#algBox input[value='Tojás']").is_checked()
        assert pg.locator("#trcBox input[value='Szezámmag']").is_checked()
        pg.click("[data-close] >> nth=1")
        # tünet űrlap: Fejfájás elérhető
        pg.click("#addSym")
        assert pg.locator("#tagBox input[value='Fejfájás']").count() == 1
        pg.click("[data-close] >> nth=1")
        # összesítő
        pg.goto(B + "/#osszesito")
        pg.wait_for_selector("#algTable .frow")
        tbl = pg.inner_text("#algTable")
        assert "Tej" in tbl and "Tojás" in tbl, tbl
        rows = {r.split("\t")[0]: r.split("\t")[1:] for r in tbl.strip().split("\n")[3:] if False}
        tej = pg.locator("#algTable .frow:has-text('Tej')").inner_text().split()
        assert tej[-3:] == ["1", "/", "1"], tej  # tej: 1 étkezésből 1-et követett tünet
        csv = pg.evaluate("(()=>{})()")
        pg.screenshot(path=T + "/e2e/summary.png", full_page=True)
        pg.goto(B + "/#naplo")
        pg.reload(); pg.wait_for_selector(".entry")
        pg.screenshot(path=T + "/e2e/log.png", full_page=True)
        br.close()
    assert not errors, errors
    print("UI ok, konzolhiba nincs")
finally:
    srv.terminate()
