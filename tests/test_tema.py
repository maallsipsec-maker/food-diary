# Témaválasztó: automatikus / világos / sötét, újratöltés után is megmarad.
import os, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
env = dict(os.environ, DB_PATH=T + "/t.db", PORT="18091", HOST="127.0.0.1", AUTH_USERS="anna:pw1")
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18091"

try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(locale="hu-HU", http_credentials={"username": "anna", "password": "pw1"}, color_scheme="light")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/")
        bg = lambda: pg.evaluate("getComputedStyle(document.body).backgroundColor")
        attr = lambda: pg.evaluate("document.documentElement.getAttribute('data-theme')")
        # ikonos gombok: a kiválasztott aria-pressed="true"
        pressed = lambda: pg.get_attribute('#themeSel button[aria-pressed="true"]', "data-t")
        pick = lambda t: pg.click('#themeSel button[data-t="%s"]' % t)
        assert pressed() == "" and attr() is None
        light = bg()
        pick("dark")
        assert attr() == "dark" and bg() != light and pressed() == "dark", bg()
        dark = bg()
        pg.reload()
        assert attr() == "dark" and pressed() == "dark" and bg() == dark
        # sötét rendszer + kézi világos: a világos nyer
        pg.emulate_media(color_scheme="dark")
        pick("light")
        assert bg() == light
        # automatikus: a rendszert követi
        pick("")
        assert attr() is None and bg() == dark
        pg.reload()
        assert pressed() == "" and pg.evaluate("localStorage.getItem('naplo.theme')") is None
        assert not errs, errs
        br.close()
    print("ok: témaválasztó (automatikus/világos/sötét), megjegyzés újratöltés után")
finally:
    srv.terminate()
