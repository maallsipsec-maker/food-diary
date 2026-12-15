#!/usr/bin/env python3
"""Étkezés- és tünetnapló: egyfájlos szerver, csak a Python standard könyvtárát használja.

Környezeti változók:
  AUTH_USERS               "anna:jelszo1,bela:jelszo2" (bejelentkező oldal + session süti). A jelszóban nem lehet vessző.
  TRUSTED_PROXIES          a reverse proxy IP-címei vesszővel (alap: 127.0.0.1,::1). Csak tőlük fogadja el
                           az X-Forwarded-For utolsó elemét a belépési próbálkozások számolásához.
  TRUST_PROXY_USER_HEADER  pl. "X-Forwarded-User": a bejelentkezést a reverse proxy végzi,
                           a szerver az ebben a fejlécben kapott nevet használja.
  DB_PATH                  SQLite fájl (alap: ./data/naplo.db)
  HOST, PORT               alap: 0.0.0.0, 8080
Ha egyik auth-beállítás sincs megadva, a szerver bárkit beenged (csak teszthez).
"""
import base64
import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
DB_PATH = os.environ.get("DB_PATH", str(HERE / "data" / "naplo.db"))
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
TRUST_HEADER = os.environ.get("TRUST_PROXY_USER_HEADER", "").strip()
MAX_BODY = 64 * 1024
MAX_IMPORT = 20 * 1024 * 1024   # teljes adat importja
MAX_SYNC = 1024 * 1024          # offline kliens (Android) kötegelt szinkronja
SYNC_MAX_OPS = 2000
SESSION_COOKIE = "naplo_sid"

USERS = {}
for pair in filter(None, (p.strip() for p in os.environ.get("AUTH_USERS", "").split(","))):
    name, _, pw = pair.partition(":")
    if name.strip() and pw:
        USERS[name.strip()] = pw

ALLERGENS = ("Glutén", "Rákfélék", "Tojás", "Hal", "Földimogyoró", "Szója", "Tej", "Diófélék",
             "Zeller", "Mustár", "Szezámmag", "Szulfit", "Csillagfürt", "Puhatestűek")
TRIGGERS = ("Hagyma / fokhagyma", "Magas hisztamin / hosszú főzés", "Zsíros / olajban sült",
            "Tejföl / laktóz", "Cukros / édes", "Fűszeres / csípős", "Savas / paradicsomos", "Koffein / kakaó")
SOURCES = ("Házi", "Ipari konyha / étterem", "Kényelmi étel (bolti, kész)")
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[0-9a-f]{16}$")
TOKEN_RE = r"[A-Za-z0-9_-]{43}"

# Sikertelen belépések nyilvántartása IP szerint és összesen (brute-force védelem)
LOGIN_FAILS = {}
LOGIN_ALL = []                 # minden sikertelen próbálkozás ideje: IP-cserélgetés ellen
LOGIN_LOCK = threading.Lock()
FAIL_WINDOW, FAIL_PER_IP, FAIL_TOTAL = 300, 10, 50   # 5 percen belül
TRUSTED_PROXIES = {p.strip() for p in os.environ.get("TRUSTED_PROXIES", "127.0.0.1,::1").split(",") if p.strip()}

# Statikus fájlok: induláskor felvett fehérlista (/static/... -> fájl), így útvonal-trükközéssel nem érhető el más.
STATIC = HERE / "static"
CTYPES = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}
STATIC_FILES = {"/static/" + f.relative_to(STATIC).as_posix(): f
                for f in STATIC.rglob("*") if f.is_file() and f.suffix in CTYPES and f.name not in ("index.html", "login.html")}
INDEX = STATIC / "index.html"
LOGIN = STATIC / "login.html"
ASSET_RE = re.compile(r'(/static/[\w./-]+\.(?:css|js|png))"')


def page(f):
    """HTML oldal a hivatkozott CSS/JS/kép tartalmi hash-ével (?v=...): ha egy fájl változik, a böngésző
    vagy egy köztes gyorsítótár (proxy) új címként kéri le, így frissítés után nem marad régi stílus."""
    def ver(m):
        a = STATIC_FILES.get(m.group(1))
        return m.group(0) if not a else '%s?v=%s"' % (m.group(1), hashlib.sha256(a.read_bytes()).hexdigest()[:10])
    return ASSET_RE.sub(ver, f.read_text(encoding="utf-8")).encode("utf-8")

# Lejárt, visszavont vagy ismeretlen megosztó link
GONE_PAGE = """<!doctype html>
<html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><meta name="robots" content="noindex,nofollow">
<title>Lejárt link · Étkezés- és tünetnapló</title><link rel="stylesheet" href="/static/css/app.css"></head>
<body><main class="wrap"><h1>Étkezés- és tünetnapló</h1>
<p class="alert">Ez a link lejárt, vagy visszavonták. Kérj újat attól, aki küldte.</p></main></body></html>
""".encode("utf-8")

