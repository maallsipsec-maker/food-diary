#!/bin/sh
# Debian/Ubuntu LXC-ben, rootként, a csomag mappájából: sh install.sh
set -eu
apt-get update -qq
apt-get install -y -qq python3
id naplo >/dev/null 2>&1 || useradd -r -s /usr/sbin/nologin -d /opt/naplo naplo
install -d /opt/naplo
install -m 644 server.py /opt/naplo/
rm -rf /opt/naplo/static /opt/naplo/index.html
cp -r static /opt/naplo/static
chmod -R a+rX /opt/naplo/static
[ -f /etc/naplo.env ] || install -m 600 naplo.env.example /etc/naplo.env
install -m 644 naplo.service /etc/systemd/system/naplo.service
systemctl daemon-reload
if grep -q CSERELD-LE /etc/naplo.env; then
  echo "Írd át a jelszavakat az /etc/naplo.env fájlban, majd: systemctl enable --now naplo"
  exit 0
fi
systemctl enable --now naplo
systemctl --no-pager --lines=5 status naplo || true
