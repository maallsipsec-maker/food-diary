import json, os, tempfile, shutil, subprocess, sys, time, base64, urllib.request, urllib.error, sqlite3, datetime as dt
from playwright.sync_api import sync_playwright

T = tempfile.mkdtemp(prefix="naplo-test-")
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(T + "/e2e5", ignore_errors=True)
env = dict(os.environ, DB_PATH=T + "/e2e5/t.db", PORT="18085", HOST="127.0.0.1", AUTH_USERS="anna:pw1")
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18085"
AUTH = {"Authorization": "Basic " + base64.b64encode(b"anna:pw1").decode()}
try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)

    def call(path, data=None, method="GET", auth=True):
        h = dict(AUTH) if auth else {}
        if data is not None: h["Content-Type"] = "application/json"
        r = urllib.request.Request(B + path, json.dumps(data).encode() if data is not None else None, h, method=method)
        try:
            resp = urllib.request.urlopen(r)
            return resp.status, (json.load(resp) if resp.status != 204 else None)
        except urllib.error.HTTPError as e:
            return e.code, None

    d = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    _, m = call("/api/entries", {"type": "meal", "at": d + "T08:00", "food": "Joghurt", "allergens": ["Tej"]}, "POST")
    call("/api/entries", {"type": "symptom", "at": d + "T08:40", "tags": ["Csalánkiütés"], "severity": 2, "mealId": m["id"]}, "POST")
    pid = call("/api/state")[1]["profiles"][0]["id"]
    call("/api/profiles/" + pid, {"name": "Bori"}, "PUT")

    # jogosultság: share kezelés belépés nélkül tilos
    assert call("/api/shares", auth=False)[0] == 401
    assert call("/api/shares", {"days": 7}, "POST", auth=False)[0] == 401
    assert call("/api/shares", {"days": 5, "profile": pid}, "POST")[0] == 400  # csak 1/7/30
    st, sh = call("/api/shares", {"days": 7, "profile": pid}, "POST"); assert st == 201 and len(sh["token"]) == 43
    tok = sh["token"]

    # nyilvános: token nélkül/rossz tokennel nem
    assert call("/api/state", auth=False)[0] == 401
    assert call("/api/shared/" + "A" * 43, auth=False)[0] == 404
    st, pub = call("/api/shared/" + tok, auth=False)
    assert st == 200 and pub["child"] == "Bori" and len(pub["entries"]) == 2 and all("by" not in e for e in pub["entries"]), pub
    # a token nem tárolódik nyersen
    raw = sqlite3.connect(T + "/e2e5/t.db").execute("SELECT th FROM shares").fetchall()
    assert tok not in raw[0][0] and len(raw[0][0]) == 64
    # a nyilvános úton nincs írás / más API
    assert call("/api/entries", {"type": "meal", "at": d + "T09:00", "food": "x"}, "POST", auth=False)[0] == 401
    assert call("/api/shared/" + tok, {}, "POST", auth=False)[0] == 401

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        # 1) böngésző belépés nélkül (új kontextus, nincs Authorization): a link működik
        ctx = br.new_context(locale="hu-HU", viewport={"width": 1000, "height": 900})
        pg = ctx.new_page()
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(B + "/r/" + tok)
        pg.wait_for_selector("#repDoc h1")
        doc = pg.inner_text("#repDoc")
        assert "Riport · Bori" in doc and "Csalánkiütés" in doc and "kb. 40 perc" in doc, doc
        assert not pg.locator("#mainHead").is_visible() and not pg.locator("#mainNav").is_visible()
        assert not pg.locator("#btnShare").is_visible() and not pg.locator("#rBack").is_visible()
        pg.select_option("#rPeriod", "7")  # időszak váltható
        assert pg.locator("#repDoc h1").count() == 1
        pg.close(); ctx.close()
        # 2) belépett felület: link létrehozás, másolás-mező, lista, visszavonás
        # a böngésző bejelentkező oldalon lép be (session süti); a sütit a kontextus megtartja
        ctx = br.new_context(locale="hu-HU", viewport={"width": 1000, "height": 900})
        r = ctx.request.post(B + "/api/login", data={"username": "anna", "password": "pw1", "remember": True})
        assert r.ok, r.status
        pg = ctx.new_page()
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(B + "/#riport"); pg.wait_for_selector("#repDoc h1")
        assert pg.locator("#shareBox").is_hidden()
        pg.click("#btnShare"); pg.wait_for_selector("#shDays")
        assert "Nincs aktív link" not in pg.inner_text("#shareBox")  # a fenti API-s link már látszik
        pg.select_option("#shDays", "1"); pg.click("text=Új link létrehozása")
        pg.wait_for_selector("#shareBox input[type=text]")
        url = pg.input_value("#shareBox input[type=text]")
        assert url.startswith(B + "/r/") and len(url) == len(B) + 3 + 43, url
        pg.emulate_media(media="print")
        assert pg.locator("#shareBox").is_hidden()  # nyomtatásban nincs
        pg.emulate_media(media="screen")
        n = pg.locator("#shareBox li").count(); assert n == 2, n
        # visszavonás
        pg.locator("#shareBox li >> text=Visszavonás").first.click()
        
        for _ in range(40):
            if pg.locator("#shareBox li").count() == 1: break
            pg.wait_for_timeout(100)
        assert pg.locator("#shareBox li").count() == 1
        pg.close(); ctx.close()
        br.close()
    st, shares = call("/api/shares"); assert len(shares["shares"]) == 1
    # lejárat: múltba állított lejárat -> 404
    c = sqlite3.connect(T + "/e2e5/t.db"); c.execute("UPDATE shares SET exp=1"); c.commit(); c.close()
    assert call("/api/shared/" + tok, auth=False)[0] == 404
    assert call("/api/shares")[1]["shares"] == []
    # lejárt/visszavont link a böngészőben
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(locale="hu-HU")
        pg.goto(B + "/r/" + tok); pg.wait_for_selector(".alert")
        assert "lejárt" in pg.inner_text("body"); br.close()
    # a szerver már a HTML-nél 404-et ad lejárt / ismeretlen / hibás formájú tokenre
    for t in (tok, "A" * 43, "rovid", ""):
        try:
            urllib.request.urlopen(B + "/r/" + t); raise AssertionError("200 jött: " + t)
        except urllib.error.HTTPError as e:
            assert e.code == 404 and "lejárt" in e.read().decode(), t
    assert not errors, errors
    print("ok: megosztó link (létrehozás, nyilvános olvasás, visszavonás, lejárat, jogosultság) rendben")
finally:
    srv.terminate()
