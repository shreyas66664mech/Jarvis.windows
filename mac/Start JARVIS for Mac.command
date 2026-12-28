#!/bin/bash
# J.A.R.V.I.S. for Mac 1.12: starts the helper and opens the JARVIS page in Chrome.
cd "$(dirname "$0")" || exit 1
SITE="https://shreyas66664mech.github.io/Jarvis.windows/"
if ! xcode-select -p >/dev/null 2>&1 && ! [ -x /opt/homebrew/bin/python3 ] && ! [ -x /usr/local/bin/python3 ]; then
  echo "JARVIS needs Apple's free Command Line Tools."
  echo "A window opens now: press Install, wait until it is finished, then start this file again."
  xcode-select --install
  exit 0
fi
PY="$(command -v python3)"
[ -x /usr/local/bin/python3 ] && PY=/usr/local/bin/python3
[ -x /opt/homebrew/bin/python3 ] && PY=/opt/homebrew/bin/python3
if ! open -a "Google Chrome" "$SITE" 2>/dev/null; then
  echo "Google Chrome is not installed. Get it from google.com/chrome, because Safari blocks Mac control."
  open "$SITE"
fi
exec "$PY" jarvis_mac.py
