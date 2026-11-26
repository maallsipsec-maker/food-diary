#!/bin/sh
# Előállítja a naplo-deploy.sh-t: egyetlen, bemásolható frissítő script, amibe a server.py és a static/ tömörítve bele van csomagolva.
# Használat a projekt gyökeréből: sh tools/build-deploy.sh   ->  naplo-deploy.sh
set -eu
cd "$(dirname "$0")/.."
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
python3 -m py_compile server.py && rm -rf __pycache__
tar czf "$TMP/p.tgz" --owner=0 --group=0 server.py static
SUM=$(sha256sum "$TMP/p.tgz" | cut -d' ' -f1)
{
  sed -n '/^#--HEAD--$/,/^#--TAIL--$/p' tools/deploy-template.sh | sed '1d;$d'
  base64 -w 76 "$TMP/p.tgz"
  sed -n '/^#--TAIL--$/,$p' tools/deploy-template.sh | sed '1d' | sed "s/@SUM@/$SUM/"
} > naplo-deploy.sh
sh -n naplo-deploy.sh
echo "naplo-deploy.sh kész ($(wc -c < naplo-deploy.sh) bájt)"
