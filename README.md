<!--
GigaMail — mail for your AI agent
Copyright (C) 2026 Adecubed

This program is free software: you can redistribute it and/or modify it
under the terms of the GNU Affero General Public License as published by
the Free Software Foundation, either version 3 of the License, or (at your
option) any later version. See the LICENSE file for details.
-->
<!-- mcp-name: io.github.adecubed/gigamail -->

<div align="center">
  <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/gigamail-logo-256.png" alt="GigaMail logo" width="120" />

  <h1>GigaMail</h1>

  <p>
    <strong>English</strong> ·
    <a href="docs/readme/README.it.md">Italiano</a> ·
    <a href="docs/readme/README.es.md">Español</a> ·
    <a href="docs/readme/README.de.md">Deutsch</a> ·
    <a href="docs/readme/README.zh.md">中文</a>
  </p>

  <p><strong>All your mailboxes in one app, with your AI agent inside.</strong></p>

  <p>
    GigaMail is a free email app for Windows, macOS and Linux. It brings Gmail, Outlook and any IMAP account into one inbox, on your computer.<br />
    Your AI agent (Claude, ChatGPT or any MCP client) reads, searches and drafts for you. Nothing is sent without your OK.
  </p>

  <p>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/download-windows-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/download-windows-light.svg" alt="Download for Windows"></picture></a>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/download-macos-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/download-macos-light.svg" alt="Download for macOS"></picture></a>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/download-linux-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/download-linux-light.svg" alt="Download for Linux (beta)"></picture></a>
  </p>

  <p>
    <a href="https://gigamail.ai"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-site-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-site-light.svg" alt="gigamail.ai"></picture></a>
    <a href="https://modelcontextprotocol.io"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-mcp-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-mcp-light.svg" alt="MCP server"></picture></a>
    <a href="plugins/gigamail/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-claude-code-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-claude-code-light.svg" alt="Claude Code plugin"></picture></a>
    <a href="https://chatgpt.com/plugins/plugins_6aa41ff2b150819181fcdf4c944933a3"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-codex-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-codex-light.svg" alt="Codex plugin"></picture></a>
    <a href="https://clawhub.ai/adecubed/skills/gigamail"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-openclaw-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-openclaw-light.svg" alt="OpenClaw plugin"></picture></a>
    <a href="https://github.com/adecubed/hermes-plugin-gigamail"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-hermes-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-hermes-light.svg" alt="Hermes Agent plugin"></picture></a>
    <a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-license-dark.svg"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/brand/readme/link-license-light.svg" alt="License AGPL-3.0"></picture></a>
  </p>

  <p>
    <a href="https://pypi.org/project/gigamail/"><img src="https://img.shields.io/pypi/v/gigamail?label=pip%20install%20gigamail&color=5b6bff" alt="PyPI" /></a>
    <a href="https://pepy.tech/projects/gigamail"><img src="https://static.pepy.tech/personalized-badge/gigamail?period=total&units=INTERNATIONAL_SYSTEM&left_color=GREY&right_color=GREEN&left_text=downloads" alt="PyPI downloads" /></a>
    <a href="https://github.com/adecubed/gigamail"><img src="https://img.shields.io/github/stars/adecubed/gigamail?style=flat&color=ffb000" alt="GitHub stars" /></a>
    <a href="https://github.com/adecubed/gigamail/actions/workflows/ci.yml"><img src="https://github.com/adecubed/gigamail/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
    <a href="https://codecov.io/gh/adecubed/gigamail"><img src="https://codecov.io/gh/adecubed/gigamail/graph/badge.svg" alt="Coverage" /></a>
    <a href="https://github.com/adecubed/gigamail/actions/workflows/codeql.yml"><img src="https://github.com/adecubed/gigamail/actions/workflows/codeql.yml/badge.svg" alt="CodeQL" /></a>
    <a href="https://scorecard.dev/viewer/?uri=github.com/adecubed/gigamail"><img src="https://api.scorecard.dev/projects/github.com/adecubed/gigamail/badge" alt="OpenSSF Scorecard" /></a>
  </p>

  <p>Like GigaMail? <a href="https://github.com/adecubed/gigamail">A ⭐ on GitHub</a> helps other people find it.</p>

  <p>
    <a href="#what-works-today">What works today</a> ·
    <a href="#install">Install</a> ·
    <a href="#connect-your-agent">Connect your agent</a> ·
    <a href="#security">Security</a> ·
    <a href="#privacy">Privacy</a> ·
    <a href="docs/guide.md">Guide</a> ·
    <a href="CHANGELOG.md">Changelog</a>
  </p>
