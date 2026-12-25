#!/bin/bash
# ============================================================
# TOHA OS - one-line install for macOS, no "cannot be opened" block
#
#   curl -fsSL https://raw.githubusercontent.com/Toha-Group/toha-os/on-dinh/packaging/macos/get-toha.sh | bash
#
# Downloads the same TohaOS-macOS.zip the website links to, copies TOHA OS.app into
# Applications, then runs its first-time install right here in this Terminal window.
# A .zip since 0.686.2: it is built on any machine (packaging/macos/build-zip.sh), where a .dmg
# needed a Mac.
# Why no Gatekeeper prompt: macOS only checks files a browser saved (they carry a quarantine
# flag), and the app is not signed with an Apple Developer ID yet. A file curl downloads
# carries no such flag.
# ============================================================
set -euo pipefail

URL="${TOHA_MACOS_ZIP_URL:-https://github.com/Toha-Group/toha-os/releases/download/desktop/TohaOS-macOS.zip}"
[ "$(uname -s)" = "Darwin" ] || { echo "This installer is for macOS. On Linux run ./install.sh from the repo."; exit 1; }

TMP="$(mktemp -d)"
cleanup() { rm -rf "${TMP}"; }
trap cleanup EXIT

echo ""
echo "  TOHA OS: dang tai bo cai... (downloading)"
curl -fL --progress-bar -o "${TMP}/TohaOS-macOS.zip" "${URL}"
# ditto keeps each file's permissions, so the app's launcher stays executable.
ditto -x -k "${TMP}/TohaOS-macOS.zip" "${TMP}/app"
[ -d "${TMP}/app/TOHA OS.app" ] || { echo "The download has no TOHA OS.app"; exit 1; }

# /Applications when it is writable (an admin account), else ~/Applications.
DEST="/Applications"
[ -w "${DEST}" ] || { DEST="${HOME}/Applications"; mkdir -p "${DEST}"; }
# Replace only the app bundle; the brain lives in ~/TohaOS and is never touched here.
rm -rf "${DEST}/TOHA OS.app"
cp -R "${TMP}/app/TOHA OS.app" "${DEST}/"
xattr -dr com.apple.quarantine "${DEST}/TOHA OS.app" 2>/dev/null || true
echo "  Da chep TOHA OS vao ${DEST} (copied to ${DEST})"

APP="${DEST}/TOHA OS.app"
if [ -d "${HOME}/TohaOS/.git" ] && [ -x "${HOME}/TohaOS/.venv/bin/python" ]; then
  echo "  TOHA da cai san, dang mo... (already installed, opening)"
  open "${APP}"
  exit 0
fi
# First install in THIS window. stdin is the curl pipe, so give the installer the keyboard
# back: install.sh asks for the TOHA admin account and may ask for the Mac password.
bash "${APP}/Contents/Resources/bootstrap.sh" < /dev/tty
