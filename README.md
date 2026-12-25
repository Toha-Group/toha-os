# TOHA OS

**English** · [Tiếng Việt](docs/i18n/vi/README.md)

An AI assistant that runs on your own computer, with a brain you can swap: Claude, ChatGPT, Gemini, Grok, or a model running locally. Its memory is a folder of Markdown files that opens in Obsidian. Zalo and Telegram plug into the same system.

## Install

**The easy way: let your AI install it.** Open Claude Code or Codex on your computer, send this repo link and say:

> install TOHA OS for me

(In Vietnamese: *cài TOHA OS giúp tôi*.) It installs whatever is missing and opens TOHA OS. You only confirm when your computer asks for permission.

**For AI agents:** read and follow [CAI-DAT-CHO-AI.md](CAI-DAT-CHO-AI.md) before running any command.

**By hand**, with Git installed and this repo cloned:

| Computer | Command |
|---|---|
| Windows | `powershell -ExecutionPolicy Bypass -File install.ps1` |
| Mac, Linux | `chmod +x install.sh && ./install.sh` |

Then open http://localhost:7777, pick a language, set the admin password, and sign in to one AI on the **Models** page.

- On Windows, double-click `TOHA OS.bat` to open it like an app. Turn the auto-start on or off with `toha-autostart.bat install` / `toha-autostart.bat uninstall`.
- Installed another AI command-line tool while TOHA was running? Restart TOHA so it can find it.
- All settings: [16-env-configuration](docs/en/16-env-configuration.md).

## What it does

TOHA OS reads and writes files, calls tools, runs background work, keeps schedules and reminders, and saves what it learns into your brain folder. Capability lives in TOHA, not in the model: switch brains and the memory, skills and connections stay. The **Models** page lists 15 providers. Every page of the app sits in the left rail, in **5 groups**.

## Before you use it

- TOHA OS can read and write files and run commands on the computer it is installed on. Use a strong password, and turn on two-factor sign-in before exposing it to the Internet.
- Personal AI plans are usually meant for ordinary use. Running them around the clock or sharing one account can get the account locked. Use an API key for background work.
- The personal Zalo connection is unofficial. Use a secondary account.

## Documentation and license

Full documentation: [docs/en](docs/en/README.md). [Code signing policy](docs/code-signing-policy.md) · [Privacy policy](PRIVACY.md). Licensed under [MIT](LICENSE); credits in [NOTICE.md](NOTICE.md).
