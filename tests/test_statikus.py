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
    assert get("/")[0] == 401
    req = urllib.request.Request(B + "/", headers={"Authorization": "Basic YW5uYTpwdzE="})
    html = urllib.request.urlopen(req).read().decode()
    assert "<script>" not in html and "<style>" not in html and "style=" not in html
    # útvonal-trükközés és nem listázott fájl nem érhető el
    for path in ["/static/../server.py", "/static/%2e%2e/server.py", "/static/index.html", "/static/js/", "/server.py",
                 "/static/js/nincs.js"]:
        assert get(path)[0] in (401, 404), path
    print("ok: statikus fájlok, CSP, útvonal-védelem rendben")
finally:
    srv.terminate()
