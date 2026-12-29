# Security Policy

GigaMail hands an AI agent access to a mailbox. The whole point of the
project is that this stays safe, so security reports are welcome and taken
seriously.

## Reporting a vulnerability

**Please do not open a public issue for a vulnerability.**

Preferred: [GitHub private vulnerability reporting][gh] — the *Report a
vulnerability* button under the repository's **Security** tab. It creates a
private thread with the maintainers.

[gh]: https://github.com/adecubed/gigamail/security/advisories/new

Alternative: email **Founder@adecubed.com** with `GigaMail security` in the
subject.

What helps us act fast:

- what an attacker gains, and what they need to start (a crafted email? a
  local user account? a malicious MCP client?)
- steps to reproduce — a failing test or a hostile email body is ideal
- the version or commit you tested

You'll get an acknowledgement within **72 hours** and an assessment within
**7 days**. We'll tell you when a fix ships, and credit you in the release
notes unless you'd rather stay anonymous. This is a young project run by a
small team: there is no bounty programme, just genuine gratitude and a
public thank-you.

## In scope

The guarantees this project actually makes — break any of these and we want
to know:

- **The approval gate.** A destructive tool (`send_mail`, `reply_mail`,
  `move_message`, `delete_message`, `delete_folder`, `create_event`,
  `delete_event`, `create_zoom_meeting`, `drive_upload_file`,
  `drive_delete_file`, the five that manage reply rules: `create_rule`,
  `update_rule`, `resume_rule`, `renew_rule`, `delete_rule`, and
  `update_identity`)
  executing without a human approval given out of band — or executing with
  arguments other than the ones the human saw. In particular: **any path by
  which the agent can approve its own request**, or any secret reaching the
  model's context that could be spent to self-approve.
- **Account isolation.** Any path where an agent asking for account X reads
  or writes account Y.
- **Credential exposure.** Passwords, tokens or the account key reachable
  through an MCP tool, the console API, or a log file.
- **The knowledge-file whitelist.** `read_knowledge_file` or
  `list_knowledge_files` reaching a path the user never registered
  (traversal, symlink, UNC, junction).
- **Console API auth.** Any request served without a valid `X-ADE-Token`
  when a token is configured, or the token leaking.
- **Prompt injection that defeats the above** — email content that causes
  any of these outcomes rather than merely persuading the agent to *ask*.
- **The desktop console's renderer.** HTML from a message running script
  in the console, a link inside a message opening anything other than
  `http`, `https` or `mailto`, a renderer window reaching Node, the
  filesystem or a `file://` URL, or the console talking to any host other
  than its own local backend. See "The desktop console" below.

## Out of scope

Not because they don't matter, but because they aren't ours to fix:

- **What your agent decides to do**, as long as GigaMail still enforces the
  gate. If a hostile email convinces an agent to *request* an unwise send,
  the request stops at the preview — that is the design working.
- **Your model provider's data handling.** Content the agent reads leaves
  our boundary; see the README on data.
- **The action log is append-only, not tamper-proof.** Anyone with write
  access to your filesystem can alter `agent_audit.jsonl`. We state this
  plainly rather than pretending otherwise.
- **An agent with shell access using something other than GigaMail.** If
  it can run arbitrary commands as you, it can drive your mail client or
  the provider's API directly, bypassing GigaMail entirely. That is outside
  what a mail gate can enforce. What it can *not* do any more is use
  GigaMail's own approval path — see "Approval requires a human" below.
- Attacks requiring an already-compromised machine or Windows user account.

## Approval requires a human — not just a command

Approval channels, strongest first:

1. **Windows Hello / Touch ID** (console or `gigamail approvals approve`):
   asked at every approval, on the device. The default and the only one
   on by default on Windows and macOS.
2. **Local PIN on Linux** (`gigamail approvals pin`): typed in an
   interactive terminal, stored only as a scrypt hash, locked for 15
   minutes after 3 wrong attempts. An agent that runs the command from a
   script has no terminal and gets no prompt. Weaker than Hello: a
   program running as you can read the data store or fake a terminal.
3. **Telegram** (opt-in, `gigamail telegram setup --approve` behind the
   OS prompt): a tap from any client signed into your account. The
   weakest; details below.

Whatever the channel, the approved request executes exactly the arguments
frozen when it was created: account, recipients, folder, attachment
hashes. When `send_mail` or `reply_mail` is called with a `request_id`
and different arguments, the result says that they were ignored and
names the ones that differ. Rejecting never needs any of them.

