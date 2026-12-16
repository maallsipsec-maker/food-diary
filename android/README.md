# Android app (beta) – offline-first client

**Magyar lent.**

Android client by [@maallsipsec-maker](https://github.com/maallsipsec-maker).

A companion Android app for the Food & Symptom Diary server. It is not standalone: it pairs with your own server (HTTPS only) and keeps a local copy, so meals, symptoms, stool and phases can be logged without a connection. Pending changes are uploaded automatically when the network returns (`POST /api/sync`); statistics, the doctor's report and share links open in the server's web UI.

- **Build:** the `Android APK` GitHub Actions workflow builds a debug APK whenever `android/` changes (download it from the run's *Artifacts*), and attaches it to every published release. Locally: `gradle assembleDebug` in this folder (JDK 17, Android SDK 34).
- **Pairing:** server address (`https://…`) and a user from `AUTH_USERS`. Only the session cookie is stored, not the password; when it expires (30 days) the app asks you to log in again.
- **Conflicts:** the last change received by the server wins.
- **Rejected changes** (e.g. invalid data) are not discarded: the app shows them in red until you edit or delete the item.
- No cloud backup of app data (health data and session cookie are excluded from Android backups).
- UI in the same eight languages as the web (HU, EN, DE, ES, FR, PL, PT, ZH) and light / dark / system theme. Texts come from the web dictionaries plus `android/i18n-android.json`; after changing either, run `python3 tools/android_i18n.py`.

---

Az Android klienst [@maallsipsec-maker](https://github.com/maallsipsec-maker) készítette.

Kísérő Android-alkalmazás a naplószerverhez. Önmagában nem működik: a saját szerveredhez párosítod (csak HTTPS), és helyi másolatot tart, így kapcsolat nélkül is rögzíthető étkezés, tünet, széklet és szakasz. A függő változásokat a hálózat visszatérésekor magától feltölti (`POST /api/sync`); a statisztika, az orvosi riport és a megosztó link a szerver webes felületén nyílik.

- **Fordítás:** az `Android APK` GitHub Actions munkafolyamat elkészíti a debug APK-t, ha az `android/` mappa változik (a futás *Artifacts* részéből tölthető le), és minden közzétett kiadáshoz is csatolja. Helyben: `gradle assembleDebug` ebben a mappában (JDK 17, Android SDK 34).
- **Párosítás:** szervercím (`https://…`) és egy `AUTH_USERS`-beli felhasználó. Csak a munkamenet-sütit tárolja, a jelszót nem; lejáratkor (30 nap) újra belépést kér.
- **Ütközés:** a szerverre utoljára beérkezett változás marad meg.
- **Elutasított változás** (pl. hibás adat) nem vész el: pirosan jelzi, amíg a tételt nem szerkeszted vagy törlöd.
- Az app adatai nem kerülnek az Android felhőmentésébe (egészségügyi adat és munkamenet-süti).
- A felület ugyanazon a nyolc nyelven érhető el, mint a web, világos / sötét / rendszer témával. A szövegek a webes szótárakból és az `android/i18n-android.json`-ból jönnek; ha valamelyik változik: `python3 tools/android_i18n.py`.
