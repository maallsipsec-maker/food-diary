import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, datetime as dt
from playwright.sync_api import sync_playwright
from kozos import OPEN_FOLDS

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
B = "http://127.0.0.1:18097"
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18097", HOST="127.0.0.1"); env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
day = lambda n: (dt.date.today() - dt.timedelta(days=n)).isoformat()


def call(path, data=None, method="GET"):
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
    pid = call("/api/state")[1]["profiles"][0]["id"]
    _, other = call("/api/profiles", {"name": "Peti"}, "POST")
    # előtte (7–4 napja): sok tünet; szakasz alatt (3 napja–ma, 4 nap): 1 tünetes nap, és egy tejes kihágás
    for n in (7, 6, 5, 4):
        call("/api/entries", {"type": "meal", "at": day(n) + "T08:00", "food": "Joghurt", "allergens": ["Tej"], "profile": pid}, "POST")
        call("/api/entries", {"type": "symptom", "at": day(n) + "T09:00", "tags": ["Csalánkiütés"], "severity": 2, "profile": pid}, "POST")
    for n in (3, 2, 1, 0):
        call("/api/entries", {"type": "meal", "at": day(n) + "T08:00", "food": "Rizs", "profile": pid}, "POST")
    call("/api/entries", {"type": "meal", "at": day(2) + "T12:00", "food": "Keksz", "traces": ["Tej"], "profile": pid}, "POST")
    call("/api/entries", {"type": "stool", "at": day(1) + "T10:00", "bristol": 6, "profile": pid}, "POST")

    # szerver-ellenőrzés
    bad = [{"kind": "x", "subject": "Tej", "start": day(3)}, {"kind": "elim", "subject": " ", "start": day(3)},
           {"kind": "elim", "subject": "Tej", "start": "2026-13-01"}, {"kind": "elim", "subject": "Tej", "start": day(1), "end": day(3)},
           {"kind": "elim", "subject": "Tej", "start": day(3)}]   # utolsó: profil nélkül
    for b in bad[:-1]:
        assert call("/api/phases", {**b, "profile": pid}, "POST")[0] == 400, b
    assert call("/api/phases", bad[-1], "POST")[0] == 400
    # kezelés típus: a szakasz kihágást nem számol, felirata "Kezelés: …"
    _, tr = call("/api/phases", {"kind": "treat", "subject": "Antibiotikum-kúra", "start": day(1), "profile": pid}, "POST")
    assert tr and next(p for p in call("/api/state")[1]["phases"] if p["id"] == tr["id"])["kind"] == "treat"
    assert call("/api/phases/" + tr["id"], method="DELETE")[0] == 204
    # profil törlése nem engedett, ha szakasza van
    _, ph = call("/api/phases", {"kind": "elim", "subject": "Hal", "start": day(1), "profile": other["id"]}, "POST")
    assert call("/api/profiles/" + other["id"], method="DELETE")[0] == 409
    assert call("/api/phases/" + ph["id"], method="DELETE")[0] == 204
    assert call("/api/profiles/" + other["id"], method="DELETE")[0] == 204

    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 400, "height": 900})
        pg.add_init_script(OPEN_FOLDS)   # az összesítő kártyái nyitva
        pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
        pg.on("pageerror", lambda x: errors.append(str(x)))
        # felület: új szakasz az Összesítőn
        pg.goto(B + "/#osszesito"); pg.wait_for_selector("#phaseAdd")
        assert "Még nincs szakasz" in pg.inner_text("#phaseList")
        pg.click("#phaseAdd")
        pg.click("#phaseForm button[type=submit]")
        assert "mit hagytok el" in pg.inner_text("#phError")
        pg.select_option("#phKind", "treat"); pg.click("#phaseForm button[type=submit]")
        assert "milyen kezelés" in pg.inner_text("#phError")
        pg.select_option("#phKind", "elim")
        pg.fill("#phSubject", "Tej"); pg.fill("#phStart", day(3)); pg.fill("#phNotes", "allergológus kérte")
        pg.click("#phaseForm button[type=submit]")
        pg.wait_for_selector("#phaseList .phase")
        item = pg.inner_text("#phaseList")
        assert "Elimináció: Tej" in item and "folyamatban" in item and "4 nap" in item, item
        assert "Szakasz alatt: 1/4 tünetes nap" in item and "előtte ugyanannyi nap alatt: 4/4" in item, item
        assert "1 étkezésben szerepelt" in item and "Keksz" in item, item
        assert not pg.evaluate("document.documentElement.scrollWidth > innerWidth")
        # szerkesztés: lezárás tegnappal
        pg.click("#phaseList >> text=Szerkesztés")
        assert pg.input_value("#phSubject") == "Tej"
        pg.fill("#phEnd", day(1)); pg.click("#phaseForm button[type=submit]")
        pg.wait_for_selector("#phaseList .phase:not(:has-text('folyamatban'))")
        assert "3 nap" in pg.inner_text("#phaseList")
        pg.click("#phaseList >> text=Szerkesztés"); pg.fill("#phEnd", ""); pg.click("#phaseForm button[type=submit]")
        pg.wait_for_selector("#phaseList .phase:has-text('folyamatban')")
        # napló: futó szakasz felül, napfejlécen a nap sorszáma
        pg.goto(B + "/#naplo"); pg.reload(); pg.wait_for_selector("#phaseNow .phase-chip")
        assert pg.inner_text("#phaseNow") == "Elimináció: Tej · 4. nap"
        heads = pg.locator(".day-head h3").all_inner_texts()
        assert "1. nap" in heads[3] and "Elimináció" not in heads[4], heads
        # riport + megosztó link: szakasz rész
        pg.goto(B + "/#riport"); pg.reload(); pg.wait_for_selector("#repDoc h1")
        rep = pg.inner_text("#repDoc")
        assert "Szakaszok: elimináció, visszavezetés, kezelés" in rep and "1 / 4" in rep and "4 / 4" in rep and "Keksz" in rep, rep
        _, sh = call("/api/shares", {"days": 1, "profile": pid}, "POST")
        pg.goto(B + "/r/" + sh["token"]); pg.wait_for_selector("#repDoc h1")
        assert "Elimináció: Tej" in pg.inner_text("#repDoc")
        # törlés megerősítéssel
        pg.goto(B + "/#osszesito"); pg.reload(); pg.wait_for_selector("#phaseList .phase")
        pg.click("#phaseList >> text=Törlés"); pg.click("#phaseList >> text=Igen, törlöm")
        pg.wait_for_selector("#phaseList :text('Még nincs szakasz')")
        br.close()
    assert call("/api/state")[1]["phases"] == []
    assert not errors, errors
    print("ok: szakaszok (ellenőrzés, összevetés, kihágás, napló, riport, megosztás, szerkesztés, törlés) rendben")
finally:
    srv.terminate()
