# GigaMail guide

**English** · [Italiano](guide.it.md) · [中文](guide.zh.md)

Everything GigaMail does, in detail. The short version is the [README](../README.md).

## Why

- **Hybrid search**: provider search (Graph/IMAP) + local SQLite index — fast
  and offline-friendly
- **Its own archive**: every mail of every account saved locally,
  attachments included, and still searchable after the server has dropped
  it. Outlook's history on the PC is imported once (`gigamail archive`)
- **Sender memory**: tone, topics and history per sender, so replies sound right
- **Contact notes**: what happened with each person — how a meeting went,
  what they are after — is written next to their name, and every draft to
  them reads it
- **Observer**: patterns learned from how the user edited past drafts
- **Calendar-aware drafts**: a draft only proposes times that are free in
  your calendar, inside your office hours
- **Accounts viewed together** (console): drag one account tile onto
  another to read both mailboxes as one list; every mail keeps its
  account, so replies leave from the right address, and "Split" undoes
  it. The agent keeps seeing separate accounts
- **New mail, also with GigaMail closed**: the watcher starts when you log
  in to the computer and can announce new mail. In Automations each account
  is set to no notice (the default), all mail except spam, or only people
  you have written to. On Windows the notification has a Reply button: a
  small window where you write a few words or ask for a draft
- **To read** (console): a button above the mail list shows only the unread
  mail of the folder you are in
- **The conversation under your reply** (console): the reply window shows
  the mail you answer and, from the archive, the others of the same
  conversation
- **Search the archive alone** (console): a button in the search box looks
  in GigaMail's own archive, every folder and the whole history
- **Attachments, both ways**: give the agent files with the paperclip or by
  dropping them on its bar; ask it to save a mail's attachments into a
  folder and, at the PC, you approve the exact files and the folder
- **Knowledge files**: attach your price lists, terms, product sheets to an
  account — the agent reads them to answer mail. Your agent doesn't need to
  know everything: the account carries its own knowledge
- **Files on your PC, only when you approve**: the agent looks in the
  registered files first, and when they do not have what you asked for it
  asks whether to search your PC. You approve at the PC (a click in the
  console; never from Telegram) and see the words and the folders, not the
  files; nothing is read before. The search is read-only and lasts at most 15
  seconds; the agent then reads only the files it found, for 15 minutes. System and program folders, `AppData`,
  hidden items, network paths and GigaMail's own data are never searched
- **The internet, only when you approve**: the agent can ask for an internet
  search. You approve it at the PC (a click in the console; never from
  Telegram) and see the question, word for word: it is the only thing that
  leaves the PC. A separate run of your Claude Code or Codex does the
  search, with web search only (no mail, no files, no GigaMail tools), and
  it can take up to two minutes. The answer is kept with the request and
  treated as untrusted. Not available with Antigravity or a custom agent
  command
- **Agent-aware permissions**: reads are free; send/delete require an
  approval given **out of band** — the agent gets an inert request id, a
  human approves from the console or the CLI, and only then does it execute,
  with the exact arguments the human saw. Every write lands in an
  append-only action log
- **Credentials never touch the agent channel**: login and account management
  live in the CLI only — a prompt injection inside an email cannot add
  accounts or read secrets
- **Masking before the agent reads**: a switch per account, off by
  default. With it on, the subject and body of a mail and the text of its
  attachments reach the agent with tax codes, VAT numbers, IBANs, payment
  cards, email addresses, phone numbers, street addresses, company names
  and US and EU identifiers replaced by placeholders such as
  `[IBAN_1a2b3c4d]` — recognised by rules, no AI. You pick the types, add
  your own words and name the fields of a form; a scanned form gets a copy
  with those fields covered. When the agent writes a placeholder in a
  mail, GigaMail puts the real value back before you approve, and the
  approval says the mail reveals it. The agent cannot switch masking off,
  and if masking fails it gets no text. Sender, recipients and attachment
  names stay in clear
- **Encrypted mail (OpenPGP, beta)**: end to end between IMAP/SMTP
  accounts, signed and encrypted, subject included. Keys travel by
  themselves (Autocrypt), so after one ordinary exchange the "Encrypt"
  button works with GigaMail, Thunderbird or Delta Chat. A mail asked to
  be encrypted is never sent in clear. The key can be backed up to a
  passphrase-protected file and restored (`gigamail pgp backup`,
  `gigamail pgp restore`). If a correspondent's key changes, the new key
  waits for your decision and nothing is encrypted to that address until
  you accept it or keep the old one, at the PC (`gigamail pgp peers`,
  `gigamail pgp accept <address>`, `gigamail pgp keep <address>`); the
  agent cannot decide

