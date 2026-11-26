#!/bin/sh
# Összes e2e teszt: sh tests/run.sh   (kell: python3, playwright + chromium; a QR-teszthez opencv-python)
set -u
cd "$(dirname "$0")"
fail=0
for t in test_*.py; do
  if python3 "$t" >/tmp/naplo-test.log 2>&1; then
    echo "OK    $t: $(tail -n1 /tmp/naplo-test.log)"
  else
    echo "HIBA  $t"; tail -n 15 /tmp/naplo-test.log; fail=1
  fi
done
exit $fail
