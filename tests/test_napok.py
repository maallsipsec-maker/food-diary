# Napló: alapból csak a mai nap nyitott, a többi nap fejléce (összegzéssel) látszik és kattintásra nyílik;
# a kézi nyitás újrarajzoláskor megmarad; mentés után a bejegyzés napja kinyílik; „Minden nap kinyitása” megmarad.
import datetime as dt, json, os, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18096", HOST="127.0.0.1")
env.pop("AUTH_USERS", None)
B = "http://127.0.0.1:18096"


def post(path, data):
    r = urllib.request.Request(B + path, json.dumps(data).encode(), {"Content-Type": "application/json"}, method="POST")
    return json.load(urllib.request.urlopen(r))


day = lambda n: (dt.date.today() - dt.timedelta(days=n)).isoformat()

srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception:
            time.sleep(0.2)
    post("/api/entries", {"type": "meal", "at": day(0) + "T00:05", "food": "Mai reggeli"})
    post("/api/entries", {"type": "meal", "at": day(1) + "T08:00", "food": "Tegnapi reggeli"})
    post("/api/entries", {"type": "symptom", "at": day(1) + "T09:00", "tags": ["Hasfájás"], "severity": 1})
    post("/api/entries", {"type": "meal", "at": day(3) + "T08:00", "food": "Régi ebéd"})

    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hu-HU", viewport={"width": 400, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(B + "/#naplo")
        pg.wait_for_selector("details.day")
        is_open = lambda d: pg.eval_on_selector('details.day[data-day="%s"]' % d, "e=>e.open")

        assert is_open(day(0)) and not is_open(day(1)) and not is_open(day(3))
        assert pg.is_visible("text=Mai reggeli") and not pg.is_visible("text=Tegnapi reggeli")
        # a csukott nap összegzése látszik
        head = pg.inner_text('details.day[data-day="%s"] > summary' % day(1))
        assert "1 étkezés" in head and "1 tünet" in head, head

        # kattintásra nyílik, és újrarajzolás (szűrőváltás) után is nyitva marad
        pg.click('details.day[data-day="%s"] > summary' % day(1))
        assert pg.is_visible("text=Tegnapi reggeli")
        pg.click('#filters .pill[data-f="meal"]'); pg.click('#filters .pill[data-f="all"]')
        assert is_open(day(1)) and is_open(day(0))
        # a mai napot be lehet csukni, és az is megmarad
        pg.click('details.day[data-day="%s"] > summary' % day(0))
        pg.click('#filters .pill[data-f="meal"]'); pg.click('#filters .pill[data-f="all"]')
        assert not is_open(day(0))

        # régi napra mentett bejegyzés: annak a napja kinyílik
        pg.click("#addMeal")
        pg.fill("#fAt", day(3) + "T12:00"); pg.fill("#fFood", "Pótolt vacsora"); pg.click("#saveBtn")
        pg.wait_for_selector("text=Pótolt vacsora", state="visible")
        assert is_open(day(3))

        # minden nap kinyitása: újratöltés után is megmarad, visszakapcsolva csak a mai nyitott
        pg.click("#allDays")
        assert is_open(day(0)) and is_open(day(1)) and is_open(day(3))
        assert pg.inner_text("#allDays") == "Csak a mai nap kinyitva"
        pg.reload(); pg.wait_for_selector("details.day")
        assert is_open(day(1)) and is_open(day(3))
        pg.click("#allDays")
        assert is_open(day(0)) and not is_open(day(1)) and not is_open(day(3))
        assert pg.inner_text("#allDays") == "Minden nap kinyitása"
        assert not errs, errs
        br.close()
finally:
    srv.terminate()
print("ok: napló napjai (mai nyitva, többi összecsukva összegzéssel, kézi nyitás, mentés, mind kinyitása) rendben")
