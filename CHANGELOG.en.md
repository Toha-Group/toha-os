# Changelog

*[Tiếng Việt](CHANGELOG.md) · **English***

Newest release first. You can also read it inside the app under **Settings → Updates**.

## [1.0.4] - 2026-12-28
### Added
- **Real Zalo stickers.** On personal Zalo, the bot sends a sticker when a customer asks, or when the mood is cheerful, such as a hello, a thank-you or congratulations. At most one sticker per chat every 3 minutes. To get none, write "never send stickers" in the Agent's instructions. You can also ask TOHA, for example "send a congratulations sticker to the Sales group".
- **A bell when a customer waits too long (off by default).** On the statistics page of the Inbox, pick how long, from 5 minutes to 2 hours. When nobody has answered by then, the TOHA bell names the customer. TOHA sends nothing to the customer.
- **Listening to voice messages in a group (off by default).** Tick it per personal Zalo group and TOHA writes voice messages down as text. They go to the listening service you use, which may charge you; the offline listener works on this machine.
- **Times when group messages may be missing.** When the machine was off or offline, the top of the Group Brain page shows from when to when, and which groups may miss messages.
- **Obsidian vaults on this machine are found for you.** Open the brain picker to see the ones not connected yet under "Found on this machine".
### Fixed
- **The brain graph is easier to read** when you move the mouse over a point.
- **The panel where you talk with the Agent no longer says a tool is missing** for sending stickers or messages. The Agent gives you a job card to run.

## [1.0.3] - 2026-12-27
### Added
- **Connect an Obsidian vault you already have.** Open the brain picker, press the button to connect an existing Obsidian vault, then tick each folder the customer bot may read. It does not read a folder you did not tick.
- **Group profile and your instructions.** TOHA writes down what a group is for, who does what and what is unclear. You can type instructions for each group, and they always beat what TOHA wrote by itself.
- **The bot asks the owner when it is stuck (off by default).** It waits for you to approve the answer before sending it.
- **Reading files sent to a group (off by default).** Tick it per personal Zalo group to let the AI read PDF, Word, Excel and CSV files. A file that speaks of passwords, codes or keys is skipped. A file that could not be read is named under "Open questions" of the group.
- **Reminders for tasks that are nearly due.** A task with a deadline is mentioned the day before, on the day, and once when it is overdue. The reminder goes to your TOHA bell, and to your Telegram if connected, never into the group.
### Security
- **The bot that answers customers can no longer read internal group notes** when both share one brain. Update if you have a customer bot and have turned on Group Brain.
- **More ways of sending passwords and OTP codes are hidden.** This covers two people sending codes at the same time, a code inside a sentence, a code sent again after a mistake, and sentences such as "the switchboard sent … to the customer's account to sign in".
- **Older notes are checked again once after the update.** Codes left in the notes and the waiting messages of Group Brain are hidden. The Group Brain page shows how many lines were hidden and where you should look yourself. What was already sent to the AI, backups and older Git history cannot be taken back, so change any password that was ever sent in a group.
- **A bot answer that contains a key or a token is held back** and not sent.
### Fixed
- **Ordinary numbers are no longer hidden by mistake.** Prices, order codes, account numbers, phone numbers and the Vietnamese short words "mk" and "pass" stay, also in the same message as an OTP code.
- **When part of an AI answer is broken, TOHA asks once more** and keeps the good part. Tasks the AI made up are not written.
- **A task that comes back after it was done is written as a new task.**
- **A message edited on Telegram** changes in the Inbox and the notes too.
- **What the bot itself says no longer becomes knowledge of the group.**
- **A reminder the bell could not save no longer counts as given.** TOHA tries again after 10 minutes, and Telegram does not get the same reminder twice.
- **When the settings file of Group Brain is locked or broken,** TOHA uses the spare copy and keeps your list of groups.
- **Two accounts with the same group id** no longer read each other's group when searching.
- **Steps after installing:** after you change where the backup goes, it shows done only when a new backup has succeeded.

## [1.0.2] - 2026-12-26
### Security
- **Passwords and OTP codes split over several messages are hidden too.** In 1.0.1, sending "OTP" and then the code in the next message let the code into the notes. Forms such as `access_token`, `client_secret` and `DB_PASSWORD` are now hidden as well. Update if you have turned on Group Brain.
- **A message recalled on Zalo is also removed from the notes and the Inbox.** Its text is removed from the original messages, notes, tasks, quotes and the Inbox of groups with Group Brain on. What was already sent to the AI and older backup history cannot be taken back.
- **Group Brain accepts groups only.** It cannot be turned on for a private chat, and a private chat turned on earlier is no longer read.
### Fixed
- **Messages are no longer marked done when the AI gives a broken answer.** They are kept, and the Group Brain page shows how many and why. Press "Distill now" to try again.
- **The steps after installing show done only when things really work.** Group Brain must be on with its brain folder in place, and the latest backup must have succeeded.
- **The Group Brain page follows the light or dark theme of the app.**
- **The install guide for Claude Code and Codex recognises a machine that already has a TOHA account** and no longer asks to create one again.

## [1.0.1] - 2026-12-26
### Added
- **Group Brain.** Turn on a Zalo or Telegram group and its messages are written into Obsidian, where the AI draws out tasks, decisions, knowledge and customers with links to the original messages. A group can only ask about its own notes. A message recalled on Zalo also loses its text in the archive.
- **Steps after installing.** The Group Brain page shows whether an AI, Zalo, a group and the backup are really working on this machine.
### Security
- **Each group can only read its own notes.** In 1.0.0 a member of one group could ask for another group's notes. Update if you have turned on Group Brain.
- **A hostile group name no longer runs code on the Group Brain page.** Every name is shown as plain text.
- **More ways of writing passwords and OTP codes are hidden** before messages go to the AI.
### Fixed
- **Group Brain lists your groups and can call the AI.** In 1.0.0 the list was always empty.
- **When the AI is signed out or out of allowance, messages wait** instead of being skipped. TOHA tries again less and less often rather than calling nonstop.
- **The steps after installing tell the truth.** A fresh install no longer shows an AI as connected, and an expired Zalo sign-in shows as not done.
- **The mascot Reset button goes back to TOHA blue.**

## [1.0.0] - 2026-12-25
### Added
- **The first TOHA OS release.** Name, documentation and installers carry the TOHA brand.
- **Install with one sentence.** Give the repo link to Claude Code or Codex and say "install TOHA OS for me".
- **Zalo works right after the QR scan.** The Zalo program and its extra tools (images, files, mentions, notes, reminders, polls, reading images, friends) ship inside the app, with nothing to download or install. They stay hidden until a Zalo account is connected.
- **Choose which Zalo groups are saved.** TOHA saves only the groups you tick, no other group and no private chat. Nothing ticked means nothing saved. An account with a bot on duty is the exception: the bot has to read every chat to answer.
### Changed
- **Switching off Record conversations really stops.** That account's Zalo process is closed, and messages sent while it was off are not fetched later.
- **The Zalo sign-in QR code opens only on the machine running TOHA**, not on other machines of the same network.
- **TOHA OS does not count installs.** Your machine sends nothing on its own about how you use TOHA.
- **No more buy buttons and no request for a GitHub star.**
- **TOHA Store is out of the menu for now**, until it has a store of its own. A plugin or a pack still installs from a .zip file on the Plugins page.
### Fixed
- **The Auto card in Settings no longer shows bare codes** right after the page opens.
- **Voice input no longer turns common Vietnamese words that sound like the name into TOHA.** Calling the assistant by a name split in two still works.
