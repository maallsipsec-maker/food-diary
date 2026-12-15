import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, datetime as dt
from playwright.sync_api import sync_playwright
from kozos import OPEN_FOLDS

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
d = (dt.date.today() - dt.timedelta(days=1)).isoformat()


def server(port, name):
    env = dict(os.environ, DB_PATH=T + "/" + name + ".db", PORT=str(port), HOST="127.0.0.1"); env.pop("AUTH_USERS", None)
    p = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        try: urllib.request.urlopen("http://127.0.0.1:%d/healthz" % port, timeout=1); break
        except Exception: time.sleep(0.2)
    return p, "http://127.0.0.1:%d" % port


def call(base, path, data=None, method="GET", raw=None):
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    r = urllib.request.Request(base + path, body, {"Content-Type": "application/json"}, method=method)
    try:
        resp = urllib.request.urlopen(r)
        return resp.status, (json.load(resp) if resp.status != 204 else None), resp.headers
    except urllib.error.HTTPError as e:
        return e.code, None, e.headers


s1, A = server(18098, "a")
s2, Bb = server(18099, "b")
try:
    pid = call(A, "/api/state")[1]["profiles"][0]["id"]
    call(A, "/api/profiles/" + pid, {"name": "Bori"}, "PUT")
    _, peti, _ = call(A, "/api/profiles", {"name": "Peti"}, "POST")
    call(A, "/api/entries", {"type": "meal", "at": d + "T08:00", "food": "Joghurt", "allergens": ["Tej"], "profile": pid}, "POST")
    call(A, "/api/entries", {"type": "stool", "at": d + "T10:00", "bristol": 6, "profile": peti["id"]}, "POST")
    call(A, "/api/phases", {"kind": "elim", "subject": "Tej", "start": d, "profile": pid}, "POST")

    # export: letöltendő fájl, minden profil
    st, exp, hd = call(A, "/api/export")
    assert st == 200 and "attachment" in hd["Content-Disposition"] and "naplo-mentes-" in hd["Content-Disposition"]
    assert exp["app"] == "etkezesi-naplo" and len(exp["profiles"]) == 2 and len(exp["entries"]) == 2 and len(exp["phases"]) == 1

    # import egy másik (üres) példányba: minden bekerül, azonos azonosítókkal és profilhoz rendeléssel
    st, res, _ = call(Bb, "/api/import", exp, "POST")
    assert st == 200 and res["profiles"]["uj"] == 2 and res["entries"]["uj"] == 2 and res["phases"]["uj"] == 1, res
    s = call(Bb, "/api/state")[1]
    names = {p["id"]: p["name"] for p in s["profiles"]}
    assert names[pid] == "Bori" and names[peti["id"]] == "Peti"
    assert {e["id"]: e["profile"] for e in s["entries"]} == {e["id"]: e["profile"] for e in exp["entries"]}
    # újra importálva semmi nem duplázódik
    st, res, _ = call(Bb, "/api/import", exp, "POST")
    assert res["entries"] == {"uj": 0, "megvolt": 2, "hibas": 0} and len(call(Bb, "/api/state")[1]["entries"]) == 2, res
    # meglévő nem íródik felül: helyben módosított bejegyzés megmarad
    eid = exp["entries"][0]["id"]
    call(Bb, "/api/entries/" + eid, {"type": "meal", "at": d + "T08:00", "food": "Joghurt (javítva)"}, "PUT")
    call(Bb, "/api/import", exp, "POST")
    assert next(e for e in call(Bb, "/api/state")[1]["entries"] if e["id"] == eid)["food"] == "Joghurt (javítva)"
    # hibás bejegyzés kimarad, a többi bekerül; idegen fájl elutasítva
    bad = {**exp, "entries": exp["entries"] + [{"id": "c" * 16, "data": {"type": "meal", "at": "x"}},
                                               {"id": "../x", "data": exp["entries"][0]["data"]}],
           "profiles": [], "phases": []}
    st, res, _ = call(Bb, "/api/import", bad, "POST")
    assert res["entries"]["hibas"] == 2, res
    assert call(Bb, "/api/import", {"foo": 1}, "POST")[0] == 400
    assert call(Bb, "/api/import", raw=b"{nem json", method="POST")[0] == 400
    # 64 KB fölötti (de 20 MB alatti) import is megy
    big = {**exp, "profiles": [], "phases": [], "entries": [
        {"id": "%016x" % (10**12 + i), "at": d + "T12:00", "profile": pid,
         "data": {"type": "meal", "at": d + "T12:00", "food": "Étel %d" % i, "notes": "x" * 200}} for i in range(600)]}
    assert len(json.dumps(big)) > 64 * 1024
    st, res, _ = call(Bb, "/api/import", big, "POST")
    assert st == 200 and res["entries"]["uj"] == 600, res

    # felület: letöltés gomb és import fájlból
    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(locale="hu-HU", accept_downloads=True)
        pg = ctx.new_page()
        pg.add_init_script(OPEN_FOLDS)   # az összesítő kártyái nyitva
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(A + "/#osszesito"); pg.wait_for_selector("#importFile", state="attached")
        with pg.expect_download() as dl:
            pg.click("text=Teljes mentés letöltése (JSON)")
        path = T + "/letoltott.json"; dl.value.save_as(path)
        assert json.load(open(path))["app"] == "etkezesi-naplo" and dl.value.suggested_filename.startswith("naplo-mentes-")
        pg.set_input_files("#importFile", path)
        pg.wait_for_selector("#importResult li")
        txt = pg.inner_text("#importResult")
        assert "bejegyzés: 0 új, 2 már megvolt" in txt and "profil: 0 új, 2 már megvolt" in txt, txt
        open(T + "/rossz.json", "w").write("nem json")
        pg.set_input_files("#importFile", T + "/rossz.json")
        pg.wait_for_selector("#importResult .alert")
        br.close()
    assert not errors, errors
    print("ok: export/import (letöltés, másik példányba, nincs duplikáció, nincs felülírás, hibás kimarad, nagy fájl, felület) rendben")
finally:
    s1.terminate(); s2.terminate()