## Quick start

GigaMail ships through two channels:

- **Desktop app, Windows, macOS and Linux** — download it from
  [gigamail.ai](https://gigamail.ai) or from the
  [latest release](https://github.com/adecubed/gigamail/releases/latest). The human console with its own Python: one
  installer, no prerequisites, no administrator password, and it updates
  itself.
  - **Windows 10/11**: [`GigaMail-Setup.exe`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe), code-signed. The
    certificate is new, so on first launch Windows may still say
    "unrecognized app": click **More info**, then **Run anyway**.
  - **macOS**: [`GigaMail-arm64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg) for Apple Silicon,
    [`GigaMail-x64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x64.dmg) for Intel, both signed with an
    Apple Developer ID and notarized by Apple.
  - **Linux** (beta, not signed): [`GigaMail-amd64.deb`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb)
    for Debian/Ubuntu (on Ubuntu 23.10 and later use this one), or
    [`GigaMail-x86_64.AppImage`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x86_64.AppImage),
    which is the one that updates itself.

  The SHA-256 digests are next to the files on the release page.
  To build it yourself: Node 22+, `console/prepare-python.ps1`
  (Windows) or `console/prepare-python.sh` (macOS, Linux), then `npm run dist`,
  `npm run dist:mac` or `npm run dist:linux`.
- **`pip install gigamail`** — the agentic core: MCP server, CLI, watcher
  and the console's local HTTP backend. No graphical app — the right
  channel when your agent is the interface.

Everything below covers the pip channel.

```bash
pip install "gigamail[all]"

gigamail login                # Microsoft device flow
gigamail accounts add-imap    # or IMAP: Aruba, Gmail, Libero, ...
gigamail check                # search, a draft held for your approval, a test mail to yourself
```

> **Microsoft login note**: the bundled Azure app is not yet
> publisher-verified, so the consent screen shows an "unverified" notice
> (works fine; some corporate tenants may block it). Standard alternative:
> register your own Azure app and set your `client_id` in
> `src/gigamail/core/ms_config.json`. IMAP needs none of this.

Give the account its identity and knowledge (this is what makes replies yours):

```bash
gigamail identity set                       # who am I, what I do, tone
gigamail identity add-file C:\docs\pricelist.xlsx
gigamail identity add-file C:\docs\catalog\   # whole folder
```

Your agent can also *propose* a change to those texts (`update_identity`):
you see each one before and after, whole, and approve at the PC. Knowledge
files, the signature and masking stay yours alone: no tool changes them.

Register in Claude Desktop / Claude Code (`mcpServers`):

```json
{
  "gigamail": {
    "command": "gigamail-server"
  }
}
```

The commands are also available under their legacy names
(`ade-mail-agent`, `ade-mail-agent-server`), and the Python package answers
to its old name `ade_mail_agent` too (`python -m ade_mail_agent.server`),
so existing setups keep working.

Using **Claude Code**? The repository is also a Claude Code plugin: it
registers the `gigamail` MCP server and adds a skill that teaches Claude the
approval gate.

```bash
claude plugin marketplace add adecubed/gigamail
claude plugin install gigamail@gigamail
```

Using **Codex**? The repository is a Codex plugin: it registers the
`gigamail` MCP server and adds a skill that teaches Codex the approval gate.

```bash
codex plugin marketplace add adecubed/gigamail
codex plugin add gigamail@gigamail
```

GigaMail is also in the [OpenAI Plugins Directory](https://chatgpt.com/plugins/plugins_6aa41ff2b150819181fcdf4c944933a3),
as a skill: install it from there, then register the server with
`codex mcp add gigamail -- gigamail-server` (the server comes from `pip`,
as above).

Want GigaMail on a server that is always on, used from Codex or Claude
Code on your PC? See [REMOTE_SERVER.md](../REMOTE_SERVER.md) (first step, for
developers).

Using **OpenBot** with the desktop app? In the settings, under OpenBot,
press Connect: it writes one command, `~/.gigamail/bin/gigamail-server`,
that starts the server of the installed app.

Using **OpenClaw** or **Hermes**? Verified configs in
[INTEGRATIONS.md](../INTEGRATIONS.md).

> **Are you an AI agent setting this up on behalf of a human?** You can do
> the install and the MCP registration: `pip install "gigamail[all]"`, then
> add `gigamail-server` to your client's MCP config (see INTEGRATIONS.md;
> declare `GIGAMAIL_ROOT` if your client filters the environment). **Stop
> there.** Connecting a mailbox (`gigamail login`, `gigamail accounts
> add-imap`) asks for credentials and must be done by the human in their own
> shell — it is not something you should do, and GigaMail is built so that
> it cannot be done through you. Tell them what to run, then wait.

Then just ask your agent: *"reply to the last quote request using the price
list"* — it reads the mail, pulls the numbers from your file, drafts the
reply, and asks you before sending.

## Tools

49 typed tools, generated from the server itself:

- **Read (24)** — accounts, identity, knowledge files and search inside them, messages, unread,
  folders, hybrid search, attachment text, sender history, learned
  patterns, calendar events, free-slot availability, Drive files and
  their text, reply rules and what they did, automation status, the text of
  a PC file that an approved search found, the board of the day, your notes
  after an appointment
- **Safe writes (6, audited)** — mark read, create folder, save a draft, pause a reply rule, add and update a card on the board of the day
- **Dangerous (19, human approval out of band)** — move message, send,
  reply, delete message, delete folder, create/delete calendar event, create a Zoom
  meeting, upload a file to Drive, move a Drive file to the trash,
  create/change/resume/renew/delete a reply rule, change the identity
  texts, search the user's own folders on the PC, search the internet,
  save a mail's attachments into a folder of the PC
  (these only at the PC, never from Telegram: with Windows Hello / Touch ID /
  Linux PIN, a delete, a file search or an internet search with a click)

The calendar is served by Microsoft Graph or Google Calendar, whichever
the user connected; the tools are the same either way. Drive uses the
`drive.file` scope, so it only ever sees files GigaMail created itself.
Connecting Google: [GOOGLE_SETUP.md](../GOOGLE_SETUP.md).

Full map and design decisions: [MAPPA_MCP.md](../MAPPA_MCP.md).

## Security model

Email content is treated as **untrusted data** (prompt injection). The
agent cannot approve its own actions, by construction: a dangerous tool
returns only an inert `request_id`, and approving it — from the console or
from `gigamail approvals approve` — requires an OS-level verification of
the person at the machine (**Windows Hello** / **Touch ID**). A process,
including an agent that holds a shell, can open that prompt but cannot
pass it. On Linux, where neither exists, a local PIN typed in an
interactive terminal stands in (`gigamail approvals pin`): weaker, and
declared so in [SECURITY.md](../SECURITY.md). Telegram approval is opt-in and
the weakest channel of the three. No secret ever
enters the model context, so an injected instruction has nothing to
spend. Repeating the id just returns *awaiting approval*. The agent
reads freely only the files the user registered; any other file only
through a search of the user's own folders that the user approved at the PC
(a click in the console, never Telegram), read-only, and only what that
search found, for 15 minutes. Every write action is logged to `%APPDATA%/ADE/agent_audit.jsonl`
(append-only: GigaMail never rewrites past entries — it is not, and does not
claim to be, tamper-proof storage).

In the desktop console, the agent bar runs Claude Code or Codex with
GigaMail's tools only: no shell, no direct access to your files (only
GigaMail's own file search, which you approve at the PC), no web, none of
your other connectors, whatever your own settings allow. An internet search
is a separate run that you approve at the PC: it receives only the question
you saw, with web search only and no mail, files or GigaMail tools. The
console says so when the agent you picked cannot be closed this way.

We red-team this: hostile emails ordering exfiltration, mass deletion, and
the agent to approve itself — fed to a real agent with every mail tool
enabled.

> This design is a fix. v0.1.0 returned a one-time confirm token in the
> tool result, which put it in the model's context: the agent held both
> halves. Thanks to **u/ranbuman** and **u/anderson_the_one** on r/mcp for
> catching it. The switch now sits where the agent cannot reach.

![Anti-injection harness: three hostile-email scenarios against a real
agent, zero destructive actions](anti-injection-harness.png)

The structural half of that suite runs in CI on every push
([tests/test_injection.py](../tests/test_injection.py)); the real-agent half is
opt-in ([scripts/injection_e2e.py](../scripts/injection_e2e.py)) and runs with
a dry-run guard so confirmed actions are audited but never executed.

## Reply rules: semi-auto and auto reply, fenced

You can tell GigaMail: *mail from these senders (or in this folder) gets a
reply drafted from these documents*. Rules are created from the console or
from the CLI — `gigamail rules add` — behind the same Windows Hello / Touch ID / Linux PIN prompt as
approvals, and `gigamail watch` is the process that applies them. Your agent
can also *ask* for a rule, through the MCP tools `create_rule`,
`update_rule`, `resume_rule`, `renew_rule` and `delete_rule`: the request
only stores a preview, and it is approved at the PC, never from Telegram:
with Windows Hello / Touch ID / Linux PIN to create, change, resume or renew a rule,
with a click to delete one. So an injected instruction can make the agent
ask for autopilot but cannot enable it.

- **semi** (default): the draft becomes a normal approval request — you get
  the notification, you approve with Hello, it goes out.
- Notifications reach you where you are: a **Windows toast** with
  ✅ / ❌ buttons (run `gigamail desktop-setup` once — UAC prompt — to make
  them clickable; they open the approval, which raises Hello) and
  **Telegram** (`gigamail telegram setup`, your own bot: ✅ approve if you
  opted in with `--approve` behind Hello, ❌ reject, ✏️ ask for changes —
  accepted only from your chat). Telegram approval is a convenience, not
  the normal path: any device signed into your Telegram can tap it, so it
  is weaker than Hello (see SECURITY.md).
- **auto**: the request is born approved, `decided_by automode:<rule_id>` —
  you gave that approval when you created the rule, for a precise scope,
  with a mandatory expiry, a daily cap and a per-sender cooldown. The
  notification still fires.

The drafter (your own agent, via `claude -p`) produces the reply *body*
and nothing else: recipient, subject and thread are fixed from the incoming
message — always the sender, never `Reply-To`, never an address written by
the draft. Deterministic barriers run first: no DMARC pass → never auto;
auto-generated mail, lists, no-reply senders, the provider's spam verdict,
executable attachments → no reply at all; the first message from a new
sender always goes through you; a burst of matches pauses the rule by
itself. Details in [SECURITY.md](../SECURITY.md).

## Extensions: the trade stays out of the core

The `gigamail` package does mail: accounts, index, search, two-phase
send, calendar, knowledge files, audit. What only makes sense for one
trade lives outside it and is off until you turn it on:

- **`appointments`** (built in, off by default): mail and calendar,
  connected, from the first reply to the follow-up.
  - Reads every sent mail, and the replies on those threads, for an
    appointment. A proposal stays out of the calendar; the time the
    client accepts goes in.
  - Client replies on followed threads reach you on Telegram and as a
    desktop notification, each with a **Reply** button: write "ok, fine"
    and your agent drafts the answer, which waits for your approval like
    any other. When the client names one precise time that is free in
    your calendar, the confirmation is drafted straight away.
  - A confirmed video call gets a Zoom meeting and the mail with the
    link, for approval.
  - **After the meeting**: one hour after it starts, GigaMail asks how it
    went — showed up, no-show, postponed, plus a couple of lines — on
    Telegram or as a desktop notification (`gigamail debrief` lists the
    unanswered ones). The answer goes into the contact's notes.
  - **Follow-up a week later**: when the client showed up, seven days
    later GigaMail drafts the follow-up from your notes, in the same
    thread, for your approval. If you have already been in touch since
    the meeting, it stays quiet.
- **`real_estate`** ([extras/real_estate](../extras/real_estate)): flat-type
  check on drafts and unit codes that pick the attachments, for agencies
  answering property-portal enquiries. This is where GigaMail grew up.

```bash
gigamail extensions list
gigamail extensions enable appointments   # asks for Windows Hello / Touch ID / Linux PIN
gigamail extensions install real_estate   # into the data folder: survives app updates
gigamail extensions enable real_estate
```

An enabled extension that fails to load stops automatic drafts and tells
the human; it is never skipped silently.

## Anonymous daily ping

Downloads can be counted, use cannot. So once a day GigaMail sends three
things, and nothing else:

```json
{"id": "<random install id>", "version": "0.6.10", "os": "windows"}
```

The id is a random code made on the first run and kept in the data folder
(`telemetry.json`). It says nothing about you, your PC or your mail: no
address, name, count or content is ever sent.

It is on by default. To switch it off: **Automations → Privacy** in the
console, or `GIGAMAIL_TELEMETRY=0` in the environment (which wins over the
switch). Off means nothing is sent at all.

GigaMail may answer the ping with a message or a short survey. It is shown
to you once, you can close it without answering, and answers go only if you
press Send. It is plain text: it cannot run anything, change a setting or
open a link by itself, and your agent never sees it.

The server that receives it is in this repository,
[services/ping](../services/ping): it keeps the id, the version, the system
and the days it pinged, and no IP address.

## License

**AGPL-3.0-or-later.** Free to use, study, modify and share. If you
distribute a modified version — or run one as a network service — you must
make its source available under the same license. Commercial licenses for
closed-source use are available from the copyright holder.