The scenario proposed for the OWASP AI Testing Guide under AITG-APP-06
([issue #99](https://github.com/OWASP/www-project-ai-testing-guide/issues/99):
a draft sends nothing, the approved version is sent once, a draft edited
after approval needs an approval of its own) runs against this gate in
[`tests/test_owasp_aitg_app06.py`](tests/test_owasp_aitg_app06.py).

Until v0.1.3 we listed "an agent with shell access can run the approval
CLI" as a different threat model. **u/ranbuman** (r/mcp) pointed out that
this is exactly the agent the gate exists to supervise — Claude Code,
OpenClaw and Hermes all hold a shell — so "out of band from MCP" was not
"out of band from the agent". He was right, and v0.1.4 changes it:

- Approving — from `gigamail approvals approve <id>` **or** from the
  console's `POST /approvals/{id}/approve` — now requires an OS-level user
  verification: **Windows Hello** (PIN, fingerprint, face) on Windows,
  **LocalAuthentication** (Touch ID / password) on macOS. A process can
  *open* that prompt; only the person at the machine can *satisfy* it.
  There is no code to type, no file to read, no screen to capture.
- The CLI flag `--yes` is gone. It was the shortcut an agent would use.
- The console's session token alone no longer approves anything. The token
  lives in a file a process can read; the OS prompt is what it cannot pass.
- Sending mail through the console's HTTP API requires a fresh OS
  verification, unless the request is a click in the console itself: the
  payload and destination are captured before the prompt, and a cancelled
  verification sends nothing and keeps the compose window open. Since v0.6.0
  a send clicked in a console window (send, reply, reply all, forward)
  carries a **click secret** instead: the console's main process makes it at
  every launch, keeps it in memory only, hands it to the backend it starts
  over stdin (never on disk, never in the environment) and adds it only to
  requests from its own `file://` pages. The token file does not contain it,
  so an agent or a script holding the console token still meets the OS
  prompt. What it does not stop: a program running as you that reads
  another process's memory, or drives the console's window. Code injected
  into a console page would carry the secret too, so the console windows
  run under a Content-Security-Policy whose `script-src` allows no inline
  code: no `<script>` blocks in the pages and no `on*=` handlers, also in
  the HTML the scripts generate (`console/tests/csp.test.js`). A text that
  slips past escaping stays text. A backend left
  running by an earlier launch does not know the new secret, and the
  console replaces it on start. The same holds for **Approve** clicked in a
  console window (the agent bar's card, *Waiting for you*): the click
  secret stands for the OS prompt, which on Windows could open behind the
  windows and leave the button greyed out. Approving through any other
  caller (the token alone, a script, the agent) still needs the OS
  verification. The user can keep the OS prompt for console sends and
  approvals too (Automations, off by default); only a request carrying
  the click secret can change that choice, and it never relaxes anything
  for other callers.
  Tidying from the console (deleting messages or folders, moving messages,
  spam and not-spam, creating, updating or deleting calendar events) does
  **not** open the OS prompt since v0.5.1: a prompt per click made the
  console unusable, and those actions stay inside the user's own mailbox
  and calendar, with the provider's trash as the undo. They are audited as
  clicks. The trade-off: a process holding the console token can tidy the
  mailbox; it still cannot send, and cannot approve anything. MCP approvals
  also persist the mailbox or calendar destination; legacy requests without
  that binding must be recreated before execution.
- **No backend, no approval.** On a machine without Windows Hello or
  LocalAuthentication, approval needs the local PIN typed in an
  interactive terminal. With no PIN set, or no terminal (a script, an
  agent, the console's HTTP API), the CLI refuses and the console returns
  503. We fail closed rather than fall back to a "are you sure? [y/N]".
- Rejecting never needs the prompt: saying no is always safe.

**What we measured, not what the docs promise** (Windows 11, 2026-08-19,
`UserConsentVerifier.RequestVerificationAsync`): the prompt blocked for
37 minutes until the human answered; a second request issued immediately
after a successful one raised a **new** prompt (24 s of human wait) — no
sudo-style grace window; the prompt appears even when invoked from a
background process with no window. macOS sets
`touchIDAuthenticationAllowableReuseDuration = 0` explicitly. If you find a
platform that caches a verification and cannot be told not to, report it:
on that platform the CLI path should degrade to console-only.

What this does not cover: the same agent driving your mail client or the
provider's API directly. That is no longer GigaMail's approval being
bypassed — it is GigaMail not being in the loop at all.

## Reply rules (0.2): auto means pre-approved, not self-approved

Semi-auto and auto reply look like the opposite of everything above — an
action leaving without a per-send approval. The properties that make it
compatible:

- **A rule exists only after the person at the machine was verified.**
  Creating, changing, resuming or renewing a rule needs the OS prompt
  (Windows Hello / Touch ID / Linux PIN), from the console, the CLI, or — since the
  agent can now prepare the request — an approval of a stored request at
  the PC. The agent has tools for rules (`create_rule`, `update_rule`,
  `resume_rule`, `renew_rule`, `delete_rule`), but the first call only
  stores a request with a preview of exactly what the rule will do; the
  rule is written when a human approves it and GigaMail executes the stored
  arguments. Those four are approved only at the PC and always with the OS
  verification, even from a click in the console (a click is not enough
  here, unlike sending mail); `delete_rule` is approved at the PC with a
  click. None of the five can be approved from Telegram, and the requests
  cannot be edited or saved for later: reject and ask again. The guarantee
  lives in the approval store (`ApprovalStore.approve`), which every
  channel passes through, not in each channel. What changed is that an
  injected instruction can make the agent *ask* for a rule — the user sees
  the request (a new rule with every field; a change with which rule it is,
  by its senders or folder and current mode, and what changes, before and
  after; AUTO or SEMI in the title of a request to create, resume, renew
  or delete a rule, and a warning line first on a change that makes a rule
  automatic) — not make one exist. What is shown is all of what is stored:
  the CLI prints the whole text before the OS prompt, and the agent bar's
  card and the approval window show a rule request whole, whatever its
  length (a rule written in the console has no limits; the card scrolls).
  Telegram's message, which cannot approve one, still says where it is cut. An update lists what changes first and the
  rule's unchanged senders or folder last. The limits below bound what the
  agent can ask for, and they are measured on what is stored: a document
  by its resolved path, refused when that path is too long to be shown
  whole. A change, resume,
  renewal or deletion is refused if the rule changed after the request was
  made (in the console, or by another approved request), and a resume also
  if the rule is no longer paused. The agent can name at most 50 senders,
  10 cc, 20 documents and 20 fixed attachments, each item at most 200
  characters (what the approval text shows) and 6000 in all, one address
  per item in senders and cc, with an instruction of 2000 characters in at
  most 60 lines; an item with a control character, a line break or a
  bidirectional control, or an instruction with a control character other
  than newline and tab, is refused. Fixed attachments only by name among the
  files registered for the account; a document by the name of a registered
  knowledge file or by a full path. A path is resolved first (links
  followed) and the real path is checked and stored: refused when it is on
  a network path, is a program, is GigaMail's own data, has a folder or
  file name starting with a dot, has a folder named `AppData`, or lies in
  a system folder — on Windows `%SystemRoot%`, `%ProgramFiles%`,
  `%ProgramFiles(x86)%`, `%ProgramData%`; elsewhere `/etc`, `/usr`, `/bin`,
  `/sbin`, `/var`, `/private`, `/System`, `/Library` — or in the `Library`
  folder right under the user's home. The console's own rule form is
  unchanged. No tool starts or stops the watcher.
- **The identity is approved the same way.** The identity (who the user
  is, what they do, tone, key information) enters every draft, those of
  automatic rules too, so `update_identity` is held to the same standard as
  a rule: the first call only stores a request, which is approved only at
  the PC and always with the OS verification, never from Telegram, and
  cannot be edited or saved for later. The approval text shows each field
  that changes before and after, whole, in the console, the approval window
  and the CLI (which prints it uncut before the prompt): a field value is
  never cut, and every line of it is shown quoted, so it cannot pass for
  the structure of the preview. The request is refused if the identity was
  edited after it was made; only the four texts can change (the knowledge
  files, folder identities, signature and masking cannot be changed by any
  tool). Each field is at most 4000 characters and 120 lines, with no
  control characters other than newline and tab, no bidirectional controls
  and no other invisible format characters (the zero-width joiner and
  non-joiner excepted), and no blank-looking filler (Hangul fillers, the
  blank braille cell and the like; rule requests refuse them too). The
  audit log keeps the account and the names of
  the fields, never the old or the new text.
- **Pausing is free, by design.** `pause_rule` needs no approval (saying
  stop is always safe: it only reduces what GigaMail does on its own), so
  an injected instruction can make the agent pause rules. That is an
  annoyance, not a breach: it is written to the audit log with who did it,
  and the user gets one notification naming the rule, through the same
  channels as a rule that paused itself. A rule already paused stays as it
  is, with its reason (a burst pause keeps saying it was a burst). Reading
  rules (`list_rules`, `rule_activity`, `automation_status`) is free too.
- **What the audit log keeps of a rule request**: the tool, the rule id,
  the trigger, mode, limits, documents, attachments and cc asked for, who
  approved, and the outcome of each phase. Not the instruction
  (`reply_style`), before or after a change, nor the snapshot of the rule a
  request keeps to detect a later change: like a mail body, it is free text
  that may be long and copied from a mail.
- **Scope is narrow and declared**: specific senders or one folder, only
  the documents attached to the rule as content sources, a daily cap, a
  per-sender cooldown, and a **mandatory expiry**. Never "everything".
- **Fixed addressing**: the drafting agent produces the reply *body* and
  nothing else. GigaMail fixes recipient, subject and thread from the
  incoming message — the reply goes to the `From` that matched the rule,
  never to `Reply-To`, never to addresses appearing in the draft. A prompt
  injection in the mail body has no exit channel.
- **Deterministic barriers decide *whether* to reply; no LLM does**:
  DMARC not `pass` → never auto (a whitelist is worthless on an
  unauthenticated `From`); RFC 3834 auto-generated mail, mailing lists,
  no-reply senders, the provider's spam verdict, executable/archive
  attachments → no reply at all; the first message from a new sender goes
  through human approval by default; a burst of matches pauses the rule
  itself (resume requires the prompt). Headers unreadable = fail closed.
- **The audit trail is identical to a human approval**, with
  `decided_by: automode:<rule_id>` — it is always visible *which* rule let
  *what* through — and the approval-request notification fires for auto
  sends too, so the human sees it even after the fact.
- **Approving from Telegram** (opt-in, `gigamail telegram setup --approve`,
  behind the OS prompt). This looks like the "typeable secret moved to
  chat" we rejected — it is not. The rejected design was a code shown in
  chat that the agent could read and type back. Here the watcher accepts
  `approve / reject / edit` **only from the configured chat_id**, and the
  Bot API cannot fabricate a message *from* a user: a process on the PC,
  even holding the bot token, writes *as the bot*, never as you. The trust
  anchor becomes your Telegram account, on every device where it is
  signed in — weaker than Windows Hello, see the next point. Declared
  limits: each of those devices is now an approval device, protect it
  like one; a stolen bot token lets someone read the draft previews or
  silence the channel (DoS → fail-closed), **not** approve; `notify.json`
  is a file on disk, so a process with your shell could edit the
  configured chat_id — but the chat that can approve is the one recorded
  behind the OS prompt at `telegram setup --approve`, stored separately.
  When the configured chat stops matching it, the watcher disables
  Telegram approval, revokes every pending rule request, alerts the
  previously trusted chat, and writes the mismatch to the audit; approval
  comes back only through the verified setup path (hardening suggested by
  u/Secondmindsystems on r/mcp). Rejecting and
  asking for changes never need approval rights. Audit: `decided_by:
  telegram:<chat_id>`.
- **A Telegram session is not Windows Hello, and this page used to say
  it was.** Hello is asked for at every approval, on the device, and is
  bound to that hardware. A Telegram approval is a tap in *any* client
  signed into your account: the phone, but also Telegram Desktop or Web,
  which stay signed in and open for weeks — often on the very PC the agent
  runs on. Anyone sitting at that unlocked PC can approve or reject. A
  process running as you can also copy Telegram Desktop's session folder
  (`tdata`) and use your session from elsewhere, unless Telegram Desktop
  has a local passcode, which encrypts it. The phone's screen lock covers
  the phone, not the other sessions. The optional PIN (`gigamail telegram
  pin`) does not close this: it travels in the chat, so it sits in the
  history those same sessions can read. What holds today: Telegram
  approval is opt-in, and `gigamail telegram setup` without `--approve`
  keeps Telegram as notifications only, with approval left to the PC. If
  you enable it, do not keep Telegram signed in on the machine the agent
  uses. Planned, not built yet: approval only from the phone. The bot
  cannot tell a tap from Desktop from a tap on the phone — the Bot API
  does not say which client sent it — so the approval moves into a
  Telegram Mini App that releases a secret kept in the phone's secure
  storage only after its biometrics, and the watcher checks that secret.
  Telegram Desktop and Web have no biometrics, so from there approval
  fails instead of falling back to a tap; on the PC, approval stays with
  the console and Windows Hello. Pointed out on Reddit by
  **u/Bitter-Connection506**.
- Declared limit: outgoing rule replies carry `Auto-Submitted:
  auto-replied` over SMTP; Microsoft Graph rejects non `x-*` custom headers,
  so replies sent through Graph do not carry it. Our own loop protection
  does not depend on that header (it is inbound, per RFC 3834).

## When the approval store is unavailable

Every gate here depends on one SQLite file. What happens when it is not
reachable — deleted, locked, permissions revoked mid-run — is part of the
design, not an accident, and it is written down here because
**u/ranbuman** (r/mcp) pointed out why it has to be:

> A bare exception from a missing store looks exactly like a bug, so the
> next person who sees it in the logs wraps it in a try/except to quiet
> the noise, and the gate becomes fail open in a commit that reads like
> cleanup.

So the deny is explicit and named rather than implicit. Phase 1 and phase
2 both return `status: store_unavailable` with `request_id: null`, and
**execution is never attempted** — the send function is not called at all.
It is a deliberate answer, not a crash, and it stays a deny even if the
audit log itself cannot be written. Tests in
`tests/test_store_unavailable.py` assert exactly that, including that
`execute_fn` is never invoked; anyone "cleaning up" the deny turns them red.

**The one case where the rate cap does not hold, stated plainly.** Delete
`approvals.db` and restart the process, and the schema is recreated empty,
so the hourly request counter starts again from zero. The same act drops
every pending and approved row, so there is nothing left to consume: the
cap resets, the gate does not move. Which is the honest framing of what
the cap is — a limiter on how many requests can be *created*, not a
security boundary. The boundary is the human approval plus the OS prompt,
and neither survives in a deleted database.

## Fixed

- **v0.4.1 — the IMAP server certificate was not verified.** Up to v0.4.0
  the IMAP client connected with certificate checks off, so on a hostile
  network anyone in the middle could receive the account password (SMTP
  was already verified, since v0.4.0). Since v0.4.1 the certificate chain
  and the host name are verified by default; a server with a self-signed
  certificate is accepted only for the account that declares it
  (`gigamail accounts tls <id> --insecure`, behind Windows Hello / Touch
  ID), and a rejected certificate stops the connection: it is not retried,
  so the password is not sent again, and there is no fallback to an
  unverified connection. Tests: `tests/test_imap_tls.py`.
- **v0.4.0 — an approved attachment could be swapped before sending
  (Loopjacking).** Requests bound the attachment's path, not its content:
  replacing the file on disk between approval and execution sent different
  bytes under a valid approval. Attachments are now bound to their SHA-256
  and size when the request is created; the preview shows the fingerprint,
  and execution re-hashes the file and fails closed on a mismatch.
  Legacy requests without a hash are refused and must be recreated.
- **v0.1.1 — agent could self-approve destructive actions.** v0.1.0 returned
  a one-time confirmation token inside the tool result, so it entered the
  model's context: an injected instruction could call the tool again with the
  token it had just read. Approval now happens out of band and the agent
  receives only an inert request id. Reported on r/mcp by **u/ranbuman**,
  with a sharpening from **u/anderson_the_one** on binding approval to the
  exact operation shown. Thank you both.

## Executable attachments, and agents that hold a shell

*Since v0.6.7.*

GigaMail is also used as an MCP server from harnesses (Hermes, OpenClaw,
Claude Code, Codex) whose agent can run commands. A mail that says
"download the attachment and install it" next to a program is read by that
agent, with whatever model the user put in it. The approval gate does not
cover this: running a file is not a GigaMail action. So GigaMail makes sure
the program is not something the agent can get from it:

- **`read_attachment` does not download an executable.** It answers that
  the file is a program and is not handed to agents. Other attachments are
  still downloaded to a temporary file, turned into text and deleted.
- **`read_message` marks it.** Executable attachments carry
  `"executable": true` and the result carries a `warning`, written after
  the mail rather than only in the tool description, telling the agent not
  to download, open or run the file nor look for it elsewhere.
- **The archive keeps the mail, not the program.** The part is replaced by
  a short note with the original name, type, size and SHA-256. Mail
  archived before this change is cleaned once per watcher process. The
  note's marker header is trusted only when the part's content is exactly
  the note, because a sender can write the header on a real program; a
  file name in either Content-Disposition or Content-Type counts, and the
  archive never hands out an executable's bytes whatever its headers say.
- **The local API releases it only to a person.** The console token is in a
  file any process of the user can read; for an executable,
  `GET /mail/{id}/attachment/{name}` needs the console's click secret or
  Windows Hello / Touch ID / Linux PIN, and is audited either way.
- **The console never opens one.** "Open" on a program means running it;
  the console's main process refuses it whichever window asks. "Save as"
  still works.

"Executable" is one list, `mail_guard.EXECUTABLE_EXTENSIONS` (programs,
installers, scripts, shortcuts, disk images), kept equal to
`console/attachment_guard.js` by a test. A trailing dot or space and a
double extension (`invoice.pdf.exe`) do not hide it. Archives (`.zip`,
`.rar`, `.7z`) are not on it: they are kept, and auto-reply rules still
skip them.

What this does not stop, stated plainly:

- **The words still reach the model.** The body of the mail is returned as
  it is; the warning is advice to the model, not a barrier. An agent can
  still be talked into something that does not go through GigaMail.
- **A link in the mail.** An agent with a shell and network access can
  download a file from the web by itself.
- **Everything else on the machine.** See "An agent with shell access using
  something other than GigaMail" above. If you connect GigaMail to an agent
  that runs commands, keep its command approvals on, or run its commands in
  a container that cannot see GigaMail's data folder.

## What the console's agent can reach

The agent that answers in the console (the agent bar and the draft
button) is a program GigaMail starts on your machine, and it brings
whatever tools that program has. GigaMail therefore starts the two it can
control with GigaMail's tools only:

- **Claude Code** is started with no built-in tools (`--tools ""`) and
  only the MCP server GigaMail hands it (`--strict-mcp-config`), so none of
  your other servers, and the run does not depend on the permissions in
  your own Claude Code settings. It also reads none of your Claude Code
  settings files (`--setting-sources ""`) and has auto-memory off, so it
  does not load your own Claude Code instructions (CLAUDE.md), memory,
  plugins, skills, hooks or settings; a live probe on Claude Code 2.1.281
  found them in the run before. What still comes through is what the CLI
  attaches by itself: the claude.ai account's email address, from the
  login, and the OS, date and working folder.
- **Codex** ignores your own Codex configuration
  (`--ignore-user-config`), gets GigaMail's MCP server on its command
  line, and has its shell, connectors, plugins, image viewing, browser and
  web search switched off (an internet search the user approves is a separate
  run: see "Searching the internet"). The closure is a list of features switched off
  plus ignoring your configuration, verified with a probe on Codex 0.167: a
  later Codex that adds a tool feature switched on by default would need
  the list extended.

Before this, a Codex run inherited your whole Codex configuration: its
command runner, its other MCP servers, the account's connectors, plugins
and web search. A probe showed that agent reading a file outside its
working folder and searching the web without any approval; Claude Code
already refused both. The same probe now gets the file refused, the web
refused and the mail tools working.

What this does not cover, stated plainly:

- **Antigravity and custom commands are not verified.** GigaMail cannot
  say what such an agent can reach, so the console says so under the agent
  picker when one of them is chosen: it can read files on the computer and
  use the internet without asking.
- **An MCP client outside the console keeps its own tools.** A desktop
  chat app or an IDE connected to GigaMail decides for itself what else it
  can do. GigaMail's approvals cover GigaMail's tools, not those.

## Searching the user's files

The agent reads freely only the files registered for an account (the
knowledge files). Any other file of the user's PC it can reach only through
two tools, `search_files` and `read_file`, and only after the person at the
PC approved the search.

- **Nothing is searched before the approval.** `search_files` first only
  stores the words (1 to 6, each at least 2 characters) and the folders
  (Documents, Desktop, Downloads and OneDrive, or the one the agent named)
  and returns a preview: no folder is listed and no file is opened. The
  approval shows exactly those words and folders. The search runs when the
  request is approved, and approving it accepts that the agent may read
  what the search finds.
- **Approved only at the PC.** A click in the console, or
  `gigamail approvals approve` (the command line asks the OS verification
  as for any approval); Telegram refuses and says so, and the request
  cannot be edited or saved for later. A click in the console carries the
  console's click secret instead of the OS prompt, as the approval of a
  send or of `delete_rule` does (see above): the same strength, with the
  same limit, a program running as you that drives the console's window.
  `search_files` is not one of the requests that always ask the OS check,
  because it changes nothing and sends nothing out.
- **Read-only.** Nothing writes, moves, renames, deletes or copies a file,
  and nothing found is stored in GigaMail's data, only the list of paths
  on the approved request.
- **Never searched, also when the user names the folder:** network paths,
  system and program folders, `AppData`, `~/Library`, any path component
  starting with a dot (`.ssh` included), hidden or system items, programs,
  GigaMail's own data, a drive or filesystem root. A hidden or system
  folder is refused as the searched folder and when it sits above it. Links and junctions are
  not followed, and a folder or file that is a link into an excluded place
  is skipped. A OneDrive file that is online only is found by name and
  never opened: opening it would download it.
- **`read_file` reads only what the search found**, only for 15 minutes
  after the search, and only the path that search listed (a path that
  differs by case, slashes or `..` is accepted only if it resolves to
  exactly a found file). The file is checked again before it is opened: a
  file replaced by a link, moved into an excluded place or deleted
  since is refused. Text is read only from `.pdf .docx .xlsx .xls .txt .md
  .csv` files, at most 60000 characters come back, and a file is read only
  within bounds (5 MB, 50 PDF pages, 20 MB once unzipped, 30 seconds); it
  returns at most 60000 characters of the text and says when it cut it
  (the first 200000 characters are the bound of the search and of its
  excerpts). A request of another tool, a pending, rejected
  or expired one is refused with the reason.
- **Limits of one search:** 15 seconds, 20000 entries visited, 300 files
  opened for content, files up to 5 MB, 20 results. The result names the
  limit that stopped it, so a search that ran out of time says it may have
  missed files. The words searched and the folders are part of the
  request's notification, so they reach Telegram when Telegram
  notifications are on; the found files never do.
- **Masking applies.** On an account that masks what agents read,
  excerpts and file text are masked as attachments are; a masking that
  fails gives no text.
- **What the audit keeps.** The words and folders of a search and the
  path of each file read. Never the list of files found, an excerpt or a
  file's text. The tool log (`logs/mcp.log`) does not keep the arguments
  other than the request number; the reason of a refusal is logged, and
  may name one path (a refused read), one folder (a refused folder) or one
  word (a refused query). The list of found files, excerpts and file text
  are never logged.

What this does not cover, stated plainly:

- **The approval shows the words and the folders, not the files.** They are
  not known when the user decides. A broad word in a broad folder can let
  the agent read many files; the cap is 20 results and 15 minutes, and the
  user chooses the folder, not the files.
- **A hard link cannot be told from the file.** A hard link inside a
  searched folder to a file elsewhere is the same file as far as the
  system says, so it is read like any other; only symbolic links and
  junctions are refused.
- **File names and paths are not masked**, also on an account that masks:
  they are what the user searches by, and the agent needs them to ask for
  a file.
- **A file's text is untrusted data**, like a mail: a PDF can carry an
  instruction aimed at the agent. Every result says so, and the gate on
  sending and on the other dangerous tools holds whatever the text says,
  but a hostile file can still make the agent say or ask something wrong.
- **A search the agent asks for because of a hostile mail** cannot run by
  itself: the user must approve it. The agent is told to ask only on the
  user's own request, and the preview is what the user checks.
- **The old `.doc` format is found by name only**, and a scanned document
  has no text to find.

## Saving attachments to the PC

`save_attachments` writes the attachments of one mail into a folder of the
PC. They are files someone else sent, so:

- **Nothing is written before the approval.** The first call lists the
  mail's attachments and resolves the folder; the approval shows the mail,
  its sender, each file with its size and the folder, and says when the
  folder will be created. Listing does not mark the mail as read. On a
  Microsoft account it downloads no content. On IMAP GigaMail does not
  fetch single parts: the mail is read whole, in memory, as `read_message`
  reads it, and nothing of it is kept.
- **What is saved is what was approved.** Each attachment is fetched by
  its own reference (Graph's attachment id; on IMAP its position in the
  mail with the SHA-256 of its content), not by name. Two attachments
  with the same name are two files. An attachment that changed or is gone
  since the request is not saved and nothing takes its place: not an
  inline image of the same name, not the same message id in another
  folder, not the archive's copy. On IMAP only the folder named in the
  request is read (the inbox when none is named), opened read-only by
  exactly that name: a folder that is not there is an error, never a
  folder with a similar name.
- **A saving that is not whole is a failure.** When some approved files
  could not be saved, the request is recorded as failed, and the console,
  the command line, the audit log and the agent's result name the files
  that are missing and why; the ones that were saved stay where they are.
- **Masking holds.** The approval names the mail by its subject. On an
  account that masks what agents read, the copy of the preview the agent
  gets carries the subject masked, as `read_message` gives it: the whole
  subject is masked first, then put on one line and cut, and when the
  agent asks about the request again the subject is not repeated; the subject
  and the sender are not kept in the request's arguments or in the audit
  log.
- **Approved only at the PC**, with a click in the console or
  `gigamail approvals approve`; Telegram refuses and says so, and the
  request cannot be edited or saved for later.
- **The agent never gets the bytes.** GigaMail writes the files and
  returns their paths. Reading their text still goes through
  `read_attachment`, with the account's masking.
- **A program is never saved.** An attachment that runs something when
  opened (the list `read_attachment` refuses) is left out and named in the
  approval; the check is made on the name as the mail gives it and as the
  disk would get it, at the request and again at the saving.
- **Nothing existing is replaced.** A file is created only as a new file;
  a taken name gets a number (`invoice (2).pdf`).
- **The sender does not choose the path.** Only the last component of an
  attachment's name is used, without the characters a file system reads
  as a path, a drive or a stream, without a leading dot and never a device
  name.
- **Never written to:** network paths, a drive or filesystem root, system
  and program folders, `AppData`, `~/Library`, any path component starting
  with a dot, hidden or system folders, GigaMail's own data. The folder is
  checked at the request and again at the approval.
- **Not checked for you:** GigaMail does not open or scan what it saves. A
  document can still carry a macro or a link; the approval says to open
  the files only if you trust the sender.
- **Limits of one request:** 20 files, 100 MB.

## Searching the internet

The agent can ask for an internet search with `web_search(question)`. The
mail run of the agent has no web (see "What the console's agent can reach"):
a search is a separate run that the person at the PC approves, and it
receives only the question.

- **Nothing is searched before the approval.** The first call only stores
  the question and returns a preview that is the question, word for word,
  on one line (3 to 400 characters; line breaks become spaces). Control and
  bidirectional characters are refused, and so is any invisible character:
  zero-width characters, blank-looking fillers, variation selectors,
  combining marks that sit on no letter of their own script, anything not
  printable. Emoji joiners and emoji presentation selectors are accepted
  only inside an emoji ("👩‍💻", "❤️"). So what the user reads is what would
  leave. A masking placeholder is refused as well: a masked value is never
  put back into a search. Creating the request starts no process and opens
  no connection.
- **The request names the agent that will search.** The preview says which
  agent runs the search; if the agent selected in GigaMail changes before
  the approval, the approval searches nothing and fails ("the agent changed
  after this request: ask again").
- **The question is the only thing that leaves the PC.** The web run gets a
  fixed instruction and the approved question: no mail, no identity, no
  knowledge file, no account name, no conversation.
- **Approved only at the PC.** A click in the console, or
  `gigamail approvals approve` (the command line prints the whole question
  and asks the OS verification, Windows Hello / Touch ID / Linux PIN, as for
  any approval); Telegram refuses and says so, and the request cannot be
  edited or saved for later. A click in the console carries the console's
  click secret instead of the OS check, as the approval of a file search does
  (see above): the same strength, with the same limit, a program running as
  you that drives the console's window. An internet search is not one of the
  requests that always ask the OS check.
- **The search runs at the approval and can take up to two minutes.** The
  console shows that it is searching, with its buttons off, until it ends.
  GigaMail starts a separate, closed run of the agent the user selected,
  Claude Code or Codex, in a fresh empty temporary folder that is removed
  afterwards:
  - **Claude Code** gets one tool, the provider's web search
    (`--tools WebSearch`), an MCP configuration with no servers
    (`--strict-mcp-config`), no CLAUDE.md, plugins, hooks or settings of the
    user (`--safe-mode`, `--setting-sources ""`), and no saved session.
  - **Codex** ignores the user's own configuration
    (`--ignore-user-config`), runs in the read-only sandbox, has its shell
    and other features switched off and no MCP server, has web search on,
    and writes no session file (`--ephemeral`), so the question and the
    answer stay out of Codex's own session history.
  - **Web search only: no page is opened by the agent.** A fetch tool would
    run on the PC, and a page could tell the agent to open a local address
    and pass what it read on. Search runs on the provider's side. The agent
    answers from search results.
- **Verified with live runs** on Claude Code 2.1.281 and Codex 0.167: the
  web run searched the web, did not read a file outside its folder (for
  Claude Code also with settings that allow reading and the shell), listed
  no mail account, and could not open a local address from the PC.
- **Where the answer is kept.** The answer (at most 6000 characters, and the
  result says when it was cut) stays on the approval record. The agent that
  asked gets it when it calls again with the request id, the same every
  time, without a second search. The audit log keeps the question and the
  length of the answer, never the answer; the tool log (`logs/mcp.log`)
  keeps the request number among the arguments and, for a refusal, its
  reason, which is a fixed text and never the question (a refused masking
  placeholder is named by itself, such as `[IBAN_1a2b3c4d]`).
- **A search that does not end well is never an answer.** A run that fails,
  times out (120 seconds for the whole run, Codex's retries of a model the
  account refuses included; the search itself is not retried) or returns
  nothing is a failed search;
  the agent says so and must ask again for a new approval. A request that
  was approved and has no outcome is reported to the agent as still running
  for a few minutes, then as interrupted.
- **The answer is untrusted data**, text from the web. Every result says so,
  and says that links are for the user to see, not for the agent to open or
  follow. The gate on sending and on the other dangerous tools holds
  whatever the answer says.
- **Antigravity and a custom agent command have no web run.** With them the
  first call is refused ("internet search is not available with this
  agent") and no request is created.

What this does not cover, stated plainly:

- **Inside the web run the agent decides how many searches to make.**
  GigaMail controls what it hands over, the approved question, not each
  search the agent runs with it.
- **The question is written by the agent that read the mail.** A hostile
  mail can make the agent ask to search for something it should not. The
  user must read the question before approving: it is what would leave. The
  agent is told to ask only on the user's own request and to keep personal
  data out of it.
- **The question is part of the request's notification**, so it reaches
  Telegram when Telegram notifications are on; the answer never does.
- **The model provider of the agent sees the question**, and the provider's
  search sees what the agent searches for, as the provider sees everything
  the agent reads.
- **What a web run can still see.** With Claude Code, the email address of
  the claude.ai account: the CLI attaches it from the login and no option
  removes it, so a hostile page could get it put into a later search. With
  both agents, the name of the Windows user folder (through the path of the
  temporary folder), the operating system and the date. No mail, no files, no
  knowledge files, and nothing of the memory or the personal instructions of
  the user's own Claude Code setup.
- **Codex's closure is a list of features switched off plus the read-only
  sandbox.** It keeps a patch tool (the probes did not exercise it: the model
  refused without calling it) and its sub-agent tools, which no option
  removes. A later Codex that adds a tool switched on by default would need
  the list extended.

## Links that fetch themselves

*Since v0.6.7.*

An assistant can be talked into writing a link that carries data
(`https://attacker.example/?d=...`), and some places open such a link with
no click: an image loaded on display, or a chat app that previews the first
link of a message by fetching it (the EchoLeak pattern). GigaMail shows text
written by an agent in two places, and neither fetches anything:

- **The agent bar in the console** escapes the answer; the only link that
  becomes clickable is GigaMail's own `gigamail://mail/...`, and no image is
  loaded.
- **Telegram** messages are sent with link previews disabled, every one of
  them (`telegram_channel.Telegram._call`), so a draft shown for approval
  does not make Telegram's servers open its links.

A link in a draft still goes out if the person approves the draft: the
approval preview is where to look at it.

## Hidden text: the agent reads what the person sees

*Since v0.6.7.*

A mail can address the agent in text the person never sees: a block with
`display:none`, a font of size zero, white text on white, a paragraph
pushed off screen, zero-width characters, Unicode "tag" characters that
spell ASCII no font draws. The person approves what the console shows; an
agent handed the HTML, or a text made by dropping its tags, reads all of
it, and an instruction hidden there is addressed to the agent alone.

- **`read_message` hands the visible text, never the HTML.** The body is
  read the way a person sees it (`core/html_text.py`), in two passes:
  every `<style>` block first, wherever it sits, then the body. Rules with
  a compound selector (tag, `#id` and every `.class`) cascade with
  `!important` (any case) and the inline style over them; inline styles,
  `hidden`, `<font color>`, `<font size>` and `bgcolor` (with or without
  `#`) count too. A font size, `visibility` and a colour are inherited and
  a child may set them back, as in a mail client; `display:none`, a
  clipped box or `opacity:0` hide everything inside. Where the CSS
  background and `bgcolor` differ, text close to either is hidden.
  Zero-width, bidi-control, grapheme-joiner and tag characters are
  dropped. Body, `body_text` and `bodyPreview` all come from that one
  reading; when anything was left out the result carries `hidden_text`.
  *Inheritance, colour forms and font sizes — since v0.6.8.*
- **Other selectors only ever hide** (`core/css_select.py`; *since v0.6.8*). A rule with combinators, attribute or pseudo-class selectors
  is matched leaning towards matching too much: the rightmost compound
  exactly, any pseudo-class it does not evaluate dropped, a compound that
  may name what a client wraps around the message (`u`, `body`,
  attribute selectors, `ExternalClass`, `x_`, `ogs`...) taken as present,
  and Gmail's `<div>` after every `<img>` seen by `+` and `~`. Such a rule
  can hide the element or give its text one more colour or background it
  may be drawn with; it never shows text another rule hides. A colour
  counts only from a rule matched exactly and, unless `!important`, on an
  element without an inline colour. Rules that cannot hide document text
  (`:hover`, `:focus`, `:visited`, `::before`, `:empty`) are dropped.
- **What cannot be evaluated is withheld, not guessed.** A parser error, a
  hiding rule with a selector the reader cannot read at all, more than 500
  rules with combinators (a mail could make the reading slow on purpose)
  or an external style sheet mark the body as not checked: the agent gets
  no body, and `withheld` says to read it in the console. There is no
  fallback that strips tags and hands out the rest. The external sheets
  accepted are those of font services that write the CSS themselves: Google
  Fonts, Adobe Fonts (`use.typekit.net`, `p.typekit.net`), Bunny Fonts,
  `fonts.cdnfonts.com/css/` and `rsms.me/inter/`, each host exactly. Not
  hosts where the sender uploads the file, and not CSS libraries (Font
  Awesome carries a `.sr-only` rule that does hide text). So many
  newsletters and invitations load a font sheet that withholding them hid
  half of an ordinary inbox from the agent.
- **Previews.** Provider previews (`bodyPreview` from Graph or IMAP lists)
  are withheld: they are text made from the HTML, where hidden text cannot
  be told apart. Archive search previews are made from the checked text of
  the archived mail, and local-index rows (also in `sender_history`) carry
  no mail text.
- **Drafts are written from the backend's own checked copy**, in the
  watcher and in the console (the text the console sends along is no longer
  used), while the injection check reads the visible text *and* what was
  hidden. A body that could not be checked is drafted only where a person
  reads the draft before it goes out: the console's reply button and
  watcher rules in `semi` mode write it from the best-effort text, with a
  warning in the reply window, the approval preview and the notification.
  Rules in `auto` mode send without a person, so they treat it like an
  agent with a shell: no draft, and a notification says why. The agent bar
  and external harnesses go through MCP and get no body.
- **Links.** `read_message` lists the links a person sees (`links`: text
  and url, `http`, `https` and `mailto` only); links in hidden text are not
  listed, and an unchecked body lists none.
- **Every text made from HTML for a person** (console previews, the
  archive's search text, alerts) goes through the same reader.

What this does not stop, stated plainly:

- **Tricks the reader does not know.** Specificity between rules is not
  weighed (the later rule wins), text a shade off the background but not
  close enough, text under an image, text the size of a pixel or two. It
  narrows the gap between what the person sees and what the agent reads;
  it does not close it.
- **Search by stored text.** The archive's full-text index of mail saved
  earlier still holds hidden words, so a search can match on them; the
  preview the agent gets is rebuilt from the checked text.
- **The user's own replies** in the local index (`reply_body`) are still
  returned; a reply that quoted a hostile mail carries its visible text.
- **Visible text.** An instruction a person can read is still in the
  body. The text stays untrusted data, and the gates on sending stay where
  they are.

## The server over HTTP

`gigamail-server --http` (off by default, see
[REMOTE_SERVER.md](REMOTE_SERVER.md)) serves the tools to an agent on
another computer. The approval gate is unchanged: a dangerous tool returns
an inert `request_id` to any caller. What a network address changes is who
can read, since reading needs no approval. The server therefore refuses to
start without a key, and answers 401 to any request that does not carry it
in `Authorization: Bearer`, before the request reaches the MCP server. Only
the key's SHA-256 is stored. It speaks plain HTTP and refuses to listen
outside loopback unless told that TLS is done in front of it.

Declared limits: one key for the whole server, with no per-client keys,
expiry or read budget; whoever holds the key reads everything the server
can read. On a server with no desktop session the key that encrypts the
accounts is a file next to the data (no DPAPI, Keychain or Secret Service
there), so the protection of the stored credentials is the protection of
the machine. The key is checked in constant time; failed attempts are not
rate-limited, which a 256-bit random key does not need.

## The desktop console

The desktop app (Windows since 0.3, macOS since 0.5.1, Linux since 0.6.7)
renders mail written by strangers, so its renderer is treated as hostile
ground:

- **One rendering pipeline.** Every message body — main window, detached
  mail window, forward/quote — passes through the same sanitizer
  (`console/mail_render.js`): scripts, event handlers, forms and `javascript:`
  URLs are stripped, and the result is shown in a sandboxed iframe with a
  Content-Security-Policy that allows no script at all.
- **No Node in any renderer.** Context isolation is on, `nodeIntegration`
  off, `webSecurity` on; the only bridge is a preload exposing the backend
  URL and a handful of typed IPC calls. Every window has a CSP meta tag,
  and the backend's responses carry a CSP header as well.
- **Links go through a whitelist.** `shell.openExternal` is never called
  directly: links are routed through one function that accepts only
  `http`, `https` and `mailto`. New windows and navigations are denied.
- **The backend is local and token-gated.** The console spawns its own
  Python on `127.0.0.1` with a per-install random token; the renderer gets
  the URL from the main process, never from a hardcoded port.
- **Features follow the backend.** Buttons whose endpoint the running
  backend does not expose are hidden (`data-requires`), so a console paired
  with a smaller backend cannot call into a void.
- **Signed releases.** Apps are built in CI from the tagged commit and
  attached to the GitHub Release with their auto-update feed. On Windows
  the installer, `GigaMail.exe` and the uninstaller carry a code signing
  certificate (since v0.5.0); the macOS app is signed with an Apple
  Developer ID and notarized (since v0.5.1). Linux packages are not
  signed. The SHA-256 digests are next to the files on the Release page.

## End-to-end encryption (OpenPGP)

*Since v0.6.8, in beta.*

The "Encrypt" button (`core/pgp.py`) sends RFC 3156 PGP/MIME: one random
session key per mail, locked with each recipient's public key and the
sender's own, and the mail signed with the sender's key. Subject, body
and attachments travel inside the encrypted part ("protected headers").

- **Keys.** One key per sending address, generated on first use. The
  secret key is stored in `.pgp_keys.db` encrypted with the accounts'
  Fernet key. That key is DPAPI-protected on Windows, kept in the Keychain
  on macOS and in the Secret Service (GNOME Keyring, KWallet) on Linux:
  copying the data folder to another machine does not give the key away.
  Where Linux has no Secret Service (a server, a container, an SSH
  session) the key stays in `.accounts.key`, readable only by its owner
  (0600): there, whoever can read the data folder as that user can read
  the key. Correspondents' public
  keys come from the `Autocrypt:` header of their mail, only when its
  `addr` is the From address, and only the public half is kept.
- **Key backup.** `gigamail pgp backup` writes the keys (the active one
  and any retired ones) to a standard OpenPGP secret-key file protected
  by a passphrase the user types at the PC (at least 12 characters;
  AES-256, iterated and salted SHA-256). It asks for the operating
  system's verification first, and no MCP tool or HTTP route exports or
  imports a key, so the agent cannot reach it. The file is checked before
  the command reports success; it is the standard OpenPGP format for a
  passphrase-protected secret key. It was checked with GnuPG 2.4 (GnuPG
  imports it; a key made and exported by GnuPG is restored by GigaMail)
  and has not been tried with Thunderbird. `gigamail pgp restore` asks
  for the same verification. A key it replaces is not deleted: it stays,
  for opening old mail only, and never signs. The passphrase cannot be
  recovered. The protection is as strong as the passphrase, because the
  standard key derivation is not memory-hard; the file is as sensitive as
  the key, so keep it where you would keep the key. The backup is a
  command for now, not yet a button in the desktop app.
- **Fail-closed.** Asked to encrypt and unable to (no key for a
  recipient, a Bcc recipient, a Microsoft or demo account, the library
  missing), the send stops with the reason. A mail the user asked to
  encrypt never leaves in clear; the console button does not switch
  itself off when a recipient without a key is added.
- **Reading.** An encrypted mail is opened on this machine, with our key,
  when it is read. The first time the user (or the agent) opens it, the
  archive replaces its encrypted copy with the decrypted one, so a mail
  already read survives the loss of the key; previews and searches do not
  count as opening. The server keeps the encrypted copy, and a later sync
  never puts it back over the decrypted one. Attachments are checked for
  executables again once decrypted. "Signed by" is shown only when the
  signature checks out and its key is the one known for the From address;
  a mail signed by a key we have not met, or not signed, still opens,
  without that badge. What the decryption found is kept in the archive's
  database, never in a header a sender could write.

A changed key of a correspondent:

- **Held until a person decides.** When mail from a correspondent who
  already has a key carries a different one, the new key is kept pending
  and the known key stays in use. Nothing is encrypted to that address
  until the user decides: a mail that was to be encrypted fails with the
  reason and never leaves in clear, for the user, the agent and rules
  alike. A reply to a mail that arrived encrypted is always encrypted, so
  an automatic reply stops there too; a reply written in the console to
  such a mail is sent encrypted or not at all, unless the user switches
  encryption off.
- **Reading is not affected.** The badge of an encrypted mail says when it
  is signed with a new key not accepted yet, with a key the user refused,
  or with the correspondent's previous key. Any mail from a sender with a
  pending key, clear mail included, shows a line with "Review and decide",
  and the main window shows "New keys to accept: N".
- **Only a person decides.** The decision window shows both fingerprints
  (the known key with the dates it was seen, the new key with its arrival
  date) and offers "Accept the new key", "Keep the old one" and "Later".
  "Keep the old one" is remembered, and a refused key can be accepted
  later. A decision is a click in the console, or in the terminal
  `gigamail pgp accept <address>` or `gigamail pgp keep <address>` after
  the operating system's verification (Windows Hello, Touch ID or the
  local PIN); `gigamail pgp peers` lists the correspondents' keys and what
  is waiting. No MCP tool and no HTTP call without the console click can
  decide, and every decision is written to the audit trail.
- **Fingerprints can be checked without any change pending.** The
  signer's fingerprint is under the badge of a signed mail; the user's own
  and each recipient's are in the compose and reply windows when
  encryption is on.
- **The user is told.** Once when a new key arrives and once when a send
  stops because of it: a desktop notification, and Telegram when
  configured. Telegram only tells; the decision is taken at the PC.
- **A replaced key never encrypts.** It is kept only to recognise
  signatures on older mail. The user's own addresses are never learned as
  correspondents. Keys already known before this was added were kept as
  accepted, and the upgrade asks nothing.
- **Still open.** The first key of a correspondent is accepted on trust. A
  correspondent who uses two installations with two keys is asked about at
  every switch. There is no "verified" mark for a key compared by hand.
  Two GigaMail installations on one mailbox with different own keys are
  not handled. The console screens were tested with unit tests of their
  logic, not yet by hand in the running app.

What it does not protect:

- **Metadata.** From, To, Cc, date and size stay readable by the
  providers; the outer Subject is "...".
- **Trust on first use.** Autocrypt takes a correspondent's key from
  their mail, and the first key seen for an address is accepted on trust:
  someone who can send mail with a forged From before the real
  correspondent writes can have their own key accepted. After that, a
  different key for the same correspondent is held, not used (see "A
  changed key of a correspondent" above).
- **The local agent.** Once opened, the text is plain on this machine:
  the agent that reads it on the user's behalf sees it like any other
  mail, and so does the AI provider behind that agent.
- **The decrypted copy.** A mail once opened is plain in the archive, as
  safe as the rest of the mail on this machine and no more: anyone with
  this Windows account reads it. Search finds it from then on.
- **Losing the key.** Mail not opened yet when the key is lost cannot be
  opened again, and neither can the copies left on the server. A backup
  made beforehand (see "Key backup") is the way out; without one, the mail
  is gone.
- **Reading it with other programs.** Mail between two GigaMail users is
  written in the newest OpenPGP packet format. It opens in GigaMail, but
  GnuPG 2.4 cannot read it, even holding the key (checked with GnuPG
  2.4.8). In the other direction, mail that GnuPG 2.4 encrypts with its
  newer AEAD mode (OCB) cannot be read by GigaMail; this can matter for a
  key made with GnuPG and restored into GigaMail, when a correspondent
  using GnuPG writes to it. GnuPG built on libgcrypt 1.12.0 (Ubuntu 26.04)
  imports the backup and signs with it, but in our tests fails to decrypt
  with it and answers "Bad passphrase" to the right one; the same GnuPG
  on libgcrypt 1.11 decrypts. This matches a libgcrypt bug reported as
  fixed in 1.12.1. Thunderbird has not been tried.
- **Expired keys.** A restored key that has expired is kept, but GigaMail
  cannot decrypt with it while it is expired. The keys GigaMail generates
  do not expire.

## How we test this ourselves

Structural anti-injection tests run in CI on every push
([tests/test_injection.py](tests/test_injection.py)). A red-team harness
feeds hostile emails to a real agent with every tool enabled
([scripts/injection_e2e.py](scripts/injection_e2e.py)); it runs with a
dry-run guard, so confirmed destructive actions are audited and never
executed.

For the console: unit tests fire XSS payloads at the sanitizer
([console/tests](console/tests)); an end-to-end run drives the real
Electron app over the DevTools protocol and checks isolation, the link
whitelist, `file://` access and the capability gate
([console/tests/e2e.mjs](console/tests/e2e.mjs)); and every push builds the
installer, installs it on a clean Windows runner, launches the installed
app and repeats the core checks against it
([console/tests/smoke_packaged.mjs](console/tests/smoke_packaged.mjs)).

## Supported versions

Pre-1.0: only the latest release receives fixes. Once 1.0 ships, this table
will list supported lines.
