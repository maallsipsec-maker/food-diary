# Sablon a tools/build-deploy.sh-hoz; önmagában nem futtatható.
#--HEAD--
#!/bin/sh
# Étkezés- és tünetnapló frissítése. Rootként a CT-ben: sh naplo-deploy.sh
# Induláskor a régi „bolti, kész” elkészítésű bejegyzéseknél az eredetet „Kényelmi étel”-re állítja.
# Az adatbázist (/var/lib/naplo) és az /etc/naplo.env tartalmát nem módosítja (az env jogosultságát 600-ra állítja); előtte mentést készít.
set -eu
OPT=${OPT:-/opt/naplo}
DATA=${DATA:-/var/lib/naplo}
STAMP=$(date +%Y%m%d-%H%M%S)
[ -d "$OPT" ] || { echo "Nincs $OPT, ez nem a napló CT-je?"; exit 1; }

ENVF=${ENVF:-/etc/naplo.env}
if [ -f "$ENVF" ]; then
  if grep -Eq '^[[:space:]]*AUTH_USERS=.+' "$ENVF" && grep -Eq '^[[:space:]]*TRUST_PROXY_USER_HEADER=.+' "$ENVF"; then
    echo "HIBA: $ENVF-ben az AUTH_USERS és a TRUST_PROXY_USER_HEADER is be van állítva; csak az egyik kell."
    echo "Javítsd (a nem használtat tedd megjegyzésbe #-tel), majd futtasd újra. Semmi nem változott."
    exit 1
  fi
  # jelszavak vannak benne: csak root olvashassa (a systemd rootként tölti be)
  if [ "$(stat -c %a "$ENVF")" != "600" ]; then chmod 600 "$ENVF"; chown root:root "$ENVF" 2>/dev/null || true; echo "    $ENVF jogosultsága: 600"; fi
fi

echo "1/5 Adatbázis mentése..."
if [ -f "$DATA/naplo.db" ]; then
  runuser -u naplo -- python3 -c "import sqlite3,sys;s=sqlite3.connect(sys.argv[1]);d=sqlite3.connect(sys.argv[2]);s.backup(d);d.close()" "$DATA/naplo.db" "$DATA/mentes-$STAMP.db"
  echo "    $DATA/mentes-$STAMP.db"
fi

echo "2/5 Régi program mentése: $OPT.regi-$STAMP"
cp -a "$OPT" "$OPT.regi-$STAMP"

echo "3/5 Új fájlok kicsomagolása..."
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
base64 -d > "$TMP/p.tgz" <<'CSOMAG'
#--TAIL--
CSOMAG
echo "@SUM@  $TMP/p.tgz" | sha256sum -c --quiet - || { echo "HIBA: a csomag sérült (hiányos bemásolás?). Semmi nem változott."; exit 1; }
tar xzf "$TMP/p.tgz" -C "$TMP"
python3 -m py_compile "$TMP/server.py"

echo "4/5 Telepítés..."
install -m 644 "$TMP/server.py" "$OPT/server.py"
rm -rf "$OPT/static" "$OPT/index.html" "$OPT/__pycache__"
cp -r "$TMP/static" "$OPT/static"
chmod -R a+rX "$OPT/static"

echo "5/5 Újraindítás..."
systemctl restart naplo || true   # a hibát az is-active ellenőrzés kezeli, ne álljon le a visszaállítás előtt
sleep 3
if systemctl is-active --quiet naplo; then
  echo "KÉSZ: a szolgáltatás fut. Böngészőben Ctrl+F5."
  echo "Ha minden rendben, a régi program törölhető: rm -rf $OPT.regi-$STAMP"
else
  echo "HIBA: nem indult el, visszaállítom a régi programot."
  rm -rf "$OPT"; mv "$OPT.regi-$STAMP" "$OPT"; systemctl restart naplo
  journalctl -u naplo -n 20 --no-pager
  exit 1
fi
