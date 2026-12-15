# Étkezés- és tünetnapló

[English](README.md) · **Magyar** · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Polski](README.pl.md) · [Português](README.pt.md) · [中文](README.zh.md)

Önhosztolt webes napló gyerekek étkezéséről, tüneteiről és székletéről, orvosnak átadható összesítővel és riporttal. Felület: magyar, angol, német, spanyol, francia, lengyel, portugál, kínai.

> **Fontos:** a napló gyakorisági kimutatást ad, nem diagnózist, és nem helyettesíti az orvost. Ételt vagy ételcsoportot csak orvossal (allergológus, gasztroenterológus) egyeztetve hagyjatok el: a korai kihagyás elronthatja a vizsgálati eredményeket. Akut tüneteknél (légzési nehézség, arc- vagy nyelvduzzanat, ismétlődő hányás, aluszékonyság) azonnal hívjátok a 112-t.

Python szerver (csak standard könyvtár) + statikus felület, SQLite adatbázissal. Nincs külső függőség, a böngésző sem tölt be semmit más hostról.

## Felépítés

```
server.py                 HTTP szerver, API, belépés, megosztó linkek, SQLite
static/index.html         az oldal HTML váza
static/css/app.css        stílusok (világos/sötét téma, nyomtatás)
static/js/theme.js        témaválasztó (automatikus/világos/sötét, böngészőnként megjegyezve)
static/js/main.js         belépési pont: nézetváltás, vezérlők, frissítés
static/js/model.js        konstansok, állapot, tünet–étkezés kapcsolat, összesítő számítás
static/js/data.js         API-hívások, betöltés
static/js/log.js          Napló nézet
static/js/summary.js      Összesítő nézet
static/js/report.js       Riport (nyomtatható, megosztható)
static/js/share.js        megosztó link + QR
static/js/form.js         rögzítő/szerkesztő űrlap
static/js/util.js         DOM- és dátumsegédek
static/js/i18n.js         többnyelvűség: t(), tv(), applyDom()
static/js/lang/*.js       szótárak: hu (alap), en, de, es, fr, pl, pt, zh
static/js/vendor/qrcode.js  QR-kód generátor (Kazuhiko Arase, MIT)
tests/                    e2e tesztek: sh tests/run.sh
tools/build-deploy.sh     bemásolható frissítő script előállítása
tools/i18n_check.py       fordítás ellenőrzése (hiányzó kulcsok)
```

Az allergén-, tényező- és eredetlista két helyen van: `static/js/model.js` és `server.py`. Ha módosul, mindkettőben kell.


## Bejegyzéstípusok

- Étkezés: étel, termék/összetevők, mennyiség, elkészítés, eredet (házi / ipari konyha, étterem / kényelmi étel), allergének, egyéb kiváltó tényezők. A régi „bolti, kész” elkészítést a szerver induláskor (és importkor) „Kényelmi étel” eredetre írja át.
- Tünet: tünetcímkék, erősség, melyik étkezés után, tartam, teendő.
- Széklet: Bristol-skála (1–7). Csak a kóros állag (1–2, 5–7) számít tünetnek az összesítőben; a riportban külön rész mutatja az eloszlást.

## Napló nézet

Alapból csak a mai nap van kinyitva (ha ma még nincs bejegyzés, a legutóbbi nap); a többi napnak a fejléce és az összegzése (étkezés, tünet, széklet száma, szakaszok) látszik, kattintásra nyílik. A kézzel nyitott vagy csukott nap újrarajzoláskor is úgy marad, mentés után a bejegyzés napja kinyílik. A „Minden nap kinyitása” gomb állapotát a böngésző megjegyzi.

## Összesítő

A táblák „tünet követte / összes” formában mutatják az étkezéseket (pl. `4 / 6`), mellettük az összes étkezés átlagával. „Érdemes figyelni” címkét csak az kap, ami legalább 5 esetből, a 95%-os Wilson-féle alsó határral is az átlag fölött van; az 5-nél ritkább tételek halványan, alul látszanak. Ez feltevés, nem bizonyíték: sok tételt hasonlít össze, az összetevők együtt járnak, és az időablak a napszakot is méri.

Ha egy tünetet olyan étkezéshez kötöttek, amely a tünet után volt, az nem számít okként; az ilyen tünet az időablak szerint számít.

Kezelési szakasz napjai alapból kimaradnak a táblákból (kapcsoló az összesítőben és a riportban); a riport tünet-eseményei és teljes naplója ezeket is tartalmazza. A kártyák össze vannak csukva, a fejlécük egy soros összefoglalót mutat; a nyitott állapotot a böngésző megjegyzi.

## Szakaszok: elimináció, visszavezetés, kezelés

