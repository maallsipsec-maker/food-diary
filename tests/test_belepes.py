# Bejelentkezés: login oldal, session süti, kilépés, „maradjak bejelentkezve”, próbálkozás-korlát
# (X-Forwarded-For cserélgetésével sem kerülhető meg), HTTP Basic tartalék, és a böngészős folyamat.
import base64, http.client, json, os, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18100", HOST="127.0.0.1", AUTH_USERS="anna:pw1,bela:jelszo:kettospont")
env.pop("TRUST_PROXY_USER_HEADER", None); env.pop("TRUSTED_PROXIES", None)
B = "http://127.0.0.1:18100"


def req(method, path, body=None, headers=None):
    """Átirányítást nem követ; (státusz, fejlécek, törzs)."""
    c = http.client.HTTPConnection("127.0.0.1", 18100, timeout=5)
    h = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=h)
    r = c.getresponse(); out = (r.status, r.headers, r.read()); c.close()
    return out


def login(user, pw, remember=True, headers=None):
    return req("POST", "/api/login", {"username": user, "password": pw, "remember": remember}, headers)


def sid_of(hd):
    ck = hd.get("Set-Cookie", "")
    return ck.split(";")[0].split("=", 1)[1] if ck.startswith("naplo_sid=") else ""


LOG = T + "/szerver.log"
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=open(LOG, "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)

    # belépés nélkül: főoldal -> /login, API 401, a login oldal és a login.js elérhető
    st, hd, _ = req("GET", "/")
    assert st == 302 and hd["Location"] == "/login", (st, hd["Location"])
    assert req("GET", "/api/state")[0] == 401
    st, hd, body = req("GET", "/login")
    assert st == 200 and b'id="loginForm"' in body and "script-src 'self'" in hd["Content-Security-Policy"]
    assert req("GET", "/static/js/login.js")[0] == 200
    # a hivatkozott CSS/JS/kép tartalmi verzióval (?v=): frissítés után nem marad régi stílus a gyorsítótárban
    assert b'/static/css/app.css?v=' in body and b'/static/js/login.js?v=' in body and b'/static/img/logo.png?v=' in body
    assert req("GET", "/static/css/app.css?v=barmi")[0] == 200
    assert req("GET", "/static/login.html")[0] in (401, 404)          # csak /login-on keresztül

    # hibás és jó jelszó; kettőspont a jelszóban; a süti HttpOnly, SameSite=Lax
    assert login("anna", "rossz")[0] == 401
    assert login("senki", "pw1")[0] == 401
    st, hd, body = login("bela", "jelszo:kettospont")
    assert st == 200 and json.loads(body)["me"] == "bela"
    st, hd, body = login("anna", "pw1")
    ck = hd["Set-Cookie"]
    assert st == 200 and "HttpOnly" in ck and "SameSite=Lax" in ck and "Max-Age=2592000" in ck, ck
    sid = sid_of(hd)
    cookie = {"Cookie": "naplo_sid=" + sid}
    st, _, body = req("GET", "/api/state", headers=cookie)
    assert st == 200 and json.loads(body)["me"] == "anna" and json.loads(body)["authMode"] == "session"
    st, hd, _ = req("GET", "/login", headers=cookie)                   # belépve: a login oldal a főoldalra visz
    assert st == 302 and hd["Location"] == "/"
    # https proxy mögött Secure süti
    assert "Secure" in login("anna", "pw1", headers={"X-Forwarded-Proto": "https"})[1]["Set-Cookie"]
    # „maradjak bejelentkezve” nélkül 1 napos süti
    assert "Max-Age=86400" in login("anna", "pw1", remember=False)[1]["Set-Cookie"]
    # kilépés: a munkamenet érvénytelen, a süti törlődik
    st, hd, _ = req("POST", "/api/logout", headers=cookie)
    assert st == 200 and "Max-Age=0" in hd["Set-Cookie"]
    assert req("GET", "/api/state", headers=cookie)[0] == 401
    # kilépés minden eszközről: anna összes munkamenete megszűnik, béláé nem
    a1, a2 = sid_of(login("anna", "pw1")[1]), sid_of(login("anna", "pw1")[1])
    b1 = sid_of(login("bela", "jelszo:kettospont")[1])
    ck = lambda s: {"Cookie": "naplo_sid=" + s}
    st, hd, body = req("POST", "/api/logout-all", headers=ck(a1))
    assert st == 200 and json.loads(body)["sessions"] >= 2 and "Max-Age=0" in hd["Set-Cookie"], body
    assert req("GET", "/api/state", headers=ck(a1))[0] == 401 and req("GET", "/api/state", headers=ck(a2))[0] == 401
    assert req("GET", "/api/state", headers=ck(b1))[0] == 200
    # sima kilépés csak az adott munkamenetet zárja le
    a3, a4 = sid_of(login("anna", "pw1")[1]), sid_of(login("anna", "pw1")[1])
    req("POST", "/api/logout", headers=ck(a3))
    assert req("GET", "/api/state", headers=ck(a3))[0] == 401 and req("GET", "/api/state", headers=ck(a4))[0] == 200
    # napló: proxy mögött a valódi kliens IP és a proxy címe; induláskor a megbízható proxyk
    req("GET", "/healthz", headers={"X-Forwarded-For": "203.0.113.5"})
    time.sleep(0.2)
    log = open(LOG).read()
    assert '203.0.113.5 (via 127.0.0.1) "GET /healthz' in log and "Megbízható proxy (X-Forwarded-For): 127.0.0.1, ::1" in log, log[-500:]
    # hamis / formailag hibás süti
    assert req("GET", "/api/state", headers={"Cookie": "naplo_sid=" + "A" * 43})[0] == 401
    assert req("GET", "/api/state", headers={"Cookie": "naplo_sid=../x"})[0] == 401
    # HTTP Basic tartalék szkriptekhez
    basic = {"Authorization": "Basic " + base64.b64encode(b"anna:pw1").decode()}
    assert req("GET", "/api/state", headers=basic)[0] == 200

    # próbálkozás-korlát: 10 hiba után 429, a helyes jelszóra is; az X-Forwarded-For cserélgetése nem segít
    # (a teszt a 127.0.0.1-ről jön, ami alapból megbízható proxy: ott az XFF UTOLSÓ eleme számít)
    for i in range(10):
        assert login("anna", "rossz%d" % i, headers={"X-Forwarded-For": "10.0.0.%d, 203.0.113.9" % i})[0] == 401
    assert login("anna", "pw1", headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.9"})[0] == 429
    # másik (valódi, proxy által hozzáfűzött) IP még beléphet
    assert login("anna", "pw1", headers={"X-Forwarded-For": "198.51.100.7"})[0] == 200
    # összesített korlát: sok különböző IP-ről érkező hibák után mindenkinek 429
    for i in range(45):
        login("anna", "x", headers={"X-Forwarded-For": "192.0.2.%d" % i})
    assert login("anna", "pw1", headers={"X-Forwarded-For": "198.51.100.8"})[0] == 429
finally:
    srv.terminate(); srv.wait()

# böngészős folyamat friss szerveren: átirányítás, hibaüzenet, belépés, kilépés gomb
env["DB_PATH"] = T + "/t2.db"
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 390, "height": 800})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/")
        pg.wait_for_url("**/login")
        # elrendezés: a mezők és a gomb olyan szélesek, mint a cím; a logó középen
        w = lambda s: pg.evaluate("s=>{const r=document.querySelector(s).getBoundingClientRect();return [Math.round(r.left),Math.round(r.width)]}", s)
        assert w("#loginUser") == w("#loginTitle") == w("#loginBtn"), (w("#loginUser"), w("#loginTitle"))
        lg, cd = w(".login-logo"), w(".login-card")
        assert abs((lg[0] + lg[1] / 2) - (cd[0] + cd[1] / 2)) <= 1, (lg, cd)
        pg.fill("#loginUser", "anna"); pg.fill("#loginPass", "rossz"); pg.click("#loginBtn")
        pg.wait_for_selector("#loginError:not([hidden])")
        assert "Hibás" in pg.inner_text("#loginError")
        pg.click("#togglePw"); assert pg.get_attribute("#loginPass", "type") == "text"
        pg.fill("#loginPass", "pw1"); pg.click("#loginBtn")
        pg.wait_for_selector("#addMeal")
        pg.wait_for_selector("#btnLogout")   # az adatok betöltése után jelenik meg
        pg.reload(); pg.wait_for_selector("#addMeal")                    # a session megmarad
        # a kilépés gomb menüt nyit; Escape és kattintás máshová bezárja
        pg.click("#btnLogout"); assert pg.is_visible("#logoutMenu")
        pg.keyboard.press("Escape"); assert not pg.is_visible("#logoutMenu")
        pg.click("#btnLogout"); pg.click("h1"); assert not pg.is_visible("#logoutMenu")
        pg.click("#btnLogout"); pg.click("#btnLogoutHere"); pg.wait_for_url("**/login")
        pg.goto(B + "/"); pg.wait_for_url("**/login")
        assert not errs, errs

        # a böngésző a korábbi Basic belépés adatait magától minden kéréshez hozzáteszi (régi verzióból
        # megmaradt): ettől nem léphet be, és kilépés után sem léptetheti vissza
        ctx = br.new_context(locale="hu-HU", viewport={"width": 390, "height": 800},
                             extra_http_headers={"Authorization": "Basic " + base64.b64encode(b"anna:pw1").decode()})
        pg = ctx.new_page()
        pg.goto(B + "/"); pg.wait_for_url("**/login")
        assert pg.evaluate("fetch('/api/state').then(r=>r.status)") == 401
        pg.fill("#loginUser", "anna"); pg.fill("#loginPass", "pw1"); pg.click("#loginBtn")
        pg.wait_for_selector("#addMeal")
        pg.click("#btnLogout"); pg.click("#btnLogoutHere"); pg.wait_for_url("**/login")
        pg.wait_for_timeout(500)
        assert pg.url.endswith("/login") and pg.is_visible("#loginForm"), pg.url   # nem léptette vissza
        pg.goto(B + "/"); pg.wait_for_url("**/login")
        # minden eszközről: a másik böngészőben (másik munkamenet) is kilép
        c1, c2 = br.new_context(locale="hu-HU"), br.new_context(locale="hu-HU")
        p1, p2 = c1.new_page(), c2.new_page()
        for pp in (p1, p2):
            pp.goto(B + "/login"); pp.fill("#loginUser", "anna"); pp.fill("#loginPass", "pw1"); pp.click("#loginBtn")
            pp.wait_for_selector("#btnLogout")
        p1.click("#btnLogout"); p1.click("#btnLogoutAll"); p1.wait_for_url("**/login")
        assert p2.evaluate("fetch('/api/state').then(r=>r.status)") == 401
        br.close()
finally:
    srv.terminate()
print("ok: belépés (login oldal, session süti, kilépés, korlát XFF-cserével is, Basic tartalék, böngésző) rendben")
