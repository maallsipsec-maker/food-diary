import json, os, tempfile, shutil, subprocess, sys, time, base64, urllib.request
import cv2
from playwright.sync_api import sync_playwright
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="naplo-test-")
shutil.rmtree(T + "/e2e6", ignore_errors=True); os.makedirs(T + "/e2e6")
env = dict(os.environ, DB_PATH=T + "/e2e6/t.db", PORT="18086", HOST="127.0.0.1"); env.pop("AUTH_USERS", None)
srv = subprocess.Popen([sys.executable, "-I", PROJ + "/server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
B = "http://127.0.0.1:18086"
try:
    for _ in range(30):
        try: urllib.request.urlopen(B + "/healthz", timeout=1); break
        except Exception: time.sleep(0.2)
    errors = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for scheme in ("light", "dark"):
            pg = br.new_page(locale="hu-HU", viewport={"width": 1000, "height": 900}, color_scheme=scheme, device_scale_factor=2)
            pg.on("pageerror", lambda x: errors.append(str(x)))
            pg.on("console", lambda x: errors.append(x.text) if x.type == "error" else None)
            pg.goto(B + "/#riport"); pg.wait_for_selector("#btnShare")
            pg.click("#btnShare"); pg.wait_for_selector("#shDays"); pg.click("text=Új link létrehozása")
            pg.wait_for_selector("#shareBox .qr svg")
            url = pg.input_value("#shareBox input[type=text]")
            f = f"{T}/e2e6/qr-{scheme}.png"; pg.locator("#shareBox .qr").screenshot(path=f)
            img = cv2.imread(f); val, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
            assert val == url, (scheme, val, url)
            pg.screenshot(path=f"{T}/e2e6/box-{scheme}.png", full_page=True)
            pg.close()
        br.close()
    assert not errors, errors
    print("ok: QR világos és sötét témában is a linket adja vissza")
finally:
    srv.terminate()
