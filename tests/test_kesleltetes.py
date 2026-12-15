import json, os, tempfile, shutil, subprocess, sys, time, urllib.request, datetime as dt
from playwright.sync_api import sync_playwright

T = tempfile.mkdtemp(prefix="naplo-test-")
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(T + "/e2e3", ignore_errors=True)
env = dict(os.environ, DB_PATH=T + "/e2e3/t.db", PORT="18083", HOST="127.0.0.1")
env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18083"
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)

    def call(path, data=None, method="POST"):
        r = urllib.request.Request(B + path, json.dumps(data).encode() if data is not None else None,
                                   {"Content-Type": "application/json"}, method=method)
        resp = urllib.request.urlopen(r)
        return json.load(resp) if resp.status != 204 else None

    d = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    # étkezés 08:30, tünet 09:05 -> mentéskor 35 perc
    m = call("/api/entries", {"type": "meal", "at": d + "T08:30", "food": "Joghurt", "allergens": ["Tej"]})
    call("/api/entries", {"type": "symptom", "at": d + "T09:05", "tags": ["Csalánkiütés"], "severity": 2,
                          "mealId": m["id"], "delayMin": 35})
    # utólag pontosítás: az étkezés valójában 08:00 volt -> 1 óra 5 perc
    call("/api/entries/" + m["id"], {"type": "meal", "at": d + "T08:00", "food": "Joghurt", "allergens": ["Tej"]}, "PUT")

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 1000, "height": 900})
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(B + "/")
        pg.wait_for_selector(".entry.symptom")
        log = pg.inner_text("#log")
        assert "kb. 1 óra 5 perc az evés után (Joghurt)" in log, log
        assert "35 perc" not in log, log
        # riport
        pg.goto(B + "/#riport"); pg.reload()
        pg.wait_for_selector("#repDoc h1")
        rep = pg.inner_text("#repDoc")
        assert "kb. 1 óra 5 perc" in rep and "35 perc" not in rep, rep
        # szöveges összesítő
        txt = pg.evaluate("(()=>{const s=document.querySelector('#repDoc');return s.innerText})()")
        # étkezés a tünet utánra téve -> figyelmeztetés
        call("/api/entries/" + m["id"], {"type": "meal", "at": d + "T10:00", "food": "Joghurt"}, "PUT")
        pg.goto(B + "/#naplo"); pg.reload()
        pg.wait_for_selector(".entry.symptom")
        assert "az étkezés időpontja a tünet után van" in pg.inner_text("#log")
        # étkezés törlése -> tartalék: eltárolt 35 perc, és a tünet nem tűnik el az összesítőből
        call("/api/entries/" + m["id"], method="DELETE")
        pg.reload(); pg.wait_for_selector(".entry.symptom")
        assert "kb. 35 perc az evés után" in pg.inner_text("#log")
        assert not errors, errors
        br.close()
    print("ok: utólagos étkezésidő-módosítás a naplóban és a riportban helyes, nincs konzolhiba")
finally:
    srv.terminate()
