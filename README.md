# Food & Symptom Diary

**English** · [Magyar](README.hu.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Polski](README.pl.md) · [Português](README.pt.md) · [中文](README.zh.md)

A small self-hosted web app for families to log a child's meals, symptoms and stool, and to hand a clear summary to the doctor. UI in English, Hungarian, German, Spanish, French, Polish, Portuguese and Chinese.

- Meals with ingredients, the 14 EU allergens, digestive triggers (FODMAP, histamine, fat…) and food origin
- Symptoms with severity, duration and the meal they followed; stool on the Bristol scale
- Frequency tables against the overall baseline, with a statistical "worth watching" flag
- Elimination / reintroduction / treatment phases, compared with the period before
- Printable report (A4 / PDF) and an expiring, read-only share link with QR code for the doctor
- Several child profiles, login with sessions, light/dark theme, full JSON backup

Python standard library + SQLite: no external dependencies, and the browser loads nothing from other hosts.

> **Important:** the diary produces frequency statistics, not a diagnosis, and does not replace a doctor. Only eliminate foods after consulting an allergist or gastroenterologist: premature exclusion can invalidate test results. For acute symptoms (difficulty breathing, swelling of the face or tongue, repeated vomiting, unusual drowsiness) call your emergency number (112 in the EU) immediately.

## Quick start (Docker)

Ready-made image on GitHub Packages (`ghcr.io/maallsipsec-maker/food-diary`, amd64 and arm64, rebuilt on every release):

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="anna:password1,ben:password2" ghcr.io/maallsipsec-maker/food-diary:latest
```

Or with the included `docker-compose.yml`: `docker compose pull && docker compose up -d` (ready image) or `docker compose up -d --build` (build from source). Change the passwords in it first. The database lives in the `naplo-data` volume and survives image updates.

The container listens on `127.0.0.1:8080`; put a reverse proxy with HTTPS in front of it, e.g. Caddy:

```
diary.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Do not expose it without HTTPS: the password and session cookie would travel unencrypted.

Behind a reverse proxy, the proxy appears to the container as the Docker network gateway. Put that address into `TRUSTED_PROXIES` (see `docker network inspect`), otherwise the login rate limit treats every client as one IP.

The image is built and published by `.github/workflows/docker.yml` whenever a new GitHub release (e.g. tag `v1.2.0`) is published; it can also be started manually from the Actions tab.

## Proxmox LXC (without Docker)

In a Debian/Ubuntu container (no nesting needed), as root, from the unpacked folder:

```
sh install.sh
nano /etc/naplo.env        # set the passwords
systemctl enable --now naplo
```

Update to a new version from the unpacked folder: `sh deploy.sh` (database and passwords are kept).

Single-file update: `sh tools/build-deploy.sh` creates `naplo-deploy.sh`, a single file containing the whole program (with backup, checksum and automatic rollback). Copy it to the container and run `sh naplo-deploy.sh`. It is ~170 KB: transfer it as a file, pasting it into a terminal may freeze the console. Each GitHub release also has it attached.

The service runs as user `naplo`, data is in `/var/lib/naplo/naplo.db`. Point the reverse proxy to port 8080 of the container and firewall the port to the proxy only. Proxmox container backups (`vzdump`) include the database.

## Android app (beta)

An offline-first Android client lives in [`android/`](android/README.md): log entries without a connection, they sync automatically (`POST /api/sync`) when the network returns. The APK is built by GitHub Actions and attached to releases.

## Configuration

Environment variables (`/etc/naplo.env` in LXC, `environment:` in Docker):

| Variable | Meaning |
|---|---|
| `AUTH_USERS` | `anna:password1,ben:password2` – login page with session cookie. No comma in passwords, no colon in usernames. |
| `TRUSTED_PROXIES` | IP addresses of the reverse proxy (default `127.0.0.1,::1`). Only from these is the last `X-Forwarded-For` element trusted for logging and rate limiting. |
| `TRUST_PROXY_USER_HEADER` | e.g. `Remote-User`: the reverse proxy (Authelia, Authentik…) does the login and passes the username in this header. The server must then be reachable only through the proxy. |
| `DB_PATH` | SQLite file (default `./data/naplo.db`; Docker: `/data/naplo.db`) |
| `HOST`, `PORT` | default `0.0.0.0`, `8080` |

With no authentication variable set, anyone can access the diary – for testing only.

## Login

- Login page at `/login`, session cookie (HttpOnly, SameSite=Lax, Secure behind an HTTPS proxy). "Keep me logged in" lasts 30 days, otherwise 1 day. Entries show who recorded them. The logout menu offers logging out on this device or on all devices.
- HTTP Basic auth works for scripts (curl, Home Assistant…), but not from browsers: a browser would silently resend cached Basic credentials after logout.
- Rate limit: within 5 minutes, 10 failed logins per IP and 50 in total lead to HTTP 429. The global limit protects against IP rotation, but during an attack it can also block legitimate logins for 5 minutes.
- Behind a proxy the service log (`journalctl -u naplo`) shows the real client IP with the proxy address in brackets; on startup it prints the trusted proxies.
- If the proxy does the login, exclude `/r/*` and `/api/shared/*` from protection, otherwise the doctor's share link also asks for a login.