# Nincs inline script/stílus: minden a static/ mappából jön.
CSP = ("default-src 'self'; style-src 'self'; script-src 'self'; "
       "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


@contextlib.contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("CREATE TABLE IF NOT EXISTS entries("
                  "id TEXT PRIMARY KEY, at TEXT NOT NULL, by TEXT, created INTEGER NOT NULL, data TEXT NOT NULL)")
        c.execute("CREATE INDEX IF NOT EXISTS entries_at ON entries(at)")
        c.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS shares("
                  "id TEXT PRIMARY KEY, th TEXT NOT NULL UNIQUE, exp INTEGER NOT NULL, created INTEGER NOT NULL, by TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS sessions("
                  "th TEXT PRIMARY KEY, user TEXT NOT NULL, exp INTEGER NOT NULL, created INTEGER NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, name TEXT NOT NULL, created INTEGER NOT NULL)")
        for table in ("entries", "shares"):
            cols = [r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)]
            if "profile" not in cols:
                c.execute("ALTER TABLE %s ADD COLUMN profile TEXT" % table)
        c.execute("CREATE INDEX IF NOT EXISTS entries_profile ON entries(profile)")
        c.execute("CREATE TABLE IF NOT EXISTS phases(id TEXT PRIMARY KEY, profile TEXT NOT NULL, created INTEGER NOT NULL, "
                  "by TEXT, data TEXT NOT NULL)")
        migrate_stool(c)
        migrate_prep(c)
        migrate_profiles(c)


def first_profile(c):
    r = c.execute("SELECT id FROM profiles ORDER BY created, id LIMIT 1").fetchone()
    return r["id"] if r else None


def migrate_profiles(c):
    """Több gyerek: ha még nincs profil, a régi becenévvel (meta.child) létrejön az első,
    és minden profil nélküli bejegyzés és megosztó link hozzá kerül."""
    pid = first_profile(c)
    if not pid:
        old = c.execute("SELECT v FROM meta WHERE k='child'").fetchone()
        name = (old["v"].strip() if old else "") or "Gyerek 1"
        pid = secrets.token_hex(8)
        c.execute("INSERT INTO profiles(id, name, created) VALUES(?,?,?)", (pid, name[:40], int(time.time() * 1000)))
    n = c.execute("UPDATE entries SET profile=? WHERE profile IS NULL", (pid,)).rowcount
    c.execute("UPDATE shares SET profile=? WHERE profile IS NULL", (pid,))
    if n:
        print("%d bejegyzés az első profilhoz rendelve" % n, flush=True)


OLD_PREP = "bolti, kész"   # megszűnt elkészítési mód: helyette az eredet "Kényelmi étel (bolti, kész)"


def prep_to_source(d):
    """A régi "bolti, kész" elkészítést átteszi az eredetbe (ha az még nincs megadva). Igazat ad, ha változott."""
    if d.get("type") != "meal" or d.get("prep") != OLD_PREP:
        return False
    d["prep"] = ""
    if not d.get("source"):
        d["source"] = SOURCES[2]
    return True