</div>

## New in 0.6.11

<table>
  <tr><th align="left" valign="top">Watcher</th><td>Tells you about new mail even with GigaMail closed, in about 70 MB of RAM. You choose the accounts.</td></tr>
  <tr><th align="left" valign="top">Reply from the notification</th><td>On Windows: write a few words or ask your agent for a draft, without opening the console.</td></tr>
  <tr><th align="left" valign="top">To read</th><td>One button shows only the mail you have not read yet.</td></tr>
  <tr><th align="left" valign="top">Save attachments by asking</th><td>"Save the attachments of this mail on the desktop": the agent prepares it, you see each file and the folder, and approve.</td></tr>
  <tr><th align="left" valign="top">Give files to your agent</th><td>Drop them in the agent bar, or use the paperclip.</td></tr>
  <tr><th align="left" valign="top">The whole conversation</th><td>Under the reply while you write it.</td></tr>
  <tr><th align="left" valign="top">Archive search</th><td>Search all your mail on your PC, also what the server no longer has.</td></tr>
  <tr><th align="left" valign="top">Any IMAP account</th><td>Add any mailbox that has an IMAP and an SMTP server. For 18 more providers (Yahoo, iCloud, Alice, TIM, PEC Aruba, Fastmail and others) the servers are now filled in for you.</td></tr>
</table>

## What works today