Az Összesítő fülön jelölhető, ha az orvos kérésére valamit elhagytok (elimináció), visszavezettek, vagy kezelés zajlik (pl. antibiotikum; a riport elkülöníti az ez alatti tüneteket): mit, mettől, meddig (üresen: folyamatban). A napló tetején látszik a futó szakasz és hányadik napja tart, a napok fejlécén is. Az összesítő és a riport minden szakaszra megmutatja a tünetes napokat a szakasz alatt és az előtte lévő, ugyanolyan hosszú időszakban; eliminációnál jelzi, ha a szakasz alatt mégis került olyan étel, amely a kerülendőt tartalmazza vagy nyomokban tartalmazza (allergénnév vagy az étel nevében szereplő szó alapján).

## Teljes mentés (export / import)

Az Összesítő alján: „Teljes mentés letöltése (JSON)” minden profilt, bejegyzést és szakaszt letölt egy fájlba (`GET /api/export`). „Visszatöltés fájlból” csak hozzáfűz: a meglévő azonosítójú adat kimarad, semmi nem íródik felül vagy törlődik, így ugyanaz a fájl többször is betölthető. Megosztó linkek nem kerülnek a mentésbe. Az import legfeljebb 20 MB; ha a reverse proxy kisebb kéréseket enged (nginx alapból 1 MB: `client_max_body_size`), azt is emelni kell.

## Több gyerek (profilok)

A fejlécben választható ki, melyik gyerek naplója látszik; új profil és átnevezés is ott van. Minden nézet (napló, összesítő, riport) és a megosztó link is csak a kiválasztott profil adatait mutatja. A kiválasztás eszközönként megmarad. Profilt csak akkor lehet törölni, ha nincs benne bejegyzés, és nem az utolsó.

A profilok előtti adatbázisnál a szerver első induláskor létrehozza az első profilt a régi becenévvel (vagy „Gyerek 1” névvel), és minden meglévő bejegyzést és megosztó linket hozzá rendel.

A korábbi verzió a Bristol-értéket a tünetbejegyzésben tárolta; a szerver első induláskor ezeket egyszer átalakítja külön széklet-bejegyzéssé (`meta.migr_stool`).

## Indítás (Docker)

Kész kép a GitHub Packages-ből (`ghcr.io/maallsipsec-maker/food-diary`, amd64 és arm64, minden kiadáskor frissül):

```
docker run -d --name naplo --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="anna:jelszo1,bela:jelszo2" ghcr.io/maallsipsec-maker/food-diary:latest
```

Vagy a `docker-compose.yml`-lel: `docker compose pull && docker compose up -d` (kész kép), illetve `docker compose up -d --build` (saját build a forrásból). Előtte írd át benne a jelszavakat. Az adatbázis a `naplo-data` kötetben van, frissítéskor (új kép) megmarad.

Reverse proxy mögött a proxy a konténer felől a Docker-hálózat átjárójaként látszik; ezt a címet add meg `TRUSTED_PROXIES`-ben (`docker network inspect`), különben a belépési korlát mindenkit egy IP-nek lát.

A Docker-képet a `.github/workflows/docker.yml` építi és teszi közzé, amikor a GitHubon új kiadás (Release, pl. `v1.2.0` tag) jelenik meg; kézzel is indítható az Actions fülön.

A konténer a `127.0.0.1:8080` címen figyel, a reverse proxy mutasson rá az aldomainről, például Caddy-vel:

```
naplo.pelda.hu {
    reverse_proxy 127.0.0.1:8080
}
```

HTTPS nélkül ne tedd ki: a belépés jelszava és a munkamenet-süti különben titkosítatlanul megy.

## Proxmox LXC, Docker nélkül

Debian/Ubuntu CT-ben (nesting nem kell), rootként, a kicsomagolt mappából:

```
sh install.sh
nano /etc/naplo.env        # jelszavak átírása
systemctl enable --now naplo
```

Frissítés új verzióra, a kicsomagolt mappából: `sh deploy.sh` (az adatbázist és a jelszavakat nem érinti).

Egyfájlos frissítés: `sh tools/build-deploy.sh` előállítja a `naplo-deploy.sh`-t, ami egyetlen fájlban tartalmazza a programot (mentéssel, ellenőrzőösszeggel, hiba esetén visszaállítással). Másold fel a CT-re fájlként (pl. `scp`-vel), és futtasd: `sh naplo-deploy.sh`. Kb. 170 KB, terminálba beillesztve lefagyhat a konzol. Minden GitHub-kiadáshoz csatolva is megtalálható.

A szolgáltatás a `naplo` felhasználóval fut, az adat a `/var/lib/naplo/naplo.db` fájlban van. A reverse proxy a CT címének 8080-as portjára mutasson, a portot tűzfalazd le a proxyra. A Proxmox CT-mentés (`vzdump`) az adatbázist is viszi.

## Android-alkalmazás (béta)

Az [`android/`](android/README.md) mappában offline-first Android kliens van: kapcsolat nélkül is lehet rögzíteni, a hálózat visszatérésekor magától szinkronizál (`POST /api/sync`). Az APK-t a GitHub Actions fordítja, és a kiadásokhoz csatolja.

## Belépés

