# Az Android-app szótárai (android/app/src/main/assets/i18n) naprakészek a webes szótárakhoz és az
# android/i18n-android.json-hoz képest, és minden nyelvben megvan minden Android-szöveg.
import os, subprocess, sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r = subprocess.run([sys.executable, PROJ + "/tools/android_i18n.py", "--check"], capture_output=True, text=True)
assert r.returncode == 0, r.stdout + r.stderr
print("ok: Android-szótárak naprakészek")