<table>
  <tr><th align="left" valign="top">Accounts</th><td>Microsoft 365 and Outlook (Microsoft Graph, or IMAP with an app password); Gmail and Google Workspace (IMAP with an app password); Aruba, Libero and seventeen more with the servers already filled in (Virgilio, Alice, TIM, Tin.it, Fastweb, PEC Aruba, Yahoo, iCloud, GMX, AOL, AT&T, Comcast / Xfinity, Fastmail, mail.com, Zoho Mail, GoDaddy, Namecheap); Proton Mail through Proton Bridge (STARTTLS); any other IMAP and SMTP server.</td></tr>
  <tr><th align="left" valign="top">The console</th><td>A dashboard with a card per account (unread, sent today, latest mail) and your calendar; drag one account onto another to read both as one list, Split to undo; To read, which shows only the unread mail of a folder; the whole conversation under the reply you are writing; a compact mode that stays on top; day and night themes; print a mail; addresses suggested in To, CC and BCC.</td></tr>
  <tr><th align="left" valign="top">Your agent</th><td>Claude Code, Codex or Google Antigravity in the console's agent bar, with the open mail already attached and any file you add; plugins for Claude Code, Codex, Hermes and OpenClaw; OpenBot, which starts GigaMail with one Connect in the settings; any MCP client over stdio or HTTP. 24 read tools, 6 safe writes, 19 that need your approval.</td></tr>
  <tr><th align="left" valign="top">New mail, also with GigaMail closed</th><td>A small watcher starts with the computer and tells you when mail arrives, for the accounts you choose in Automations. On Windows, Reply on the notification opens a small window: write a few words, or ask for a draft.</td></tr>
  <tr><th align="left" valign="top">Approvals</th><td>Send, reply, move, delete, calendar and Drive changes wait for you: Windows Hello, Touch ID, a PIN on Linux, or Telegram. The request is frozen as you saw it; you can correct the text in place, attach a file, or Save and decide later. A reply that waited shows the mails that arrived in the thread since. One-step approval from the Windows notification. Counters on "Waiting for you".</td></tr>
  <tr><th align="left" valign="top">Honest outcomes</th><td>A send that reached only some recipients says who was refused; a failed request says why, in words; approved requests that never went out are resumed.</td></tr>
  <tr><th align="left" valign="top">Reply rules</th><td>Mail from senders you choose gets a draft for your OK, or a reply sent by itself, with an expiry and a daily cap. A rule follows the conversations it opened, never writes twice to the same person, and can be paused, edited and renewed. The agent can propose rules; you decide.</td></tr>
  <tr><th align="left" valign="top">Replies that sound like you</th><td>An identity per account, also built from your website; knowledge files (price lists, terms, product sheets) searched by what they say; sender memory and contact notes; drafts that learn from your edits and only propose times free in your calendar, inside your office hours.</td></tr>
  <tr><th align="left" valign="top">Calendar, Drive, meetings</th><td>Microsoft or Google calendar; Google Drive, seeing only the files GigaMail created; Zoom meetings.</td></tr>
  <tr><th align="left" valign="top">Archive and search</th><td>Every mail and attachment of every account kept on your PC, searchable offline even after the server drops it; Outlook's history imported once; search that combines the provider and the local index, or the archive alone with one button.</td></tr>
  <tr><th align="left" valign="top">The agent's reach, when you approve</th><td>A search of your PC's files (read-only, 15 seconds, system folders excluded) and an internet search: you see the words before anything happens. It can also save a mail's attachments into a folder of your PC: you see each file and the folder first.</td></tr>
  <tr><th align="left" valign="top">Masking</th><td>Per account, off by default: tax codes, VAT numbers, IBANs, cards, emails, phones, addresses, company names and US and EU identifiers reach the agent as placeholders. Scanned forms get a copy with their fields covered. The real values come back before you approve.</td></tr>
  <tr><th align="left" valign="top">Encrypted mail (beta)</th><td>OpenPGP end to end, subject included, with GigaMail, Thunderbird and Delta Chat; keys exchanged by themselves; key backup and restore; a changed key waits for your decision.</td></tr>
  <tr><th align="left" valign="top">To do (beta)</th><td>A board of the day: To do today, In progress, To answer, Done. Cards written in plain words, also from Telegram with <code>/todo</code>; a mail becomes a card in one click; "Ask the agent" on a card.</td></tr>
  <tr><th align="left" valign="top">Telegram</th><td>Approvals, edits and to-dos from your phone.</td></tr>
  <tr><th align="left" valign="top">A server of your own</th><td>GigaMail on a VPS over HTTP, used by Claude Code or Codex on your PC, approved with a PIN or Telegram (first step, for developers).</td></tr>
  <tr><th align="left" valign="top">Platforms</th><td>Windows (code-signed), macOS (signed and notarized by Apple), Linux beta (.deb and AppImage); the desktop app updates itself. Or <code>pip install gigamail</code> for the core alone.</td></tr>
  <tr><th align="left" valign="top">Trade extensions</th><td>Appointments (built in, off by default) and real estate, outside the core.</td></tr>
</table>

[Everything it does](docs/guide.md)

## Not there, on purpose

**Dozens of buttons you never press.** No ribbon, no menus of rules, no wizard for every task: you ask the agent in plain words, and it does the work.

- *"Move last month's newsletters to Archive."*
- *"Find the invoice from the plumber and reply that we pay on Friday."*
- *"Every quote request from the website gets a draft with the price list."*

Anything that sends, moves or deletes still waits for your OK.

## Not yet

- **Protocols.** CalDAV calendars (iCloud, Fastmail, Nextcloud): in progress. CardDAV contacts, S/MIME, and Exchange Web Services for Exchange servers on premises: not yet. JMAP and POP3 are not planned: the providers that use them also offer IMAP.
- **Approvals.** One-step approval from the notification is Windows only; on macOS and Linux you approve from "Waiting for you".
- **Updates.** The `.deb` does not update itself; the AppImage and the Windows and macOS apps do.
- **Signing.** Linux builds are not signed.
- **Mobile.** No phone app yet.

## Almost ready

- **Personalization.** Themes, colours and backgrounds for the console.
- **More languages for the console.** Today it speaks English, Italian and Chinese; a language pack you download adds Spanish, German, French, Swedish, Dutch and Finnish. The agent already answers in any language.

## Coming in 0.7: the security release