## Using it

**Entry types**
- Meal: food, product/ingredients, amount, preparation, origin (homemade / canteen, restaurant / convenience food), allergens ("contains" and "may contain traces"), other triggers.
- Symptom: symptom tags, severity, which meal it followed, duration, action taken.
- Stool: Bristol scale 1–7. Only abnormal consistency (1–2, 5–7) counts as a symptom in the summary; the report shows the distribution separately.

**Diary view.** Only today is expanded by default (or the latest day if today has no entries); other days show a one-line summary and open on click. The "Expand all days" choice is remembered by the browser.

**Summary.** Tables show "followed by symptom / total" (e.g. `4 / 6`) next to the average over all meals. "Worth watching" is shown only for items with at least 5 occurrences whose 95 % Wilson lower bound is still above the average; rarer items are faded. These are hypotheses, not proof: many items are compared, ingredients occur together, and the time window also measures time of day. A symptom linked to a meal that came after it is not attributed to that meal; it counts by the time window instead. Days in a treatment phase are excluded from the tables by default (toggle in the summary and the report).

**Phases.** On the summary tab you can record elimination, reintroduction or treatment (e.g. antibiotics): what, from when, until when (empty: ongoing). The diary shows the running phase and its day count. The summary and the report compare symptom days during each phase with an equally long period before it; for eliminations they warn if a food containing (or with traces of) the excluded item was eaten anyway.

**Profiles.** Choose the child in the header; every view and share link shows only that profile. A profile can be deleted only if it is empty and not the last one.

**Report and sharing.** The "Summary for doctor" tab opens the report: symptom events, allergen and food tables, phases, stool distribution and the full diary by day. "Print / Save as PDF" prints on A4. "Share via link" creates an unguessable, read-only link (`/r/<token>`, valid 1, 7 or 30 days) that opens without login; only a hash is stored, and any link can be revoked. The report shows the whole diary (not the names of who logged entries) – give it only to the doctor and revoke it after the visit. Shared pages send `X-Robots-Tag: noindex`.

**Backup.** At the bottom of the summary: "Download full backup (JSON)" exports all profiles, entries and phases (`GET /api/export`). "Restore from file" only adds missing records – nothing is overwritten or deleted, so the same file can be imported repeatedly. Share links are not included. Maximum import size is 20 MB; raise your proxy's limit if needed (nginx default 1 MB: `client_max_body_size`).

Backup of the live database in Docker:

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## Languages

English, Hungarian, German, Spanish, French, Polish, Portuguese and Chinese. The UI follows the browser language (Hungarian if there is no dictionary for it) and can be switched in the header, on the login page and in the report; the choice is remembered per browser.

Stored values (allergens, symptoms, triggers, origin, preparation, duration) stay in Hungarian in the database, so switching language never affects existing entries; only their display is translated.

Adding a language:

1. Copy `static/js/lang/hu.js` to e.g. `it.js` and translate the texts. Keep the keys and `{n}`-style parameters; `_locale` sets the date format (e.g. `it-IT`).
2. Plurals can be given as an object on one line: `"log.count.meals": {"one": "{n} pasto", "other": "{n} pasti"}`.
3. Stored values are translated with keys like `"v.alg.Tej": "Latte"`; `python3 tools/i18n_check.py hu` prints the full list.
4. In `static/js/i18n.js`: `import it from './lang/it.js';` and add it to `DICTS` and `LANGS`.
5. `python3 tools/i18n_check.py it` lists what is still missing. Missing keys fall back to Hungarian.

Server-generated texts (expired share link page, API errors) are in Hungarian; the login page translates errors by status code.

## Project layout

```
server.py                 HTTP server, API, login, share links, SQLite
static/index.html         page skeleton
static/login.html         login page
static/css/app.css        styles (light/dark theme, print)
static/js/main.js         entry point: views, controls, refresh
static/js/model.js        constants, state, symptom–meal linking, summary statistics
static/js/data.js         API calls, loading
static/js/log.js          diary view
static/js/summary.js      summary view
static/js/report.js       report (printable, shareable)
static/js/phases.js       elimination / reintroduction / treatment phases
static/js/share.js        share link + QR
static/js/form.js         entry form
static/js/profile.js      child profiles
static/js/backup.js       export / import
static/js/theme.js        theme switcher
static/js/i18n.js         translations: t(), tv(), applyDom()
static/js/lang/*.js       dictionaries: hu (base), en, de, es, fr, pl, pt, zh
static/js/util.js         DOM and date helpers
static/js/vendor/qrcode.js  QR code generator (Kazuhiko Arase, MIT)
tests/                    end-to-end tests: sh tests/run.sh
tools/build-deploy.sh     builds the single-file updater naplo-deploy.sh
tools/i18n_check.py       translation check (missing keys)
tools/android_i18n.py     Android app dictionaries from the web ones
```

The allergen, trigger and origin lists exist in two places: `static/js/model.js` and `server.py`. Change both together.

## Tests

`sh tests/run.sh` – every test runs with its own temporary database and port. Requires `pip install playwright opencv-python` and `playwright install chromium`.

## License

MIT, see [LICENSE](LICENSE). The bundled QR code library (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) is also MIT licensed; its license header is kept in the file.
