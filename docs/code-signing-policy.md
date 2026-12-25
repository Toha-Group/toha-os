# Code signing policy

> **Status (2026-12-25):** TOHA OS installers are **not signed yet**. Windows SmartScreen and macOS Gatekeeper can warn about a downloaded installer file. Installing from this repository, by an AI agent or with `install.ps1` / `install.sh`, does not use an installer file.

## What the installer does

1. Clones this repository into the `TohaOS` folder of the current user, so the in-app **Update** button works.
2. Installs Git, Python and Node.js if they are missing, through winget or from git-scm.com, python.org and nodejs.org.
3. Installs the Python libraries listed in [`requirements.txt`](../requirements.txt).
4. Installs four AI command-line tools **from their own vendors**: Claude Code (Anthropic), Codex (OpenAI), Antigravity CLI (Google) and Grok Build (xAI). They are separate products with their own licenses and privacy policies.
5. Starts TOHA OS when you sign in to the computer.

Removing TOHA OS keeps the `TohaOS` folder with your notes until you delete it yourself.

## Team roles

Roles (committers and reviewers, approvers) will be named here before the first signed installer is published.

## Privacy policy

See [PRIVACY.md](../PRIVACY.md).
