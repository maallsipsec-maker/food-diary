#!/bin/sh
# Frissítés a CT-n, rootként, a kicsomagolt mappából: sh deploy.sh
# Csak a programot cseréli; az adatbázist (/var/lib/naplo) és az /etc/naplo.env-et nem érinti.
set -eu
cd "$(dirname "$0")"
python3 -m py_compile server.py
install -m 644 server.py /opt/naplo/server.py
rm -rf /opt/naplo/static /opt/naplo/index.html
cp -r static /opt/naplo/static
chmod -R a+rX /opt/naplo/static
rm -rf /opt/naplo/__pycache__
systemctl restart naplo
sleep 1
systemctl --no-pager --lines=3 status naplo || true
