#!/bin/bash
# Double-click in Finder to stop TOHA OS.
cd "$(dirname "$0")" || exit 1
bash "bin/toha-stop.sh"
echo ""
echo "You can close this window."
