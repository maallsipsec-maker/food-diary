import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, datetime as dt
from playwright.sync_api import sync_playwright

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18089", HOST="127.0.0.1"); env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18089"


def call(path, data=None, method="POST"):
    r = urllib.request.Request(B + path, json.dumps(data).encode() if data is not None else None,
                               {"Content-Type": "application/json"}, method=method)
    try:
        resp = urllib.request.urlopen(r)
        return resp.status, (json.load(resp) if resp.status != 204 else None)
    except urllib.error.HTTPError as e:
        return e.code, None


try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    d = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    # szerver: csak széklet erősség nélkül jó; tünethez továbbra is kell erősség; érvénytelen Bristol nem
    assert call("/api/entries", {"type": "symptom", "at": d + "T10:00", "bristol": 0})[0] == 400
    assert call("/api/entries", {"type": "symptom", "at": d + "T10:00", "bristol": True})[0] == 400
    assert call("/api/entries", {"type": "symptom", "at": d + "T10:00", "tags": ["Hasfájás"]})[0] == 400
    _, m = call("/api/entries", {"type": "meal", "at": d + "T08:00", "food": "Zabkása"})
    assert call("/api/entries", {"type": "symptom", "at": d + "T09:00", "bristol": 4})[0] == 201      # normál
    _, m2 = call("/api/entries", {"type": "meal", "at": d + "T12:00", "food": "Joghurt", "allergens": ["Tej"]})
    assert call("/api/entries", {"type": "symptom", "at": d + "T13:00", "bristol": 6, "mealId": m2["id"]})[0] == 201  # kóros
    _, st = call("/api/state", method="GET")
    sy = sorted((e for e in st["entries"] if e["type"] == "symptom"), key=lambda e: e["at"])
    assert [e["bristol"] for e in sy] == [4, 6] and sy[0]["severity"] is None, sy

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1000, "height": 900})
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        # összesítő: a normál (4) nem tünet, a kóros (6) igen, és a Joghurthoz tartozik
        pg.goto(B + "/#osszesito"); pg.wait_for_selector("#foodTable .frow")
        stats = dict(zip(pg.locator("#stats dt").all_text_contents(), pg.locator("#stats dd").all_text_contents()))
        assert stats["Tünet"] == "1" and stats["Tünetes nap"] == "1", stats
        zab = pg.locator("#foodTable .frow:has-text('Zabkása')").inner_text().split()
        jog = pg.locator("#foodTable .frow:has-text('Joghurt')").inner_text()
        assert zab[-2:] == ["1×", "0×"], zab
        assert jog.split()[-1] == "1×" and "Bristol 6" in jog, jog
        assert "Bristol 6" in pg.inner_text("#tagCount") and "Bristol 4" not in pg.inner_text("#tagCount")
        assert pg.locator("#algTable .frow:has-text('Tej')").inner_text().split()[-1] == "1×"
        # napló: mindkettő látszik
        pg.goto(B + "/#naplo"); pg.reload(); pg.wait_for_selector(".entry.symptom")
        log = pg.inner_text("#log")
        assert "1 tünet · 1 normál széklet" in log, log
        assert "Bristol 4 (normál)" in log and "Bristol 6 (pépes)" in log
        # riport: Bristol rész eloszlással
        pg.goto(B + "/#riport"); pg.reload(); pg.wait_for_selector("#repDoc h1")
        rep = pg.inner_text("#repDoc")
        assert "Széklet (Bristol-skála)" in rep and "4 (normál)" in rep and "6 (pépes)" in rep, rep
        dist = pg.locator(".rt.bristol tbody td").all_inner_texts()
        assert dist == ["0×", "0×", "0×", "1×", "0×", "1×", "0×"], dist
        # űrlap: csak széklet, erősség nélkül menthető; tünethez erősség kell
        pg.goto(B + "/#naplo"); pg.reload(); pg.wait_for_selector("#addSym")
        pg.click("#addSym"); pg.select_option("#fBristol", "2"); pg.click("#saveBtn")
        pg.wait_for_selector("#sheet", state="hidden")
        pg.click("#addSym"); pg.click("#tagBox label:has-text('Hasfájás')"); pg.click("#saveBtn")
        assert "erős" in pg.inner_text("#formError")
        pg.click("[data-close] >> nth=1")
        # szerkesztés visszatölti az értéket
        pg.locator(".entry.symptom:has-text('Bristol 6') >> text=Szerkesztés").click()
        assert pg.input_value("#fBristol") == "6"
        br.close()
    _, st = call("/api/state", method="GET")
    assert sorted(e.get("bristol") or 0 for e in st["entries"] if e["type"] == "symptom") == [2, 4, 6]
    assert not errors, errors
    print("ok: Bristol (normál nem számít, kóros igen; riport eloszlás; űrlap) rendben")
finally:
    srv.terminate()