def migrate_prep(c):
    """Induláskor: a tárolt bejegyzésekben is átírja (ismételten futtatva nem csinál semmit)."""
    n = 0
    for r in c.execute("SELECT id, data FROM entries").fetchall():
        d = json.loads(r["data"])
        if prep_to_source(d):
            c.execute("UPDATE entries SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), r["id"]))
            n += 1
    if n:
        print("Átírva: %d bejegyzés elkészítése (bolti, kész) -> eredet (kényelmi étel)" % n, file=sys.stderr, flush=True)


def migrate_stool(c):
    """Egyszeri átalakítás: a tünetbejegyzésekben tárolt Bristol-érték külön "stool" (széklet) bejegyzés lesz.
    Csak székletet tartalmazó tünet -> átíródik székletté; tünet + széklet -> a tünet marad, mellé új széklet."""
    if c.execute("SELECT 1 FROM meta WHERE k='migr_stool'").fetchone():
        return
    n = 0
    for r in c.execute("SELECT id, at, by, created, profile, data FROM entries").fetchall():
        d = json.loads(r["data"])
        b = d.get("bristol")
        if d.get("type") != "symptom" or b not in (1, 2, 3, 4, 5, 6, 7) or isinstance(b, bool):
            continue
        stool = {"type": "stool", "at": d["at"], "bristol": b, "notes": ""}
        if d.get("tags") or d.get("other"):
            d.pop("bristol", None)
            c.execute("UPDATE entries SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), r["id"]))
            c.execute("INSERT INTO entries(id, at, by, created, profile, data) VALUES(?,?,?,?,?,?)",
                      (secrets.token_hex(8), r["at"], r["by"], r["created"], r["profile"], json.dumps(stool, ensure_ascii=False)))
        else:
            stool["notes"] = d.get("notes", "")
            c.execute("UPDATE entries SET data=? WHERE id=?", (json.dumps(stool, ensure_ascii=False), r["id"]))
        n += 1
    c.execute("INSERT INTO meta(k, v) VALUES('migr_stool', ?)", (str(n),))
    if n:
        print("Átalakítva %d Bristol-érték külön széklet-bejegyzéssé" % n, flush=True)


def s(v, n):
    return v.strip()[:n] if isinstance(v, str) else ""


def clean(d):
    """Ellenőrzi és normalizálja a bejegyzést; ValueError, ha hibás."""
    if not isinstance(d, dict):
        raise ValueError("body")
    t, at = d.get("type"), d.get("at")
    if t not in ("meal", "symptom", "stool") or not isinstance(at, str) or not AT_RE.match(at):
        raise ValueError("type/at")
    time.strptime(at, "%Y-%m-%dT%H:%M")
    out = {"type": t, "at": at, "notes": s(d.get("notes"), 1000)}
    if t == "meal":
        out["food"] = s(d.get("food"), 120)
        if not out["food"]:
            raise ValueError("food")
        out["brand"] = s(d.get("brand"), 500)
        out["amount"] = s(d.get("amount"), 80)
        out["prep"] = s(d.get("prep"), 40)
        out["firstTime"] = bool(d.get("firstTime"))
        out["source"] = d.get("source") if d.get("source") in SOURCES else ""
        prep_to_source(out)
        for key, allowed in (("allergens", ALLERGENS), ("traces", ALLERGENS), ("triggers", TRIGGERS)):
            raw = d.get(key)
            out[key] = [a for a in allowed if isinstance(raw, list) and a in raw]
    elif t == "stool":
        bristol = d.get("bristol")
        if bristol not in (1, 2, 3, 4, 5, 6, 7) or isinstance(bristol, bool):
            raise ValueError("bristol")
        out["bristol"] = bristol
    else:
        raw = d.get("tags")
        tags = [s(x, 60) for x in raw if isinstance(x, str)][:20] if isinstance(raw, list) else []
        tags = [x for x in tags if x]
        other = s(d.get("other"), 120)
        if not tags and not other:
            raise ValueError("tags")
        sev = d.get("severity")
        if sev not in (1, 2, 3) or isinstance(sev, bool):
            raise ValueError("severity")
        meal_id = d.get("mealId")
        delay = d.get("delayMin")
        ok_delay = isinstance(delay, (int, float)) and not isinstance(delay, bool) and -10**6 < delay < 10**6
        out.update({
            "tags": tags, "other": other, "severity": sev,
            "mealId": meal_id if isinstance(meal_id, str) and ID_RE.match(meal_id) else None,
            "delayMin": int(delay) if ok_delay else None,
            "duration": s(d.get("duration"), 40), "action": s(d.get("action"), 300),
        })
    return out


def clean_phase(d):
    """Szakasz: elimináció / visszavezetés / kezelés; {kind, subject, start, end, notes}; ValueError, ha hibás."""
    if not isinstance(d, dict) or d.get("kind") not in ("elim", "reintro", "treat"):
        raise ValueError("kind")
    subject = s(d.get("subject"), 60)
    if not subject:
        raise ValueError("subject")
    start, end = d.get("start"), d.get("end") or ""
    for v in (start, end):
        if v and (not isinstance(v, str) or not DATE_RE.match(v)):
            raise ValueError("date")
    if not start:
        raise ValueError("start")
    time.strptime(start, "%Y-%m-%d")
    if end:
        time.strptime(end, "%Y-%m-%d")
        if end < start:
            raise ValueError("end")
    return {"kind": d["kind"], "subject": subject, "start": start, "end": end, "notes": s(d.get("notes"), 500)}


def load_phases(c, profile=None):
    q = "SELECT id, profile, data FROM phases" + (" WHERE profile=?" if profile else "")
    rows = c.execute(q, (profile,) if profile else ()).fetchall()
    out = [{**json.loads(r["data"]), "id": r["id"], "profile": r["profile"]} for r in rows]
    return sorted(out, key=lambda x: x["start"], reverse=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "naplo"

    # ---- segédek ----
    def send(self, code, body=b"", ctype="application/json; charset=utf-8", extra=None, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cache-Control", cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_file(self, body, ctype):
        """Statikus fájl és főoldal: a böngésző minden betöltéskor rákérdez (no-cache), de ha nem változott,
        304-et kap tartalom nélkül. Frissítés után így azonnal az új verzió jön, Ctrl+F5 nélkül,
        és nem keveredhet régi és új JS-fájl."""
        etag = '"%s"' % hashlib.sha256(body).hexdigest()[:32]
        if etag in [x.strip() for x in self.headers.get("If-None-Match", "").split(",")]:
            return self.send(304, b"", ctype, extra={"ETag": etag}, cache="no-cache")
        self.send(200, body, ctype, extra={"ETag": etag}, cache="no-cache")

    def redirect(self, location):
        self.send(302, b"", "text/plain; charset=utf-8", extra={"Location": location})

    def get_cookie(self, name):
        raw = self.headers.get("Cookie", "")
        if not raw:
            return ""
        c = SimpleCookie()
        try:
            c.load(raw)
        except Exception:
            return ""
        return c[name].value if name in c else ""

    def session_cookie(self, value, max_age):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto", "").lower() == "https" else ""
        return f"{SESSION_COOKIE}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}{secure}"

    def share_alive(self, token):
        th = hashlib.sha256(token.encode()).hexdigest()
        with db() as c:
            return c.execute("SELECT 1 FROM shares s JOIN profiles p ON p.id = s.profile WHERE s.th=? AND s.exp >= ?",
                             (th, int(time.time() * 1000))).fetchone() is not None

    def json(self, code, obj, extra=None):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), extra=extra)

    def user(self):
        if USERS:
            # 1. Munkamenet süti ellenőrzése
            sid = self.get_cookie(SESSION_COOKIE)
            if sid and re.fullmatch(TOKEN_RE, sid):
                th = hashlib.sha256(sid.encode()).hexdigest()
                now = int(time.time() * 1000)
                with db() as c:
                    row = c.execute("SELECT user, exp FROM sessions WHERE th=?", (th,)).fetchone()
                    if row:
                        if row["exp"] >= now and row["user"] in USERS:
                            return row["user"]
                        c.execute("DELETE FROM sessions WHERE th=?", (th,))
            # 2. HTTP Basic tartalék, csak szkripteknek (curl, Home Assistant stb.). Böngészőből nem fogadjuk el:
            #    a korábbi Basic belépés adatait a böngésző eltárolja és minden kéréshez magától hozzáteszi,
            #    így kilépés után azonnal visszaléptetné. A böngésző minden kéréshez küld Sec-Fetch-* fejlécet,
            #    a szkriptek nem.
            h = self.headers.get("Authorization", "")
            if h.startswith("Basic ") and not self.headers.get("Sec-Fetch-Site"):
                try:
                    name, _, pw = base64.b64decode(h[6:]).decode("utf-8").partition(":")
                except Exception:
                    return None
                exp = USERS.get(name)
                if exp is not None and hmac.compare_digest(exp.encode(), pw.encode()):
                    return name
            return None
        if TRUST_HEADER:
            v = self.headers.get(TRUST_HEADER, "").strip()
            return v[:60] if v else None
        return "névtelen"

    def body(self, limit=MAX_BODY):
        if "application/json" not in self.headers.get("Content-Type", "").lower():
            self.json(415, {"error": "json kell"})
            return None
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.json(411, {"error": "Content-Length kell"})
            return None
        if n < 0 or n > limit:
            self.json(413, {"error": "túl nagy"})
            return None
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.json(400, {"error": "érvénytelen json"})
            return None

    # ---- belépés / kilépés ----
    def client_ip(self):
        """A kliens IP-je a próbálkozások számolásához. Az X-Forwarded-For első elemét a kliens bármire
        beállíthatja, ezért csak megbízható proxy esetén, és csak az utolsó (a proxy által hozzáfűzött) elemet."""
        peer = self.client_address[0]
        xff = [x.strip() for x in self.headers.get("X-Forwarded-For", "").split(",") if x.strip()]
        return xff[-1] if peer in TRUSTED_PROXIES and xff else peer

    def login(self):
        if not USERS:
            return self.json(200, {"ok": True, "me": self.user() or "névtelen"})
        ip = self.client_ip()
        now_s = time.time()
        with LOGIN_LOCK:
            LOGIN_ALL[:] = [t for t in LOGIN_ALL if now_s - t < FAIL_WINDOW]
            for k in [k for k, v in LOGIN_FAILS.items() if not v or now_s - v[-1] >= FAIL_WINDOW]:
                del LOGIN_FAILS[k]          # lejárt bejegyzések: a szótár nem nőhet korlátlanul
            fails = [t for t in LOGIN_FAILS.get(ip, []) if now_s - t < FAIL_WINDOW]
            if len(fails) >= FAIL_PER_IP or len(LOGIN_ALL) >= FAIL_TOTAL:
                return self.json(429, {"error": "Túl sok sikertelen próbálkozás. Próbáld újra 5 perc múlva."})
        raw = self.body()
        if raw is None:
            return
        username = s(raw.get("username"), 80) if isinstance(raw, dict) else ""
        password = raw.get("password") if isinstance(raw, dict) and isinstance(raw.get("password"), str) else ""
        remember = bool(raw.get("remember", True)) if isinstance(raw, dict) else True

        expected = USERS.get(username)
        # azonos hosszú hash-ek összevetése: a futásidőből a jelszó hossza sem derül ki
        digest = lambda v: hashlib.sha256(v.encode("utf-8")).digest()
        ok = hmac.compare_digest(digest(expected or "\0nincs-ilyen-felhasznalo"), digest(password)) and expected is not None
        if not ok:
            with LOGIN_LOCK:
                LOGIN_FAILS.setdefault(ip, []).append(now_s)
                LOGIN_ALL.append(now_s)
            return self.json(401, {"error": "Hibás felhasználónév vagy jelszó."})

        with LOGIN_LOCK:
            LOGIN_FAILS.pop(ip, None)

        max_age = 30 * 86400 if remember else 86400
        token = secrets.token_urlsafe(32)
        now_ms = int(time.time() * 1000)
        exp_ms = now_ms + max_age * 1000
        with db() as c:
            c.execute("DELETE FROM sessions WHERE exp < ?", (now_ms,))
            c.execute("INSERT INTO sessions(th, user, exp, created) VALUES(?,?,?,?)",
                      (hashlib.sha256(token.encode()).hexdigest(), username, exp_ms, now_ms))
        self.json(200, {"ok": True, "me": username}, extra={"Set-Cookie": self.session_cookie(token, max_age)})

    def logout(self, everywhere=False):
        """Kilépés ezen az eszközön; everywhere=True: a felhasználó összes munkamenete (minden eszközön)."""
        sid = self.get_cookie(SESSION_COOKIE)
        n = 0
        if sid and re.fullmatch(TOKEN_RE, sid):
            th = hashlib.sha256(sid.encode()).hexdigest()
            with db() as c:
                row = c.execute("SELECT user FROM sessions WHERE th=?", (th,)).fetchone()
                if everywhere and row:
                    n = c.execute("DELETE FROM sessions WHERE user=?", (row["user"],)).rowcount
                else:
                    n = c.execute("DELETE FROM sessions WHERE th=?", (th,)).rowcount
        self.json(200, {"ok": True, "sessions": n}, extra={"Set-Cookie": self.session_cookie("", 0)})

    # ---- útvonalak ----
    def route(self):
        path = urlparse(self.path).path
        if path == "/healthz" and self.command in ("GET", "HEAD"):
            return self.send(200, b"ok", "text/plain; charset=utf-8")
        # statikus JS/CSS: belépés nélkül is (a megosztó linkhez és a login oldalhoz kell), adatot nem tartalmaz
        f = STATIC_FILES.get(path)
        if f and self.command in ("GET", "HEAD"):
            return self.send_file(f.read_bytes(), CTYPES[f.suffix])
        # nyilvános, tokenes, csak olvasható riport (belépés nélkül); lejárt/ismeretlen linkre rendes 404-es oldal
        m = re.fullmatch(r"/r/([^/]*)", path)
        if m and self.command in ("GET", "HEAD"):
            robots = {"X-Robots-Tag": "noindex, nofollow"}
            if not (re.fullmatch(TOKEN_RE, m.group(1)) and self.share_alive(m.group(1))):
                return self.send(404, GONE_PAGE, "text/html; charset=utf-8", extra=robots)
            return self.send(200, page(INDEX), "text/html; charset=utf-8", extra=robots)
        m = re.fullmatch(r"/api/shared/(%s)" % TOKEN_RE, path)
        if m and self.command == "GET":
            return self.shared(m.group(1))

        # belépő oldal és auth végpontok
        if path == "/login" and self.command in ("GET", "HEAD"):
            if not USERS or self.user() is not None:   # proxy-belépésnél vagy belépés nélkül nincs mit kitölteni
                return self.redirect("/")
            return self.send_file(page(LOGIN), "text/html; charset=utf-8")
        if path == "/api/login" and self.command == "POST":
            return self.login()
        if path == "/api/logout" and self.command == "POST":
            return self.logout()
        if path == "/api/logout-all" and self.command == "POST":
            return self.logout(everywhere=True)

        me = self.user()
        if me is None:
            if path in ("/", "/index.html") and self.command in ("GET", "HEAD"):
                return self.redirect("/login")
            return self.json(401, {"error": "belepes kell"})

        if path in ("/", "/index.html") and self.command in ("GET", "HEAD"):
            return self.send_file(page(INDEX), "text/html; charset=utf-8")
        if path == "/api/state" and self.command == "GET":
            return self.state(me)
        if path == "/api/sync" and self.command == "POST":
            return self.sync(me)
        if path == "/api/entries" and self.command == "POST":
            return self.create(me)
        m = re.fullmatch(r"/api/entries/([0-9a-f]{16})", path)
        if m and self.command == "PUT":
            return self.update(m.group(1))
        if m and self.command == "DELETE":
            return self.delete(m.group(1))
        if path == "/api/phases" and self.command == "POST":
            return self.create_phase(me)
        m = re.fullmatch(r"/api/phases/([0-9a-f]{16})", path)
        if m and self.command == "PUT":
            return self.update_phase(m.group(1))
        if m and self.command == "DELETE":
            return self.delete_phase(m.group(1))
        if path == "/api/export" and self.command == "GET":
            return self.export()
        if path == "/api/import" and self.command == "POST":
            return self.import_all(me)
        if path == "/api/profiles" and self.command == "POST":
            return self.create_profile()
        m = re.fullmatch(r"/api/profiles/([0-9a-f]{16})", path)
        if m and self.command == "PUT":
            return self.rename_profile(m.group(1))
        if m and self.command == "DELETE":
            return self.delete_profile(m.group(1))
        if path == "/api/shares" and self.command == "GET":
            return self.list_shares()
        if path == "/api/shares" and self.command == "POST":
            return self.create_share(me)
        m = re.fullmatch(r"/api/shares/([0-9a-f]{16})", path)
        if m and self.command == "DELETE":
            return self.delete_share(m.group(1))
        self.json(404, {"error": "nincs ilyen"})

    def state_payload(self, c, me):
        rows = c.execute("SELECT id, by, created, profile, data FROM entries ORDER BY at DESC, created DESC").fetchall()
        profiles = c.execute("SELECT id, name FROM profiles ORDER BY created, id").fetchall()
        phases = load_phases(c)
        entries = [{**json.loads(r["data"]), "id": r["id"], "by": r["by"], "createdAt": r["created"], "profile": r["profile"]}
                   for r in rows]
        auth_mode = "session" if USERS else ("proxy" if TRUST_HEADER else "none")
        return {"me": me, "authMode": auth_mode, "profiles": [dict(p) for p in profiles],
                "entries": entries, "phases": phases}

    def state(self, me):
        with db() as c:
            payload = self.state_payload(c, me)
        self.json(200, payload)

    def sync(self, me):
        """Offline-first kliens (Android) kötegelt szinkronja. A kérés: {"ops": [{opId, entity: entry|phase,
        action: upsert|delete, id, profile, createdAt, data}]}. Minden művelet idempotens (ugyanaz az azonosító
        újraküldve felülírja, nem duplikál), így szakadozó kapcsolatnál az újraküldés biztonságos.
        Válasz: a végrehajtott (applied) és az elutasított (rejected, hibaüzenettel) opId-k, plusz a teljes
        állapot, mint a /api/state. Ütközésnél az utoljára beérkezett változat marad meg."""
        raw = self.body(MAX_SYNC)
        if raw is None:
            return
        ops = raw.get("ops") if isinstance(raw, dict) else None
        if not isinstance(ops, list) or len(ops) > SYNC_MAX_OPS:
            return self.json(400, {"error": "ops"})
        applied, rejected = [], []
        now = int(time.time() * 1000)
        with db() as c:
            fallback = first_profile(c)
            for op in ops:
                op_id = op.get("opId") if isinstance(op, dict) else None
                if not (isinstance(op_id, str) and 0 < len(op_id) <= 64):
                    continue
                entity, action, tid = op.get("entity"), op.get("action"), op.get("id")
                if entity not in ("entry", "phase") or action not in ("upsert", "delete") \
                        or not (isinstance(tid, str) and ID_RE.match(tid)):
                    rejected.append({"opId": op_id, "error": "érvénytelen művelet"})
                    continue
                table = "entries" if entity == "entry" else "phases"
                if action == "delete":
                    c.execute("DELETE FROM %s WHERE id=?" % table, (tid,))
                    applied.append(op_id)
                    continue
                try:
                    d = clean(op.get("data")) if entity == "entry" else clean_phase(op.get("data"))
                except ValueError as e:
                    rejected.append({"opId": op_id, "error": str(e)})
                    continue
                pid = self.profile_of(c, op) or fallback
                created = op.get("createdAt")
                if not (isinstance(created, int) and not isinstance(created, bool) and 0 <= created < 10**14):
                    created = now
                data = json.dumps(d, ensure_ascii=False)
                if entity == "entry":
                    c.execute("INSERT INTO entries(id, at, by, created, profile, data) VALUES(?,?,?,?,?,?) "
                              "ON CONFLICT(id) DO UPDATE SET at=excluded.at, data=excluded.data, profile=excluded.profile",
                              (tid, d["at"], me, created, pid, data))
                else:
                    c.execute("INSERT INTO phases(id, profile, created, by, data) VALUES(?,?,?,?,?) "
                              "ON CONFLICT(id) DO UPDATE SET data=excluded.data, profile=excluded.profile",
                              (tid, pid, created, me, data))
                applied.append(op_id)
            payload = self.state_payload(c, me)
        payload.update({"ok": True, "applied": applied, "rejected": rejected, "serverTime": now})
        self.json(200, payload)

    def profile_of(self, c, raw):
        """A kérésben megadott profil, ha létezik; különben None."""
        pid = raw.get("profile") if isinstance(raw, dict) else None
        if isinstance(pid, str) and ID_RE.match(pid) and c.execute("SELECT 1 FROM profiles WHERE id=?", (pid,)).fetchone():
            return pid
        return None

    def create(self, me):
        raw = self.body()
        if raw is None:
            return
        try:
            d = clean(raw)
        except ValueError as e:
            return self.json(400, {"error": str(e)})
        eid = secrets.token_hex(8)
        with db() as c:
            pid = self.profile_of(c, raw) or first_profile(c)   # régi (gyorsítótárazott) kliens: első profil
            c.execute("INSERT INTO entries(id, at, by, created, profile, data) VALUES(?,?,?,?,?,?)",
                      (eid, d["at"], me, int(time.time() * 1000), pid, json.dumps(d, ensure_ascii=False)))
        self.json(201, {"id": eid})

    def update(self, eid):
        raw = self.body()
        if raw is None:
            return
        try:
            d = clean(raw)
        except ValueError as e:
            return self.json(400, {"error": str(e)})
        with db() as c:
            pid = self.profile_of(c, raw)   # profil nélkül a bejegyzés a helyén marad
            n = c.execute("UPDATE entries SET at=?, data=?, profile=COALESCE(?, profile) WHERE id=?",
                          (d["at"], json.dumps(d, ensure_ascii=False), pid, eid)).rowcount
        self.json(200 if n else 404, {"id": eid} if n else {"error": "nincs ilyen"})

    def delete(self, eid):
        with db() as c:
            n = c.execute("DELETE FROM entries WHERE id=?", (eid,)).rowcount
        self.send(204 if n else 404, b"" if n else b'{"error":"nincs ilyen"}')

    # ---- eliminációs / visszavezetési szakaszok ----
    def create_phase(self, me):
        raw = self.body()
        if raw is None:
            return
        try:
            d = clean_phase(raw)
        except ValueError as e:
            return self.json(400, {"error": str(e)})
        pid = secrets.token_hex(8)
        with db() as c:
            prof = self.profile_of(c, raw)
            if not prof:
                return self.json(400, {"error": "profile"})
            c.execute("INSERT INTO phases(id, profile, created, by, data) VALUES(?,?,?,?,?)",
                      (pid, prof, int(time.time() * 1000), me, json.dumps(d, ensure_ascii=False)))
        self.json(201, {"id": pid})

    def update_phase(self, pid):
        raw = self.body()
        if raw is None:
            return
        try:
            d = clean_phase(raw)
        except ValueError as e:
            return self.json(400, {"error": str(e)})
        with db() as c:
            n = c.execute("UPDATE phases SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), pid)).rowcount
        self.json(200 if n else 404, {"id": pid} if n else {"error": "nincs ilyen"})

    def delete_phase(self, pid):
        with db() as c:
            n = c.execute("DELETE FROM phases WHERE id=?", (pid,)).rowcount
        self.send(204 if n else 404, b"" if n else b'{"error":"nincs ilyen"}')

    # ---- teljes export / import ----
    def export(self):
        with db() as c:
            profiles = [dict(r) for r in c.execute("SELECT id, name, created FROM profiles ORDER BY created, id")]
            entries = [{"id": r["id"], "at": r["at"], "by": r["by"], "created": r["created"], "profile": r["profile"],
                        "data": json.loads(r["data"])}
                       for r in c.execute("SELECT id, at, by, created, profile, data FROM entries ORDER BY at")]
            phases = [{"id": r["id"], "profile": r["profile"], "created": r["created"], "by": r["by"],
                       "data": json.loads(r["data"])}
                      for r in c.execute("SELECT id, profile, created, by, data FROM phases ORDER BY created")]
        body = json.dumps({"app": "etkezesi-naplo", "version": 1, "exported": time.strftime("%Y-%m-%dT%H:%M:%S"),
                           "profiles": profiles, "entries": entries, "phases": phases},
                          ensure_ascii=False, indent=1).encode("utf-8")
        name = "naplo-mentes-%s.json" % time.strftime("%Y-%m-%d")
        self.send(200, body, extra={"Content-Disposition": 'attachment; filename="%s"' % name})

    def import_all(self, me):
        """Csak hozzáfűz: a már meglévő azonosítójú profil, bejegyzés, szakasz kimarad, semmi nem íródik felül."""
        raw = self.body(MAX_IMPORT)
        if raw is None:
            return
        if not isinstance(raw, dict) or raw.get("app") != "etkezesi-naplo" or raw.get("version") != 1:
            return self.json(400, {"error": "nem a napló exportfájlja"})
        res = {k: {"uj": 0, "megvolt": 0, "hibas": 0} for k in ("profiles", "entries", "phases")}
        now = int(time.time() * 1000)

        def num(v):
            return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 10**14 else now

        with db() as c:
            for p in raw.get("profiles") or []:
                pid = p.get("id") if isinstance(p, dict) else None
                name = s(p.get("name"), 40) if isinstance(p, dict) else ""
                if not (isinstance(pid, str) and ID_RE.match(pid) and name):
                    res["profiles"]["hibas"] += 1
                    continue
                n = c.execute("INSERT OR IGNORE INTO profiles(id, name, created) VALUES(?,?,?)",
                              (pid, name, num(p.get("created")))).rowcount
                res["profiles"]["uj" if n else "megvolt"] += 1
            known = {r["id"] for r in c.execute("SELECT id FROM profiles")}
            fallback = first_profile(c)
            for e in raw.get("entries") or []:
                try:
                    eid = e["id"]
                    assert isinstance(eid, str) and ID_RE.match(eid)
                    d = clean(e["data"])
                except (KeyError, TypeError, AssertionError, ValueError):
                    res["entries"]["hibas"] += 1
                    continue
                prof = e.get("profile") if e.get("profile") in known else fallback
                by = s(e.get("by"), 60) or me
                n = c.execute("INSERT OR IGNORE INTO entries(id, at, by, created, profile, data) VALUES(?,?,?,?,?,?)",
                              (eid, d["at"], by, num(e.get("created")), prof, json.dumps(d, ensure_ascii=False))).rowcount
                res["entries"]["uj" if n else "megvolt"] += 1
            for ph in raw.get("phases") or []:
                try:
                    pid = ph["id"]
                    assert isinstance(pid, str) and ID_RE.match(pid)
                    d = clean_phase(ph["data"])
                except (KeyError, TypeError, AssertionError, ValueError):
                    res["phases"]["hibas"] += 1
                    continue
                prof = ph.get("profile") if ph.get("profile") in known else fallback
                n = c.execute("INSERT OR IGNORE INTO phases(id, profile, created, by, data) VALUES(?,?,?,?,?)",
                              (pid, prof, num(ph.get("created")), s(ph.get("by"), 60) or me,
                               json.dumps(d, ensure_ascii=False))).rowcount
                res["phases"]["uj" if n else "megvolt"] += 1
        self.json(200, res)

    # ---- profilok (gyerekek) ----
    def profile_name(self):
        raw = self.body()
        if raw is None:
            return None
        name = s(raw.get("name"), 40) if isinstance(raw, dict) else ""
        if not name:
            self.json(400, {"error": "name"})
            return None
        return name

    def create_profile(self):
        name = self.profile_name()
        if name is None:
            return
        pid = secrets.token_hex(8)
        with db() as c:
            c.execute("INSERT INTO profiles(id, name, created) VALUES(?,?,?)", (pid, name, int(time.time() * 1000)))
        self.json(201, {"id": pid, "name": name})

    def rename_profile(self, pid):
        name = self.profile_name()
        if name is None:
            return
        with db() as c:
            n = c.execute("UPDATE profiles SET name=? WHERE id=?", (name, pid)).rowcount
        self.json(200 if n else 404, {"id": pid, "name": name} if n else {"error": "nincs ilyen"})

    def delete_profile(self, pid):
        """Csak üres profil törölhető, és az utolsó nem: bejegyzés így nem veszhet el."""
        with db() as c:
            if not c.execute("SELECT 1 FROM profiles WHERE id=?", (pid,)).fetchone():
                return self.json(404, {"error": "nincs ilyen"})
            if c.execute("SELECT 1 FROM entries WHERE profile=? UNION SELECT 1 FROM phases WHERE profile=? LIMIT 1",
                         (pid, pid)).fetchone():
                return self.json(409, {"error": "a profilban vannak bejegyzések"})
            if c.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] <= 1:
                return self.json(409, {"error": "az utolsó profil nem törölhető"})
            c.execute("DELETE FROM shares WHERE profile=?", (pid,))
            c.execute("DELETE FROM profiles WHERE id=?", (pid,))
        self.send(204)

    # ---- megosztó linkek ----
    def shared(self, token):
        th = hashlib.sha256(token.encode()).hexdigest()
        now = int(time.time() * 1000)
        with db() as c:
            c.execute("DELETE FROM shares WHERE exp < ?", (now,))
            sh = c.execute("SELECT s.exp, s.profile, p.name FROM shares s JOIN profiles p ON p.id = s.profile "
                           "WHERE s.th=?", (th,)).fetchone()
            if not sh:
                return self.json(404, {"error": "a link lejárt vagy visszavonták"})
            # csak a linkhez tartozó gyerek bejegyzései
            rows = c.execute("SELECT id, data FROM entries WHERE profile=? ORDER BY at DESC, created DESC",
                             (sh["profile"],)).fetchall()
            phases = load_phases(c, sh["profile"])
        entries = [{**json.loads(r["data"]), "id": r["id"]} for r in rows]
        self.send(200, json.dumps({"child": sh["name"], "entries": entries, "phases": phases, "exp": sh["exp"]},
                                  ensure_ascii=False).encode("utf-8"), extra={"X-Robots-Tag": "noindex, nofollow"})

    def list_shares(self):
        now = int(time.time() * 1000)
        with db() as c:
            c.execute("DELETE FROM shares WHERE exp < ?", (now,))
            rows = c.execute("SELECT s.id, s.created, s.exp, s.by, s.profile, p.name AS profileName FROM shares s "
                             "LEFT JOIN profiles p ON p.id = s.profile ORDER BY s.created DESC").fetchall()
        self.json(200, {"shares": [dict(r) for r in rows]})

    def create_share(self, me):
        raw = self.body()
        if raw is None:
            return
        days = raw.get("days") if isinstance(raw, dict) else None
        if days not in (1, 7, 30) or isinstance(days, bool):
            return self.json(400, {"error": "days"})
        token = secrets.token_urlsafe(32)
        now = int(time.time() * 1000)
        sid, exp = secrets.token_hex(8), now + days * 86400 * 1000
        with db() as c:
            pid = self.profile_of(c, raw)
            if not pid:
                return self.json(400, {"error": "profile"})
            c.execute("INSERT INTO shares(id, th, exp, created, by, profile) VALUES(?,?,?,?,?,?)",
                      (sid, hashlib.sha256(token.encode()).hexdigest(), exp, now, me, pid))
        self.json(201, {"id": sid, "token": token, "exp": exp})

    def delete_share(self, sid):
        with db() as c:
            n = c.execute("DELETE FROM shares WHERE id=?", (sid,)).rowcount
        self.send(204 if n else 404, b"" if n else b'{"error":"nincs ilyen"}')

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = route

    def log_message(self, fmt, *args):
        # proxy mögött a valódi kliens IP (és hogy melyik proxyn át jött), különben a kapcsolat címe
        peer, ip = self.client_address[0], self.client_ip()
        who = ip if ip == peer else "%s (via %s)" % (ip, peer)
        sys.stderr.write("%s %s\n" % (who, fmt % args))


def main():
    if USERS and TRUST_HEADER:
        sys.exit("HIBA: az AUTH_USERS és a TRUST_PROXY_USER_HEADER közül csak az egyik adható meg (/etc/naplo.env).")
    init_db()
    if USERS:
        print("Belépés: bejelentkező oldal (session), %d felhasználó" % len(USERS), flush=True)
    elif TRUST_HEADER:
        print("Belépés: a reverse proxy által küldött %s fejléc" % TRUST_HEADER, flush=True)
    else:
        print("FIGYELEM: nincs beállítva belépés (AUTH_USERS), bárki eléri az adatokat.", file=sys.stderr, flush=True)
    print("Megbízható proxy (X-Forwarded-For): %s" % (", ".join(sorted(TRUSTED_PROXIES)) or "nincs"), flush=True)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("Figyel: http://%s:%d" % (HOST, PORT), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
