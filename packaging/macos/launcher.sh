#!/bin/bash
# ============================================================
# TOHA OS.app (the one inside TohaOS-macOS.zip, or a .dmg built on a Mac) - what a double-click runs.
#
# First run (no TOHA in ~/TohaOS yet): opens Terminal on bootstrap.sh, which checks the Mac,
# installs what is missing and starts TOHA. Terminal on purpose: the first install takes
# minutes and may ask for the Mac password once, so the person must SEE what happens.
# Every run after that: bin/toha-start.sh, which only opens the window when TOHA is already
# up and starts it first when it is not. It never restarts a running server.
#
# Unlike the in-repo "TOHA OS.app" (which must stay inside the repo folder), this bundle can
# live in /Applications: it finds TOHA through TOHA_HOME, default ~/TohaOS.
# ============================================================
TOHA_HOME="${TOHA_HOME:-$HOME/TohaOS}"
RES="$(cd "$(dirname "$0")/../Resources" && pwd)"

if [ -d "${TOHA_HOME}/.git" ] && [ -x "${TOHA_HOME}/.venv/bin/python" ] && [ -x "${TOHA_HOME}/bin/toha-start.sh" ]; then
  exec "${TOHA_HOME}/bin/toha-start.sh"
fi

# macOS asks once whether "TOHA OS" may control Terminal. If the person clicks Don't Allow
# (or the prompt never shows), osascript fails and nothing would happen at all: fall back to
# putting the command on the clipboard, opening Terminal, and saying "paste it".
# Not `open -a Terminal bootstrap.sh`: a script copied off the downloaded .dmg carries the
# quarantine flag, and Gatekeeper blocks it when it is opened through LaunchServices.
if ! osascript - "${RES}/bootstrap.sh" "${TOHA_HOME}" <<'AS' >/dev/null 2>&1
on run argv
  tell application "Terminal"
    activate
    do script "TOHA_HOME=" & quoted form of (item 2 of argv) & " bash " & quoted form of (item 1 of argv)
  end tell
end run
AS
then
  # %q escapes spaces and quotes in a form both bash and zsh (the Terminal default) accept.
  printf 'TOHA_HOME=%q bash %q\n' "${TOHA_HOME}" "${RES}/bootstrap.sh" | pbcopy
  open -a Terminal
  osascript -e 'display alert "TOHA OS" message "Terminal is open. Paste (Cmd+V) and press Enter to install TOHA OS.\n\nTerminal da mo. Dan (Cmd+V) roi bam Enter de cai TOHA OS."' >/dev/null 2>&1 || true
fi
