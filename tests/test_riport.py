import json, os, tempfile, shutil, subprocess, sys, time, urllib.request, datetime as dt
from playwright.sync_api import sync_playwright
from kozos import OPEN_FOLDS

T = tempfile.mkdtemp(prefix="naplo-test-")
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(T + "/e2e2", ignore_errors=True)
env = dict(os.environ, DB_PATH=T + "/e2e2/t.db", PORT="18082", HOST="127.0.0.1")
env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18082"
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)

    def post(path, data, method="POST"):
        r = urllib.request.Request(B + path, json.dumps(data).encode(), {"Content-Type": "application/json"}, method=method)
        return json.load(urllib.request.urlopen(r))

    today = dt.date.today()
    d = lambda n: (today - dt.timedelta(days=n)).isoformat()
    pid = json.load(urllib.request.urlopen(B + "/api/state"))["profiles"][0]["id"]
    post("/api/profiles/" + pid, {"name": "Bori"}, "PUT")
    m1 = post("/api/entries", {"type": "meal", "at": d(2) + "T08:30", "food": "Joghurt", "brand": "Danone natúr, összetevők: tej, tejfehérje",
                               "amount": "3 evőkanál", "prep": "bolti, kész", "firstTime": True, "allergens": ["Tej"], "traces": ["Földimogyoró"]})
    post("/api/entries", {"type": "symptom", "at": d(2) + "T09:05", "tags": ["Csalánkiütés", "Fejfájás"], "severity": 2,
                          "mealId": m1["id"], "delayMin": 35, "duration": "15–60 perc", "action": "orvost hívtak", "notes": "arc nem dagadt"})
    post("/api/entries", {"type": "meal", "at": d(1) + "T12:00", "food": "Rizs főzve", "prep": "főtt"})
    m3 = post("/api/entries", {"type": "meal", "at": d(1) + "T18:00", "food": "Tojásrántotta", "allergens": ["Tojás", "Tej"]})
    post("/api/entries", {"type": "symptom", "at": d(1) + "T19:30", "tags": ["Hasfájás"], "severity": 1, "mealId": None, "delayMin": None})

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 1000, "height": 900})
        pg.add_init_script(OPEN_FOLDS)   # az összesítő kártyái nyitva
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(B + "/#osszesito")
        pg.wait_for_selector("#foodTable .frow")
        assert pg.locator("#btnCsv").count() == 0
        pg.click("text=Riport megnyitása")
        pg.wait_for_selector("#repDoc h1")
        assert location_hash(pg) if False else pg.evaluate("location.hash") == "#riport"
        doc = pg.inner_text("#repDoc")
        for needle in ["Riport · Bori", "Tünet-események", "Csalánkiütés, Fejfájás", "Allergén: Tej · Nyomokban: Földimogyoró",
                       "Allergének és tünetek", "Ételek és tünetek", "Teljes napló", "Termék, összetevők: Danone natúr",
                       # a régi „bolti, kész” elkészítésből eredet lett
                       "Mennyiség, elkészítés: 3 evőkanál", "Eredet: Kényelmi étel (bolti, kész)",
                       "orvost hívtak · arc nem dagadt", "nem diagnózis"]:
            assert needle in doc, needle
        # fő UI elrejtve a riportnál, időszakváltás működik
        assert not pg.locator("#mainHead").is_visible() and not pg.locator("#mainNav").is_visible()
        pg.select_option("#rPeriod", "7")
        assert pg.locator("#period").input_value() == "7"
        pg.select_option("#rWin", "2")
        pg.select_option("#rPeriod", "14")
        # tej: Joghurt (megjelölt tünet követi) + Tojásrántotta (jelöletlen tünet 90 perccel később, 2 órás ablakon belül) = 2/2
        tej = pg.locator("#repDoc .rep-sec:has(h2:text('Allergének és tünetek')) tr:has-text('Tej')").inner_text().split()
        assert tej[-3:] == ["2", "/", "2"], tej   # tünet követte / összes
        assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        # nyomtatási nézet
        pg.emulate_media(media="print")
        pg.screenshot(path=T + "/e2e2/print.png", full_page=True)
        pdf = pg.pdf(format="A4", prefer_css_page_size=True)
        open(T + "/e2e2/riport.pdf", "wb").write(pdf)
        pg.emulate_media(media="screen")
        # telefon szélesség
        pg.set_viewport_size({"width": 400, "height": 900})
        assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth"), "phone overflow"
        wrap = pg.evaluate("(()=>{const w=document.querySelector('.rt.ev').parentElement;return [w.clientWidth,w.scrollWidth]})()")
        assert wrap[1] > wrap[0], wrap  # a tünet-események táblája a saját dobozában görget
        assert pg.evaluate("[...document.querySelectorAll('.rt.ev td:nth-child(2)')].every(e=>e.getBoundingClientRect().width>80)")
        pg.screenshot(path=T + "/e2e2/phone.png", full_page=True)
        br.close()
    assert not errors, errors
    print("riport ok, konzolhiba nincs, pdf bájt:", len(pdf))
finally:
    srv.terminate()