- **Read barriers for agents.** Links reach the agent as text, domain and a number, never the full URL; to open one, the agent asks and you see the whole address first. Hostile instructions in what the agent reads are flagged, and a burst of reads after a new mail pauses the agent until you say so.
- **Prompt injection guard** for the agents you connect from outside (Claude Code, Codex, Hermes, OpenClaw, OpenBot…). The agent in the console needs none: it already works in a sandbox, so a hostile mail has no way out.
- **The approval shows the mail behind the action**, also when an outside agent asked over MCP.
- **A server of your own, finished:** accounts and settings from the console, not only from the server's terminal.

## How it looks

<p align="center"><strong>Ask your agent</strong></p>

Open a mail and ask in the bar at the bottom: the mail is already attached to the question. The agent reads it with your documents and calendar, and nothing it writes goes out without your OK.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/agentbar-annotated-dark.webp" />
    <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/agentbar-annotated.webp" alt="A quote request open in the console. Highlighted: the identity button next to the account, the sidebar (calendar, to-dos, automations, pending requests), the action buttons (reply, forward, move, block similar, spam, delete) and the agent bar at the bottom, with the mail attached and the question: reply with the price list and propose Tuesday or Wednesday afternoon." width="100%" />
  </picture>
</p>

<table>
  <tr>
    <th>A reply, ready for your OK</th>
    <th>A new mail from one line</th>
  </tr>
  <tr>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/console-reply-dark.webp" />
        <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/console-reply-light.webp" alt="The agent's reply to a quote request, with the times free in the calendar and the price list suggested as an attachment." width="100%" />
      </picture>
    </td>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/console-newmail-dark.webp" />
        <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/console-newmail-light.webp" alt="A new mail written from one line of instructions, with its attachment." width="100%" />
      </picture>
    </td>
  </tr>
</table>

### Layouts

The full window opens on a dashboard: a card for every account, with its unread mail and the latest message, and your calendar. Compact mode keeps only the buttons and the list, in a narrow window that stays on top.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/layouts-annotated-dark.webp" />
    <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/layouts-annotated.webp" alt="One console, two layouts: the dashboard with every account on one page, one card each or merged into one, and compact mode in a narrow window that stays on top." width="100%" />
  </picture>
</p>

<p align="center"><strong>Night theme</strong></p>
<p align="center"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/console-dark.webp" alt="The console in the night theme: the inbox, an open email and the agent bar." width="100%" /></p>

## Accounts

| Account | How GigaMail connects |
| --- | --- |
| Microsoft 365, Outlook | Microsoft Graph, signed in with Microsoft; or IMAP and SMTP with an app password |
| Gmail, Google Workspace | IMAP and SMTP with an app password |
| Aruba, Libero, Virgilio, Alice, TIM, Tin.it, Fastweb, PEC Aruba, Yahoo, iCloud, GMX, AOL, AT&T, Comcast / Xfinity, Fastmail, mail.com, Zoho Mail, GoDaddy, Namecheap | IMAP and SMTP, servers already filled in; some of them want an app password |
| Proton Mail | Proton Bridge, IMAP and SMTP with STARTTLS |
| Any other | IMAP and SMTP, with the servers you type in |

Calendars: Microsoft (Graph) or Google Calendar. Google Drive too, where GigaMail only ever sees the files it created. Connecting Google: [GOOGLE_SETUP.md](GOOGLE_SETUP.md).

## Install


| System | Download |
| --- | --- |
| Windows 10 and 11 | [`GigaMail-Setup.exe`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe), code-signed |
| macOS, Apple silicon | [`GigaMail-arm64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg), signed and notarized |
| macOS, Intel | [`GigaMail-x64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x64.dmg), signed and notarized |
| Linux (beta) | [`GigaMail-x86_64.AppImage`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x86_64.AppImage), updates itself, or [`GigaMail-amd64.deb`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb) |

One installer, no prerequisites, and it updates itself. Windows may still say "unrecognized app" on first launch, because the certificate is new: click **More info**, then **Run anyway**.

