# Offline kliens (Android) szinkron: POST /api/sync. Idempotens upsert, módosítás, elutasítás hibaüzenettel,
# törlés, szakasz, belépés nélkül 401, és a szinkronizált bejegyzés a webes állapotban is megjelenik.
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18120", HOST="127.0.0.1", AUTH_USERS="anna:jelszo1")
B = "http://127.0.0.1:18120"


def call(path, data=None, cookie=None):
    h = {"Content-Type": "application/json"}
    if cookie:
        h["Cookie"] = cookie
    r = urllib.request.Request(B + path, json.dumps(data).encode() if data is not None else None, h,
                               method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.headers.get_all("Set-Cookie") or [], json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, [], None


srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)
    assert call("/api/sync", {"ops": []})[0] == 401
    st, ck, _ = call("/api/login", {"username": "anna", "password": "jelszo1", "remember": True})
    sid = ck[0].split(";")[0]
    pid = call("/api/state", cookie=sid)[2]["profiles"][0]["id"]

    meal = {"opId": "op-1", "entity": "entry", "action": "upsert", "id": "a" * 16, "profile": pid, "createdAt": 1700000000000,
            "data": {"type": "meal", "at": "2026-12-15T08:00", "food": "Kenyér", "allergens": ["Glutén"], "prep": "nyers"}}
    sym = {"opId": "op-2", "entity": "entry", "action": "upsert", "id": "b" * 16, "profile": pid, "createdAt": 1700000000001,
           "data": {"type": "symptom", "at": "2026-12-15T08:40", "tags": ["Hasfájás"], "severity": 2,
                    "mealId": "a" * 16, "delayMin": None, "other": "", "duration": "", "action": "", "notes": ""}}
    ph = {"opId": "op-3", "entity": "phase", "action": "upsert", "id": "c" * 16, "profile": pid, "createdAt": 1700000000002,
          "data": {"kind": "elim", "subject": "Tej", "start": "2026-12-10", "end": "", "notes": ""}}
    s, _, r = call("/api/sync", {"ops": [meal, sym, ph]}, sid)
    assert s == 200 and r["applied"] == ["op-1", "op-2", "op-3"] and not r["rejected"], r
    assert len(r["entries"]) == 2 and len(r["phases"]) == 1

    # újraküldés (elveszett válasz): nem duplikál
    s, _, r = call("/api/sync", {"ops": [meal]}, sid)
    assert r["applied"] == ["op-1"] and len(r["entries"]) == 2

    # módosítás ugyanazzal az azonosítóval; a webes állapotban is az új érték, a rögzítő neve megmarad
    meal2 = dict(meal, opId="op-4", data=dict(meal["data"], food="Rozskenyér"))
    call("/api/sync", {"ops": [meal2]}, sid)
    web = call("/api/state", cookie=sid)[2]
    e = [x for x in web["entries"] if x["id"] == "a" * 16][0]
    assert e["food"] == "Rozskenyér" and e["by"] == "anna" and e["createdAt"] == 1700000000000, e

    # hibás adat: elutasítva, hibaüzenettel; az érvénytelen művelet is
    bad = dict(meal, opId="op-5", id="d" * 16, data={"type": "meal", "at": "nem dátum"})
    weird = {"opId": "op-6", "entity": "profile", "action": "upsert", "id": "e" * 16}
    s, _, r = call("/api/sync", {"ops": [bad, weird]}, sid)
    assert r["applied"] == [] and [x["opId"] for x in r["rejected"]] == ["op-5", "op-6"] and all(x["error"] for x in r["rejected"])
    assert len(r["entries"]) == 2

    # törlés (a már törölt újratörlése sem hiba)
    dl = {"opId": "op-7", "entity": "entry", "action": "delete", "id": "b" * 16}
    s, _, r = call("/api/sync", {"ops": [dl, dict(dl, opId="op-8")]}, sid)
    assert r["applied"] == ["op-7", "op-8"] and len(r["entries"]) == 1

    # rossz kérés
    assert call("/api/sync", {"ops": "x"}, sid)[0] == 400
    print("ok: szinkron (idempotens feltöltés, módosítás, elutasítás, törlés, szakasz, 401) rendben")
finally:
    srv.terminate()
