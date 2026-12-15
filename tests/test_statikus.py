import os, subprocess, sys, tempfile, time, urllib.request, urllib.error

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18087", HOST="127.0.0.1", AUTH_USERS="anna:pw1")
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18087"


def get(path):
    try:
        r = urllib.request.urlopen(B + path)
        return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, b""


try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    # JS/CSS belépés nélkül, helyes típussal (a megosztó link oldalához kell)
    for path, ctype in [("/static/js/main.js", "text/javascript"), ("/static/js/vendor/qrcode.js", "text/javascript"),
                        ("/static/css/app.css", "text/css")]:
        st, hd, body = get(path)
        assert st == 200 and hd["Content-Type"].startswith(ctype) and body, (path, st)
    # szigorú CSP, nincs inline
    csp = get("/static/js/main.js")[1]["Content-Security-Policy"]
    assert "unsafe-inline" not in csp and "script-src 'self'" in csp, csp
    # a főoldal továbbra is belépéshez kötött, és nincs benne inline script/stílus
    # belépés nélkül a főoldal a bejelentkező oldalra visz, az API 401
    final = urllib.request.urlopen(B + "/")
    assert final.url.endswith("/login") and b'id="loginForm"' in final.read(), final.url
    assert get("/api/state")[0] == 401
    req = urllib.request.Request(B + "/", headers={"Authorization": "Basic YW5uYTpwdzE="})
    html = urllib.request.urlopen(req).read().decode()
    assert "<script>" not in html and "<style>" not in html and "style=" not in html
    # útvonal-trükközés és nem listázott fájl nem érhető el
    for path in ["/static/../server.py", "/static/%2e%2e/server.py", "/static/index.html", "/static/js/", "/server.py",
                 "/static/js/nincs.js"]:
        assert get(path)[0] in (401, 404), path
    # gyorsítótár: no-cache + ETag, változatlan fájlra 304 tartalom nélkül
    st, hd, body = get("/static/js/model.js")
    assert hd["Cache-Control"] == "no-cache" and hd["ETag"], dict(hd)
    req = urllib.request.Request(B + "/static/js/model.js", headers={"If-None-Match": hd["ETag"]})
    try:
        urllib.request.urlopen(req); raise AssertionError("304 helyett 200")
    except urllib.error.HTTPError as e:
        assert e.code == 304 and e.read() == b""
    req = urllib.request.Request(B + "/static/js/model.js", headers={"If-None-Match": '"masik"'})
    assert urllib.request.urlopen(req).status == 200
    # az API továbbra sem gyorsítótárazható
    req = urllib.request.Request(B + "/api/state", headers={"Authorization": "Basic YW5uYTpwdzE="})
    assert urllib.request.urlopen(req).headers["Cache-Control"] == "no-store"
    # két belépési mód egyszerre: indulás megtagadva, érthető hibával
    env2 = dict(env, TRUST_PROXY_USER_HEADER="X-Forwarded-User", PORT="18088")
    r = subprocess.run([sys.executable, "-I", PROJ + "/server.py"], env=env2, capture_output=True, text=True, timeout=10)
    assert r.returncode != 0 and "csak az egyik" in r.stderr, (r.returncode, r.stderr)
    print("ok: statikus fájlok, CSP, útvonal-védelem, ETag, auth-ütközés rendben")
finally:
    srv.terminate()