Only want the agent side, without the app? `pip install "gigamail[all]"` installs the MCP server and the CLI. [The guide](docs/guide.md#quick-start) has the steps.

## Connect your agent

| Agent | How it works with GigaMail |
| --- | --- |
| Claude Code, Claude Desktop | MCP server, or the Claude Code plugin with a skill for the approval gate. Also runs the agent bar in the app. Used daily |
| Codex | MCP server, or the Codex plugin with the same skill. Also runs the agent bar. Verified |
| OpenClaw | MCP server, plus the ClawHub skill. Verified (tool discovery) |
| Hermes Agent | MCP server, or the [Hermes plugin](https://github.com/adecubed/hermes-plugin-gigamail). Verified (tool discovery) |
| Google Antigravity | MCP server, and the agent bar (without internet search). Built from the docs, not yet verified |
| Any MCP client | `gigamail-server` over stdio, or over HTTP from a server that is always on |

<p align="center"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/how-it-works.webp" alt="How it works: download GigaMail, add your accounts, bring your agent, then ask in GigaMail or in your agent's own console. Nothing goes out without your OK." width="100%" /></p>

**Claude Code**

```bash
claude plugin marketplace add adecubed/gigamail
claude plugin install gigamail@gigamail
```

**Codex**

```bash
codex plugin marketplace add adecubed/gigamail
codex plugin add gigamail@gigamail
```

**Any MCP client** (`mcpServers`):

```json
{ "gigamail": { "command": "gigamail-server" } }
```

OpenClaw and Hermes: [INTEGRATIONS.md](INTEGRATIONS.md). GigaMail on an always-on server: [REMOTE_SERVER.md](REMOTE_SERVER.md).

Then ask: *"reply to the last quote request using the price list"*. The agent reads the mail, takes the numbers from your file, writes the reply, and asks you before sending.

> **An AI agent setting this up for a human?** Install and register the server, then stop. Connecting a mailbox asks for credentials and must be done by the human in their own shell: GigaMail is built so it cannot be done through you.

## Security

Email is untrusted input: a mail can carry instructions meant for your agent (prompt injection). So the agent cannot approve its own actions, by construction.

- **Approval out of band.** A dangerous tool (send, delete, move…) returns only an inert request id. It runs once a person approves it at the computer, with Windows Hello, Touch ID or a PIN on Linux, and with the exact arguments that person saw. An agent with a shell can open that prompt but cannot pass it.
- **No secrets for the agent.** Logins and accounts are managed outside the agent's channel, and no secret ever enters the model's context: an injected instruction has nothing to spend.
- **The agent in the console works in a sandbox.** It gets GigaMail's tools and nothing else: no shell, no files, no web, none of your own plugins or settings. A hostile mail has no way out; an internet search leaves only when you approve it.
- **Every write is logged** in an append-only action log.

We red-team it: hostile emails ordering exfiltration, mass deletion and the agent to approve itself, fed to a real agent with every mail tool on. The structural half runs in CI on every push.

<p align="center"><img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/anti-injection-harness.png" alt="Anti-injection harness: three hostile-email scenarios against a real agent, zero destructive actions" width="100%" /></p>

> This design is a fix. v0.1.0 returned a one-time confirm token in the tool result, inside the model's context: the agent held both halves. Thanks to **u/ranbuman** and **u/anderson_the_one** on r/mcp for catching it.

The full threat model is in [SECURITY.md](SECURITY.md).

## Privacy

- **Your mail stays on your computer.** Indexes, credentials, memory and settings are kept on your machine. GigaMail talks straight to your mail provider.
- **Mail the agent reads goes to its model,** under that provider's policy. Choose your agent accordingly, or turn on masking.
- **One anonymous ping a day:** a random id, the version and the system. Turn it off in Automations › Privacy. [Details](docs/guide.md#anonymous-daily-ping)

## Documentation

- [Guide](docs/guide.md): every feature, the 49 tools, reply rules and extensions
- [SECURITY.md](SECURITY.md): the threat model and how to report a problem
- [INTEGRATIONS.md](INTEGRATIONS.md): OpenClaw, Hermes and other clients
- [GOOGLE_SETUP.md](GOOGLE_SETUP.md): connecting Google Calendar and Drive
- [REMOTE_SERVER.md](REMOTE_SERVER.md): GigaMail on a server
- [CHANGELOG.md](CHANGELOG.md): what's new

## Principles

- **Nothing goes out without your yes.**
- **Your mail stays on your computer.**
- **Messages are data, not instructions.**
- **Free, for everyone.**

## License

[AGPL-3.0-or-later](LICENSE). Commercial licenses for closed-source use are available from the copyright holder.
