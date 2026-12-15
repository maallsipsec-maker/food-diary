# Dziennik żywieniowy i objawów

[English](README.md) · [Magyar](README.hu.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · **Polski** · [Português](README.pt.md) · [中文](README.zh.md)

Niewielka aplikacja internetowa do samodzielnego hostowania, w której rodzina zapisuje posiłki, objawy i wypróżnienia dziecka, a lekarz dostaje czytelne podsumowanie. Interfejs po polsku, angielsku, węgiersku, niemiecku, hiszpańsku, francusku, portugalsku i chińsku.

- Posiłki ze składnikami, 14 alergenami UE, czynnikami wyzwalającymi dolegliwości trawienne (FODMAP, histamina, tłuszcz…) i pochodzeniem jedzenia
- Objawy z nasileniem, czasem trwania i posiłkiem, po którym wystąpiły; stolec według skali bristolskiej
- Tabele częstości w porównaniu ze średnią ogólną, ze statystycznym oznaczeniem „warto obserwować”
- Etapy eliminacji / ponownego wprowadzenia / leczenia, porównywane z okresem poprzedzającym
- Raport do druku (A4 / PDF) oraz wygasający link tylko do odczytu z kodem QR dla lekarza
- Kilka profili dzieci, logowanie z sesjami, jasny/ciemny motyw, pełna kopia zapasowa w JSON

Biblioteka standardowa Pythona + SQLite: bez zależności zewnętrznych, a przeglądarka nie pobiera niczego z innych serwerów.

> **Ważne:** dziennik pokazuje statystykę częstości, a nie diagnozę, i nie zastępuje lekarza. Pokarmy wykluczajcie wyłącznie po konsultacji z alergologiem lub gastroenterologiem: zbyt wczesna eliminacja może zafałszować wyniki badań. Przy ostrych objawach (trudności w oddychaniu, obrzęk twarzy lub języka, powtarzające się wymioty, nietypowa senność) natychmiast dzwońcie pod 112.

## Szybki start (Docker)

Gotowy obraz w GitHub Packages (`ghcr.io/maallsipsec-maker/food-diary`, amd64 i arm64, budowany przy każdym wydaniu):

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="anna:haslo1,piotr:haslo2" ghcr.io/maallsipsec-maker/food-diary:latest
```

Albo z dołączonym `docker-compose.yml`: `docker compose pull && docker compose up -d` (gotowy obraz) lub `docker compose up -d --build` (budowanie ze źródeł). Najpierw zmień w nim hasła. Baza danych jest w wolumenie `naplo-data` i przetrwa aktualizacje obrazu.

Kontener nasłuchuje na `127.0.0.1:8080`; przed nim powinien stać reverse proxy z HTTPS, np. Caddy:

```
dziennik.example.pl {
    reverse_proxy 127.0.0.1:8080
}
```

Nie udostępniaj go bez HTTPS: hasło i ciasteczko sesji byłyby przesyłane bez szyfrowania.

Za reverse proxy kontener widzi proxy jako bramę sieci Dockera. Wpisz ten adres w `TRUSTED_PROXIES` (zob. `docker network inspect`), inaczej limit prób logowania traktuje wszystkich klientów jako jeden adres IP.

Obraz buduje i publikuje `.github/workflows/docker.yml` przy każdym nowym wydaniu na GitHubie (np. tag `v1.2.0`); można go też uruchomić ręcznie w zakładce Actions.

## Proxmox LXC (bez Dockera)

W kontenerze Debian/Ubuntu (nesting niepotrzebny), jako root, w rozpakowanym katalogu:

```
sh install.sh
nano /etc/naplo.env        # ustaw hasła
systemctl enable --now naplo
```

Aktualizacja do nowej wersji z rozpakowanego katalogu: `sh deploy.sh` (baza danych i hasła pozostają bez zmian).

Aktualizacja jednym plikiem: `sh tools/build-deploy.sh` tworzy `naplo-deploy.sh`, pojedynczy plik zawierający cały program (z kopią zapasową, sumą kontrolną i automatycznym przywróceniem). Skopiuj go do kontenera i uruchom `sh naplo-deploy.sh`. Ma ok. 170 KB: przenieś go jako plik, wklejenie do terminala może zawiesić konsolę. Jest też dołączony do każdego wydania na GitHubie.

Usługa działa jako użytkownik `naplo`, dane są w `/var/lib/naplo/naplo.db`. Skieruj reverse proxy na port 8080 kontenera i ogranicz ten port zaporą tylko do proxy. Kopie zapasowe kontenerów Proxmox (`vzdump`) obejmują bazę danych.

## Konfiguracja

Zmienne środowiskowe (`/etc/naplo.env` w LXC, `environment:` w Dockerze):

| Zmienna | Znaczenie |
|---|---|
| `AUTH_USERS` | `anna:haslo1,piotr:haslo2` – strona logowania z ciasteczkiem sesji. Bez przecinka w haśle i dwukropka w nazwie użytkownika. |
| `TRUSTED_PROXIES` | Adresy IP reverse proxy (domyślnie `127.0.0.1,::1`). Tylko od nich ostatni element `X-Forwarded-For` jest uwzględniany w logach i limicie prób. |
| `TRUST_PROXY_USER_HEADER` | np. `Remote-User`: logowaniem zajmuje się reverse proxy (Authelia, Authentik…) i przekazuje nazwę użytkownika w tym nagłówku. Serwer musi być wtedy dostępny wyłącznie przez proxy. |
| `DB_PATH` | Plik SQLite (domyślnie `./data/naplo.db`; Docker: `/data/naplo.db`) |
| `HOST`, `PORT` | domyślnie `0.0.0.0`, `8080` |

Bez żadnej zmiennej uwierzytelniania każdy ma dostęp do dziennika – tylko do testów.

## Logowanie

- Strona logowania pod `/login`, ciasteczko sesji (HttpOnly, SameSite=Lax, Secure za proxy HTTPS). „Zapamiętaj mnie” działa 30 dni, w przeciwnym razie 1 dzień. Przy wpisach widać, kto je dodał. Menu wylogowania pozwala wylogować się na tym urządzeniu lub na wszystkich.
- Uwierzytelnianie HTTP Basic działa dla skryptów (curl, Home Assistant…), ale nie w przeglądarce: ta po wylogowaniu po cichu wysłałaby zapamiętane dane Basic ponownie.
- Limit prób: w ciągu 5 minut 10 nieudanych logowań z jednego IP i 50 łącznie skutkuje odpowiedzią HTTP 429. Limit łączny chroni przed zmianą adresów IP, ale podczas ataku może też na 5 minut zablokować prawidłowe logowania.
- Za proxy log usługi (`journalctl -u naplo`) pokazuje prawdziwy adres IP klienta, a w nawiasie adres proxy; przy starcie wypisuje zaufane proxy.
- Jeśli logowaniem zajmuje się proxy, wyłącz z ochrony `/r/*` i `/api/shared/*`, inaczej link lekarza też będzie wymagał logowania.

## Obsługa

**Rodzaje wpisów**
- Posiłek: jedzenie, produkt/składniki, ilość, przygotowanie, pochodzenie (domowe / stołówka, restauracja / danie gotowe), alergeny („zawiera” i „może zawierać śladowe ilości”), inne czynniki wyzwalające.
- Objaw: etykiety objawów, nasilenie, po którym posiłku, czas trwania, podjęte działanie.
- Stolec: skala bristolska 1–7. Tylko nieprawidłowa konsystencja (1–2, 5–7) liczy się w podsumowaniu jako objaw; raport pokazuje rozkład osobno.

**Widok dziennika.** Domyślnie rozwinięty jest tylko dzisiejszy dzień (lub ostatni, jeśli dziś nic nie zapisano); pozostałe dni pokazują podsumowanie i rozwijają się po kliknięciu. Przeglądarka zapamiętuje wybór „Rozwiń wszystkie dni”.

**Podsumowanie.** Tabele pokazują „wystąpił objaw / razem” (np. `4 / 6`) obok średniej ze wszystkich posiłków. „Warto obserwować” pojawia się tylko przy pozycjach z co najmniej 5 przypadkami, których dolna granica Wilsona (95%) nadal przekracza średnią; rzadsze pozycje są wyszarzone. To hipotezy, nie dowody: porównuje się wiele pozycji, składniki występują razem, a okno czasowe odzwierciedla też porę dnia. Objaw powiązany z posiłkiem zjedzonym po nim nie jest temu posiłkowi przypisywany, tylko liczony według okna czasowego. Dni z etapu leczenia są domyślnie pomijane w tabelach (przełącznik w podsumowaniu i raporcie).

**Etapy.** W zakładce podsumowania można zapisać eliminację, ponowne wprowadzenie albo leczenie (np. antybiotyk): co, od kiedy, do kiedy (puste: w trakcie). Dziennik pokazuje trwający etap i jego dzień. Podsumowanie i raport porównują dni z objawami w każdym etapie z równie długim okresem przed nim; przy eliminacji ostrzegają, jeśli mimo to podano jedzenie zawierające wykluczony składnik (lub jego śladowe ilości).

**Profile.** Dziecko wybiera się w nagłówku; każdy widok i link udostępniania pokazuje tylko ten profil. Profil można usunąć tylko wtedy, gdy jest pusty i nie jest ostatni.

**Raport i udostępnianie.** Zakładka „Podsumowanie dla lekarza” otwiera raport: zdarzenia objawowe, tabele alergenów i posiłków, etapy, rozkład stolca i pełny dziennik według dni. „Drukuj / Zapisz jako PDF” drukuje na A4. „Udostępnij linkiem” tworzy niemożliwy do odgadnięcia link tylko do odczytu (`/r/<token>`, ważny 1, 7 lub 30 dni), który otwiera się bez logowania; zapisywany jest tylko skrót, a każdy link można unieważnić. Raport pokazuje cały dziennik (bez nazw osób, które dodały wpisy) – przekaż go tylko lekarzowi i unieważnij po wizycie. Udostępnione strony wysyłają `X-Robots-Tag: noindex`.

**Kopia zapasowa.** Na dole podsumowania: „Pobierz pełną kopię zapasową (JSON)” eksportuje wszystkie profile, wpisy i etapy (`GET /api/export`). „Przywróć z pliku” dodaje tylko brakujące dane – nic nie jest nadpisywane ani usuwane, więc ten sam plik można importować wielokrotnie. Linki udostępniania nie są uwzględniane. Maksymalny rozmiar importu to 20 MB; w razie potrzeby zwiększ limit proxy (nginx domyślnie 1 MB: `client_max_body_size`).

Kopia działającej bazy w Dockerze:

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## Języki

Polski, angielski, węgierski, niemiecki, hiszpański, francuski, portugalski i chiński. Interfejs dopasowuje się do języka przeglądarki (węgierski, jeśli nie ma dla niego słownika); można go zmienić w nagłówku, na stronie logowania i w raporcie, a wybór jest zapamiętywany w przeglądarce.

Zapisane wartości (alergeny, objawy, czynniki, pochodzenie, przygotowanie, czas trwania) pozostają w bazie po węgiersku, więc zmiana języka nigdy nie wpływa na istniejące wpisy; tłumaczone jest tylko ich wyświetlanie.

Jak dodać nowy język: zob. sekcję [Languages w angielskim README](README.md#languages).

Teksty generowane przez serwer (strona wygasłego linku, błędy API) są po węgiersku; strona logowania tłumaczy błędy na podstawie kodu odpowiedzi.

## Struktura projektu

Zob. [angielskie README](README.md#project-layout).

Listy alergenów, czynników i pochodzenia znajdują się w dwóch miejscach: `static/js/model.js` i `server.py`. Zawsze zmieniaj je razem.

## Testy

`sh tests/run.sh` – każdy test działa na własnej tymczasowej bazie i własnym porcie. Wymaga `pip install playwright opencv-python` oraz `playwright install chromium`.

## Licencja

MIT, zob. [LICENSE](LICENSE). Dołączona biblioteka kodów QR (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) również jest na licencji MIT; jej nagłówek licencyjny pozostaje w pliku.
