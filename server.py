#!/usr/bin/env python3
"""Étkezés- és tünetnapló: egyfájlos szerver, csak a Python standard könyvtárát használja.

Környezeti változók:
  AUTH_USERS               "anna:jelszo1,bela:jelszo2" (HTTP Basic). A jelszóban nem lehet vessző.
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
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
DB_PATH = os.environ.get("DB_PATH", str(HERE / "data" / "naplo.db"))
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
TRUST_HEADER = os.environ.get("TRUST_PROXY_USER_HEADER", "").strip()
MAX_BODY = 64 * 1024

USERS = {}
for pair in filter(None, (p.strip() for p in os.environ.get("AUTH_USERS", "").split(","))):
    name, _, pw = pair.partition(":")
    if name.strip() and pw:
        USERS[name.strip()] = pw

ALLERGENS = ("Glutén", "Rákfélék", "Tojás", "Hal", "Földimogyoró", "Szója", "Tej", "Diófélék",
             "Zeller", "Mustár", "Szezámmag", "Szulfit", "Csillagfürt", "Puhatestűek")
TRIGGERS = ("Hagyma / fokhagyma", "Magas hisztamin / hosszú főzés", "Zsíros / olajban sült",
            "Tejföl / laktóz", "Cukros / édes", "Fűszeres / csípős", "Savas / paradicsomos", "Koffein / kakaó")
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
ID_RE = re.compile(r"^[0-9a-f]{16}$")
TOKEN_RE = r"[A-Za-z0-9_-]{43}"

# Statikus fájlok: induláskor felvett fehérlista (/static/... -> fájl), így útvonal-trükközéssel nem érhető el más.
STATIC = HERE / "static"
CTYPES = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}
STATIC_FILES = {"/static/" + f.relative_to(STATIC).as_posix(): f
                for f in STATIC.rglob("*") if f.is_file() and f.suffix in CTYPES and f.name != "index.html"}
INDEX = STATIC / "index.html"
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
        migrate_stool(c)


def migrate_stool(c):
    """Egyszeri átalakítás: a tünetbejegyzésekben tárolt Bristol-érték külön "stool" (széklet) bejegyzés lesz.
    Csak székletet tartalmazó tünet -> átíródik székletté; tünet + széklet -> a tünet marad, mellé új széklet."""
    if c.execute("SELECT 1 FROM meta WHERE k='migr_stool'").fetchone():
        return
    n = 0
    for r in c.execute("SELECT id, at, by, created, data FROM entries").fetchall():
        d = json.loads(r["data"])
        b = d.get("bristol")
        if d.get("type") != "symptom" or b not in (1, 2, 3, 4, 5, 6, 7) or isinstance(b, bool):
            continue
        stool = {"type": "stool", "at": d["at"], "bristol": b, "notes": ""}
        if d.get("tags") or d.get("other"):
            d.pop("bristol", None)
            c.execute("UPDATE entries SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), r["id"]))
            c.execute("INSERT INTO entries(id, at, by, created, data) VALUES(?,?,?,?,?)",
                      (secrets.token_hex(8), r["at"], r["by"], r["created"], json.dumps(stool, ensure_ascii=False)))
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


class Handler(BaseHTTPRequestHandler):
    server_version = "naplo"

    # ---- segédek ----
    def send(self, code, body=b"", ctype="application/json; charset=utf-8", extra=None, api=True):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, code, obj):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def user(self):
        if USERS:
            h = self.headers.get("Authorization", "")
            if h.startswith("Basic "):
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

    def body(self):
        if "application/json" not in self.headers.get("Content-Type", "").lower():
            self.json(415, {"error": "json kell"})
            return None
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.json(411, {"error": "Content-Length kell"})
            return None
        if n < 0 or n > MAX_BODY:
            self.json(413, {"error": "túl nagy"})
            return None
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.json(400, {"error": "érvénytelen json"})
            return None

    # ---- útvonalak ----
    def route(self):
        path = urlparse(self.path).path
        if path == "/healthz" and self.command in ("GET", "HEAD"):
            return self.send(200, b"ok", "text/plain; charset=utf-8")
        # statikus JS/CSS: belépés nélkül is (a megosztó linkhez kell), adatot nem tartalmaz
        f = STATIC_FILES.get(path)
        if f and self.command in ("GET", "HEAD"):
            return self.send(200, f.read_bytes(), CTYPES[f.suffix])
        # nyilvános, tokenes, csak olvasható riport (belépés nélkül)
        m = re.fullmatch(r"/r/(%s)" % TOKEN_RE, path)
        if m and self.command in ("GET", "HEAD"):
            return self.send(200, INDEX.read_bytes(), "text/html; charset=utf-8",
                             extra={"X-Robots-Tag": "noindex, nofollow"})
        m = re.fullmatch(r"/api/shared/(%s)" % TOKEN_RE, path)
        if m and self.command == "GET":
            return self.shared(m.group(1))
        me = self.user()
        if me is None:
            return self.send(401, b'{"error":"belepes kell"}',
                             extra={"WWW-Authenticate": 'Basic realm="Naplo", charset="UTF-8"'})
        if path in ("/", "/index.html") and self.command in ("GET", "HEAD"):
            return self.send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
        if path == "/api/state" and self.command == "GET":
            return self.state(me)
        if path == "/api/entries" and self.command == "POST":
            return self.create(me)
        m = re.fullmatch(r"/api/entries/([0-9a-f]{16})", path)
        if m and self.command == "PUT":
            return self.update(m.group(1))
        if m and self.command == "DELETE":
            return self.delete(m.group(1))
        if path == "/api/child" and self.command == "PUT":
            return self.set_child()
        if path == "/api/shares" and self.command == "GET":
            return self.list_shares()
        if path == "/api/shares" and self.command == "POST":
            return self.create_share(me)
        m = re.fullmatch(r"/api/shares/([0-9a-f]{16})", path)
        if m and self.command == "DELETE":
            return self.delete_share(m.group(1))
        self.json(404, {"error": "nincs ilyen"})

    def state(self, me):
        with db() as c:
            rows = c.execute("SELECT id, by, created, data FROM entries ORDER BY at DESC, created DESC").fetchall()
            child = c.execute("SELECT v FROM meta WHERE k='child'").fetchone()
        entries = [{**json.loads(r["data"]), "id": r["id"], "by": r["by"], "createdAt": r["created"]} for r in rows]
        self.json(200, {"me": me, "child": child["v"] if child else "", "entries": entries})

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
            c.execute("INSERT INTO entries(id, at, by, created, data) VALUES(?,?,?,?,?)",
                      (eid, d["at"], me, int(time.time() * 1000), json.dumps(d, ensure_ascii=False)))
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
            n = c.execute("UPDATE entries SET at=?, data=? WHERE id=?",
                          (d["at"], json.dumps(d, ensure_ascii=False), eid)).rowcount
        self.json(200 if n else 404, {"id": eid} if n else {"error": "nincs ilyen"})

    def delete(self, eid):
        with db() as c:
            n = c.execute("DELETE FROM entries WHERE id=?", (eid,)).rowcount
        self.send(204 if n else 404, b"" if n else b'{"error":"nincs ilyen"}')

    def set_child(self):
        raw = self.body()
        if raw is None:
            return
        name = s(raw.get("name"), 40) if isinstance(raw, dict) else ""
        with db() as c:
            c.execute("INSERT INTO meta(k, v) VALUES('child', ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (name,))
        self.json(200, {"name": name})

    # ---- megosztó linkek ----
    def shared(self, token):
        th = hashlib.sha256(token.encode()).hexdigest()
        now = int(time.time() * 1000)
        with db() as c:
            c.execute("DELETE FROM shares WHERE exp < ?", (now,))
            sh = c.execute("SELECT exp FROM shares WHERE th=?", (th,)).fetchone()
            if not sh:
                return self.json(404, {"error": "a link lejárt vagy visszavonták"})
            rows = c.execute("SELECT id, data FROM entries ORDER BY at DESC, created DESC").fetchall()
            child = c.execute("SELECT v FROM meta WHERE k='child'").fetchone()
        entries = [{**json.loads(r["data"]), "id": r["id"]} for r in rows]
        self.send(200, json.dumps({"child": child["v"] if child else "", "entries": entries, "exp": sh["exp"]},
                                  ensure_ascii=False).encode("utf-8"), extra={"X-Robots-Tag": "noindex, nofollow"})

    def list_shares(self):
        now = int(time.time() * 1000)
        with db() as c:
            c.execute("DELETE FROM shares WHERE exp < ?", (now,))
            rows = c.execute("SELECT id, created, exp, by FROM shares ORDER BY created DESC").fetchall()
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
            c.execute("INSERT INTO shares(id, th, exp, created, by) VALUES(?,?,?,?,?)",
                      (sid, hashlib.sha256(token.encode()).hexdigest(), exp, now, me))
        self.json(201, {"id": sid, "token": token, "exp": exp})

    def delete_share(self, sid):
        with db() as c:
            n = c.execute("DELETE FROM shares WHERE id=?", (sid,)).rowcount
        self.send(204 if n else 404, b"" if n else b'{"error":"nincs ilyen"}')

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = route

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def main():
    init_db()
    if USERS:
        print("Belépés: HTTP Basic, %d felhasználó" % len(USERS), flush=True)
    elif TRUST_HEADER:
        print("Belépés: a reverse proxy által küldött %s fejléc" % TRUST_HEADER, flush=True)
    else:
        print("FIGYELEM: nincs beállítva belépés (AUTH_USERS), bárki eléri az adatokat.", file=sys.stderr, flush=True)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("Figyel: http://%s:%d" % (HOST, PORT), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
