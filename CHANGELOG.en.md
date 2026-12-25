# Changelog

*[Tiếng Việt](CHANGELOG.md) · **English***

Newest release first. You can also read it inside the app under **Settings → Updates**.

## [1.0.0] - 2026-12-25
### Added
- **The first TOHA OS release.** Name, documentation and installers carry the TOHA brand.
- **Install with one sentence.** Give the repo link to Claude Code or Codex and say "install TOHA OS for me".
- **Zalo works right after the QR scan.** The Zalo program and its extra tools (images, files, mentions, notes, reminders, polls, reading images, friends) ship inside the app, with nothing to download or install. They stay hidden until a Zalo account is connected.
- **Choose which Zalo groups are saved.** TOHA saves only the groups you tick, no other group and no private chat. Nothing ticked means nothing saved. An account with a bot on duty is the exception: the bot has to read every chat to answer.
- **Group Brain.** Turn on a Zalo or Telegram group and its messages are written into Obsidian, where the AI draws out tasks, decisions, knowledge and customers with links to the original messages. A group can only ask about its own notes. A message recalled on Zalo also loses its text in the archive.
- **Steps after installing.** The Group Brain page shows whether an AI, Zalo, a group and the backup are really working on this machine.
### Changed
- **Switching off Record conversations really stops.** That account's Zalo process is closed, and messages sent while it was off are not fetched later.
- **The Zalo sign-in QR code opens only on the machine running TOHA**, not on other machines of the same network.
- **TOHA OS does not count installs.** Your machine sends nothing on its own about how you use TOHA.
- **No more buy buttons and no request for a GitHub star.**
- **TOHA Store is out of the menu for now**, until it has a store of its own. A plugin or a pack still installs from a .zip file on the Plugins page.
### Fixed
- **The Auto card in Settings no longer shows bare codes** right after the page opens.
- **Voice input no longer turns common Vietnamese words that sound like the name into TOHA.** Calling the assistant by a name split in two still works.