- `AUTH_USERS="anna:jelszo,bela:jelszo"`: bejelentkező oldal (`/login`) és munkamenet-süti (HttpOnly, SameSite=Lax, https proxy mögött Secure), „maradjak bejelentkezve” 30 napig, különben 1 napig. A bejegyzések mellett a felhasználónév jelenik meg. A kilépés gomb menüjében: kilépés ezen az eszközön, vagy minden eszközről (a felhasználó összes munkamenete). Szkriptekhez (curl, Home Assistant stb.) a HTTP Basic is működik, böngészőből viszont nem: a böngésző a korábban megadott Basic adatokat magától minden kéréshez hozzáteszi, és kilépés után visszaléptetne. A jelszóban nem lehet vessző; a felhasználónévben kettőspont.
- A szolgáltatás naplójában (`journalctl -u naplo`) proxy mögött a valódi kliens IP áll, mellette zárójelben a proxy címe; induláskor kiírja a megbízható proxykat.
- Próbálkozás-korlát: 5 percen belül IP-nként 10, összesen 50 hibás belépés után 429. Az IP a kapcsolat címe; reverse proxy mögött a proxy címét add meg: `TRUSTED_PROXIES=192.168.1.10` (alap: `127.0.0.1,::1`), ekkor az `X-Forwarded-For` utolsó, a proxy által hozzáfűzött eleme számít. Az összesített korlát IP-cserélgetés ellen véd, támadás alatt a jogos belépést is 5 percre megállíthatja.
- Ha a proxy végzi a belépést (Authelia, Authentik stb.): `TRUST_PROXY_USER_HEADER=Remote-User`, és a szerverhez csak a proxyn át lehessen hozzáférni.
- Egyik sincs megadva: bárki beléphet, csak teszthez jó.

## Adat

Dockerben az SQLite fájl a `naplo-data` kötetben van (`/data/naplo.db`), LXC-ben a `/var/lib/naplo/naplo.db` fájlban. Mentés futás közben (Docker):

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/mentes.db');s.backup(d)"
```

Az orvosnak szánt riport az „Összesítő az orvosnak” fülről nyitható (`#riport`): tünet-események, allergén- és ételtáblázat, teljes napló napokra bontva. A „Nyomtatás / mentés PDF-be” gombbal A4-re nyomtatható vagy PDF-be menthető (telefonon a böngésző megosztás menüjéből). Az összesítő szövegként is másolható.

## Riport megosztása linkkel

A riport oldalon a „Megosztás linkkel” gombbal kitalálhatatlan, csak olvasható linket lehet készíteni (`/r/<token>`, 1, 7 vagy 30 napig érvényes). A link belépés nélkül megnyitható, a riport időszaka és ablaka állítható, szerkeszteni nem lehet. A teljes link csak létrehozáskor látszik (az adatbázisban csak a lenyomata van), a lista alatt bármelyik visszavonható. A riport a napló teljes tartalmát mutatja (a bejegyzők nevét nem), ezért csak az orvosnak add át, és a vizit után vond vissza.

Ha a reverse proxy végzi a belépést (Authelia stb.), a `/r/*` és az `/api/shared/*` útvonalat ki kell venni a védelem alól, különben az orvos is bejelentkezést kap. Az indexelést a szerver `X-Robots-Tag: noindex` fejléccel tiltja.

## Nyelvek

Magyar, angol, német, spanyol, francia, lengyel, portugál és kínai. Alapból a böngésző nyelvét választja (ha nincs hozzá szótár, magyar); a fejlécben és a
bejelentkező oldalon lévő választóval átállítható, böngészőnként megjegyzi. A szótárak a `static/js/lang/` mappában vannak.

Új nyelv:

1. `static/js/lang/hu.js` másolása pl. `it.js` néven, a szövegek fordítása. A kulcsok és a `{n}`-szerű paraméterek maradnak; az `_locale` a dátumformátumot adja (pl. `it-IT`).
2. Többes számnál az érték lehet objektum a nyelv szabályai szerinti alakokkal: `"log.count.meals": {"one": "{n} pasto", "other": "{n} pasti"}` (egy sorban).
3. A tárolt értékek (allergén, tünet, tényező, eredet, elkészítés, tartam) az adatbázisban magyarul maradnak, így a nyelvváltás a régi bejegyzéseket nem érinti. A megjelenített nevük `"v.alg.Tej": "Latte"` formában adható meg; a teljes lista: `python3 tools/i18n_check.py hu`.
4. `static/js/i18n.js`: `import it from './lang/it.js';`, majd a `DICTS` és a `LANGS` bővítése.
5. `python3 tools/i18n_check.py it` kiírja, mi hiányzik még. Hiányzó kulcsnál a magyar szöveg jelenik meg.

A szerver saját szövegei (lejárt megosztó link oldala, API-hibák) magyarok maradnak; a bejelentkező oldal a hibakód alapján fordít.

## Tesztek

`sh tests/run.sh` – minden teszt saját ideiglenes adatbázissal és porttal fut. Kell hozzá: `pip install playwright opencv-python` és `playwright install chromium`.

## Licenc

MIT, lásd [LICENSE](LICENSE). A beépített QR-kód könyvtár (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) szintén MIT licencű; a licencsor a fájl elején megmarad.
