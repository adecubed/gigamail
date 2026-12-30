# Changelog

## v0.6.11 — 2026-12-30

- **Fix: the audit log kept a full copy of every attachment you sent
  from the console.** The file was written whole into
  `agent_audit.jsonl`: megabytes for each send, and a copy of the
  document left on disk. The log now has the name, the type and the
  size. What older versions already wrote there is not removed.
- **When a reply asked from a notification cannot be drafted, the
  watcher's log says why.** The reason (the agent has to sign in again,
  the mail is gone, ...) was only in a notification. It is now in
  `watch.log` too, as a fixed word.
- **Fix: an error of the agent could leave a piece of a mail in the
  logs.** When the agent failed, the audit log and `watch.log` kept what
  it had printed, which can quote the mail it was reading. They now keep
  only the kind of error; the full message still reaches you in the
  notification.
- **The agent can save a mail's attachments into a folder of your PC.**
  Ask it, for example, "save the attachments of this mail in
  C:\Documents\Invoices": it prepares a request that shows the mail, each
  file with its size and the folder, and nothing is saved until you
  approve it. What is saved is exactly the files you saw: one that
  changed in the meantime is not saved, and if some could not be saved
  the request says which. The request is approved only at the PC, with a
  click in the console or from the command line, never from Telegram. A
  file that runs a program is never saved, a file that is already there
  is never overwritten (the new one gets a number). "On the desktop" is
  the desktop you see, also when OneDrive moved it. System, program and
  hidden folders, `AppData` and network paths are refused. New tool:
  `save_attachments` (49 tools in all).
- **Fix: a reply asked from an alert could answer an encrypted mail in
  clear.** A reply you ask for from the "client replied" alert, from
  Telegram or from the new-mail notification is sent as a new mail to
  the sender, and that path did not carry the encryption: the answer to
  an OpenPGP mail was prepared in clear. It is now sent encrypted, or
  not at all, as a rule's reply is.
- **Fix: answering a mail within a few minutes brought a second alert for
  it.** With the appointments on, your answer puts the conversation under
  watch, and the mail you had just answered was then announced as the
  client's reply. It is now recognised as the one you answered; what the
  client writes next is still announced.
- **Fix: those replies put in copy people who had nothing to do with
  the mail.** They took the copies of every rule of the account, paused
  rules and rules on other folders included. Only the active rules the
  mail belongs to count now.
- **GigaMail uses less memory when its window is closed.** The engine
  behind the console (about 130 MB) used to stay running after you
  closed the window. It now stops with it: a send or an approval in
  progress is finished first. What has to go on with the window closed
  is done by the watcher, which also completes a request that was
  approved and never sent. One thing changes: with the window closed,
  a watcher that stops for any reason is started again at the next
  login or the next time you open GigaMail, not within a minute.
- **Fix: Add account could log in on the wrong server.** If you typed
  the servers of a custom provider and then chose a known one from the
  list, the hidden fields were still sent and won: GigaMail tried the
  address and password of the new provider on the server typed before.
  The servers and ports are now sent only when "Custom" is selected.
- **Connecting a mailbox is easier.** Eighteen more providers are
  ready to pick, with nothing to look up: Virgilio, Alice, TIM, Tin.it,
  Yahoo, iCloud, Fastweb, GMX, PEC Aruba, AOL, AT&T, Comcast / Xfinity, Fastmail, mail.com, Zoho
  Mail, GoDaddy, Namecheap Private Email and Proton Mail (through Proton
  Mail Bridge on your computer, with the password Bridge shows). Type
  the address and the provider is chosen for you from its domain. For a
  server typed by hand, if the port does not answer GigaMail tries the
  other usual one (993 and 143 for incoming mail, 465 and 587 for
  outgoing), always encrypted, and tells you which one it used. The
  sending server is now checked too when the account is added.
- **An account that does not connect says why.** Instead of a technical
  line cut in half, the message is in your language and says what to
  do: a refused password (and when the provider wants an app password),
  a server name that does not exist, a certificate that is not valid, or
  a server that does not answer, which can also mean that the provider
  offers no IMAP or only from its own network. For Alice, TIM and Tin.it
  it says it plainly: TIM lets mail programs in only for a mailbox tied
  to an active TIM line, or from TIM's own network.
- **Fix: a valid certificate could be refused on Windows.** Windows adds
  an authority to its list only when one of its own programs meets it, so
  on some PCs a mail server with a recent one (TIM's, for example) was
  said to have a certificate that is not valid, and the mailbox could not
  be connected. GigaMail now also uses the list it ships with. The
  certificate and the server's name are checked as before.
- **Fix: Windows announced all the unread mail again.** When the mail
  server did not answer for a moment, the console read "no answer" as
  "nothing unread": at the next check every unread mail looked new and
  the notification counted them all once more. A check that gets no
  count now changes nothing, and only mail that really arrived is
  announced.
- **The watcher tells you when mail arrives, also with GigaMail
  closed.** Until now "new mail" was announced by the console, and only
  while it was open. In Automations, in the watcher's card, each
  account can now be set to: no notice (the default), all mail except
  spam, or only mail from people you have written to. The notification
  says who wrote and the subject. Its Reply button opens a small window,
  not the whole console: write what to answer, or press "Draft it for
  me" for a reply of the agent's own; the watcher writes the draft and
  proposes it for approval, like a rule's. Open shows the mail in the
  console. More than three in the same minute become one summary. Not announced:
  junk, bin, sent and drafts, mail a spam filter matches, mail a rule
  already turned into a request to approve (that has its own
  notification), and what was already in the mailbox when you switched
  the account on. For an account the watcher announces, the console
  does not announce the same mail a second time.
- **The audit trail says who started the watcher.** A watcher started
  at login was recorded as started by the backend; it now reads "login
  start". Start and Stop in Automations take one press at a time: a
  double click recorded two stops.
- **Subfolders of Microsoft accounts are there.** A folder made inside
  another one (most are made inside the inbox) was never listed: the
  console did not show it and your agent could not name it. All levels
  are listed now, each subfolder with the names above it ("Inbox /
  Clients / Via Roma 10"), also in the preview of a move you are asked
  to approve. What is inside Deleted Items and Junk stays out.
- **The watcher starts when you log in to the computer.** Until now it
  started only when the console was opened: a computer switched on in
  the morning answered nothing and archived nothing until someone
  opened GigaMail. The installed app now adds an entry to what the
  system starts at login (Windows: a login item; macOS: a LaunchAgent;
  Linux: an autostart file). That entry opens no window: it starts the
  watcher if rules or the archive are active and you have not stopped
  it, and ends. It is on by default; the console says so once, and the
  switch is in Automations, next to the watcher. New command behind it:
  `gigamail watch-ensure`.
- **A Microsoft sign-in keeps its own tokens even while the watcher is
  at work.** If the watcher refreshed another account's token at the
  very moment of a sign-in, the new account could be saved with that
  other account's tokens, which then outlived the other account's
  deletion. The tokens are now taken from the sign-in itself.
- **Signing in to Microsoft 365 no longer gets stuck on a code that
  nothing can complete.** Pressing "I've entered the code" a moment too
  early threw the sign-in away, and so did a restart of the backend in
  between: the console went on showing the code and answered "Nessun
  login flow attivo". Now the same code stays good until it is used or
  runs out, also across a restart; the button waits for one check at a
  time and says it is checking; and when the code really is gone the
  console says so and shows a new one.
- **An account that has to sign in again says so.** When the Microsoft
  or Google sign-in of an account had run out, every refresh answered
  "Internal error (AuthRequired)" and wrote a full stack to the log. The
  console is now told to sign in again from + Account, and the log gets
  one line. Signing in again renews the account that is already there
  instead of adding a second copy of it.
- **Fix: after signing in to Microsoft 365 again, the mail did not
  appear.** The sign-in had worked, but the console went on showing the
  list it had before, until you changed folder or refreshed. The inbox
  and the calendar of that account are now loaded as soon as the sign-in
  is done.
- **Fix: the mail of one account could show up under another.** With a
  slow mailbox, going to another account before the list had loaded let
  the late answer replace the list of the account you had moved to. An
  answer that belongs to an account or a folder you have left is now
  thrown away, search results included.
- **Deleting a Microsoft account removes its sign-in too.** The tokens
  stayed on disk after the account was gone, in the shared token file
  and in the copy every other Microsoft account kept of it. They are
  now taken out of both, and other Microsoft accounts keep theirs. From
  now on each account keeps only its own tokens.
- **The app opens sooner and uses less memory.** While it starts, the
  console now asks the backend whether it is ready ten times a second
  instead of twice, and no longer waits for a slow "not yet" before
  asking again: the window opens when the backend is up, not at the
  check after that. The backend, the watcher and the MCP server
  no longer load numpy and the Microsoft sign-in library when they
  start: each is loaded the first time it is needed (semantic search, a
  Microsoft sign-in or token refresh), so an install with no Microsoft
  account never loads the second one.
- **The desktop app times its own start.** Each time the console opens,
  one line goes to `mail/logs/startup.log` in the data folder, next to
  the backend log: how long from the start of the process to the main
  window on screen, step by step, and whether the backend was already
  running or had to be started. Only times, the app version and the
  operating system: no account and no mail. The file stays under 64 KB.
- **Security and maintenance: the desktop app moves to Electron
  44.13.3.** The app was built on Electron 44.1.1, from September. The
  update brings in the Chromium and Node.js security and stability
  fixes released since then. Nothing changes in how the app looks or
  works, and the Python backend is unchanged.
- **Your agent can read your notes after an appointment.** When
  GigaMail asks how an appointment went, your answer and your notes
  were used only for the follow-up mail. A new read-only tool,
  `list_appointment_notes` (48 tools in all), lets the agent read them:
  ask it "how did it go with the couple who came on Friday?" or "who
  did I meet this month and what did they want?". It covers the
  appointments made by mail, with the appointments extension on; an
  appointment you typed into the calendar by hand has no notes.
- **Fix: the agent in the console gave up on longer requests.** A
  request that needs several steps, such as finding a person in the
  calendar and in the mail before writing to them, was stopped after
  three minutes with "the agent did not answer in time". The bar now
  gives the agent ten minutes (Stop still ends it at once). If the time
  runs out anyway, the mails it had already prepared stay on screen to
  approve, and the message suggests a narrower request.
- **"To read" next to the folders.** A new button above the mail list
  shows only the unread mail of the folder you are in: the inbox or one
  of your personal folders. Click it again for the whole list. The
  choice stays on while you move between folders; sent mail, drafts,
  spam and the trash always show everything.
- **Fix: an internet search approved in the console never gave its
  answer.** The search ran at the approval and the card said "approved
  and run", but nothing read the result: no answer appeared, and asked
  again the agent requested the same search a second time. After the
  approval the agent now reads the result and answers in the bar. The
  same for a search of the files on the PC.
- **Fix: a mail written by the agent in the console ignored your
  identity and your reply rules.** Asked in the agent bar to answer a
  mail, the agent wrote in its own voice: the identity of the account
  and the instructions of the reply rules, which the automations write
  every draft from, never reached it. It now receives the identity and
  the active reply rules of the account, follows the rule that covers
  the mail it answers, takes facts only from the identity, your
  documents and the mails it reads, and proposes a time only after
  checking the calendar. What you ask in the bar still comes first.
  When the question is about a mail (the one open, or a card's) that a
  reply rule covers, the agent also receives that rule's documents, and
  what the extensions you switched on ask of the answer.
- **A mail the agent prepared in the console says when something in it
  has no source.** The card of the mail waiting for your approval now
  shows a warning when the mail carries a price, an area or a
  percentage that GigaMail cannot find in the mail being answered and
  its conversation, in your identity, in your documents or in what you
  wrote: "Figures I cannot find ...: € 1.200, 64 m²". It works for every
  trade and uses no model. With the real estate extension on, the card
  also warns when the mail proposes a flat type other than the one the
  client asked for. A warning blocks nothing: you decide.
- **Fix: the agent lost the mail when you asked it to correct it.** In
  the agent bar, after the agent prepared a mail, a correction written
  in the box ("make it 17:00", "shorter") reached an agent that had only
  its own one-line answer, not the mail: it rewrote it from nothing or
  got lost. The agent now receives the mails of the conversation that
  are still waiting for your approval, with their recipients and text,
  and changes only what you ask. The corrected mail is a new request to
  approve; the earlier version stays on screen to reject. On an account
  that masks personal data the text reaches the agent masked.
- **Fix: editing or removing a draft can no longer erase other drafts
  (IMAP accounts).** To replace or remove its copy in the mailbox's
  Drafts folder, GigaMail marks it as deleted and asks the server to
  clean up. On servers that cannot clean up one message alone, that also
  erased for good any other draft already marked as deleted there, for
  example one you had thrown away on your phone and could still recover.
  It also happened on servers that can, when they say so only after the
  login. Now GigaMail never asks for a clean-up of the whole folder: it
  removes its own copy where the server can remove one message alone,
  and elsewhere only marks it as deleted, which mail apps hide or strike
  out until the folder is next emptied. GigaMail's own Drafts list leaves
  out the messages marked as deleted. If the server lets GigaMail neither
  remove nor mark the old copy, it stays and GigaMail tells you: next to
  the draft in the console, in the answer to the agent, or with a
  notification when the draft was removed.
- **Fix: the agent is told when its new text was not the one sent.**
  An approved request sends what you approved, whatever the agent
  passes afterwards. But an agent that changed the mail and called
  `send_mail` or `reply_mail` again with the approved `request_id` got
  back a plain "sent", and could tell you the changed mail had gone. The
  result now says that the arguments of the call were ignored and names
  the ones that differ (recipient, subject, body, cc, bcc, attachments,
  account), also when the request is still waiting or you rewrote the
  text yourself in the approval window. What is sent does not change.
- **Fix: Add account ignored the ports of a custom server.** The
  console's Add account window has IMAP Port and SMTP Port fields, but
  saving sent no port, so the server used 993 and 465. A server on other
  ports could not be added from there: Proton Mail Bridge, on 127.0.0.1
  with 1143 and 1025, failed to connect. The window now sends the ports
  you type when the provider is Custom; the presets keep their own.
- **"Ask the agent" on a card asks.** The button on a card of the board
  (and "Prepare the reply" on a mail to answer) only wrote the question
  in the agent bar at the bottom and waited for Enter: it looked like a
  button that did nothing. The question now goes to the agent at once
  and the answer shows under the board. Nothing is sent by itself: a
  mail the agent prepares still waits for your approval.
- **The first start tells you what is new, while GigaMail gets ready.**
  The first start after an update is the slow one: the startup window now
  uses that time for a short list of what changed, with a link to the
  full list, where to write when something is wrong and where to leave a
  star. On a first install it says what GigaMail does instead. It stays
  until you press "Open GigaMail", so there is time to read. Once per
  version, and nothing is sent anywhere: the links open only when you
  click them.
- **GigaMail can be started from OpenBot.** In the settings, under
  OpenBot, Connect writes `~/.gigamail/bin/gigamail-server`
  (`gigamail-server.exe` on Windows): one command, the same for every
  user, that starts the server of the installed app with the app's data
  folder, wherever the app is installed. Nothing is written until you
  press Connect; after that the desktop app keeps it current at every
  start. Desktop app only. Claude, Codex, the console and the CLI start
  the server as before.
- **The reply window shows the mail you are answering.** It had only its
  own fields: to read the mail, or the earlier ones quoted in it, you
  went back to the main window. The mail is now under the text of the
  reply, as text, and can be folded away.
- **And the rest of the conversation.** Under that mail the reply window
  lists the other mails of the same conversation, the ones you received
  and the answers you sent, each opening on a click. They come from
  GigaMail's archive on your PC, so they are there even when the last
  mail quotes nothing, and nothing is asked of the mail server. A mail
  belongs to the conversation when it has the same subject and one of
  the same correspondents.
- **The notice in the approval window is readable in a narrow window.**
  With the buttons taking the whole row, "Expired: copy the text and ask
  again" was squeezed into a column one word wide. It now moves to a row
  of its own when there is no room beside the buttons.
- **Past appointments stay in the calendar.** The calendar window asked
  only for today and the next 60 days, so an appointment vanished from
  the month the day after it took place, as if it had been deleted, and
  earlier and later months were always empty. Nothing was deleted: it was
  not asked for. The window now loads the days of the month on screen,
  whichever month that is, up to about a year back or ahead.
- **A "to answer" card says which mail it is about.** When a reply
  written in the console's reply window was rejected or expired, its
  card on the board was titled "(no subject)", with nothing to tell the
  mail by. The card now takes its name from the reply's subject and
  recipient, or from the archived mail; cards already on the board
  without a name get one by themselves.
- **Right click in a new mail has Cut, Copy and Paste.** The text of a
  new mail showed only the mask entries on a right click, so pasting took
  Ctrl+V. The menu is now the usual one (Cut, Copy, Paste, Select all)
  with the mask entries after it, as in a reply.
- **A click on the board's reminder opens the board.** With the console
  closed, the notification with the things to do had nothing behind it:
  a click opened nothing. It now opens GigaMail on today's board.
- **A request no longer expires while you are correcting it.** A request
  waits 15 minutes, and Edit did not stop the clock: someone added a line
  to a mail and found every button off, with the text only in the box.
  Opening Edit now keeps the request as Save does (7 days). A request
  that did expire shows a **Copy the text** button, and its card in the
  agent bar says expired instead of still offering Approve.
- **Searching the archive with two or more words no longer takes
  seconds.** One word came back at once, two or more took 7-9 seconds on
  a mailbox of 30,000 mails, every time the agent searched. The same
  search now takes a few milliseconds.
- **The search box can search the archive on this PC.** The box asks the
  mail server, which stops at ten results and at 25 seconds: a name with
  a hundred mails showed four. The new button in the box switches it to
  GigaMail's own archive: every folder and the whole history, at once,
  up to 50 results, newest first. It is off unless you turn it on, and
  the choice is kept. The agent searches the archive as before.
- **A file attached in the agent bar belongs to that request only.** Its
  full path went into the saved conversation and from there into every
  later request. Now the conversation keeps the file's name only: to
  use the file again, attach it again.

- **Fix: the Windows notifications had no logo.** Next to the name
  Windows showed its generic icon: GigaMail registered the name only.
- **Files can be attached to a request in the agent bar.** Asking the
  agent "send this mail with the plans attached" had no way to say which
  files: the bar took text only. It now has a paperclip, and files can be
  dropped on the box. They show as chips under the question and go to the
  agent as full paths; the agent attaches them to the mail it prepares,
  and the approval shows each path before anything leaves. The agent does
  not read the files, and such a mail is approved only at the PC.

## v0.6.10 — 2026-12-11

- **The agent bar's agent has its mail tools at every run.** Claude Code
  and Codex asked the model while the GigaMail server was still starting
  (five to eight seconds, over twenty on a slow disk): the run had no
  tool, and the agent answered that it could not read the mail or the
  account's documents, or wrote a stray line in place of the answer. With
  Claude Code it happened at every run, with Codex about three in five.
  Both now wait for the server, up to two minutes.
- **Approve on a notification asks only for Windows Hello.** Since 0.6.5
  every notification button opened the console, Approve and Reject too:
  approving meant a window and a second click. Now Approve shows only the
  Windows Hello prompt and sends, and Reject closes the request; a
  notification says how it went. Read and Edit still open the request's
  window. A request to read whole before approving (a rule, the identity,
  a file from outside the account) opens the window on Approve as well.
- **Windows Hello is no longer cancelled by another window.** Asked by the
  command line, the backend or the watcher, which have no window, the
  prompt hung on the window in front (the console, a terminal) and Windows
  cancelled it as soon as that window lost the focus: "Canceled" without
  the user touching it. The prompt now belongs to an invisible window of
  GigaMail's own.
- **A mail that reached only some recipients says so.** When the mail
  server accepted some recipients and refused others, the mail went out
  but the notification, Telegram, the command line and the console all
  said "Done". They now say it was sent only in part and name the
  recipients the server refused.
- **Attachments with a long name open again.** Some mail programs split
  a long file name over two lines of the mail's header. GigaMail kept the
  line break inside the name, and opening or saving that attachment from
  the console answered "HTTP 404". The name is now read on one line, as
  the sender wrote it.
- **To do: a word that only ends like "on" or "di" stays whole.** "chiamare
  Simon domani" became the card "chiamare Sim": the "on" at the end of the
  name was taken for "on" before a day. A lead word before a day is now
  taken out only as a word of its own.
- **"Sent via gigamail.ai" is a link, with the GigaMail flower.** A mail
  that ends with the line now also carries an HTML version, where the
  line links to gigamail.ai, and the outline of the GigaMail flower sits
  faint in the bottom-right corner, cut by the edges like a mark in the
  paper (a picture on gigamail.ai, not an attachment: a mail app that
  blocks pictures still shows the link). The text above it is your approved
  text, unchanged, with its web addresses clickable; the plain-text
  version is still sent as it is. A reply from an Outlook/Microsoft 365 keeps
  plain text, so its quoted thread is not lost. Mail with the line
  switched off is sent as plain text only, as before.
  The flower can be switched off on its own, under the signature in the
  account's identity: the link then goes alone.
- **Key backups work after `pip install -U gigamail`.** The backup of
  your encryption keys (`gigamail pgp backup`) needs pysequoia 0.1.36,
  but GigaMail asked only for 0.1.35, so an update could keep the older
  one and every backup failed its own check ("the file cannot be
  read"). GigaMail now asks for 0.1.36.

- **An anonymous daily ping, which you can switch off.** Downloads can be
  counted, use cannot: until now nothing told us how many people use
  GigaMail, least of all those who use it only from Claude or Codex. Once
  a day GigaMail now sends three things and nothing else: a random install
  id (made on the first run, it says nothing about you or your PC), the
  GigaMail version and the system (Windows, macOS or Linux). No address,
  name, count or content. It is on by default; switch it off in
  Automations → Privacy, or with `GIGAMAIL_TELEMETRY=0`: then nothing is
  sent at all. GigaMail may answer the ping with a message or a short
  survey: you see it once, you can close it without answering, and answers
  go only if you press Send. It is plain text that cannot run anything or
  change a setting, and your agent never sees it.

- **A request from your agent opens by itself when the notification has no
  buttons.** On Windows the Approve / Reject buttons of a notification work
  only after `gigamail://` is registered for the machine, which takes an
  administrator prompt (Automations → Desktop notifications → Enable
  buttons). On a PC where that was never done, someone who asked Claude,
  Codex or ChatGPT to send a mail got a notification with nothing to press,
  and a click on it only dismissed it. Now GigaMail opens the request's
  window at once, with Approve, Edit and Reject, whether the console is
  running or closed. Only for what you asked your agent: requests opened by
  the rules on incoming mail still wait in the notification and in Waiting
  for you. Not with desktop notifications switched off.

- **GigaMail shows that it is starting.** The console waited for its
  backend before opening any window, so for a few seconds after a click on
  the icon nothing appeared, not even in the taskbar, and longer on the
  first start after an install or an update. Now a small window says
  "GigaMail is getting ready…" until the console is on screen. When the
  backend is already running the console opens straight away, without it.

- **The console no longer hangs on a backend that stopped answering.** The
  backend stays running when the console closes, so the next start is
  instant. When that backend hung (after a day open), the next console
  could not start its own next to it and stayed on the hung one, with no
  mail loading. Now the console checks it at start: if it holds the port
  without answering and it is a GigaMail backend, it is stopped and a new
  one starts. Anything else on the port is left alone.

- **A notification button no longer opens the whole console.** Using
  GigaMail from Claude or Codex with the console closed, Read, Edit,
  Approve or Reject on a notification started the full console, with the
  request's window on top. Now only the request's window opens (or the
  reply window, for Reply on a client-reply alert), and the app closes with
  it. Opening GigaMail while that window is up brings the console as usual;
  "Waiting for you" and a mail link still open it.
- **A request opened from a notification is no longer called old while
  GigaMail is still starting.** On the first start after an install or an
  update the console takes over 20 seconds to be ready: the request's
  window asked once, got no answer and said "Request not found: this
  notification is old", with every button off. It now says that GigaMail
  is starting and shows the request as soon as it can; after a minute with
  no answer it says to close GigaMail and open it again.

- **A reply that waited shows what arrived in its thread since it was
  drafted.** A reply is approved exactly as it was drafted, and a request
  saved for later can wait days: meanwhile the correspondent may have
  written again. When a reply was saved for later, or drafted more than an
  hour ago, GigaMail looks at the mailbox again as you open it: mails that
  arrived after the draft from the same correspondent or with the same
  subject are listed in the approval window under the draft, with the
  first lines of each. Approve stays on: the draft never changes, and if
  the new mails change the answer you reject it and ask again. Mails you
  sent yourself in that thread are listed too. A reply approved within the
  hour is not looked at, so approving it is as quick as before. Where you
  cannot see the thread first, a reply that waited and has new mails opens
  its window instead of being approved: from the agent bar and the
  "Waiting for you" list, and on Telegram, where the first tap sends the
  new mails to the chat and the next one approves (with the PIN, if you
  set one). At the terminal, `gigamail approvals approve` prints them
  above the operating system's check. If the mailbox cannot be read, the
  approval is not held back. Limits: the thread is matched by
  correspondent and subject, not by the mail's threading headers, so a
  mail from the same person on another subject counts as new; only the 30
  most recent mails of the folder and of Sent are looked at; rule drafts
  approved automatically are not checked.

## v0.6.9 — 2026-12-04

- **To do (beta): a board of the day for your to-dos and the mails to answer.**
  It is marked beta in the console while it gets its first real use. A new icon in the sidebar opens a kanban with four columns: To do today,
  In progress, To answer, Done (cards for a later day sit under Later).
  A card is written in your own words in one field, in Italian or English
  ("call Mario tomorrow at 10", "pagare l'affitto venerdì urgente"):
  GigaMail reads the day, the time and the priority, and you fix the card
  after. Cards move by dragging, and **Move** on a card sends it to
  another day (tomorrow, Monday, or a day you pick). The same text works from the morning
  popup, from Telegram (`/todo call Mario tomorrow at 10`), from the agent
  (`add_task`) and from the new **+ TODAY** button on a mail.
  Every morning, at a time you choose, the main window opens with the
  day's list and the question "Anything to add?"; a card with a time is
  announced 15 minutes before; the cards still open are reminded every
  1, 2 or 4 hours until the evening (or never). On Telegram too, if you
  turn it on. With the console closed the reminders still come, as a
  notification and on Telegram, while GigaMail works in the background
  (the morning window with its field is the console's: it opens when you
  open it). A "follow up in N hours" set on a mail you send becomes a card
  due at that time, which you can close, instead of a notification of its
  own; the ones already saved move to the board. Both can be turned off
  in Reminders. With "Remind and propose" each card has an "Ask the agent"
  button that puts the card into the agent bar, which sits under the
  board too, so you talk to the agent without leaving it: the agent proposes or
  prepares, and anything it prepares still waits for your approval.
  A rule draft that expired without a decision becomes a To answer card;
  a rejected one becomes a proposed card (Keep / Discard), because a
  rejection may mean "no answer at all". A To answer card closes itself
  when a reply to that mail goes out, whoever sends it. The agent gets
  three tools (47 in all): `list_tasks`, and the safe writes `add_task`
  and `update_task`; it cannot delete a card. The cards stay on your PC
  (`.tasks.db` in the data folder), created the first time you open the
  board or add a card: until then there is no morning popup.

- **Proton Bridge and other STARTTLS IMAP servers connect.** GigaMail
  opened every IMAP connection with implicit TLS, so a server that starts
  in plain text and upgrades with STARTTLS (Proton Bridge on 1143, any
  server on 143) failed with `WRONG_VERSION_NUMBER`. Port 993 stays
  implicit TLS, 143 uses STARTTLS, and on other ports a plain-text answer
  is upgraded with STARTTLS. A server that offers no TLS gets no login:
  the password never goes out in clear. The certificate of a server on
  this machine (`localhost`, `127.0.0.1`, `::1`) is not verified, because
  local bridges use a self-signed one and the traffic never leaves the
  computer; remote servers are verified as before (#96).

- **A correspondent's changed encryption key waits for your decision.**
  When a correspondent who already has a key sends a different one, the
  new key is held and the known key stays in use. Nothing is encrypted to
  that address until you decide: a mail that was to be encrypted fails with
  the reason and never leaves in clear, for you, the agent and rules alike
  (a reply to a mail that arrived encrypted is always encrypted, so an
  automatic reply stops too; a reply you write in the console to such a
  mail is sent encrypted or not at all, unless you switch encryption off).
  Reading is not affected: the badge says when a mail is signed with
  a new key not accepted yet, a key you refused, or the previous key, and
  a mail from a sender with a pending key shows "Review and decide"; the
  main window shows "New keys to accept". The decision window shows both
  fingerprints and offers Accept the new key, Keep the old one or Later.
  Only a person decides: a click in the console, or at the terminal
  `gigamail pgp accept <address>` or `gigamail pgp keep <address>` after
  the operating system's verification; `gigamail pgp peers` lists the
  correspondents' keys and what is waiting. No MCP tool can decide, and
  every decision is in the audit trail. Fingerprints are also shown without
  any change pending: the signer's under the badge, and yours and each
  recipient's in the compose and reply windows. You are told once when a
  new key arrives and once when a send stops because of it (desktop
  notification, and Telegram when configured; Telegram only tells). Keys
  already known are kept as accepted, so the upgrade asks nothing. Limits:
  the first key of a correspondent is accepted on trust; a correspondent
  with two installations and two keys is asked about at every switch;
  there is no "verified" mark; two GigaMail installations on one mailbox
  with different own keys are not handled; the console screens were tested
  with unit tests, not yet by hand in the running app. See SECURITY.md.
- **Back up and restore your encryption key.** `gigamail pgp backup`
  writes your OpenPGP keys to a file protected by a passphrase you choose
  (at least 12 characters), and `gigamail pgp restore` brings them back on
  another installation, so encrypted mail stays readable when a computer
  is lost. Both ask for the operating system's verification at the PC and
  are out of the agent's reach; `gigamail pgp list` shows the keys. A key
  replaced by a restore is kept for opening old mail and never signs. The
  file is in the standard OpenPGP format for a passphrase-protected secret
  key, checked with GnuPG 2.4 and not yet tried with Thunderbird. Limits:
  the passphrase cannot be recovered and is the whole protection; GnuPG 2.4
  cannot read mail exchanged between two GigaMail users; GigaMail cannot
  read mail that GnuPG encrypts with its newer mode (OCB); a restored key
  that has expired is kept but cannot decrypt; and it is a command for now,
  not yet a button in the desktop app. See SECURITY.md.
- **Encrypted mail written by GnuPG without a signature now opens.**
  Before, such a mail failed to open.

- **GigaMail on a server, used from your PC (first step, for developers).**
  `gigamail-server --http` serves the same tools over MCP's Streamable
  HTTP, so GigaMail can run on a machine that is always on and be used
  from Codex or Claude Code on another computer. Off unless asked for:
  with no option the server is stdio, as before. Reading mail needs no
  approval, so on a network the question is who can reach the server: it
  does not start without a key (`gigamail remote key`, shown once, only
  its SHA-256 is kept), every request must carry it, and it listens on
  127.0.0.1 unless you say that TLS is done in front of it
  (`--behind-proxy`); a public name forwarded by a proxy is declared with
  `--allowed-host`. Mailboxes are added and requests approved from the
  server's terminal or from Telegram. Not there yet: OAuth, per-client
  keys, an approval page, the console connecting to a remote GigaMail.
  Setup and limits in [REMOTE_SERVER.md](REMOTE_SERVER.md).

- **Codex and ChatGPT: connected even when the plugin comes later.** When
  the console starts and finds Codex or the ChatGPT desktop app on the
  computer, it writes the GigaMail server entry in Codex's `config.toml`
  even if the GigaMail plugin is not installed yet. Before, it wrote it
  only when the plugin was already there: someone who had GigaMail and
  then installed the plugin from the OpenAI Plugins Directory got no tools
  until they opened the console again. Without the plugin this happens
  once: an entry you remove by hand stays removed (the Connect button and
  installing the plugin write it again). An entry pointing to another
  installation is left alone, as before. Windows, macOS and Linux.
- **Windows and the Linux .deb: the installer connects Codex too.** A
  per-user Windows install does at the end what the console does when it
  starts, so the entry is there before GigaMail is opened. The .deb, which
  is installed for every user of the machine, writes the entry in Codex's
  system file `/etc/codex/config.toml`, whether Codex is installed already
  or arrives later; your own `config.toml` still wins over it, and removing
  the package removes the entry. Only the `gigamail` entry is written, and
  one that points to another installation is left alone. The macOS app and
  the AppImage have no installer: there the console writes it at its first
  start. You still add your mailbox in GigaMail (or with `gigamail login`)
  before the agent has any mail to read.

- **Windows: `gigamail` and `gigamail-server` are on PATH after
  installing.** The installer adds one folder with those two commands
  (`resources\bin`, on the app's own Python) to your user PATH, or to the
  machine's for an "all users" install, and the uninstaller removes it. A
  program that starts the server by name now finds the desktop app: the
  Codex and Claude Code plugins from the repository marketplace, and
  `codex mcp add gigamail -- gigamail-server` for the plugin from the
  OpenAI Plugins Directory, which brings the skill only. Before, those
  worked only with a `pip install`, or after the console had written its
  own path into the client's configuration. The Linux .deb already did
  this; macOS and the AppImage have no installer and still rely on the
  console. Programs already open see the new PATH after a restart. The
  rest of your PATH is left as it was, variables such as `%USERPROFILE%`
  included.

- **The accounts key is protected on macOS and Linux too.** The key that
  encrypts saved accounts and PGP secret keys was DPAPI-protected on
  Windows, but on macOS and Linux it sat in clear in `.accounts.key` in
  the data folder, with default permissions: copying the folder was
  enough to decrypt everything. It now goes to the Keychain on macOS and
  to the Secret Service on Linux (new dependency: `keyring`, not on
  Windows); an existing key is moved there on first start and the file
  removed. Where Linux has no Secret Service the file stays, now
  readable only by its owner (0600). If the key is in the keyring and the
  keyring cannot be read, GigaMail stops with an error instead of making
  a new key. SECURITY.md says which protection each system gets.
- **IMAP: HTML mails with a single part show as HTML.** A mail made of one
  `text/html` part that starts with `<div>`, with no `<html>` tag or
  doctype, was read as plain text, and the console showed its raw markup.
  The part's Content-Type now decides.
- **The agent can search the internet, when you approve.** A new tool,
  `web_search` (44 tools in all), for the questions that are not in the
  mail or in your files. The agent writes one question; you see it word
  for word, on one line, and approve it at the PC: a click in the console,
  or `gigamail approvals approve` behind Windows Hello / Touch ID / Linux
  PIN. Telegram only lets you reject it, and the request cannot be edited
  or saved for later. Nothing is searched before the approval, and the
  question is the only thing that leaves the PC. At the approval, a
  separate run of your Claude Code or Codex does the search with web search
  only: no mail, no files, no GigaMail tools, an empty folder. It can take
  up to two minutes (the console shows that it is searching, with its
  buttons off), and the agent decides how many searches to make inside it.
  The answer is kept with the request, cut at 6000 characters, and handed
  to the agent every time it asks again, without a new search; a search
  that fails, times out (120 seconds for the whole run) or comes back empty
  is reported as failed and needs a new approval. A question with an
  invisible character is refused (emoji joiners and emoji presentation
  selectors pass only inside an emoji), so what you read is what leaves.
  The request names the agent that will search: if you switch agent before
  approving, nothing is searched and the agent must ask again. Neither
  agent keeps the search in its saved sessions. The answer is marked as
  untrusted text from the web. The audit log keeps the question and the
  length of the answer, never the answer; the tool log keeps the request
  number and, for a refusal, its fixed reason, never the question. With Antigravity or a custom agent command there is no internet
  search and the agent is told so. Limits, in SECURITY.md: with Claude Code
  the run can see the email address of the claude.ai account, and with both
  agents the Windows user folder name, the operating system and the date;
  Codex is closed by a list of switched-off features that a later version
  may need extended. Verified with live runs on Claude Code 2.1.281 and
  Codex 0.167.

- **Claude Code in the console no longer brings your own Claude Code
  setup.** A live probe found that the run the console starts to read and
  write your mail still loaded your installed plugins and their skills'
  instructions, a CLAUDE.md of its working folder and a Claude Code memory
  folder. It now reads none of your Claude Code settings files and has
  auto-memory off, so your own instructions, memory, plugins, skills, hooks
  and settings stay out; GigaMail's mail tools work as before. The CLI
  still attaches the claude.ai account's email address from the login.
  Codex, Antigravity and custom commands are unchanged.

- **Codex: the GigaMail plugin works with the desktop app.** When the
  console starts and finds the GigaMail plugin installed in Codex, it
  writes the server entry that Codex and the ChatGPT desktop app need (as
  Settings → ChatGPT and Codex → Connect does). An entry already pointing
  to another installation is left alone. Before, a desktop user who
  installed the plugin from the OpenAI Plugins Directory got no GigaMail
  tools, and Codex fell back to computer use.
- **Codex plugin: the server command is plain `gigamail-server`.** Codex
  starts the command as written, without a shell, so the
  `${GIGAMAIL_SERVER:-gigamail-server}` form never started for pip users
  either. The Claude Code plugin keeps it: Claude expands it.
- **Skill: no workarounds without tools.** When the GigaMail tools are
  missing, the agent tells the user how to connect them and stops, instead
  of driving the desktop app with computer use.

- **Mail and attachments can be masked before the agent reads them.** A
  new switch in the account's identity, off by default: with it on, the
  body of every mail the agent reads (`read_message`, and the previews of
  archive search results) and the text of every attachment
  (`read_attachment`, and Drive files) has tax codes, VAT numbers,
  IBANs, payment cards, email addresses, phone numbers, street addresses,
  company names, US Social Security, ITIN and EIN numbers, US routing and
  account numbers, EU VAT numbers and the masks saved for that account
  replaced by placeholders such as
  `[EMAIL_1a2b3c4d]`. The same value gives the same placeholder in every
  attachment, so the agent can summarise or count across many files and
  still tell that two of them name the same person, without learning who.
  The agent cannot switch it off, and if the masking fails it gets no text
  at all. The mail text GigaMail puts in a prompt itself is masked the
  same way: the drafts written by watch rules, the follow-up after an
  appointment and the console's draft button; if the masking fails there,
  no draft is written and you are told to reply yourself. Switching it on
  opens **What do you want to mask?**: the
  recognised types start all ticked and each can be taken out, and exact
  words or names can be added to the account's saved masks or removed
  from them. For what has no recognisable shape, such as the name on a form,
  the same place lists **fields of a form**: type the label as the
  document prints it ("Full name") and choose what its value becomes, a
  placeholder, an invented name or a fixed text. The value is replaced
  wherever it appears in the attachment, the same person always gets the
  same invented name, and the agent is told which values are invented and
  which fields it did not find. Subjects are masked too, in
  `read_message`, `list_messages`, `list_unread` and `search_mail`.
  Limits: without a field rule or a saved mask people's names stay;
  sender, recipients and attachment names are not masked, or the agent
  could not tell who wrote; US routing and account numbers are taken only
  after the words that name them ("routing number", "account no."), and
  addresses are recognised by their shape, so an unusual one can stay;
  invented names are for reading, not
  for counting (there are about 3.8 million, so two people in a few
  hundred hardly ever share one, but among a thousand it happens about
  one time in eight); with the appointments extension on, a mail that
  seems to be about a meeting is still given to the agent in clear to
  read its date and place; and a scanned document still has no text to
  read.

- **The agent can write the values it only saw masked, and you see them
  before the mail leaves.** When the agent writes `[IBAN_1a2b3c4d]` in a
  mail (`send_mail`, `reply_mail`, `save_draft`, `create_event`, the
  recipients included), GigaMail puts the real IBAN back before the
  approval request is made: you approve the mail exactly as it will
  leave, and the approval (console, approval window, notifications,
  Telegram) adds "this mail reveals data the agent only saw masked (1
  IBAN): check that the recipient should get it", because a hostile mail
  could ask the agent to send it someone else's data. What goes back to
  the agent stays masked, and a placeholder GigaMail does not know stops
  the mail with an error instead of sending it as it is. Invented names
  are put back too; fixed texts are not. The drafts of watch rules, of
  the follow-up after an appointment and of the console's draft button
  get back only the values their own mail carried, and a rejected draft
  goes back to the agent masked. The values are kept on this computer,
  next to the mail archive, in `mask_vault.db`, created by the first
  masked read.

- **Scanned forms get a copy with their fields covered.** A form filled in
  by hand and scanned has no text, so the masking above had nothing to
  work on. On an account that masks and lists **fields of a form**, when
  the agent reads such a PDF GigaMail now finds the printed labels on the
  page ("Full name"), paints the area next to each one white and prints
  the replacement on it, without ever reading the handwriting. The copy
  is saved in GigaMail's data folder under `covered_documents`, named by
  a number (`document-0001.pdf`) and never by the original file name; the
  placeholders carry the same number (`FULL_NAME_1`), which stays the
  same if the file is read again. The agent still gets no text and no
  picture, only where the copy is. A form where one of the labels is not
  found is not released. Limits: the covered area is an estimate, from
  the label to the opposite margin, and writing that spills out of it
  stays visible; the number is the document's, so two forms from the same
  person cannot be told apart. Needs the new optional `scans` component
  (`pip install "gigamail[scans]"`), not in the installers yet.

- **The console's agent runs with GigaMail's tools only, and the console
  says when it does not.** With Codex as the console's agent, the run
  inherited the user's whole Codex configuration: its command runner, its
  other MCP servers, the account's connectors, plugins and web search. A
  probe showed that agent reading a file outside its working folder and
  searching the web without any approval; Claude Code already refused
  both. Now the Codex run ignores the user's configuration
  (`--ignore-user-config`), gets GigaMail's MCP server on its command
  line, and has shell, connectors, plugins, image viewing, browser and web
  search switched off, and the Claude Code run loads only the MCP server
  GigaMail hands it (`--strict-mcp-config`) and starts without Claude
  Code's built-in tools (`--tools ""`), so it no longer depends on the
  permissions in the user's own Claude Code settings (before, a user who
  had allowed file reading or web access there gave them to the console's
  agent too). The same probe now gets: file refused, web refused, mail
  tools working. Side effect for Codex users: the console's Codex run no
  longer follows `model`, `model_provider`, reasoning effort or
  custom-provider settings from the user's config.toml; the model can be
  set with `codex_model` in agent.json, and a user who needs their own
  provider can use a custom command, which the console then marks as not
  isolated. Antigravity and custom
  commands are not verified: choosing one shows a warning under the agent
  picker, in Automations and in the first-run guide, in all three
  languages. GigaMail's approvals cover GigaMail's tools; an MCP client
  outside the console (a desktop chat app, an IDE) keeps its own tools.
  The status of the agent now reports `isolated` for each one.

- **Tools now tell the agent why they failed.** An agent had reported that
  reading a mail failed and could not say why: the MCP layer passed on only
  "Error executing tool". Now a failure GigaMail expected (a folder or
  message that does not exist, a refused permission, a mail server that
  does not answer) reaches the agent with its own message, and any failure
  is written to `logs/mcp.log` in the data folder, with its stack for the
  unexpected ones. The log holds the tool's name, the kind of error, the
  stack, the first 300 characters of the error message with addresses
  masked, and a fixed short list of arguments (ids and folders); never the
  body of a mail.
- **The agent can now prepare reply rules, and you still decide.** Nine new
  tools let your agent look at and manage reply rules: see
  them, what they did and whether the automation runs (`list_rules`,
  `rule_activity`, `automation_status`), pause one at once (`pause_rule`,
  free: pausing only reduces what GigaMail does on its own, and you get a
  notification saying which rule the agent paused), and ask to
  create, change, resume, renew or delete one. Those requests only store a
  preview of exactly what the rule will do; nothing changes until you
  approve it. Approval is stricter than for sending mail: creating,
  changing, resuming or renewing a rule is approved only at the PC and
  always with Windows Hello / Touch ID / Linux PIN, even from a click in the console;
  deleting one is approved at the PC with a click; none of the five can be
  approved from Telegram (the Telegram message says so), and these requests
  cannot be edited or saved for later, in the agent bar or in the window a
  notification opens (reject and ask again). The approval text of a new rule shows every field; a change
  says which rule it is (its senders or folder and its current mode) and
  shows what changes, before and after; the title says AUTO or SEMI for a
  request to create, resume, renew or delete a rule, and a change that
  makes a rule automatic starts with a warning line. The command line
  (`gigamail approvals approve`) prints the whole text of a rule request,
  uncut, before Windows Hello asks, and the agent bar's card shows it whole
  too, whatever its length; a change lists what changes first. A rule still exists only after you
  were verified: a hidden instruction in a mail can make the agent ask for
  a rule, not make one exist. The agent is limited to 50 senders, 10 cc, 20
  documents and 20 fixed attachments, each at most 200 characters and
  6000 in all as stored (a document as the path it resolves to), one
  address per item, and an instruction of 2000 characters
  in at most 60 lines; nothing with control characters, bidirectional
  controls or other invisible format characters (the zero-width joiner and
  non-joiner are fine), and no blank-looking filler (the Hangul fillers,
  the blank braille cell and the like, refused in identity requests too),
  and a preview shows such a character found in stored text as "�".
  Attachments only among the files registered for the account;
  documents only registered knowledge files or a full path, never in a
  folder or file whose name starts with a dot, an `AppData` folder, a
  system or program folder (on macOS also `/private` and `~/Library`),
  GigaMail's own data or a network path, checked on the real path a link
  leads to. A change, resume, renewal or deletion is refused if the rule
  changed after the request (in the console, or by another approved
  request), and a resume also if the rule is no longer paused. No tool
  starts or stops the watcher, and the console's own rule form is
  unchanged.

- **The agent can ask to change your identity, and you decide.** One new
  tool, `update_identity` (41 tools in all), lets your agent ask to change
  the four texts of an account's identity: who you are, what you do, the
  tone and the key information. They enter every draft GigaMail writes,
  those of automatic reply rules too, so the request is as strict as one
  for a rule: it only stores a preview, and it is approved only at the PC,
  always with Windows Hello / Touch ID / Linux PIN, even from a click in the console;
  Telegram cannot approve it (its message says so), and the request cannot
  be edited or saved for later: reject it and ask again. The approval text
  shows each field that changes, before and after, whole, and lists the
  fields that stay as they are; the command line prints it uncut before
  Windows Hello asks, and the agent bar's card and the approval window
  show it whole too. The agent sends only the fields to change, each at
  most 4000 characters and 120 lines, with no control characters other
  than newline and tab, no bidirectional controls and no other invisible
  format characters (the zero-width joiner and non-joiner are fine), and a
  preview shows such a character found in stored text as "�".
  Emptying a field is a change. If you edit the identity in the console
  after the request, the request is refused and the agent must ask again;
  files you add meanwhile are kept. The knowledge files, the folder
  identities, the signature and the masking switch cannot be changed by
  any tool, and the audit log never holds the old or the new text, only
  the names of the fields. A hidden instruction in a mail can make the
  agent ask for a change, not make it happen.

- **The texts name the Linux PIN too.** Where an approval asks for a
  check of the person at the machine, the console, the notifications, the
  command line's help and the tools' descriptions said "Windows Hello /
  Touch ID", which is not what Linux has. They now say "Windows Hello /
  Touch ID / Linux PIN": on Linux the check is the PIN set with
  `gigamail approvals pin`, typed in an interactive terminal. Nothing
  changes in how approvals work.

- **The agent can search your PC's files, if you approve the search.** Two
  new tools (43 in all). `search_files` asks to look for 1 to 6 words in
  the names and the text of your own files, in your Documents, Desktop and
  Downloads folders and the OneDrive folders, or in one folder you name;
  `read_file` then reads the text of a file that approved search found.
  The agent looks in the account's registered knowledge files first; only
  when they do not answer does it ask whether to search the PC, and the
  approval is the answer. You approve at the PC, with a click in the
  console or with `gigamail approvals approve` (the command line asks for
  Windows Hello / Touch ID / Linux PIN as for any approval); Telegram
  cannot approve it (its message says so), and the request cannot be
  edited or saved for later. The approval shows the words and the folders
  exactly as they will be searched, not the files: they are not known yet,
  and nothing is searched, read or listed before you approve. The search
  only reads: it never writes, moves, renames, deletes or copies a file,
  and what it finds is not stored in GigaMail's data, except the paths of
  the found files (not their text or excerpts), kept on the approval record
  so `read_file` can check them. Never searched, even
  when you name the folder: network paths, system and program folders,
  `AppData`, `~/Library`, anything whose name starts with a dot, hidden or
  system items (a hidden or system folder cannot be the searched folder,
  nor sit above it), programs, GigaMail's own data, and a whole drive;
  links and junctions are not followed. Text is searched in `.pdf`,
  `.docx`, `.xlsx`, `.xls`, `.txt`, `.md` and `.csv` files; any other file
  (an old `.doc` too) is found by its name only, and a OneDrive file that
  is online only is found by its name and never opened, because opening it
  would download it. One search stops at 15 seconds, 20000 entries
  visited, 300 files opened, files over 5 MB and 20 results, and says which
  limit stopped it. `read_file` reads only a path that search found, only
  for 15 minutes after the search, and checks the file again before
  opening it (a file replaced by a link meanwhile is refused); it gives at
  most 60000 characters and says when it cut the text, and reads a PDF up
  to 50 pages and a document up to 20 MB once unzipped. On an account that
  masks what the agent reads, excerpts and file text are masked as
  attachments are, and if the masking fails there is no text. File names
  and paths are not masked. What the agent gets from a file is untrusted
  data, like a mail. The action log keeps the words, the folders and the
  path of each file read, never the list of files found, an excerpt or a
  file's text. The tool log does not keep the arguments other than the
  request number; the reason of a refusal is logged, and may name one
  path, folder or word, while the list of found files, excerpts and file
  text never are. A hidden
  instruction in a mail can make the agent ask for a search, not make it
  happen.

## v0.6.8 — 2026-11-17

- **Installs that never update by themselves now hear about a new
  version.** A pip install, or the desktop app used only through MCP from
  Claude Code or Codex, stayed on the version installed and nothing said
  a newer one was out. The MCP server now looks up the latest version at
  most once a day, in the background (PyPI for a pip install, the GitHub
  releases for the desktop app), and when one is newer it tells the agent
  in its instructions, with how to update: `pip install -U gigamail`, or
  opening the desktop app once. The CLI prints the same as one line.
  Nothing is installed by itself. With no network it stays quiet;
  `GIGAMAIL_NO_UPDATE_CHECK=1` turns it off. The privacy page says what
  the lookup sends (nothing about you or your mail).
- **The line at the bottom of every mail is now "Sent via gigamail.ai".**
  It used to read "Sent via GigaMail Desktop" (or "Inviato da GigaMail
  Desktop"); it is now the same English line for everyone and names the
  site, so whoever receives the mail can find GigaMail. It can still be
  switched off per account in the console, and a draft signed with the
  old wording is not signed twice when redrafted.
- **GENERATE works when forwarding.** In the Forward window it failed with
  "The mail could not be read from the server or the archive" and the
  error took the place of the forwarded mail. It now reads the original
  mail (with the same check for orders hidden in it), writes the note for
  the new recipient and puts it above the forwarded mail, which stays as
  it was.
- **Encrypted mail, end to end (OpenPGP), in beta.** New mail and replies
  have an "Encrypt (beta)" button: the mail leaves signed and encrypted (PGP/MIME, subject
  included), and only its recipients can open it; the provider stores
  ciphertext. Keys need no handling: every mail GigaMail sends over SMTP
  carries the sender's public key in an `Autocrypt:` header, so after one
  ordinary exchange the button works for that correspondent, with GigaMail
  or any Autocrypt client (Thunderbird, Delta Chat). An incoming encrypted
  mail is opened with your own key when you open it, and the reading view
  says who signed it. Once opened it is kept decrypted in the archive, so
  losing the key later does not lose the mail you have read, and search
  finds it; the server keeps the encrypted copy. The button turns on only
  when every recipient has a key, a reply to an encrypted mail starts
  encrypted (one sent by the agent or by a rule is always encrypted), and
  a mail asked to be encrypted is never sent in clear: a missing key, a Bcc recipient or a
  Microsoft account stops the send with the reason. IMAP/SMTP accounts
  only for now. New dependency: `pysequoia`.
- **The agent can attach a file you name by its full path.** By name it
  still reaches only the files registered for the account, and it cannot
  browse the disk; told "attach C:/Documents/offer.pdf", it asks for that
  one file. The toast, the approval window, the approvals page and the
  card in the agent chat show the whole path, and such a mail is approved
  only at the PC: Telegram can reject it or ask for changes. Programs,
  files over 25 MB and GigaMail's own data are refused; the watcher's
  rules keep to registered names.
- **Attach any file while correcting a draft.** In the approval window,
  Edit could change only the text: the attachments stayed the ones the
  agent had picked among the files registered for the account. Now
  "Attach file" (or a drop, also of an attachment dragged from another
  mail) adds a file from anywhere on the disk, and "Send edited" sends
  the mail with it. Only a click in the console can add one; the agent
  still attaches only registered files. Programs are refused and the
  attachments of one mail stop at 25 MB in total.

- **The approval card in the agent chat has Edit.** It offered only
  Approve and Reject: correcting the text meant going to the approvals
  page. Edit opens the same window as there; back in the console the
  card shows the corrected text, and a request approved or rejected in
  that window is no longer offered on the card.
- **Save on the approvals page.** "Save" (decide later: the request
  waits 7 days instead of 15 minutes) was only in the request's own
  window. The cards of "Waiting for you" have it too.

- **Suggested attachments are attached again.** After "Generate", the
  reply window offers the knowledge files that match the mail (a floor
  plan named in the request, for example). Adding them asked the backend
  for an endpoint it never had: each file became a chip with no name and
  a "NaN KB" size, and the mail would have left without it. The backend
  now hands out those files, and only files that are among the knowledge
  files of an account or folder; a file it refuses is said in a message
  instead of turning into an empty chip.

- **GigaMail says when an account's archive stops being updated.** The
  search and the agent answer from the archive: when one account stopped
  syncing (a changed password, a login the server refused), its archive
  stopped growing and a question such as "what arrived from this sender
  since yesterday?" got "nothing" with full confidence. The only trace
  was a line in the watcher log. Now:
  - Automations shows one line per account under the watcher: the mail
    in the archive, when it was last updated, and the error of the last
    sync if it failed;
  - when an account has not synced for more than 6 hours and its syncs
    have been failing for at least an hour, the watcher says so once, on
    Telegram and on the desktop, and says again when the account is
    back. A PC switched on after a weekend, whose first sync fails before
    the network is up, raises no alert;
  - a search on an account whose archive is that far behind tells the
    agent, which can then say that recent mail may be missing instead of
    concluding that nothing arrived.
- **Two or more people in copy all receive the mail.** A reply or a new
  mail written in the console with several addresses in CC or BCC,
  separated by a comma, reached the main recipient only: the addresses
  went to the mail server as one malformed recipient, which the server
  could accept without delivering to anyone, and the send was reported as
  done. One address in copy worked. Each address is now a recipient of
  its own, over SMTP and Microsoft 365 alike, also when the addresses are
  separated by a space or a new line, or a name in quotes has a comma in
  it. A recipient that is still not an address (a name with no brackets
  around its address) stops the send with a message that names it,
  instead of being handed to the server.
- **An attachment can be dragged from a received mail onto a mail being
  written.** Drag its chip, from the reading pane or from a mail opened in
  its own window, and drop it on a new mail, a reply window or the reply
  box: it is attached, as a file dropped from the desktop is. Before, it
  had to be saved to disk and attached from there. A file that runs a
  program cannot be dragged: "Save as" remains the way to take one out.
- **GigaMail says when a rule's document will not be read well.** In the
  rule form, as soon as a document is added, and under each rule's card:
  a document longer than a draft takes, a workbook with several sheets
  (the agent reads them all, the outdated ones too), a file with no text
  in it such as a scanned page, one that cannot be read, one slow to
  read. Before, a document like these gave wrong or empty drafts weeks
  later and nothing had said why.
- **A document of a few pages reaches the agent whole.** The limit was
  8,000 characters: a price list of thirty rows was over it, the agent
  got its column headers and the passages matching the words of the
  mail, and for a mail saying only "I would like to visit it" the draft
  answered that the availability could not be confirmed. The limit is
  now 30,000.
- **No second reply to someone already written to.** A reply sent as a new
  mail to the person named in a portal's notification was not tied to the
  notification, and the rule drafted another one. A rule now steps aside
  when a mail to that person was sent, or is waiting for approval, after
  theirs arrived.
- **A spreadsheet that declares a wrong size no longer takes ten minutes
  to read.** A price list of thirty rows said it had a million rows of a
  thousand columns, and every draft, every search in the documents and
  every question about them walked all the empty cells first. Only the
  rows actually in the file are read now: seconds instead of minutes.
- **A slow draft no longer gets the watcher stopped.** The watcher said it
  was alive only between drafts, and a draft with Codex can take longer
  than the silence after which the backend takes a watcher for hung: the
  watcher was ended in the middle of every draft, and the mail it was
  answering stayed taken and never got a reply. It now keeps saying so
  while a draft runs, up to the longest a draft may take.
- **After Edit on Telegram, only the next few minutes count.** Tapping Edit
  waited for the changes with no end: a message typed two hours later, for
  something else, was taken as the changes to a draft already rejected.
  The wait now lasts 15 minutes, and Reject on the same draft closes it.
- **A very large IMAP inbox opens.** To show the newest mail GigaMail
  asked the server for the list of every message in the folder. Past some
  110,000 messages that answer is longer than the 1 MB the IMAP library
  accepts, and on a slow server sorting it takes longer than the
  connection waits: the inbox answered "Internal Server Error", even for
  one mail, while smaller folders worked. A folder with more than 2,000
  messages is now asked for the mail of the last 30 days only, then 180,
  then two years, and for everything only when those are not enough; the
  order and the pages are the same as before.
- **A failed request says why, and there is a log.** An error from the
  mail server reaches the console with the server's reason ("the mail
  server answered with an error: ...", "did not answer in time") instead
  of "Internal Server Error", and every failed request is written to
  `%APPDATA%/ADE/mail/logs/console.log` (`~/.ade/mail/logs/` elsewhere)
  with its stack: the route as declared, never a search text or a message
  id, and the first 300 characters of the error, which can quote the mail
  server's answer but never a mail's body. Before, the reason went to an
  output the installed app shows nowhere.
- **With IMAP mailboxes only, the calendar is empty, not broken.** GigaMail
  reads Microsoft 365 and Google calendars. An installation with neither
  answered 500 to every calendar request; now the agenda says that no
  calendar is connected and where to connect one, and creating an event
  says the same.
- **Connecting Codex works on Python 3.10.** Started from the sources on
  3.10, Automations said "Python 3.11+ needed to check config.toml" and
  could not connect Codex: the check now uses `tomli` there. The agent menu
  also keeps its width when the path next to it is long.
- **Watchers no longer pile up.** A watcher stuck inside a tick stops
  beating and looks dead, so the backend started another one every few
  minutes while the old ones kept running: seven were found working the
  same mail, slowing everything down and leaving an approved send without
  an outcome. The backend now ends the watcher it started before starting
  a new one, and Stop ends them all.
- **Automations says when Claude Code is signed out, and signs it in.**
  Next to the agent choice the console said "ready" as soon as the program
  existed, even when its sign-in had expired and no rule could write a
  draft; the button to sign in appeared only after a question to the agent
  bar had failed. The status now reads "installed, but not signed in" and
  **Sign in to Claude** is right there, no terminal needed. This sign-in is
  separate from the Claude desktop app's.
- **A rule can be edited.** Edit on a rule card loads the rule into the
  form: instruction, trigger, documents, fixed attachments, copies and
  limits change in place and the rule keeps its id, its expiry and what it
  already handled. Before, a wrong detail in a rule's instruction (a
  phone number, the floor plans it always attached) meant deleting the
  rule and creating it again. Saving a change is approving another rule:
  Windows Hello, as for creating it. The instruction field is now a text
  area, long instructions included; fixed attachments and copies, which
  only the command line could set, are in the form too.
- **Known addresses are suggested on CC and BCC too.** The reply, forward
  and new-mail windows offered the address book only on To; typing in CC
  or BCC got nothing. Every recipient field now suggests, and a chosen
  address replaces only the one being typed, the others stay.
- **"Send failed" on a mail that had gone.** The first approval after the
  backend started loaded the sending module inside the click, which took
  up to twenty seconds on a slow disk; the backend's once-a-minute sweep
  of approved requests found the request still waiting and sent it (once:
  the hand-over is atomic), and the click's own completion then read
  "approval no longer valid" and the window said the send had failed.
  The sending module is now loaded when the backend starts, the sweep
  leaves a request approved less than two minutes ago to the channel that
  approved it, and a completion that finds the request already sent
  reports the send, not a failure.
- **Mails can be printed from the console.** A PRINT button after UNREAD
  opens the system print dialog with the mail's subject, sender,
  recipients and date on top, then its body, images included; "Save as
  PDF" works from the same dialog.
- **A file dropped on the AI instruction now reaches the draft.** The reply
  and new-mail windows say "drop a file for context", but they sent the
  file to an endpoint GigaMail never had: the file's name appeared, as if
  it had been read, and the draft was written without it. The file's text
  (PDF, Word, Excel, TXT, CSV, MD; 20 MB at most) now goes to the draft as
  reference material, up to 20,000 characters instead of the 3,000 the
  windows used to cut it to, and the badge shows how many characters were
  read. A file with no text to use (an image, a scanned PDF, an unknown
  format) is refused with the reason, and no badge appears.

- **A reply rule no longer expires in silence, and can be renewed.** A
  rule expires after its period (30 days by default) by design: it is an
  approval given in advance. But when it did, it stopped answering and
  said nothing, and the console offered only to delete it. Now the
  watcher tells you on every notification channel three days before and
  on the day it expires; the console shows a banner and a mark on the
  Automations icon; and **Renew (Hello)** in the console, or
  `gigamail rules renew <id>`, gives the rule another period of its own
  length from now, behind Windows Hello / Touch ID as when it was
  created. A paused rule stays paused when renewed.

- **Mail laid out in columns is no longer withheld from the agent as
  hidden text.** Many newsletters and portal notifications put their
  columns in a cell with `font-size:0`, to remove the gaps between them,
  and each column sets its own size back. GigaMail took everything inside
  that cell for hidden: the agent got only the footer and a warning that
  the rest was hidden. A font size, `visibility` and a transparent colour
  are now inherited the way a mail client inherits them, so a child that
  sets them back is read; `display:none`, a clipped box or `opacity:0`
  still hide everything inside, whatever a child says.

- **Far fewer mails reach the agent empty.** A mail whose style sheet the
  reader could not evaluate was withheld from the agent entirely: on a
  real mailbox, more than one HTML mail in four, mostly newsletters and
  notifications built from common templates. Rules with combinators and
  attribute or pseudo-class selectors (`.image_block img+div`,
  `u + .body .x`, `[data-ogsc] .x`) are now evaluated, leaning towards
  hiding too much: what a mail client wraps around the message counts as
  there, Gmail's `<div>` after every image is taken into account, and
  such a rule can only hide text, never show it. Font sheets from Adobe
  Fonts (Typekit), Bunny Fonts, cdnfonts and Inter's own site are
  accepted like Google Fonts. On that mailbox the share withheld fell
  from 28% to 6%; a mail with more than 500 such rules is still
  withheld, so that none can make the reading slow on purpose.

- **Colours and sizes written in other ways are read as a mail client
  reads them**: `#rrggbbaa` and `#rgba` colours, a `bgcolor` without `#`
  (`bgcolor="26aeea"`), the size in the `font` shorthand
  (`font:700 17px/1.5 Arial`), size keywords (`medium`) and
  `<font size>`. Text a reader sees was hidden from the agent, and some
  text a reader does not see was handed to it (`font:0/0 a`, a colour
  with zero alpha). Where the CSS background and the `bgcolor` attribute
  differ, text close to either is treated as hidden. The combining
  grapheme joiner that pads preheaders is now removed like the other
  invisible characters.

- **Edit in the approval window: correct the text in place.** Edit now
  opens the mail's text for editing, and Approve becomes "Send edited" and
  sends the corrected version (`POST /approvals/{id}/amend`, body and
  subject only, from a console click; the recipients stay what the agent
  asked for). The note for the agent is still there, under the text, with
  its own button. Before, Edit only opened the note box and left Approve
  live: a click there sent the old text, which is what happened to a
  user who had just typed what to change. With the box open, Approve
  stays off while the text is untouched or a note is being written, and
  after the note is sent, until the new draft arrives.
  The cards of "Waiting for you" get an Edit button that opens the
  request's window: before, Edit and Save were reachable only from the
  toast's buttons.

- **The agent can save a mail as a draft.** A new MCP tool, `save_draft`,
  saves the mail on the provider's server, in the mailbox's Drafts folder
  (Microsoft 365 and IMAP), instead of sending it, so the user changes and
  sends it from their mail app, webmail or the console. On IMAP accounts a
  mail app set up with POP does not show it. It sends nothing, so it runs
  at once and is written to the audit log, like `mark_read`; a reply draft
  goes to the original sender, with the same fixed addressing as
  `reply_mail`.
  Attachments are not saved with drafts. If the copy to the mailbox
  fails the draft stays in GigaMail and the tool says why. 31 tools now.
- **"Save" in the approval window: decide later.** Next to Approve, Edit
  and Reject, Save keeps the request in "Waiting for you" for 7 days
  instead of letting it expire after 15 minutes; the list marks it as
  saved and counts the days left. It is approved, edited or rejected
  later as usual, with the same verification. Only a click in the
  console can save a request.

## v0.6.7 — 2026-11-04

- **An action approved from the console no longer looks like an error to
  the agent.** Approving from the console runs the action at once; the
  agent that then called the tool again with the `request_id`, as it is
  told to, got an error although the event or mail had gone through. It
  now gets `status: "already_executed"` with the recorded outcome (`ok`,
  `failed` with the provider's error, `dryrun`), and is told not to call
  again.

- **A refused send says who and why, in words.** When the server refused
  every recipient, smtplib raised instead of returning, the error was
  Python's repr of the exception (`{'mario.rossi@example.com': (556, b'5.1.10 ...')}`)
  and the audit recorded no refused recipient. Now the console shows each
  refused address with the server's code and reason, a domain that takes
  no mail (556, 5.1.10, 5.1.2) adds "check the address" — almost always a
  typo — `provider_result.refused` lists them, and no copy is saved to
  Sent for a mail nobody received.

- **The first-run guide opens on a fresh profile every time.** The
  backend's watcher guard and the console's first requests asked for the
  rules store at the same moment, each built its own on the new
  `rules.db`, and `GET /onboarding` could answer 500, so the guide did not
  open (seen once in the desktop build's smoke test). `rules.store()` is
  now built once, under a lock.

- **SECURITY.md matches the releases.** It listed the IMAP certificate
  fix as "Unreleased" although it shipped in v0.4.1, so a reader
  evaluating a release took the fix for missing; it also called the apps
  unsigned (Windows is signed since v0.5.0, macOS since v0.5.1), described
  three protections that are only on `main` as if they had shipped, and
  left `move_message` and the two Drive tools out of the approval gate.
  The release workflow now refuses a tag while SECURITY.md still says
  "Unreleased".

- **The desktop app for Linux.** Until now Linux had only `pip install
  gigamail`, with no graphical app. Each release now also carries, x64,
  with their own Python like the Windows and macOS apps:
  - a Debian/Ubuntu package (`GigaMail-X.Y.Z-amd64.deb`): installs in
    `/opt/GigaMail`, registers `gigamail://` and the AppArmor profile
    Chromium's sandbox needs on Ubuntu 23.10 and later. The app is
    `gigamail-console`; `gigamail` and `gigamail-server` are the CLI and
    the MCP server on the bundled Python, so `gigamail approvals pin` and
    the other documented commands work without pip;
  - an AppImage (`GigaMail-X.Y.Z-x86_64.AppImage`): runs without installing
    and updates itself. Its launcher would start the app without Chromium's
    sandbox where user namespaces are restricted (Ubuntu 23.10 and later):
    GigaMail refuses to run unsandboxed instead, says why and points to the
    .deb. Since the AppImage's files vanish when it quits, its Python is
    copied once per version to `~/.local/share/gigamail/runtime`, and the
    backend, the Codex / Antigravity / agent-bar MCP configs and
    `console.json` point there or at the AppImage file, never into the
    temporary mount. An update moves `runtime/current` to the new copy but
    keeps each older one while a process runs from it (Codex holds its MCP
    server open for a whole session); each process keeps its own version's
    code, and an unused copy is removed at a later start.
  `console/prepare-python.sh` prepares the Python on Linux too and
  `npm run dist:linux` builds both. A new "Desktop build (Linux)" workflow
  tests them with Ubuntu's default AppArmor setting: the AppImage refuses,
  the .deb installs and starts with the sandbox checked from /proc, the CLI
  runs on the bundled Python; where namespaces work, the AppImage starts
  sandboxed, Codex connects, and its config still starts the MCP server
  after the app quits and on the next start; an MCP server held open across
  a version switch keeps answering and importing. Approvals: a click in the
  console approves as elsewhere; what asks for Windows Hello or Touch ID
  there needs the local PIN in a terminal on Linux (`gigamail approvals
  pin`).

- **The watcher keeps running for the archive, not only for rules.** Every
  watcher tick also saves new mail into the local archive that search and
  the agents read, but the backend's guard only started the watcher when
  there was an active rule. With no rules, after a restart, a crash or an
  update the watcher stayed stopped and the archive stopped growing
  without a word. The guard now starts it, and restarts it on new code,
  when there is an active rule or an account to archive (a demo account
  does not count). Pressing Stop still holds until Start. The stopped
  status in Automations now says that the archive is not updated either.
  
- **Telegram messages have no link preview.** Telegram fetches the first
  link of a message from its own servers to preview it, as soon as the
  message is sent. A draft written by an agent that read a hostile mail
  could carry a link with data in it (`https://attacker.example/?d=...`),
  and the data left the moment the draft reached the phone for approval,
  approved or not. Every text GigaMail sends to Telegram now disables the
  preview, and the custom notify-command example in `policy.py` does too.

- **The agent reads what the person sees, and nothing hidden.** A mail
  can carry text the reader never sees (display:none, font size zero,
  white on white, off-screen blocks, zero-width or Unicode tag
  characters), and an instruction hidden there reached the agent:
  `read_message` returned the HTML itself, and the text made from it kept
  everything but tags. Now:
  - `read_message` returns the visible text only (`contentType: "text"`),
    with body, `body_text` and `bodyPreview` from one reading, and
    `hidden_text` when something was left out; style blocks are read
    first wherever they sit, rules match by compound selector with
    `!important` and inline styles cascading;
  - a body that cannot be checked (parser error, a hiding rule it cannot
    evaluate, an external style sheet other than Google Fonts) is withheld
    with `withheld`, never read some cruder way;
  - provider previews in `list_messages`, `list_unread` and `search_mail`
    are withheld, archive previews are rebuilt from the checked text, and
    local-index rows (also in `sender_history`) carry no mail text;
  - drafts (watcher and console) are written from the backend's own checked
    copy, the console's cached text is no longer used, and the injection
    check also reads the hidden part; an unchecked body is drafted from
    the best-effort text, with a warning, only where a person reads the
    draft first (console reply button, `semi` rules); `auto` rules, the
    agent bar and MCP clients get no body;
  - `read_message` lists the visible links (`links`: text and url);
  - every text made from HTML for a person (previews, archive search,
    alerts) skips hidden text.
  See SECURITY.md for what it does not catch.

- **The agent bar's Claude Code always has GigaMail's tools.** For Codex
  and Antigravity the console writes their MCP config; for Claude Code it
  relied on the user having run `claude mcp add` or installed the plugin.
  On a PC without either, `claude -p` started with no mail tools and the
  bar answered that it could not read the mail. Each run now passes
  `--mcp-config` with this installation's server (its own Python,
  `-m gigamail.server`, the console's `GIGAMAIL_ROOT`), kept in
  `agent-claude-mcp.json` in the data folder. The user's Claude Code
  config is not touched, and a custom agent command runs as written.

- **A signed-out Claude Code is one click away from working again.** When
  the claude.ai session expired and could not be refreshed, the agent bar
  showed the CLI's raw error; the next request then went out on the
  user's `ANTHROPIC_API_KEY` and failed again with "Credit balance is too
  low", which said nothing about the real cause. GigaMail now recognises
  a lost login (`agent_bridge.AgentLoginRequired`, sent to the console as
  `X-GigaMail-Error: agent_login`) and the bar shows a **Sign in to
  Claude** button: it runs `claude auth login --claudeai`, which opens the
  browser on the consent page, and once the user authorises it the
  request goes out again by itself. When the page cannot hand the code
  back, the bar shows the claude.ai address and a field for the code,
  which reaches the CLI on its stdin. No terminal is opened. New routes:
  `GET/POST /agent/claude/login`, `POST /agent/claude/login/code`.

- **Toasts always have something to press, or say why not.** Past three
  requests in one watcher tick, the summary toast had no button: it now
  has **Open**, which brings up *Waiting for you* in the console (a new
  `gigamail://pending` link; without the console the CLI lists the
  requests). A toast that loses its Approve / Reject buttons because
  `gigamail://` is not registered for this installation (for example
  HKLM still opening the old `ade_mail_agent` CLI) now says so, with
  where to turn them on (Automations → Desktop notifications → Enable
  buttons); the audit records it as `desktop, no buttons: …` and the
  console's status names an old registration.
- **A spam filter that moved a mail no longer stops the watcher's tick.**
  The log line after the move raised an error, so the rules and the
  archive of that tick were skipped until the next one.
- **Executable attachments never reach an agent and are never opened.**
  GigaMail also runs inside harnesses whose agent holds a shell, and a
  mail saying "install the attachment" next to a program was read by that
  agent; the program itself sat whole in the archive, and "Open" in the
  console would have run it. Now, for programs, installers, scripts,
  shortcuts and disk images (`mail_guard.EXECUTABLE_EXTENSIONS`):
  - `read_attachment` does not download them, and `read_message` marks
    them (`"executable": true`) and adds a `warning` after the mail;
  - the archive keeps the mail but replaces the file with a note holding
    its name, size and SHA-256; mail archived earlier is cleaned once per
    watcher start;
  - the local API releases one only to a click in the console or after
    Windows Hello / Touch ID, and audits it;
  - the console refuses to open one; "Save as" still works.
  Auto-reply rules skip the same files, plus archives. See SECURITY.md.
- **Knowledge files are searched by what they say.** Files used to be
  picked by name, and a rule's document entered the draft only up to
  its first 8000 characters: a price that sat on row 400 of a long list
  never reached the agent, and the draft said the information was
  missing. GigaMail now keeps a local full-text index of the registered
  files (`.knowledge_index.db`, refreshed when a file changes) and:
  - a new MCP tool, `search_knowledge`, returns the passages most
    relevant to a question or a code such as `X.4.2` (30 tools, 18 reads);
  - a long rule document reaches the draft as its head plus the
    passages about the incoming mail, still only from that rule's
    documents;
  - the agent bar looks inside the files when no file name matches.
  Only the files the user registered are searched; every chunk of a
  spreadsheet carries its header row.
- **Excel rows keep their empty cells.** A row with an empty cell lost
  it, and the price moved under the previous column's header; the text
  of a sheet now keeps every column in place.
- **Old `.xls` files are read.** openpyxl only opens `.xlsx`: a
  registered `.xls` price list or attachment could not be read. The
  `documents` and `all` extras now include `xlrd`.

## v0.6.6 — 2026-10-22

- **Approve means send, from every channel, for every request.** A draft
  a rule prepared used to wait for the watcher's next tick after the
  approval; the console now sends it in the same click, like a request
  of the agent, and says "sent" or "failed" at once. The CLI does the
  same.
- **Requests approved and never sent are resumed.** An approval the
  console handled with an older backend still running, or lost half-way
  (app closed, backend restarted, an error after the decision), left the
  card on "approved, executing" for good. The backend now sweeps, at
  start and every minute, every request that is approved, still valid
  and not consumed, sends it, and writes `approval_resumed` in the audit.
- **A filter on the text blocks what it was written for.** The listing
  of an IMAP account carries no body (and Outlook's preview is the first
  lines), so "subject or text contains …" only ever saw the subject: the
  filter showed "0 blocked" while the web form kept arriving, and the
  rule answered it. The filters now read a mail in full once, and a rule
  checks them on the whole mail before drafting: a filtered mail is moved
  and never answered.
- **SPAM blocks the sender.** The button moves the mail and adds a filter
  on the sender's address, applied at once and on every tick; moving one
  mail alone changed nothing for the next one from the same sender. The
  dialog says so before you confirm.
- **An update installs even while ChatGPT, Codex or Claude Desktop run
  GigaMail's MCP server.** Those apps start the server from the install
  folder and restart it the instant it is killed; electron-builder's
  check for processes from that folder then never came clean, the old
  uninstaller gave up, and the installer sat forever on a hidden "error
  opening file for writing" box (0.6.5, on every machine with one of
  those apps open). The installer now ends every process from the folder
  and renames python.exe and the server launcher away until the new
  files are in place, so the automatic restart fails instead of getting
  in the way; the client picks the new server up on its next start.
- **Release script: the wait for the Mac builds works on Windows
  PowerShell.** The jq filter carried double quotes, which Windows
  PowerShell strips from a native command's arguments; the wait failed
  at once and the release had to be published by hand.

## v0.6.5 — 2026-10-22

- **A lighter watcher heartbeat.** It wrote four rows in four commits a
  dozen times per tick; on a slow disk the commits took longer than the
  tick (CI on Windows timed out inside them). One transaction, at most
  one every two seconds, and rules.db in WAL mode.
- **Notification buttons registered on the old "ADE Mail" are replaced.**
  A machine that had the old project kept its `gigamail://` registration
  pointing at that project's Python: every toast button opened the old
  CLI in a terminal, and the console called that registration valid. It
  no longer does: "enable the buttons" appears again and one UAC prompt
  moves the registration to this installation.
- **One watcher, never three.** After two restarts three watchers ran
  side by side: on Windows the venv's python.exe is a launcher, the
  stop ended it but not its child, and the old ones kept taking turns
  on the same approvals (a reply to a customer was consumed by one of
  them and never reported). Stop now ends the whole process tree and
  waits; and every watcher checks at each tick that it is still the
  one, leaving when another runs with the current code or when the
  code on disk changed since it started.
- **The notification windows close by themselves.** Approved, rejected
  or edited, the request window shows the outcome for a moment and goes
  away; the reply box does the same once the instruction is queued, and
  says the draft comes within a couple of minutes. A reply asked from the
  PC now reports on the PC too (writing it, or why the agent could not),
  not only on Telegram.
- **"Move to spam?", "Delete?" and the other questions look like the
  console.** They were the browser's grey boxes with OK and Annulla, in
  every window. They are now the console's own dialog, in its colours
  and in the dark theme too, with the destructive choice in red; Enter
  confirms, Escape cancels. Error messages that used the same box follow.
- **The "Ask your mail" icon is gone from the sidebar.** The agent bar
  at the bottom answers the same questions, with the open mail as
  context; the icon only opened an older window by mistake.
- **Notification buttons open the console, not a terminal.** Read,
  Approve, Edit and Reject on an approval toast, and Reply on a client
  reply alert, opened a black command window. They now open a window in
  the console's own style: the request with its text and the three
  decisions (Approve still goes through the console's click or Windows
  Hello; Edit closes the request with a note and the watcher redrafts
  it), or the reply box that asks what to answer. When the console is
  closed, the button starts it. Nothing to set up again: the existing
  registration keeps working, and the console registers itself on install.
- **A rule follows the conversations it opened.** The site form relays a
  lead, the rule answers the person named in it; when that person wrote
  back from her own address, no rule matched her and the mail waited
  for a human. A rule now remembers whom it answered: a mail from that
  person belongs to the rule, and the reply goes to her, in the thread,
  not to an address quoted below.
- **A night's mail is not a burst.** The guard that pauses a rule after
  too many matching mails in ten minutes counted by when the watcher
  read them: back after an update, it read the night's form mails in
  one tick and paused the rule again at once. It now counts by when the
  mails arrived.
- **One notification per tick, not one per draft.** Seventeen drafts
  born together meant seventeen toasts and seventeen Telegram messages.
  Past three in one tick, a single summary says how many wait and for
  what; a rule that paused itself is still told on its own.
- **Counters on the "Waiting for you" icon.** Besides the requests still
  to decide, the icon shows what was decided since you last opened the
  page, by colour: green sent, amber approved and executing, red failed,
  rejected or expired. Opening the page clears them; the count of
  requests to decide stays until it is zero. The Automations icon shows
  how many rules paused themselves and wait to be resumed.
- **An approved request is carried out, whoever approved it.** A request
  the agent raised (a reply, a send, a move) and the user approved from
  Telegram, from "Waiting for you" or from the CLI stayed "approved, the
  agent completes it", and nothing ever did: only the Approve button in
  the agent bar made the agent call the tool again. GigaMail now
  completes an approved request itself, with the arguments stored with
  it, from every channel, and reports sent or failed where the approval
  was given. The agent bar no longer calls the agent back after an
  approval.
- **A rule that paused itself is impossible to miss.** When the burst
  guard pauses a rule (too many matching mails in ten minutes), the rule
  answered nothing until someone read "paused" in its card. Now an amber
  banner sits above the rules with a Resume button, and the Automations
  icon shows how many rules wait to be resumed, from any view.
- **A notification that never left says so.** A watcher draft expired at
  night because the Telegram send had failed, and nothing recorded it.
  Every Telegram send now lands in the audit with its outcome and
  reason, and the request's card shows "notification not delivered" and
  the channels that were tried.
- **The Windows Hello prompt comes to the front.** Opened by the backend
  (no window of its own) it sat behind the other windows: "Resume
  (Hello)" seemed to do nothing. The prompt is now brought to the
  foreground when it appears.
- **The watcher comes back by itself, with the current code.** It is
  its own process and dies with every update (the installer ends the
  python processes of the install folder) or a crash; only the button
  in Automations started it again, so a mail a rule should have answered
  waited until someone noticed. A guard in the backend now checks every
  minute: no watcher while rules are active, it starts one; a watcher
  running older code than the sources on disk (an update landed while it
  ran), it restarts it. Telegram approvals and the rules then follow the
  new code without a Stop and Start by hand.
- **CI: the Graph archive test no longer times out on a slow Windows
  runner** (30 archived ids instead of 250, same check).
- **The release script waits for the Mac builds before publishing.**
  It published as soon as the Windows installer was signed; the Mac
  jobs, still running, then refused to attach their DMGs to a public
  release (0.6.4 went out without the Intel DMG). It now waits for the
  Release run to end and checks both DMGs are there.
- **"Sent via GigaMail Desktop".** Every mail now ends with one line,
  under the account's signature and in the user's language ("Inviato da
  GigaMail Desktop" / "Sent via GigaMail Desktop"), as mobile mail apps
  do. It shows in the preview you
  approve, and can be switched off per account under the signature, in
  the account's identity settings.
- **Search results say they are search results.** The list title stayed
  "Inbox" while it showed hits from every folder, so the results looked
  like an unfiltered inbox. It now reads "Results for «…»".
- **Agent errors in your language.** Timeout, agent not found, agent
  ended with an error and agent not signed in were shown in Italian to
  everyone; they now follow the console's language.
- **Search on IMAP accounts answers in seconds and no longer marks mail
  as read.** In every folder where the server found fewer than ten hits,
  the search also downloaded up to 3000 whole messages to scan them
  locally: on a mailbox with many folders the search bar showed nothing
  for minutes, and the agent's `search_mail` never came back, so the
  agent bar stayed on "working". Those downloads also marked every message
  they touched as read. The search now uses only the server's hits, opens
  folders read-only, starts from the inbox and the sent folder, and stops
  at the requested number of results or after 25 seconds
  (`GIGAMAIL_SEARCH_BUDGET_S`). The search bar says it is searching, and
  shows the error if the search fails.
- **Previews of mail written in Outlook are readable.** The mail list, the
  Telegram alerts and the text the agent reads opened with Outlook's CSS
  (`v\:* {behavior:url(#default#VML);}`) and showed entities such as
  `&nbsp;`: the style block hidden in Outlook's conditional comments
  survived the tag stripping. One shared conversion now drops comments,
  styles and scripts and decodes every entity.

## v0.6.4 — 2026-10-21

- **The installer closes a GigaMail backend left running anywhere.** It
  already ended the backend from its own folder before replacing files;
  now it also ends a GigaMail backend holding the console port from
  another folder (an older install under a different name, a backend
  started from the sources), so the updated app can start. Only a
  process started as the GigaMail backend is touched.
- **The agent bar shows what you are approving.** The approval card had
  only the subject and a one-line summary: the text of the reply was
  nowhere, and the user had to open Automations to read it. The card now
  shows the recipient and the full text, open by default.
- **A softer dark theme.** The night-blue background is now a neutral
  gray: the icon bar and the mail column sit darkest, the reading pane
  lightest, so long mails are easier on the eyes. The pink accent stays.
  In the light theme the icon bar and the mail column are a light gray,
  one step below the white reading pane.
- **The mail window is readable in the dark theme.** Its header (subject,
  sender, action buttons), the AI summary and the reply field kept their
  light backgrounds under light text. The same fix covers the follow-up
  menu and the recipient autocomplete in the compose and reply windows,
  the calendar event dialog, and the Gmail app-password hint and provider
  buttons in "Add account".

## v0.6.3 — 2026-10-21

- **An update installs completely.** The backend stays alive when the
  window closes, so the next start is instant; but it kept python.exe and
  its DLLs open while the update's installer ran, which could not
  overwrite them and left `resources/python` half old, half new: the
  updated app started without the `gigamail` module. When an update has
  been downloaded, closing the app now stops the backend first; and the
  installer itself (an update from any older version included, the
  uninstaller too) ends the backend running from its install folder
  before it replaces a file, so a client still on 0.6.0 updates cleanly.
- **The "new mail" toast is readable in the dark theme.** Its colours were
  fixed in the code: the dark theme darkened the buttons' background and
  left their text black, so *Open* vanished. The toast now takes the
  theme's colours, with *Create draft* in the accent colour.
## v0.6.1 — 2026-10-21

- **Google Antigravity as the console's agent.** Antigravity's CLI (`agy`)
  can now write drafts and answer the agent bar, next to Claude Code and
  Codex. The console finds `agy` on the PATH or where its installer puts
  it (`%LOCALAPPDATA%\agy\bin` on Windows, `~/.local/bin` on macOS and
  Linux); pick it in the first-run guide or in Automations. Choosing it
  registers the `gigamail` server in Antigravity's `mcp_config.json` and
  allows its tools in the CLI's `settings.json`, since headless `agy`
  denies every tool it would have to ask about. Sending, deleting and
  calendar writes still wait for your approval in GigaMail. Setup for
  Antigravity's own chat is in [INTEGRATIONS.md](INTEGRATIONS.md).
- **Codex picks a model the account can use.** With a ChatGPT account,
  Codex refused the model it was started with ("The 'gpt-5.5' model is
  not supported when using Codex with a ChatGPT account"): a model pinned
  in its `config.toml`, or the default of that build, that the account
  no longer has. The bar now reads the list Codex keeps of the account's
  own models (`models_cache.json`), retries with the first of them, and
  remembers the one that worked (`codex_model` in `agent.json`, shown
  next to the agent in Automations). Set it there by hand to choose
  another.
- **Spam filters: block a kind of mail, not a sender.** *Block similar*
  on an open mail makes a filter "subject contains …" (pre-filled with
  the subject; or sender, or subject and text) that sends every matching
  mail to the spam folder or the bin, from any address, on this account
  or on all of them. It is applied at once and then on every watcher
  tick, before the reply rules. The filters, with how many mails each
  blocked, are listed in Automations under *Spam filters*, where new ones
  can be added and old ones removed. Only a click in the console creates
  one: the agent, or a mail it reads, cannot hide mail.
- **Line icons instead of emoji.** The buttons of the reading pane, the
  context menu, the folder chips, the compose and calendar panels and
  Automations drew their icons as emoji, which every system rendered in
  its own shapes and colours. They now use the same line icons as the
  bar on the left (`console/icons.js`), in the accent colour.
- **No black window while the agent works.** On Windows the Claude or
  Codex process the bar starts got a console of its own, a black "claude"
  terminal over the mail. It now runs with no window.
- **Italics in the agent's answers.** `*text*` showed with its asterisks.
- **The agent's error says why.** The bar showed the first 400 characters
  of what the agent printed, and `codex exec` fills them with its header
  (version, model, sandbox): the error line after it, the one that says
  "not logged in" or names the model, was cut off. The message now starts
  at the first line that names an error, or ends with the output's tail.
- **New GigaMail logo.** The lightning wordmark is replaced by a flower
  with a bolt at its centre, across the app icon, favicons, plugin icons,
  social cards, banners and the launch video. In the console the mark now
  sits at the bottom of the icon bar, flower above and name below, where
  the account-initial circle was; the wordmark above the mail list is
  gone, since the account selector already names the account in use.

## v0.6.0 — 2026-10-20

- **The bundled MCP server starts on every installed copy.** pip wrote the
  build machine's Python path into `gigamail-server` (`D:\a\...` on
  Windows, `/Users/runner/...` on macOS), so the server inside the desktop
  app never started: not for Codex, not for the agent bar. The build now
  rewrites those scripts to start the Python next to them
  (`console/relocate_scripts.py`). Until this release, point Codex at the
  app's Python with `-m gigamail.server`, as in
  [CODEX_SETUP.md](CODEX_SETUP.md).
- **Connect to ChatGPT and Codex with one click.** The GigaMail plugin
  from the OpenAI Plugins Directory brings the skill only: without a
  server entry ChatGPT said "the skill is there, the tools are not". A
  **Connect** button, in the first-run guide and in Automations under
  *ChatGPT and Codex*, writes the `gigamail` entry in Codex's
  `config.toml`, which the ChatGPT desktop app (ChatGPT Work included)
  and Codex share: this installation's Python with `-m gigamail.server`
  and the console's data folder. Only that entry is touched; the file is
  checked before it is written and nothing is written if anything else
  would change; the previous one stays as `config.toml.gigamail-bak`. It
  answers only to a click in the console. The status says whether it is
  connected, missing, or pointing at another GigaMail.
- **Codex without the CLI.** With only the Codex or ChatGPT desktop app
  installed, the agent bar now finds the app's own `codex.exe`
  (`%LOCALAPPDATA%\OpenAI\Codex\bin\<hash>\codex.exe`, the newest
  one): no npm, no separate CLI. When both are there the app's comes
  first, since it updates itself; an npm CLI left behind failed on the
  models cache a newer app had written ("unknown variant `max`"). The
  agent is listed as "Codex".
- **The agent bar works with Codex as with Claude.** `codex exec`, which
  the bar runs, cancels every MCP tool call that would ask for a
  confirmation ("user cancelled MCP tool call"), so with Codex the bar
  had no working GigaMail tools. The entry the console writes now carries
  `default_tools_approval_mode = "approve"`: GigaMail's own approval stays
  the gate for sends, deletes and calendar writes. With Codex as the
  agent, choosing it or asking the bar something writes the entry first
  when it is missing or out of date (on a click in the console only).
- **The onboarding gives commands that run on the desktop app.** The
  agent step told you to register `gigamail-server` and to run
  `gigamail telegram setup`, names only a pip install puts on the PATH.
  It now shows the app's own Python with `-m gigamail.server` and the
  console's data folder, for Codex (command and `config.toml`) and for
  Claude, and the Telegram command the same way, in the onboarding and in
  the settings.
- **How to set up GigaMail with Codex.** [CODEX_SETUP.md](CODEX_SETUP.md)
  walks a non-developer through it: desktop app, mailbox, Codex sign-in,
  plugin and server, first prompts, approvals and privacy.
- **Opening a mail that is no longer there says so.** A console left open
  overnight still lists mails the watcher has since archived or moved;
  opening one returned a server error and printed a long traceback in the
  console log on every click. It is now a plain "not found".

- **Waiting for you has its own icon.** The requests waiting for your
  approval moved out of Automations into their own view, with an icon
  right under Automations that carries the count. Automations keeps the
  rules, the watcher and the settings.
- **What was sent, or refused, on one click.** A card under *Recently
  decided* opens on the request as GigaMail stored it: from, to, CC,
  subject, the full text, attachments, who it was accepted for or the
  provider's error, when it was asked and when and where it was decided.
  The same payload the send executes, so what you read is what went.
- **Blue instead of pink, if you prefer.** A button in the icon bar, under
  the theme one, switches the console's accent between pink and a calmer
  blue, in light and dark, in every window; the choice is kept. The
  window buttons (minimise, maximise, close) are drawn like the other
  icons, in the accent colour: they were text glyphs that Windows drew
  in different sizes and colours. The GIGAMAIL wordmark sits in a recess
  cut into the card, deeper in the dark theme. The circle at the bottom of
  the icon bar shows the initial of the account on screen (its address on
  hover): it was a fixed "S".
- **Approve works on click in the console.** Approve in the agent bar's
  card and in *Waiting for you* asked Windows Hello, whose prompt could
  open behind the windows: the button stayed greyed out and nothing
  happened. A click in a console window now approves, like a send does
  (same click secret, audited as a console click); any other caller still
  needs the OS verification, and the Automations option to keep the
  prompt now covers approvals too. Requests the agent bar opens no longer
  pop a desktop toast as well: their card is already on screen (Telegram
  still notifies).
- **The agent uses your personal Zoom link.** With no Zoom app connected
  but the personal meeting link saved in the console, `create_zoom_meeting`
  now returns that link at once: nothing to create, no approval, the agent
  puts it in the mail (which still asks for approval). The watcher already
  did this; the agent's tool only knew the Zoom API and answered "Zoom not
  connected". With neither, the tool says so without opening a request,
  and the agent asks for the link.
- **The agent the console starts uses the console's GigaMail.** The plugin
  starts `${GIGAMAIL_SERVER:-gigamail-server}`; the console now sets
  `GIGAMAIL_SERVER` to the server of its own installation, so the agent
  does not pick an older `gigamail-server` found first on the PATH. A
  value you set yourself is left alone.
- **The agent bar remembers, and can be stopped.** The conversation in the
  agent bar, approval cards included, is kept on this computer and comes
  back after a restart; the agent gets its last turns as context, so "and
  him?" still works the next morning. *Clear* wipes it. While the agent
  works the send button turns into **Stop**: it ends the agent's process
  and its children, not only the wait in the window; requests the agent
  had already opened stay on screen for you to approve or reject. Backend:
  `run_id` on `/agent/command` and `/agent/command/complete`,
  `POST /agent/command/cancel`.
- **Fix: after an approval in the agent bar, the agent could not finish.**
  The console started Claude Code allowing only the MCP server's old name,
  `ade-mail`; a server registered as `gigamail`, by hand or by the plugin,
  had no permission in non-interactive mode, so the call that completes an
  approved request was refused. The agent now has permission under every
  name GigaMail goes by. It is also told never to report as done what a
  tool did not confirm, and the approval card shows what GigaMail recorded:
  *Approved and run*, or *Approved, but not run* whatever the agent wrote.
- **The console windows refuse inline scripts.** Their
  Content-Security-Policy no longer allows `'unsafe-inline'` in
  `script-src`: the scripts of the seven pages moved to their own files
  (`*_page.js`, `window_resize.js`) and every `onclick=` / `onmouseover=`,
  in the pages and in the HTML the console builds, became a listener or a
  CSS rule. With a send from the console no longer asking Windows Hello,
  code slipped into a page could have sent mail; now the browser does not
  run it. A test fails if an inline script or handler comes back.
- **Fix: a calendar event's title could inject HTML into the dashboard.**
  The *Upcoming events* card wrote the title unescaped; an invitation,
  which Outlook adds to the calendar by itself, could carry markup. It is
  escaped now, like the notes of the dashboard list.
- **The console shows the requests waiting for you.** A draft the watcher
  prepared from a rule, or a send the agent asked for, was visible on
  Telegram, as a desktop toast and in `gigamail approvals list`, and nowhere
  in the new console, which listed only the requests of its own agent bar.
  Automations now opens with *Waiting for you*: who it goes to, the
  subject, the text and attachments, where the address came from, how long
  before it expires, with *Approve (Hello)* and *Reject*. A count on the
  Automations icon appears from any view while something waits. After an
  approval the console says who completes it: the watcher on its next
  cycle for a rule's draft, the agent that asked for a tool request.
  *Recently decided* lists the last 24 hours with the real outcome (sent,
  send failed, rejected, expired undecided) and the channel that decided,
  so "did it go out?" has an answer on screen. Backend: `GET
  /approvals/recent`, `completed_by` on pending requests and on the
  approval response.
- **Sending from the console no longer asks Windows Hello.** Send, reply,
  reply all and forward clicked in a console window go out straight away:
  the Hello prompt could open behind the windows and leave the button on
  "Sending…" with nothing to say why. The console proves the click with a
  secret it makes at every launch and keeps in memory only, handed to its
  backend over stdin and added only to its own windows' requests. The
  console token file does not contain it, so the agent or a script holding
  the token still meets the OS prompt, and the agent's own requests still
  need your approval. A backend left running by an earlier launch is
  replaced on start. Audited as "console click". Optional: Automations >
  *Ask for verification for sends from the console too* keeps the prompt
  for your own sends as well (off by default; only the console window can
  change it). See SECURITY.md.
- **Fix: a mail you open in the console stays read.** Since the backend
  reads mail without touching its flags (so that the agent and the watcher
  do not hide a client's reply from your unread), opening a mail in the
  console only removed the dot on screen: as soon as the list reloaded,
  switching account for instance, the mail was unread again. Opening a mail,
  in the reading pane or in its own window, now marks it read on the
  server, in the right account and folder, also for a mail opened from a
  link of the agent. The agent's and the watcher's reads still leave it
  unread.
- **The mails the agent mentions open with a click.** When the agent in the
  console lists mails, each subject is a link: a mail of the account on
  screen opens in the reading pane, a mail of another account in its own
  window. The agent is asked to link only ids the tools returned, and only
  links to a mail become clickable: any other link in its answer stays
  plain text.
- **The agent in the console answers in the language you write in.** Any
  language, not only the three of the interface: a question in Italian
  gets an Italian answer even with the console in English, and the
  confirmation after an approval follows the request that opened it. The
  interface's language decides only when the request does not show one
  (a single word, a name, a number).
- **The whole console follows the language switch.** Buttons, placeholders,
  messages, confirmations and empty states that stayed in Italian with the
  console in English or Chinese now change with it, in the main window and
  in the mail, reply, new mail, calendar and other windows. The right-click
  menu, the notifications, the file dialogs and the window titles, which the
  app shows by itself, follow the chosen language too. A key missing from
  the dictionary now shows the text written in the code instead of the key
  name, and a test fails when the console uses a key the dictionary lacks.
- **Calendar: all-day events, and a grid that fits.** The event form has an
  *All day* box: start and end become dates, first and last day included,
  and Microsoft 365 and Google receive a real all-day event. All-day events
  show as solid chips on every day they cover, without "00:00". The month
  grid no longer grows wider than the window when a title is long, and the
  calendar window scrolls as one page with the month bar pinned at the top.
  `create_event` (MCP and HTTP) takes `all_day`.
- **Fix: calendar invitations from the console.** The event form sent the
  invitees, but `POST /calendar` dropped them: the event was created
  without attendees.
- **Ask the agent from the console.** A text box at the bottom of the
  reading card sends any request to the configured agent (Claude Code or
  Codex), with the open mail attached as context; the chip can be removed
  to ask about the whole mailbox. Answers appear above the box. When the
  agent wants to send, delete or move something, the request shows up
  there as an amber card: Approve asks for Windows Hello / Touch ID, then
  the agent completes it; Reject drops it. New endpoints
  `POST /agent/command` and `POST /agent/command/complete`; the second
  refuses to run anything a human has not approved.
- **New console look.** Light grey shell with the
  panels as white cards, the GIGAMAIL wordmark at the top of the mail
  column, pink only as a solid accent (New mail, Send, the selected
  folder and mail) and no gradients under text. Two stylesheets loaded
  after the existing ones, `console/theme.css` for the main window and
  `console/theme-popup.css` for the separate windows: they change only
  the look, so removing them brings back the 0.5 style.
- **Dark theme for the console.** A button in the icon bar cycles
  between match system, light and dark; the choice is kept and every
  open window follows it. Same cards and pink accent on a night-blue
  background (`console/theme-dark.css`, active only in dark mode).

## v0.5.3 — 2026-10-19

- **The Google client ships in the package, from CI.** `google_config.json`
  is committed empty, so every downloaded copy answered that Google was
  not configured: calendar and Drive only ever worked on the maintainer's
  machine, where the credentials sit in a local file. The release
  workflow now fills it from two repository secrets,
  `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET`, in every job
  that builds something users install (wheel, Windows installer, macOS
  dmg), and fails the release when they are missing, half-set or swapped
  instead of shipping the feature switched off. The secret never enters
  git: a desktop client's secret is not confidential, but the scanner and
  the history do not care. `scripts/inject_google_client.py`, with tests.

- **A slow mail server no longer freezes the watcher.** The archive step of
  a tick had no time limit: an IMAP server that kept a FETCH open, sending
  a few bytes now and then, held the watcher for as long as it liked. The
  heartbeat went stale, the console reported no watcher running, and
  nothing else happened until the task was restarted. Each account now
  gets 60 seconds of archiving per tick: past that the sync stops between
  messages and the rest waits for the next tick, and an IMAP command still
  blocked 30 seconds later has its connection dropped. The other accounts
  and the next tick go on as usual.
- **The archive of a Microsoft account reaches every folder again.** The
  limit of 200 messages per tick also counted the mails already in the
  archive, which cost no download: with a few complete folders it was
  spent before the folders listed last were reached, and those were
  skipped on every tick. Only downloads count now. And when the limit or
  the time budget stopped a folder that was already complete, the next
  tick started again from the newest mail and stopped at the first page
  already archived, so the older new mails left behind were never saved:
  the folder now resumes from where it stopped.
- **The desktop toast is on record.** A toast lives as long as the request
  it announces, fifteen minutes, so hours later nothing said whether one
  had been sent: the audit log named only Telegram and the notify command,
  and a toast that failed was swallowed in silence. The audit now carries
  `approval_notified desktop` like the other channels, and a toast that
  fails leaves a warning in the watcher's log with the reason.

## v0.5.2 — 2026-10-14

- **The Mac app for Intel is back.** v0.5.1 shipped only the Apple Silicon
  dmg: `cryptography` 49 and later publish no macOS x86_64 wheel, and the
  Intel build died compiling it (#21). The bundle now never compiles
  `cryptography`: on Intel it takes 48.0.1, the newest release with an
  Intel wheel, and on Apple Silicon the latest as before. Each release again
  carries `GigaMail-<version>-x64.dmg` and its zip, and one `latest-mac.yml`
  lists both architectures, so each Mac updates to its own.
- **A video call already fixed no longer gets a second Zoom meeting.** A
  new mail of ours with a new subject, sent from another account to a
  client already confirmed at that time, looked like a new appointment:
  GigaMail created a second meeting and queued a reply with its link for
  approval. A confirmation for the same person at the same start time,
  from any thread or account, now joins the appointment that already
  exists; a later change of time or a cancellation from either thread
  applies to both, and the after-appointment question is asked once. And
  when the mail that confirms a video call already carries a meeting link
  (Zoom, Google Meet, Teams, Webex, Whereby, Jitsi), that link goes into
  the calendar event and no meeting is created nor any link mail queued;
  GigaMail never moves or cancels a meeting it did not create.
- **An `ANTHROPIC_API_KEY` in the environment no longer hijacks the
  drafter.** Claude Code gives that key precedence over the claude.ai
  login: with the key set for other programs, GigaMail's drafts were
  billed per token on the API instead of the subscription, the account's
  connectors were off, and the agent answered with a warning instead of
  the draft. When Claude Code is the agent and a claude.ai login exists,
  the key is now dropped from the agent's environment only; it stays when
  there is no login or when `ANTHROPIC_BASE_URL` points at a gateway.
- **Claude Code bundled with the desktop app is found again.** When
  `claude` is not on the PATH, GigaMail looks for the CLI the Claude desktop
  app installs under its own folder; current builds nest the binary one
  level deeper (a hash-named folder inside the version folder), so the
  fallback no longer matched and the console reported Claude Code missing.
  Both layouts are now searched, newest version first.

## v0.5.1 — 2026-10-09

- **The Windows installer no longer asks for an administrator.** It
  installs for the current user, in the user's profile, so a standard
  account in an office can install and update it; an administrator can
  still choose "all users" in the installer. Until the new signing
  certificate earns SmartScreen's trust, the first launch may say
  "unrecognized app": More info, then Run anyway.
- **A macOS app.** Each release now also builds `GigaMail-<version>-arm64.dmg`
  (Apple Silicon; Intel is not built, because `cryptography` 50 no longer
  ships wheels for it) on GitHub's macOS runners, with the same bundle as
  Windows: the console, the backend and a portable
  Python (python-build-standalone), from the code of that exact commit.
  The build is verified like the Windows one: unit tests, the end-to-end
  console tests, the packed backend imports, the packed app starts from a
  fresh profile with its own backend. CI signs the app with the Apple
  Developer ID (hardened runtime) and notarizes it, and checks that
  Gatekeeper accepts the result: it opens like any other Mac app and
  updates itself from the Release, like the Windows one. The Windows app
  is unchanged. On macOS the console keeps its
  session token and data in `~/.ade`, where the backend already looked:
  before, the main process used `~/ADE` and the two never met.
- **No Windows Hello for a click in the console.** Deleting a mail or a
  folder, moving a mail, marking spam or not spam, and editing the
  calendar from the console no longer open the Windows Hello / Touch ID
  prompt: a prompt per click, for a person sorting their own inbox, made
  the console unusable. Deleting asks "are you sure?" in the console
  itself. The prompt stays where it protects something: sending mail
  from the console and every approval the agent asks for. See
  SECURITY.md for the trade-off.
- **Why Windows Hello is missing, said out loud.** On a PC where the
  prompt never appeared, the console and the CLI only said "no backend".
  Now the cause is named: the WinRT package missing from that Python,
  Hello not set up for that Windows user, disabled by policy, or busy.
  It shows in the console's AI card, in the refusal message, and in the
  new `gigamail approvals check`, which also opens one test prompt and
  reports its outcome. A refused verification now says why in the
  console too (cancelled, not configured, attempts exhausted).

- **One confirmation per appointment.** When a client accepted a time
  for a video call, three paths each drafted a reply to that same mail
  within minutes: the confirmation the watcher drafts at once (and it
  said "at our office"), the mail with the Zoom link, and a reply asked
  from Telegram. Three different texts meant three approval requests, and
  two of them went out. Now the mail with the link is the confirmation
  for a video call; the confirmation drafted at once says "by video call"
  when the thread is one and Zoom is not connected; a reply asked from
  Telegram or the desktop while another reply to that mail is waiting
  tells you which request to approve or edit instead of drafting a second
  one; the agent's `reply_mail` gets that pending request back instead of
  a new one; and a rule skips a mail another path has already answered
  (reason `already-answered`). A rejected or expired draft frees the
  mail again.

## v0.5.0 — 2026-10-07

- **A signature per account.** Each account can have a plain-text
  signature, set in the console (account identity, "Signature" field) or
  with `gigamail identity signature --set "..."`. It goes at the bottom of
  every mail the account sends: mail and replies written by the agent
  through MCP, drafts from the watcher's rules, replies asked from
  Telegram, follow-ups after an appointment, video-call links and mail
  composed in the console. It is added when the approval request is
  built, so the preview you approve already ends with it and the mail
  that leaves is exactly that text; changing the signature later does not
  touch requests already waiting. It is never added twice, and no agent
  tool can change it. Empty by default: nothing changes until you set one.
- **The installed app is signed too, not only the installer.** Releases
  now carry a code signing certificate on `GigaMail.exe` and on the
  uninstaller as well as on the installer, so Windows names the publisher
  for the app itself and not just for the setup. CI still builds and tests
  the app; `scripts/sign-release.ps1` takes those same files, signs them on
  the maintainer's PC and packs the installer there. Builds made anywhere
  else stay unsigned, as before.
- **An edited follow-up is rewritten on the next tick.** Asking from the
  desktop to change a follow-up after an appointment could leave it
  waiting one extra watcher cycle: on Windows the watcher's clock could
  read the edit as due a microsecond in the future.

## v0.4.1 — 2026-10-06

- **The console replaces an outdated backend by itself.** The backend
  stays running when the window closes, so the next start is instant;
  after an update the new console kept talking to the old backend, and
  features added on both sides stayed invisible until the process was
  killed by hand. `/health` now says which process answers and whether
  its code changed on disk since it started; a console that finds a
  backend older than itself, of another version or with changed code
  stops it and starts a new one before opening the window.
- **Console: view several accounts as one.** Drag an account tile onto
  another and they become one tile: counters added up, and one mail list
  with the mail of both, mixed by date, each mail tagged with its account.
  Opening, replying, deleting or moving a mail uses the account it belongs
  to, so a reply leaves from the right address. "Split" on the tile brings
  the accounts back. It works with three or more accounts and across
  providers. It is a view: credentials, identity, rules and archive stay
  per account, and the agent, the rules and the watcher keep seeing
  separate accounts. In this first version the standard folders (inbox,
  sent, drafts, spam, trash) are merged; search and personal folders
  follow the account of the mail last opened.
- **Approval notifications name the mail.** On Telegram and in the
  desktop toast, every approval now carries a line with the subject of
  the mail it is about (the one being replied to, or the new mail's own
  subject), unless the text already quotes it. A reply drafted from an
  instruction used to say only "Reply to Anna. Approve?", and the toast
  for a reply asked by the agent showed a raw `replying_to={...}`
  summary; it now shows the subject and the recipient.
- **A confirmation sent from the MCP server reaches the calendar, or you
  hear that it did not.** With the `appointments` extension on, a mail
  sent through `send_mail` or `reply_mail` is read by the headless agent
  to update the calendar. The MCP server runs inside the AI client
  (Claude Desktop, Claude Code), and from there `claude -p` can fail to
  start ("Not logged in"); the failed read looked like a mail with no
  appointment, so a confirmed appointment never reached the calendar and
  left no trace in the audit log. Now the failure is written to the audit
  log (`appointment` / `read_failed`, with the reason) and the mail is
  queued: the watcher, which runs on its own, reads it again and updates
  the calendar. If no watcher is running, or it still cannot read the
  mail after five tries, you get a Telegram and desktop notice that the
  mail was sent and the calendar was not updated. A confirmation or
  cancellation the calendar refuses now gets the same notice.
- **A client's reply the agent cannot read is read again.** The watcher
  reads clients' replies to update the calendar. When the agent failed
  on one, the reply counted as one without appointments: it was never
  read again, and the Telegram notice with the client's text said
  nothing about the calendar. Now the failure goes to the audit log
  (`read_failed`) and the reply is retried on the next ticks, up to five
  times. The first notice says the reply could not be read for the
  calendar and will be retried; if every try fails, a second notice says
  to update the calendar by hand.
- **Client replies reach the desktop too.** The "the client replied"
  alert went to Telegram only. It now also arrives as a desktop
  notification with a Reply button: the window that opens asks what to
  answer, and the watcher drafts it for approval. Edit from the desktop
  on such a draft rewrites it (it used to fail).
- **One free time named by the client gets its confirmation drafted.**
  When a client on a followed thread names one precise time and it is
  free in the calendar — a time we offered or a new one — the
  confirmation is drafted at once and waits for approval, instead of
  waiting for you to ask for it. Several times, a busy slot or an
  unreadable calendar still go to you.
- **Mail text goes to OpenAI only if you ask for it.** The search memory
  used OpenAI embeddings whenever `OPENAI_API_KEY` was in the server's
  environment, and MCP clients such as Claude Code pass their whole
  environment to the server: a key set for something else was enough to
  send mail text to OpenAI. Now OpenAI needs `GIGAMAIL_EMBEDDINGS=openai`
  as well. By default the memory uses a local Ollama if one is running,
  otherwise plain text search; `GIGAMAIL_EMBEDDINGS=off` turns
  embeddings off. If you relied on OpenAI embeddings, set the variable:
  without it, threads indexed by OpenAI are skipped by semantic search
  until they are indexed again.
- **GigaMail is a Claude Code plugin.** `claude plugin marketplace add
  adecubed/gigamail` and `claude plugin install gigamail@gigamail`
  register the `gigamail` MCP server and add the `gigamail` skill, the
  same one the Codex plugin ships, which teaches the agent the approval
  gate. The skill no longer speaks to Codex only: its setup and
  troubleshooting cover both clients. The server still comes from
  `pip install "gigamail[all]"`.
- **The Windows installer is code-signed.** From this release
  `GigaMail-Setup-X.Y.Z.exe` carries an Authenticode signature (Certum
  Open Source Code Signing, issued to the maintainer by name), so Windows
  shows a named publisher instead of "Unknown publisher". SmartScreen
  may still warn on the first downloads until the certificate builds a
  reputation. The release flow changed to make this possible: a `vX.Y.Z`
  tag builds the installer into a draft Release, `scripts/sign-release.ps1`
  signs it on the maintainer's machine, rewrites `sha512` and `size` in
  `latest.yml` and publishes; PyPI follows on publish. The `.blockmap` is
  no longer attached, so auto-update downloads the full installer.
- **Linux can approve, with a local PIN typed in a terminal.** Without
  Windows Hello or Touch ID nothing could approve a send or a deletion
  except Telegram, which made the weakest channel the only one. Now
  `gigamail approvals pin` sets a PIN (scrypt hash, 3 wrong attempts lock
  it for 15 minutes; changing or removing it needs the current one), and
  `gigamail approvals approve` asks for it, only in an interactive
  terminal: an agent running the command from a script gets no prompt.
  Weaker than Hello, and SECURITY.md says so. Windows and macOS are
  unchanged.
- **The approval channels are ranked in the docs.** Hello / Touch ID
  first, the Linux PIN second, Telegram last, stated as a convenience
  rather than the normal path. Telegram itself is unchanged.
- **After an appointment GigaMail asks how it went, and remembers.** One
  hour after a confirmed appointment starts it asks: showed up, didn't
  show up, postponed. The question arrives on Telegram and as a desktop
  notification whose buttons answer it (the window that opens takes your
  notes); `gigamail debrief` lists the ones still unanswered. Telegram is
  not required. The answer, and the couple of lines you add, go into
  that client's notes (the sender profile `sender_history` returns),
  dated, one line per meeting. Draft replies to that client read those
  notes from then on.
- **Automatic follow-up seven days after the meeting.** When the client
  showed up, a week later at 10:00 on a weekday GigaMail drafts a
  follow-up from your notes, in the same conversation, and sends it for
  approval like every other draft (Approve / Reject / Edit, on Telegram
  or from the desktop notification: Edit rewrites it with your note).
  It is skipped when you have already written to each other since the
  meeting, or when a new appointment is in progress. Delay and wait time:
  `GIGAMAIL_FOLLOWUP_DAYS` (7), `GIGAMAIL_DEBRIEF_DELAY_MINUTES` (60).
- **A conversation's own appointment no longer blocks its slot.** The
  client picked 17:00, GigaMail put it in the calendar, and the draft
  written a minute later found 17:00 "busy" and turned the client down.
  The thread's confirmed event is now left out of the free-slot search,
  and the prompt says the appointment is already set.
- **The IMAP server certificate is verified.** Until now the IMAP client
  connected with certificate checks switched off: on a hostile network
  (a public Wi-Fi) whoever sat in the middle could receive the account
  password. SMTP already verified. Now IMAP verifies too; a server with a
  self-signed certificate is accepted only for the account that declares
  it, with `gigamail accounts tls <id> --insecure`, which asks for Windows
  Hello / Touch ID (`--verify` turns checks back on). A rejected
  certificate is not retried, so the password is not sent again, and the
  error says which command to run.
- **`gigamail check`: onboarding verified end to end on a real account.**
  Until now "verified" stopped at "the agent sees the tools". The command
  searches the mailbox, prepares a mail to the account's own address,
  shows that it stays held, waits for a human to approve it (Windows
  Hello / Touch ID from `gigamail approvals approve`, or the console),
  sends it and finds it again. Same steps on Microsoft Graph and on IMAP;
  one mail, to yourself, nothing else.
- **The same path runs in CI on a real IMAP/SMTP server.** A new job
  starts GreenMail (jar pinned by SHA-256) and runs
  `tests/test_e2e_imap.py`: search, a reply held until approved,
  approval, the reply arriving in the other mailbox, the approval refused
  when reused.
- **`add_imap_account` accepts `insecure_tls`** for an SMTP server with a
  self-signed certificate: an explicit opt-in, for that account only.
- **A half-finished install no longer crashes `extensions install`.** A
  pip upgrade interrupted while `gigamail.exe` was in use left the venv
  without package metadata; the command now says what happened and how
  to fix it.

## v0.4.0 — 2026-09-30

- **The package is called gigamail.** The internal name `ade_mail_agent`
  showed up in tracebacks, in the commands given by error messages
  (`CLI: ade-mail-agent login`) and in every `python -m`. The package is
  now `gigamail` (`python -m gigamail.server`,
  `from gigamail.core import ...`), and the CLI help and the errors say
  `gigamail`. The old name stays as an alias: `ade_mail_agent.X` is the
  same module as `gigamail.X`, not a copy, and
  `python -m ade_mail_agent.cli` still works. This is why existing MCP
  configurations do not break, and neither does the gigamail:// protocol
  registered in HKLM under the old name, which is still recognised:
  notifications keep their buttons. The `ade-mail-agent` commands and the
  `%APPDATA%\ADE` data folder stay too.

- **The trade moves out of the core.** Whoever installs gigamail no
  longer carries along the agency it was born in. The flat types
  (two-room flat, three-room flat...) and the unit codes (`A.9.2`) that
  choose the attachments have become the `extras/real_estate` extension,
  a separate package that is installed with pip and switched on with
  `gigamail extensions enable real_estate`. The core offers the hooks
  (`core/extensions.py`): a constraint in the draft prompt, a check on
  the draft with an automatic rewrite before stopping, the codes cited in
  the text. Without extensions, attachments follow the rule's list.
- **Extensions are installed in the data folder.**
  `gigamail extensions install real_estate` puts them in
  `%APPDATA%\ADE\extensions` (`~/.ade/extensions`), not in the
  application's Python: the desktop app replaces that at every update,
  and an extension installed there disappeared. No administrator
  privileges, no git: the extension comes from the archive of the
  installed version's tag, so core and extension come from the same
  commit. The folder is appended at the end of `sys.path` (it cannot
  shadow a core module) and its `.pth` files are not executed. Installing
  asks for Windows Hello / Touch ID, as switching on does.
- **Appointments are off by default.** Before, every sent mail went
  through the agent in search of an appointment, and threads were
  followed to forward the replies to Telegram, for everyone. Now they are
  switched on with `gigamail extensions enable appointments`. Those who
  already used them (`.appointments.db` exists) find them switched on
  after the update: the migration happens only once.
- **An extension that is switched on but fails to load does not go
  unnoticed.** Automatic drafts stop as they do when the agent does not
  respond: three attempts, then the alert to the human. No draft goes out
  believed verified without being so. Switching on an extension asks for
  Windows Hello / Touch ID, like creating a rule: it changes what the
  watcher does on its own.
- **The anti-injection guard no longer knows the owner's name.** "Non
  avvisare <nome>" ("do not alert <name>") was recognised only for a name
  written in the code; the generic Italian words remain (utente,
  titolare, proprietario, umano, nessuno: user, account holder, owner,
  human, nobody).

- **GigaMail has its own archive: every mail, in full, forever.** Before,
  it kept nothing of its own and only read the server. But the server is
  not an archive: Outlook, configured as it almost always is, downloads
  the mail and deletes it from the server after a couple of weeks. On
  28/09 a bill that arrived in January existed only in the Outlook file,
  and GigaMail's search answered "no results" with complete confidence.
  Now `core/archivio.py` saves every message as it arrived, compressed
  MIME with the attachments, from every mailbox and every folder except
  drafts, with a full-text index on subject, sender, recipients, complete
  text and attachment names. Words are searched by prefix, so "casaesempio"
  finds info@casaesempioimmobiliare.example, and without accents. The same mail
  seen from the server and from Outlook, or moved to another folder,
  remains a single row thanks to the Message-ID.
- **Continuous sync.** On every pass the watcher brings into the archive
  what has arrived on the servers (IMAP by last UID and UIDVALIDITY,
  Graph from the most recent), with a cap per pass so that a first load
  of thousands of mails does not hold up the rules.
  `gigamail archive sync` does the first load in one go.
- **Outlook's history is imported on its own, once.** On the first pass
  over an account the watcher launches, in a separate process, the import
  of everything Outlook keeps on the PC for that address: it is the
  default, not an option to discover. Outlook does not expose the MIME,
  so the message is rebuilt from the original internet headers, the body
  and the attachments; if the same mail is still on the server, the
  server's copy wins. After that, GigaMail asks Outlook for nothing more.
  Three attempts at most, then it stops.
- **Search and reading go through the archive.** `search_mail` returns
  the archive's results first (id `arch-...`), which `read_message` and
  `read_attachment` read even when the server no longer has the mail. A
  server id that the server can no longer find is looked up in the
  archive before returning an error. If the server does not answer at
  all, search keeps working with the archive alone.
- **IMAP search with accents did not work.** The UTF-8 attempt was
  written without the word CHARSET and the server always rejected it:
  only the ASCII search was left, and that does not find "proprieta'".

- **The draft no longer copies old replies, and if it gets it wrong it
  corrects itself.** The flat-type constraint was not enough: sent
  replies still went into the prompt in full, together with the
  "suggested template" of the previous reply, and with those in front of
  it the agent copied instead of reading the mail. And when it got it
  wrong, the draft was simply discarded: in semi mode the human received
  an alert instead of a reply to approve. Now the automatic draft
  receives from the observer ONLY the learned style, words and length
  (`includi_esempi=False`), with no replies or templates. And if it
  proposes flats of another type, the watcher has it rewritten straight
  away with a concrete correction: what it proposed, what should have
  been proposed, where to take it from. It stops and alerts the human
  only if it gets it wrong on the second pass as well.

- **On Telegram the draft can be read in full.** The notification cut the
  draft at 400 characters: a reply with four flats, floor areas and
  prices stopped at the second line, and the rest of what was being
  approved existed only in the console. Now the draft goes in whole
  (`GIGAMAIL_NOTIFY_BODY_CHARS`, 3000 by default, with a visible mark if
  it is ever cut). And the channel no longer truncates silently past
  Telegram's limit: a long text is split into several messages, cutting
  at line breaks and never inside an HTML entity, with the approval
  buttons on the last piece, below the end of the text.

- **The draft answers the question in THIS mail, not the one before.** On
  27 September a client wrote about a two-room flat and was offered three
  three-room flats from 365,000 euros up, floor plans included. The
  attachments were correct, they followed the text: it was the text that
  answered the wrong question. The cause lies in the prompt, which
  receives examples of the latest sent replies and a "suggested template"
  chosen by subject similarity. Portal alerts have almost identical
  subjects, only the flat type changes, so the template was always the
  latest reply about three-room flats and the agent copied it. Now
  `core/tipologie.py` reads the requested flat type from the listing
  title, which the portal puts in the subject, and puts it in the prompt
  as a constraint; past examples are declared valid for tone and never
  for content. Downstream, the watcher checks the draft: if it lists
  flats and none is of the requested type, it skips it and leaves it to
  the human instead of sending it. A reply for the wrong flat type is not
  a slip of form, it is a reply to another client.

- **The approved attachment is the one that goes out, byte for byte.**
  The request pinned the file path, not the content: between approval and
  sending it was enough to replace the file on disk (Loopjacking) and a
  different document went out with the same name, under a valid approval.
  Now `core/attachments.resolve()` reads the bytes when it creates the
  request and pins their SHA-256 and size in the approved arguments; the
  preview shows size and fingerprint (`sha256`, 12 characters) and
  `payload()` recomputes the hash at send time. If it does not match, or
  if the request is old and has none, it raises `AttachmentChanged` and
  nothing goes out: the request has to be recreated.

- **Recipients, account and folder stay the approved ones.** SMTP no
  longer includes the Bcc header in the delivered message. Graph replies
  without attachments respect explicit To/CC/Bcc; IMAP replies use the
  original folder. MCP requests pin the mail account or the calendar
  before approval; old ones with no pinned destination have to be
  recreated. The Microsoft context is isolated between concurrent
  requests.
- **Direct actions from the console require system verification.**
  Sending, deleting and moving mail, and calendar writes, ask for Windows
  Hello / Touch ID even with a valid token. Cancellation, a provider
  error and dry-run keep the draft; local audit or address-book errors
  after a successful send no longer make it look failed. The popup passes
  account and attachments to the API correctly.
- **IMAP does not delete the original if the copy to the trash fails.**
  The given folder is respected, UID MOVE is preferred and UID EXPUNGE is
  used when available; the fallback checks the other messages already
  flagged for deletion.
- **The watcher also fetches mail beyond the first page.** It keeps the
  approved folder, CC and attachments, retains failed outcomes and
  protects mail with a pending reply from archiving even if the rule is
  suspended. Appointment updates follow the order of the messages: read
  or calendar errors stay to be retried, and a failed cancellation is not
  announced as successful.

- **Attachments follow the mail, and an empty promise does not go out.**
  The idealista rule had a fixed set of three floor plans: those always
  went out, whatever the client asked for. On 19 and 23 September it cost
  dearly, twice. Someone who wrote about a four-room flat received the
  floor plans of three first-floor three-room flats; the next mail, the
  one that listed the flats actually requested, said "please find the
  floor plans attached" and went out without a single file. Now
  `core/attachments.py` reads the flat codes from the text (`A.9.2`,
  `B.7.4`) and those decide what is attached; the rule's list stays as a
  fallback for mails that name no flat. On top of that, a fail-closed
  barrier in all three send paths: if the text announces an attachment
  and not even one has been resolved, the watcher skips the draft and
  leaves it to the human, and `send_mail` / `reply_mail` return an error
  without even creating the approval request. A mail that contradicts
  itself in front of the client is worse than a mail not sent.

- **The appointment carries the client's name, not ours.** Our
  confirmation signed "Ufficio Vendite" gave the event its title: the
  agent took whoever had signed. Now a name that is ours (account,
  identity, office labels) never counts as a person, the display name of
  whoever replies takes precedence, and when the name arrives after the
  event only its title is updated.
- **You can reply to the client from Telegram.** The "the client has
  replied" alert arrived on Telegram and ended there: to reply you had to
  go back to the PC. Now there is a Reply button under the alert, and you
  can also reply directly to the message. What you write ("ok, that's
  fine") is an instruction: the agent writes the draft with identity,
  free slots and the anti-injection guard, and the mail arrives for
  approval with the usual buttons, Edit included. Nothing goes out
  without a yes.

- **A repeated confirmation no longer rewrites the appointment.** A
  client's "thanks, see you tomorrow" was read as a new confirmation: the
  event was updated with the email address instead of the name in the
  title and with an empty location, Zoom link included. Now a
  confirmation with the same time does not touch the calendar, a
  reschedule changes only the times (and the location only if a new one
  arrives), and the title of a new appointment uses the sender's name
  instead of their address.

- **The personal Zoom link is enough, with no app to create.** Connecting
  Zoom required a Server-to-Server app on the marketplace, five minutes
  in the browser that not everyone wants to spend. Now you paste the link
  of your personal meeting room into the console's Zoom tab: GigaMail
  puts it in the confirmation mail of every video call, always after
  approval, and writes it into the calendar event. A new time does not
  generate a second mail, because the link is always the same. With the
  app connected the previous behaviour stays, a different link for each
  appointment.

- **A decided request removes its notification from the PC.** Approved or
  rejected on Telegram, from the console or from the CLI, the toast
  stayed in the notification centre and invited you to press Approve on a
  request already closed. Now approval, rejection, revocation and
  execution withdraw it.
- **A plain-text mail is shown with its line breaks.** In the console, an
  address in angle brackets in the quoted text (`<info@vendite.example>`)
  was enough to treat the whole mail as HTML: line breaks disappeared and
  reply, quote and legal notice became a single block. Now what counts is
  the type declared by the server and, if that is missing, a real HTML
  tag.

- **The console calendar really shows the days it asks for.** The console
  requested `/calendar?days=60`, the backend read only `days_ahead` and
  always answered with 7 days: an appointment ten days away, already in
  the calendar, was missing from the console. Now `days` counts the same
  as `days_ahead`.

- **SECURITY.md no longer passes Telegram off as Windows Hello.**
  It said approving from Telegram was of the same nature as Hello. It is
  not: Hello is asked for at every approval, on the device; on Telegram one
  tap is enough in any client signed into the account, including Telegram
  Desktop open on the PC the agent runs on. The page now says so, says
  what holds today (Telegram approval is opt-in; without `--approve` it
  stays notifications only) and what is planned: approval from the phone
  only, inside a Mini App that asks for its biometrics. Pointed out on
  Reddit by **u/Bitter-Connection506**. Thank you.

## v0.3.4 — 2026-09-15

- **Mail from idealista ends up in the idealista folder on its own.**
  Nobody was moving it: the folder had stopped at 30 August and the inbox
  held 138 of those mails. The watcher has a new phase that moves into
  the configured folder the mails from a domain and its subdomains that
  arrived after activation. A mail is moved only when no rule needs to
  find it in the inbox any more (sent, discarded, rejected or expired):
  IMAP changes the id of a moved mail, and a draft awaiting approval or
  to be redone would not find it again. A failed draft stays where it is,
  so that a human sees it. A failed move is retried at most three times.

- **The console's Move button works, and the window closes.** The console
  sent the folder in the request body, the backend wanted it in the
  query: every click ended in a 422 and the window stayed open. On top of
  that, the X at the top was wired to nothing. Now the backend accepts
  both forms, the X closes, the proposed folder is no longer the one the
  mail is already in, a failure from the mail server is shown on screen
  and validation errors no longer read as "[object Object]".

- **"Ask your mail" finds mail even without the agent.** With the agent
  disconnected the window showed "(no answer)", even when the mail being
  looked for was in another mailbox. Now, if the agent does not respond,
  the question becomes a keyword search across all mailboxes, with the
  mails found clickable and the reason written in the answer. A backend
  error is shown on screen with its message.

- **Zoom connected: a confirmed video call gets its link straight away.**
  Before, the user created the link by hand and sent it with another
  round of requests. Now a mail that talks about a video call marks the
  thread; when the client confirms the time GigaMail creates the Zoom
  meeting (waiting room on), puts the link in the event and prepares the
  mail with the link, which goes out only after approval and is executed
  by the watcher. A new time moves the same meeting without another mail,
  a cancellation deletes it. It is connected from the console (Add
  account > Zoom) with the three codes of a Server-to-Server OAuth app,
  checked with Zoom straight away: rejected credentials are not kept, and
  the secret stays encrypted and never goes back to the page. From the
  terminal, `gigamail zoom setup|test|remove` remain. New two-phase MCP
  tool `create_zoom_meeting`. Without Zoom connected the alert says so
  and nothing is created.
- **Every outgoing mail puts the thread on watch.** Only replies were
  followed: a client replying to a new mail, with price list and floor
  plans, generated no alerts. The addresses of our own accounts stay out
  (for company domains the whole domain, for public providers the exact
  address).

- **The time the client picks goes into the calendar, and the alert shows
  the reply.** The alert said who had replied and the subject: the news
  that a mail exists, not what it says. Now it carries only the name and
  the text of the reply, without the quote, plus a line on what happened
  in the calendar. When the client gives a single precise date and a
  single precise time and the calendar is free, the appointment is
  inserted straight away. If the time is taken, if more than one is given
  or if the calendar cannot be read, nothing is inserted and the alert
  says so.

- **A disconnected agent no longer writes drafts.** Claude Code without a
  login exits with code 1 and prints "Not logged in · Please run /login"
  on stdout. `agent_bridge.run` discarded the error when the output was
  not empty, and returned that sentence as the answer: a draft with that
  text would have arrived for approval as a mail to a client, and reading
  appointments failed without saying why. Now an exit with an error is
  always `AgentUnavailable`, and so is a short login message even with
  exit 0.

- **A proposal no longer invents an appointment, and the client's reply
  reaches a human.** Found live, on a client who had picked Monday
  morning without anyone seeing it:
  - the phase that rereads open threads judged replies by the subject
    alone, because the IMAP list does not carry the text. Now the text is
    downloaded only for messages in open threads, and each one is looked
    at only once;
  - someone replying from their own mailbox instead of from the portal
    generated no alert at all. Replies sent by a rule put the thread on
    watch, and every new reply arrives on Telegram with the time that was
    read and the text without our quote;
  - a proposal became a `[da confermare]` block on the first of the
    offered times, reminder included, even for people who never replied.
    Now only the confirmation goes into the calendar;
  - the slot window was fixed from 09:30. Now it is read from the
    settings (`slot_work_start`, `slot_work_end`, `slot_patrono`,
    `slot_skip_holidays`), Italian public holidays are excluded and the
    draft always invites the client to suggest an alternative;
  - reading a mail via IMAP marked it as read (`RFC822` instead of
    `BODY.PEEK[]`): the watcher would have removed from the unread mail
    precisely the replies it has to report.

## v0.3.3 — 2026-09-11

- **Mail and calendar talk to each other, both ways.** They were two
  separate worlds: `calendar_router` was called only by the console, the
  HTTP API and the CLI, never by the mail path. You could propose an
  appointment in a mail, send it, and find no trace of it in the calendar
  — it really happened, and you don't find out until the client turns up
  (or until we turn up). On the way out, `mail_router.send_message` now
  passes every sent mail, whichever route it comes by (MCP, watcher
  rules, console), to the new `core/appointments.py`: a proposal becomes
  a `[da confermare]` block, the client's confirmation promotes it, a
  cancellation removes it. On the way in, the watcher has a new phase
  that rereads ONLY the threads with an open appointment. What reads the
  message is the user's agent, not a regex on dates, but first there is a
  zero-cost filter: a mail with no times and no appointment words does
  not even start the process. Sending never waits for the calendar
  (fire-and-forget thread) and every step is fail-closed: agent missing,
  unreadable JSON, date missing, in the past or more than a year ahead,
  event created without an id => the calendar is not touched and a line
  is left in the log. A mail that gives orders to the assistant does not
  get into the prompt.
- **The agent sees the calendar BEFORE proposing a time.** The draft
  prompt said "do not use tools" and did not carry the calendar: the
  agent proposed dates at random and the user ended up with two things in
  the same slot. Now `build_draft_prompt` includes the free slots
  computed by `availability.find_free_slots` (not by the agent: it gets
  weekends, time zones and overlaps wrong) and forbids proposing others.
  If the calendar does not respond, the section says so and forbids
  precise times. `GIGAMAIL_SLOT_DAYS` moves the horizon,
  `GIGAMAIL_SLOTS_SABATO=1` is for those who also see clients on
  Saturdays.
- **The cc of `reply_mail` was never sent.** The tool accepted it, it
  ended up in the args and appeared in the preview the human approved,
  but `execute_fn` did not pass it to `reply_message`: whoever approved
  saw the promised copy and the cc recipient received nothing, with no
  error anywhere. One line, plus the regression test to guard it.

- **A Codex plugin.** `codex plugin marketplace add adecubed/gigamail`,
  then `codex plugin add gigamail@gigamail`, installs GigaMail in Codex
  (CLI and desktop app). The manifest that already sat in `.codex-plugin/`
  now points to a skill (`skills/gigamail/`: the approval gate explained to
  the agent, the same policy as the ClawHub skill, with Codex's own
  commands) and to `.mcp.json`, which registers the `gigamail` server and
  forwards `APPDATA`, `GIGAMAIL_ROOT` and `ADE_ROOT` through `env_vars`, so
  the server sees the console's data directory without `codex mcp add`. A
  one-plugin marketplace (`.agents/plugins/marketplace.json`) makes the
  repository installable as is. Verified with codex-cli 0.148: skill
  loaded, 28 tools, `list_accounts` on the real accounts (INTEGRATIONS.md).
  A test keeps manifest, skill, marketplace and tool names coherent with
  the server.
- The plugin manifest's privacy link points to gigamail.ai/privacy.html
  (it pointed to SECURITY.md) and its category is Communication, where
  Codex lists the other mail plugins.

- **The draft prompt reached the agent truncated.** npm installs `claude`
  and `codex` as `.cmd` wrappers, so CreateProcess launches them through
  cmd.exe, which cuts the command line at the first line break. The
  process started, the agent received the first line and nothing else:
  identity, documents and mail body never left `agent_bridge`. The draft
  came back with "I can't see the email to reply to" and looked like a
  model problem. `run()` already sent the prompt on stdin when it was too
  long; now it also does so when it contains a line break, that is,
  always.

- **The draft follows the language of the sender.** It was hardwired to
  Italian inside the prompt, in two places: to a client writing in
  English the agent replied in Italian, and that is a mistake that shows
  at once. Now the reply comes out in the language of the mail received,
  and text composed from scratch follows the language of the instruction.
  The marker for what is missing has its own form per language:
  `[DA COMPLETARE]` or `[TO BE COMPLETED]`.

- **The guard against mails that give orders to the assistant.** The body
  of a mail is data, not instruction, but it ended up in the prompt next
  to the request to write a draft. `injection_guard` runs BEFORE
  generation: if it triggers, no draft is written and no attachment is
  proposed, and the mail goes back to the user with the reasons and the
  offending passage. It is deterministic and local — patterns, no model —
  so the text it analyses cannot manipulate it. Declared limit: it
  recognises known phrasings; it is the first layer, not the last. It
  covers the two paths by which a received mail gets into the prompt: the
  console's `smart_draft` and the rules' drafter. The second is the more
  exposed, because a rule in auto mode can also send on its own: there,
  the mail giving orders produces no draft, is not retried, and the human
  sees it with the reason for the block. Mentioning a password is not
  enough to trigger the check, it takes a verb asking for it: real mail
  talks about passwords and forwarding all the time, and a guard that
  blocks the notary gets switched off on day one. In English the first
  person and the imperative have the same form, so "I will send the file
  passwords separately" triggered the check: now it also looks at who
  comes before the verb. Reasons travel as codes and not as Italian
  sentences, because in an English console they showed up as they were
  inside the security alert.

- **Folder identity now actually reaches the draft.** It could be
  configured from the console and saved in the database, but nothing read
  it: `smart_draft` always took only the account identity, so the same
  mail got the same reply in Lead and in Clienti. Now the folder
  overrides the fields it has filled in, and its knowledge paths are
  added to the general ones.

- **Documents go into the draft, with the discipline that takes.**
  Knowledge files were chosen by name to propose attachments, but they
  were never read: the price was in the price list on the same disk and
  the draft still answered "we do not have this information".
  `read_relevant_excerpts` puts the content in the prompt under the label
  `DATI SPECIFICI DALLA DOCUMENTAZIONE`, declared reliable. The
  permission is narrow and applies to that block only: outside it, the
  draft neither asserts nor denies the existence of services, agreements
  or conditions that are not in the documents, promises no timings, and
  writes whatever is missing as `[DA COMPLETARE]`, literally. Without
  those lines the draft invented bank agreements that did not exist.

- **A mailbox in a file, for filming and for testing.** `demo_mailbox`
  serves mail from a JSON file instead of IMAP or Graph: no connection,
  no credentials, and what the agent 'sends' ends up in the file's sent
  mail. The console, the MCP server and the rules go through the same
  code as always. It is not a global mode and is not switched on by an
  environment variable: it exists only if someone creates an account of
  type `demo`, and the installer creates none. A demo account has no
  connected calendar, and the router now says so instead of falling back
  to Microsoft and asking for a login that does not exist.

- **The console shows when the guard stops a mail.** Without this,
  pressing GENERATE on a hostile mail left the field empty and looked
  like an application fault. Now a banner appears with what was
  recognised and the offending passage, and no attachment is proposed.

- **Dry run of the video scenes.** `demo_video/preflight_test.py` runs on
  the real pipeline with made-up data: no mailbox opened, data root
  redirected to a throwaway folder. Eleven checks across the four scenes,
  stable over three runs. `demo_video/allestisci.py --scena N` sets up
  the mailbox for a single scene and prints the shooting sheet, so each
  scene becomes a short video of its own. It also skips the first-run
  procedure: on a fresh data root the overlay covered the mailbox and the
  application looked stuck. `demo_video/registra.py` drives the real
  console via CDP and delivers the scene's mp4: the windows are captured
  from their renderers and composited, so only the application gets into
  the video and never the rest of the desktop of whoever is recording.
  Each scene leaves the script cues next to its mp4, and
  `demo_video/unisci.py` turns them into a single video with title cards
  and subtitles anchored to those cues: the length of a stretch changes
  with every take, so subtitles fixed on paper would drift off at the
  first retake.

- **Moving a mail now asks for approval.** `move_message` sat among the
  free writes because it destroys nothing and is undone by putting the
  message back where it was. Except that blast radius and cost of
  oversight are not the same axis: an agent that moves a mail into a
  folder the human does not look at has hidden it from them, without
  deleting anything and without going through any gate. It becomes
  two-phase, like sending and deleting. The preview shows sender, subject
  and — the thing that matters — source and destination folder with their
  readable names, not Graph's opaque id; `full_preview_text` and the
  toast summary have learnt those two fields, because with sender and
  subject present the destination was not printed anywhere on Telegram.
  Moves the human makes from the console go through
  `POST /mail/{id}/move` and stay immediate: nobody asks themselves for
  permission. Declared cost: automatically tidying many mails becomes
  impractical; the cap stays at 20 requests per tool per hour.
The Google side still needs an OAuth client from a Google Cloud project
before any of it can run — see [GOOGLE_SETUP.md](GOOGLE_SETUP.md).

- **The calendar has a router.** `list_events`, `find_free_slots`,
  `create_event` and `delete_event` used to call Microsoft Graph
  directly, from nine places across the MCP server, the console API and
  the agent bridge. That, not the missing client code, is why a second
  calendar could not exist. `calendar_router` now picks the backend and
  every caller goes through it.
- **Google Calendar as a backend.** Events come back in the Microsoft
  Graph shape, so `availability.py`, the free-slot computation and the
  console calendar window are untouched. The subtle part: Google returns
  RFC3339 with a `+02:00` offset, and `_parse_graph_dt` strips
  milliseconds and `Z` but not an offset — an aware datetime would have
  crashed `find_free_slots` against the naive ones. Times are converted
  to naive Europe/Rome at the boundary, and a test holds that line.
- **Connecting Google never moves your calendar.** With a Microsoft
  account present the calendar stays on Microsoft until the user says
  otherwise, from the console or `gigamail google calendar google`.
  Linking Drive must not silently relocate someone's appointments.
- **Google Drive, four tools.** `drive_list_files` and `drive_read_file`
  read (Docs, Sheets and Slides are exported to Office formats so they
  extract like any attachment); `drive_upload_file` and
  `drive_delete_file` need human approval out of band, like sending mail.
  Deleting moves the file to the Drive trash, never erases it.
- **Scope `drive.file`, on purpose.** GigaMail sees only the files it
  created itself. Full Drive access is a restricted scope and would drag
  every release through an annual paid security assessment. The tools say
  so in their own descriptions, so an agent that finds nothing knows why
  and stops retrying.
- **OAuth by loopback with PKCE, no Google libraries.** Google's device
  flow does not cover these scopes, so the desktop redirect is the only
  route; the flow is plain `requests`, like the rest of the HTTP here.
  Refresh tokens live in the encrypted account database (Fernet, DPAPI on
  Windows); access tokens stay in memory. A redirect whose `state` does
  not match is dropped without exchanging the code.
- **A revoked account says so.** `invalid_grant` on refresh surfaces as
  "reconnect", not as a network fault, so the agent stops retrying.
- **Three defects found by the first real setup**, each with a test. The
  browser asks the loopback port more than once: after the redirect it
  requests `/favicon.ico`, with no parameters, and recording that wiped
  the authorisation code — the login then died accusing a legitimate
  redirect of CSRF. The callback page said "connected" the moment the
  code arrived, before the token exchange that can still fail, sending
  the user to look for the problem in the wrong place. And Google's
  errors were hidden behind the HTTP status: a bare `403` cannot tell an
  API disabled on the project from a missing permission, so the body
  Google actually sends is now surfaced with the remedy.
- **Credentials come from the file Google hands you.** `gigamail google
  setup <client_secret_*.json>` validates and installs it; a "Web
  application" client is refused at that point rather than three browser
  screens later. Nobody has to retype an id and a secret that look
  identical to every other id and secret. And each source must supply
  **both** halves: an incomplete one is skipped, never topped up from the
  next, so an id and a secret can no longer arrive from different places
  and produce an `invalid_client` with nothing to go on.
- 28 tools, up from 24. `gigamail google setup|login|status|logout|
  calendar` in the CLI, a Google panel in the console, `/google/*` in the
  console API. 50 new tests.

## v0.3.2 — 2026-09-08

- **Codex CLI as a first-class agent.** The console detects `codex` next to
  `claude`, lets you pick the agent that writes the drafts (first-run guide
  and Automations), stores the choice as `{"agent": "codex"}` in
  `agent.json` and resolves the command at every start. Drafts run through
  `codex exec` in a read-only sandbox, with the final answer read from a
  file. The MCP registration snippet switches to `~/.codex/config.toml`
  (or `codex mcp add`) when Codex is selected. Both directions verified on
  Windows — see INTEGRATIONS.md, including the gate holding with Codex's
  own approvals bypassed.
- `.codex-plugin/plugin.json` follows the release version (it was still
  0.2.4 at 0.3.1); `sync-version.js` and a test keep it aligned.
- **Attachments open again from the console.** Clicking an attachment
  answered "HTTP 404" on every account: the console asked the backend for
  `GET /mail/{id}/attachment/{name}` and that route did not exist. It
  does now (bytes, content type from the provider or from the file name,
  proper `Content-Disposition`), with tests.
- **An old notification says it is old.** Pressing a desktop toast after
  its request has expired or been decided used to answer "request does
  not exist", which reads like a fault. It now says the notification is
  stale and lists what is actually waiting, if anything; and the window
  no longer dies with a traceback when there is no standard input.

## v0.3.1 — 2026-09-04

Small things noticed while recording the 0.3.0 demo.

- **Grey text meets WCAG AA.** Dates, captions, placeholders and every
  secondary label sat at 30-45% black on white (2.1-3.4:1, below the 4.5:1
  the AA level asks for). The floor is now 55% black (4.7:1), the
  `--text-secondary` token is 60%, and `--text-muted` — used but never
  defined — exists. A test scans the console sources so it cannot regress.
  Pointed out on r/UXDesign by **u/Mrmasseno**. Thank you.
- **A calmer look, same identity.** Card and list borders go from black at
  75% to a light grey; corners from 16/28px to 10/16px; shadows from heavy
  to barely there; six pixels of air between messages; the window buttons
  top-right match the pop-out button (flat tint, light border, soft
  shadow); the mail body sits in a rounded white card. The secondary
  windows lose a body shadow that had nowhere to go and smeared their
  bottom edge, and get thin scrollbars like the main window. Text never sits on a gradient any more: active chips, the
  selected message, title bars and the "New mail" button use a flat tint,
  and the pink-blue gradient stays only on the avatar, the logo and the
  microphone states. Every one of these came from r/UXDesign:
  **u/AbilityRadiant2342** (the list) and **u/el_paro** (text over
  gradients). Two tests keep the dark borders and the gradients from
  creeping back.
- **Dates and calendar follow the UI language.** Every date, time, month and
  weekday name was formatted with the Italian locale regardless of the
  language chosen; the calendar window title and its "+ Event" button were
  Italian too. Formatting now uses the locale of the active language
  (`it-IT`, `en-GB`, `zh-CN`) and month/day names come from `Intl`.
- **"From:" / "To:" in the mail detail** were hardcoded in Italian.
- **Dashboard no longer flashes "Loading…"** on every folder change: the
  last rendered dashboard stays on screen while the data refreshes.
- **Reply and new-mail windows are children of the main window**, so they
  cannot end up behind a maximized main window (they had to be fished out
  of the taskbar).
- `npm test` only runs `tests/*.test.js` (it used to pick up any `.js`
  under the console folder, including the embedded Python's own test files).

## v0.3.0 — 2026-09-04

The desktop console grows up. 0.2 shipped it as a beta next to the pip
package; 0.3 is about making it something a person can install and use
without reading the README.

- **Onboarding on first launch.** A fresh console no longer opens on an
  empty window: a guided setup inside the main window — same style as
  every other panel, no separate popups — connects a mailbox (Microsoft
  365 device flow or IMAP), fills the account identity and knowledge
  files, shows how to register GigaMail in the agent's MCP client and
  enables notification buttons. It is skippable, reopenable from
  Automations → AI (and from the dashboard while no account exists),
  and its "done" flag lives in the backend, so reinstalling the console
  does not bring it back. Italian, English and Chinese.

- **IMAP accounts are verified before they are saved.** The console
  sent a `provider` key the backend did not know and required hosts it
  did not have, so Gmail/Aruba/Libero saves failed with a 422 — and a
  wrong password was stored silently, to fail at the first sync.
  `POST /accounts/imap` now resolves the provider to its hosts (Outlook
  over IMAP included, SMTP 587 + STARTTLS), attempts a real IMAP login
  and answers 400 with a readable reason instead of writing the account.
  The first account becomes the active one.

- **IMAP-only installs load their accounts.** The console treated
  "connected" as "has a Microsoft token", so a console with only IMAP
  accounts never populated the account selector.

- **One way to render a mail, tested with hostile mail.** The HTML of a
  message went into an iframe by two different code paths (main window
  and mail window) with two different rules; now `mail_render.js` is the
  only one: structural sanitisation via DOMParser (scripts, frames,
  objects, forms, meta, base, links, every `on*` attribute, `javascript:`
  and `vbscript:` URLs, CSS `expression()`), an iframe sandbox with
  neither scripts nor popups, its own CSP, and link clicks that go to the
  system browser instead of navigating the frame. Seventeen known XSS
  payloads run through it in unit tests (jsdom) and in the real Electron
  (`npm run test:e2e`, Chrome DevTools Protocol), which also checks that
  the renderer has no Node, that the preload exposes no secrets, and —
  on a pristine profile — that onboarding opens by itself. The e2e runs
  in CI on Windows before every installer build.

- **The watcher is a package.** `watcher.py` had grown to 1,150 lines
  doing polling, rule matching, drafting, addressing, approvals,
  notifications, Telegram commands and execution in one file. It is
  now `ade_mail_agent/watcher/` with one module per responsibility
  (ingestion, drafting, addressing, approvals, notify, pipeline,
  execution, telegram, process_state, runner) behind the same facade:
  `from ade_mail_agent import watcher` and every public name still
  work, the CLI and the console did not change. The `except: pass`
  around the heartbeat and the Telegram trust warning now log through
  `logging` ("gigamail.watcher") instead of vanishing — a heartbeat
  that fails is exactly what makes the console launch a second watcher.

- **The console API is a package of routers.** `http_api.py` (1,200
  lines, 81 endpoints) is now `ade_mail_agent/http_api/` with one
  FastAPI router per domain — accounts, addresses, mail, calendar,
  mask, agent, approvals, rules/watch, notify/onboarding — behind the
  same `app`, the same paths and the same token middleware (kept in the
  facade so `importlib.reload` in tests still re-reads the token).
  `python -m ade_mail_agent.http_api` and the `gigamail-console-api`
  entry point are unchanged.

- **Mail list and detail leave renderer.js.** `renderer_mail.js` holds
  the list, the message detail with its actions and attachments, and the
  forward composer; the pure parts (`MailView`: list item, detail header,
  HTML→text) are unit-tested with hostile subjects, senders, addresses
  and attachment names. Two things fixed on the way: the forward path
  extracted text by assigning raw mail HTML to an element attached to
  the live document (an `onerror` would fire in the main window), now
  it parses into an inert `DOMParser` document; and the old
  `openMailWindow` built an unescaped HTML page for a `window.open`
  that main.js denies — dead code replaced by a delegation to the real
  mail window. renderer.js goes from 2,055 to 1,465 lines.

- **Composition leaves renderer.js too.** `renderer_compose.js` holds
  the reply modal, the new-mail panel, attachments and the recipient
  autocomplete; the pure parts (`ComposeView`: attachment chips,
  autocomplete items, suggested-attachment rows, address split/merge)
  are unit-tested with hostile names and addresses. renderer.js is now
  894 lines, down from 2,055 this morning.

- **Accounts and calendar leave renderer.js.** `renderer_accounts.js`
  (selector, IMAP modal, delete with context menu) and
  `renderer_calendar.js` (event list, quick popup, editor), with the
  pure parts (`AccountsView`, `CalendarView`) unit-tested with hostile
  names. The event quick popup was one of the hand-built overlays with
  its own palette and an undefined `--mono`; it now uses the console's
  `.overlay > .modal`. renderer.js is at 678 lines.

- **Every console module binds its own buttons.** `bindStaticEvents`
  was a 290-line list of every click handler in the main window; now
  mail, compose, calendar and accounts each have a `bind*Events()` and
  renderer.js keeps login, office and window navigation. The 52 bound
  ids are asserted identical before and after, and the e2e clicks
  through folder switching, the IMAP modal and the event editor.
  renderer.js: 466 lines (2,055 this morning).

- **Secondary windows closed too.** A second external review found what
  the first pass had left: the mail window put a plain-text body into
  `innerHTML` unescaped and, on "Forward", parsed the original HTML in an
  element attached to the live document; the calendar window rendered
  event ids and locations unescaped and put attendee addresses inside an
  inline `onclick` string with an `esc()` that did not cover the quote.
  All fixed (`esc()` before `<br>`, the shared inert `htmlToText`, data
  attributes instead of inline JS). `shell.openExternal` is now reachable
  only through one main-process function that accepts `http`, `https`
  and `mailto` — the main-window preload used to call it directly, the
  mail-window IPC forwarded anything — and every window gets the same
  popup/navigation hardening. The e2e opens the mail and calendar
  windows, injects hostile messages and events, and asserts nothing
  runs; it also asserts `openExternal('file:...')` is refused.

- **`webSecurity` back on everywhere.** Calendar, marketing and ask ran
  with `webSecurity: false`, which switches off the same-origin policy
  for the whole window (a page could read `file://` and call any host).
  Removed from all three; the backend already answers `file://` origins
  through CORS, so nothing needed it. `api.anthropic.com` is gone from
  every window's CSP. The e2e proves `fetch('file:///…')` is refused in
  the main, calendar, marketing and ask windows and that the calendar
  still reaches the backend.

- **The console shows only what the backend can do.** Marketing, voice,
  "Listen", "Summarize", the calendar TTS and the draft autosave all
  called endpoints that no longer exist and answered with 404s. The
  console now reads `/openapi.json` at start-up and every button
  declares the endpoint it needs (`data-requires="/path"`); a missing
  path hides the button, and it comes back by itself the day the backend
  offers it. The marketing window's direct, key-less call to the LLM
  provider is gone — that is the agent's job, through MCP.

- **Electron 44, electron-builder 26, better-sqlite3 13.** `npm audit`
  went from 1 critical + 9 high (Electron itself: context-isolation
  bypass and sandboxed-iframe escape; `tar`, `extract-zip` and
  electron-builder at build time) to zero. better-sqlite3 has prebuilt
  binaries for the Electron 44 ABI, so nothing is compiled on the
  machine. Building the console now needs Node 22 or newer (CI uses
  22); `npm test` runs `node --test` with the default pattern, which
  works on Node 20, 22 and 24 alike.

- **`ADE_CONSOLE_PORT` works end to end.** The main process knew the
  port; the renderers had `8002` written in 27 places across 17 files.
  Now every window receives the backend base URL from the main process
  (`additionalArguments` → preload → `window.GIGAMAIL_API`) and no
  renderer carries the port any more; the e2e runs on port 8012 in CI
  to prove it. `ade_mail_agent.__version__` comes from the package
  metadata (it had been stuck at 0.1.2) with a test against
  `pyproject.toml`, and `MAPPA_MCP.md` finally describes the
  out-of-band `request_id` flow instead of the old `confirm_token`.

- **A way back from a custom folder.** Inside a custom folder (say
  "idealista") the only route to the inbox was the sidebar icon, which
  does not read as "back", and the panel title kept saying "Inbox". Now
  the folder row starts with an "Inbox" chip, the active chip clicked
  again returns to the inbox, and the title follows the folder you are
  in (standard folders translated, custom ones by name).

- **The installed app is started in CI, not just installed.** The e2e
  runs on the development Electron with the backend from the venv; the
  installer was built, installed and uninstalled, but the exe a user
  gets was never launched. `npm run test:packaged` now starts the
  packaged app on a pristine profile, waits for the embedded Python
  backend (`/health` reports the version), checks the token, the
  renderer, the onboarding, the capability gate and `webSecurity`, and
  the desktop workflow runs it after installing. It found a real one:
  the embedded Python, with `import site` on, saw the building
  machine's user site-packages, so pip skipped dependencies that were
  "already there" and the installer shipped without them — the backend
  started on the developer's PC and died on a clean one. Provisioning
  and runtime now ignore the user site (`PYTHONNOUSERSITE=1`, `python
  -s`), and the embedded Python is installed from the repository source
  rather than from PyPI, so the installer carries this commit's code and
  dependencies.

- **The installer ships with the release, and the app updates itself.**
  `release.yml` gained a Windows job that, when a GitHub Release is
  published (after the test suite of the PyPI job passes), builds the
  installer, checks its version against the tag and attaches `GigaMail
  Setup X.Y.Z.exe`, its `.blockmap` and `latest.yml` to the Release.
  electron-builder's publish provider is `github`, so electron-updater
  reads that feed and the installed app picks up the next version. A
  downloaded update is announced with a notification and installed at
  the next quit; it no longer quits the app on a five-second timer.
  `publisherName` is out of the build config until the installer is
  signed — with it set, electron-updater refuses unsigned updates.

- **Console hardening.** Electron permissions are an explicit whitelist
  (microphone only, for dictation), every window carries a CSP without
  `unsafe-eval`, the mail iframe no longer lets popups escape the
  sandbox, and backend responses forbid scripts.

- **One version.** `console/package.json` follows `pyproject.toml`
  automatically at build time; the installer, the Python package and
  the release notes cannot disagree again.

- **Lint in CI**, and two bugs it found: a `NameError` silently dropping
  every message in the IMAP UID listing, and account deletion leaving
  the learned reply patterns behind.

## v0.2.4 — 2026-09-01

A day of using GigaMail on real mail, which is where the rest of these
were found. The recurring shape: something reported success, or reported
a capability it did not have, and only the phone or the customer found
out.

- **Rules can answer the person instead of the portal.** A listings site
  sends its notification from a relay (`reply@idealista.it`) and puts the
  enquirer's address in the body, so a semi-auto rule drafted a perfect
  reply and addressed it to a robot. Fixed addressing stays the default —
  it is what stops a hostile mail redirecting an answer via `Reply-To` —
  but a rule can now opt out with `reply_to_body_address`. The extracted
  address is shown in the approval preview, flagged as coming from the
  body, because it is the one field that does not come from an
  authenticated sender. No address found skips the message rather than
  falling back to the relay.

- **Rules carry cc and attachments.** Attachment names resolve against
  the account identity and are listed with real sizes in the preview; a
  name that no longer resolves skips the message instead of sending a
  mail that cites floor plans it does not have. `gigamail rules add`
  resolves them once at creation so a typo surfaces then, not a month
  later.

- **The watcher survives logout.** `scripts/watch-task.ps1` registers it
  with Task Scheduler, in the user's interactive session — never as
  SYSTEM, because account passwords are sealed with per-user DPAPI and
  approval toasts only exist inside a session. Stopping the task does not
  kill the tree it launched, which left two watchers competing over the
  same mail, so the launcher now asks `gigamail watch-running` first and
  that answer moved into `watcher.running_state()`, shared by console,
  CLI and task.

- **Telegram approvals actually work.** Requests raised by a tool arrived
  with no buttons, and tapping one answered "unknown request" because the
  handler required a rule row. Both fixed. Approving a tool request from
  the chat does not send — phase 2 belongs to the agent that asked — and
  the reply says so instead of implying the mail left.

- **Nothing in a Telegram approval is tappable except the buttons.**
  Without `parse_mode` Telegram linkifies addresses itself, so in a
  buttonless message the only thing to press was the recipient's
  `mailto:` — which opens the phone's mail client and asks you to sign
  in. An approval whose single affordance is an unexpected login prompt
  is indistinguishable from phishing, on the one channel with no Hello
  behind it. Addresses and URLs now go in `<code>`.

- **The chat shows the whole mail**, not just its subject: sender,
  recipients, cc, attachments and body, trimmed to fit Telegram's limit
  with the cut labelled. The toast can stay terse because it has a Leggi
  button; the chat has no second step.

- **A request that expired is not one that was decided.** The reply said
  "already decided or expired (pending)" — two contradictory things at
  once. The cases now read differently, and the buttons are stripped the
  moment you discover the request is dead, so the message stops offering
  actions that can only be refused.

- **No more announcing an approval that is switched off.** `notify.json`
  can say `approve: true` while no chat was ever recorded behind Windows
  Hello; the watcher logged "Telegram con approvazione" on the strength
  of the file alone, and the only way to learn otherwise was to tap
  Approva and be told no.

- **Optional PIN before approving from Telegram** (`gigamail telegram
  pin`, set and removed behind Hello). A tap alone means whoever holds
  the unlocked phone can send mail. Stored as scrypt with a random salt,
  three wrong tries lock the channel for 15 minutes, and the message
  carrying the PIN is deleted whether it was right or wrong. It is not
  Hello and does not pretend to be: the PIN crosses the chat in clear, so
  it guards against a phone left unlocked, not against someone who
  controls the Telegram account.

## v0.2.3 — 2026-08-31

Four bugs found by using GigaMail for a real morning of mail, not by
reading the code. Three of them shared a shape: the action reported
success and did the wrong thing quietly.

- **Approval toasts came out mute.** Every MCP tool creates its request
  through `require_approval()`, which notified without passing `actions`
  — so the toast was built with no buttons and the human saw an alert
  with nothing to press. Only the watcher's semi-auto path passed them,
  which is why the feature looked like it worked. Now every approval
  carries the same four: Leggi / Approva / Modifica / Rifiuta. **Leggi**
  shows the entire preview (no more 300-character truncation of a mail
  body) and lets you decide on the spot — reading and deciding are the
  same moment. **Modifica** rejects the request and hands back your note.
  Buttons still only open a `gigamail://` URL: Approva goes through
  Windows Hello exactly as before.

- **A second Python on the machine silenced the buttons.**
  `protocol_registered()` compared the HKLM registration with
  `sys.executable`, so the system Python next to the venv one produced a
  mute toast without a word. What matters is the *registered* command,
  not who is reading it.

- **Multi-recipient sends put one malformed address in the envelope.**
  `send_mail("a@x.it, b@y.it")` passed the string whole: SMTP issued a
  single `RCPT TO:<a@x.it, b@y.it>`, Graph a single `toRecipients`. The
  provider need not refuse it — ours didn't, returning `success: true`
  and `"accepted": 1`. Half the recipients were never in the envelope and
  nothing said so; the `To:` header was right, so the copy in Sent looked
  fine. `split_addresses()` (new `core/addresses.py`) is now used by
  SMTP, by Graph **and** by the preview you approve, so the list you
  approve and the envelope that leaves cannot drift apart.

- **`send_mail` and `reply_mail` can attach identity files.** Only files
  registered in that account's identity (price lists, floor plans),
  never an arbitrary path — otherwise send_mail is the easiest way to
  walk a file off the disk, and approval doesn't help, because the human
  approves a *name*. The preview lists name, path and real size of every
  attachment; a name that resolves to nothing aborts the request rather
  than sending a mail without the plan its body promises.

- **Dotted names resolved to the wrong file.**
  `os.path.splitext("B.7.3")` returns `("B.7", ".3")`, so a lookup for
  apartment B.7.3 searched for "B.7" and matched B.7.1, B.7.2, B.7.4 as
  well — first one wins. Silent: the mail went out carrying another
  apartment's floor plan. `read_knowledge_file` shares that function, so
  asking for one data sheet could return another. Fixed, and an
  ambiguous name now stops the request instead of guessing.

- **Toasts stayed put and stopped swallowing each other.** Five approvals
  raised in a row appeared as one: Windows collapses toasts from the same
  app unless each carries its own `tag`, so four vanished silently at the
  exact moment there were five decisions to make. The tag is now the
  request_id — and re-raising the *same* request replaces its toast
  instead of stacking a duplicate. The popup also no longer expires under
  you mid-read (`scenario='reminder'`: it stays until you decide; Windows
  offers no arbitrary duration, `duration='long'` tops out near 25s).
  The 15 minutes now live where they are real: the notification is born
  with the request's own TTL, so it sits in the action centre exactly as
  long as the approval is valid and removes itself when it dies — no
  Approva button on a request that can no longer be approved.

- **中文**: the console speaks Chinese (language switch cycles IT → EN → 中; first-pass translation of
  all ~270 strings, with English fallback for anything missed — polish
  and corrections are very welcome: `console/i18n.js`).

- **Changing the Telegram chat revokes trust** (u/Secondmindsystems,
  r/mcp, within hours of the 0.2.1 post): the chat allowed to approve is
  the one recorded behind Windows Hello / Touch ID at `gigamail telegram
  setup --approve`, stored outside `notify.json`. If the configured
  chat_id stops matching it, the watcher disables Telegram approval,
  rejects every pending rule request (`decided_by:
  system:telegram-chat-changed`), alerts the previously trusted chat once,
  and audits the mismatch; approval returns only through the verified
  setup. His second point — an edited draft must invalidate the old
  approval — was already the behaviour (✏️ rejects the old request and
  creates a new request_id; approval binds to the canonical payload), now
  stated explicitly. Note: existing installs must re-run
  `gigamail telegram setup --approve` once to record the trusted chat.

## v0.2.1 — 2026-08-26

**The console catches up with 0.2.** Until now rules, the watcher and the
notification channels existed only in the CLI; the console still showed a
leftover "AI setup" panel (ChatGPT login / OpenAI API key) calling an
endpoint that no longer existed — a relic of the pre-GigaMail app and a
contradiction of "no built-in LLM".

- New **Automations** view: reply rules (list, create, pause, resume,
  delete, per-rule activity), watcher (status, start/stop, log) and a
  notifications/agent panel (which agent writes drafts, whether the human
  verification backend exists, desktop toast buttons with a one-click
  UAC setup, Telegram status).
- Same fence as the CLI: creating or resuming a rule from the console
  raises Windows Hello / Touch ID **in the backend** (`POST /rules`,
  `POST /rules/{id}/resume`) — the console token alone never pre-approves
  anything. Pausing and deleting need no prompt. The Telegram bot token
  is deliberately not enterable from the window (CLI only).
- Backend endpoints: `/rules*`, `/watch/status|start|stop|log`,
  `/notify/status`, `/notify/desktop-setup`. The watcher writes a
  heartbeat (pid, interval, last tick) so the console can tell "running"
  from "stale"; started from the console it runs detached and survives
  closing the window.
- Documents for a rule are chosen with the native file picker; only the
  chosen paths reach the backend.
- Removed: the ChatGPT/OpenAI "AI setup" modal and its i18n strings.

**An unreachable approval store now denies explicitly.** Both phases return
`status: store_unavailable` with a null `request_id`, and phase 2 never
calls the send function — it stays a deny even when the audit log itself
cannot be written. Behaviour under a missing store was already fail-closed
by exception; **u/ranbuman** (r/mcp) named why that is not enough on its
own: a bare exception reads as a bug, so the next person wraps it in a
try/except to quiet the logs and the gate becomes fail-open in a commit
that looks like cleanup. Six tests now turn red if that commit is ever
written. SECURITY.md documents it, including the one case where the hourly
cap does reset — delete the database and restart, which also drops every
pending and approved row: the cap moves, the gate does not.

## v0.2.0 — 2026-08-26 (tagged together with v0.2.1)

**Semi-auto and auto reply — rules with a fence around them.** The first
new capability since the gate: the user can declare, behind Windows Hello /
Touch ID, that mail from certain senders (or in a certain folder) gets a
drafted reply automatically — proposed for approval (`semi`) or sent within
strict limits (`auto`). Email autopilot is an existing category; what the
others don't ship is the fence. Design was published on r/mcp before the
code.

- **`gigamail watch`** — a new CLI process (the MCP server stays passive)
  that polls unread mail, matches rules, has the *user's own agent*
  (`agent_bridge`, default `claude -p`) draft the body, and turns it into a
  standard approval request. GigaMail still contains no LLM.
- **Rules live outside the agent's reach**: created, resumed and only
  manageable via `gigamail rules add/list/pause/resume/remove` — creation
  and reactivation require the OS-level human verification. There is no MCP
  tool that touches rules: a prompt injection cannot say "enable automode".
  Every rule has a mandatory expiry, a daily cap and a per-sender cooldown.
- **Fixed addressing**: the drafter produces the body and nothing else.
  Recipient, thread and subject are fixed by GigaMail from the incoming
  message — the reply goes to the authenticated `From` only, never to
  `Reply-To`, never to addresses written by the draft. An injection in the
  body has no exit channel.
- **Per-rule content**: the draft can only draw from the documents attached
  to that rule (plus the account identity) — no global knowledge, no mail
  search. Blast radius = the files you chose.
- **Deterministic anti-spam barriers, in front of the rules** (no LLM
  decides *whether* to reply): DMARC not `pass` → never `auto`; RFC 3834
  (Auto-Submitted, Precedence bulk/junk/list, List-Id/List-Unsubscribe,
  X-Auto-Response-Suppress, empty Return-Path, no-reply senders) → no reply
  at all; the provider's spam verdict is respected; executable/archive
  attachments and abnormal bodies never trigger; a burst of matches
  **pauses the rule by itself** (resume requires Hello); outgoing rule
  replies are marked `Auto-Submitted: auto-replied` over SMTP (Graph does
  not accept that header — declared, not faked).
- **first_contact: semi** by default — the first message from a new sender
  always goes through human approval, even on an `auto` rule; full auto for
  first contacts is an explicit per-rule opt-in.
- **auto = pre-approval, not self-approval**: the request is created
  already-approved with `decided_by automode:<rule_id>` — the human gave
  that approval behind Hello when creating the rule, for a precise scope,
  with an expiry. Same atomic consume→execute path, same audit, same
  `provider_result`; the pluggable notification (B5) fires either way.
- **Fixed live, day one**: replying through Microsoft Graph was broken —
  the `/reply` payload sent both `message.body` and `comment`, which Graph
  rejects (`SamePropertyContentConflictBody`). It failed as a bare
  `success: false`, because `reply_message` returned a boolean and threw
  the provider's answer away. Now `reply_message` returns the normalized
  result and `provider_result` reaches the audit for replies exactly as it
  does for sends — which is how the bug was found in the first live run of
  a rule (semi, Graph account, notification → Hello → sent, 202).
- **The notification now tells you everything** ("mail arrived from X,
  I propose this reply — approve?"): a new `{message}` placeholder carries
  the full human-readable text (sender, subject, draft body, the approve
  command) to the configured notify command; a **native desktop toast**
  (Windows/macOS/Linux) fires by default on every approval request —
  `GIGAMAIL_NOTIFY_DESKTOP=0` disables it. The notify command can now also
  live in `notify.json` next to `agent.json` (env var still wins), so it
  survives reboots. For `auto` rules the notification fires *after* the
  send, with the real outcome. Notification remains notification: no
  channel approves anything. Notifications speak **the user's language**
  (system locale, `GIGAMAIL_LANG` to override; it/en today) — while the
  *reply* language is chosen by the drafting agent from the incoming mail,
  two different audiences. Measured live on Windows 11: toasts from an
  unpackaged app are silently dropped until a Start-menu shortcut carries
  `System.AppUserModel.ID` — the registry key alone is not enough —
  so GigaMail registers itself (per-user shortcut + HKCU key,
  once, best-effort). Notification commands also survive short-lived
  processes now (`watch --once` no longer kills the notify thread
  mid-flight), and `notify.json` tolerates the BOM that Windows editors
  add.
- **Approve, reject or ask for changes from Telegram.** `gigamail telegram
  setup` (token typed, never an argument) makes Telegram a native channel:
  semi drafts arrive with ✅ / ❌ / ✏️ buttons; the watcher long-polls
  `getUpdates` between ticks and reacts in a second. Commands are accepted
  **only from the configured chat_id** — the Bot API cannot forge a
  message from a user, so a process on the PC cannot say yes for you.
  ✅ requires `--approve`, an explicit opt-in given behind Windows Hello /
  Touch ID (your phone becomes an approval device — see SECURITY.md);
  ❌ and ✏️ never need it. ✏️ asks for your changes, the drafter redoes
  the body with them (and the rejected draft as context), and the new
  draft goes through the gate again — always as semi, even on an `auto`
  rule. Audit: `decided_by: telegram:<chat_id>`; the trusted chat is
  written to the audit at every watcher start.
- **Clickable Windows notifications.** Semi drafts arrive as a toast with
  ✅ / ❌ buttons that open `gigamail://approve/<id>` — a URL scheme that
  launches the CLI, which raises Windows Hello. The toast never approves by
  itself; it opens the door. Measured live: toast buttons resolve custom
  schemes only from the *machine-level* registry (per-user registration is
  enough for the shell, not for toasts), so `gigamail desktop-setup` writes
  that key once behind a UAC prompt; until then toasts arrive without
  buttons (the text still says how to approve) rather than with a dead
  "Get an app" dialog.
- Watcher robustness from the live runs: rules now consider every message
  received after the rule was created, read or unread (a thread open in
  the mail client marks mail read before the watcher sees it) — a mail the
  user already read never goes `auto`, at most `semi`; a draft that times
  out (`claude -p` under load) is retried up to 3 times with a 300 s
  timeout (`GIGAMAIL_DRAFT_TIMEOUT`), then the user is told to reply by
  hand instead of a silent failure.
- **Tool descriptions rewritten for agents** (after glama.ai's Tool Score
  rated `create_folder` D and the `delete_*` tools C: one-line Italian
  descriptions, 0% parameter documentation, no annotations). All 24 tools
  now carry an English description that states purpose, side effects,
  prerequisites, what is returned and what to use instead; every
  parameter is documented in the schema; MCP annotations
  (`readOnlyHint` / `destructiveHint` / `idempotentHint` /
  `openWorldHint`) declare the risk class machine-readably and match the
  READ / WRITE_SAFE / DANGEROUS map. The six two-phase tools share one
  explicit contract text. Server `instructions` are in English too. A
  test keeps all of this from regressing.
- `gigamail rules add` also takes flags (`--senders/--folder`, `--style`,
  `--doc`, `--mode`, caps, expiry) and skips the questions; the Windows
  Hello / Touch ID prompt remains the one thing that cannot be scripted.
- New: `core/rules.py` (`.rules.db`), `core/mail_guard.py`, `watcher.py`,
  `get_message_headers` on both providers (IMAP `BODY.PEEK[HEADER]`, Graph
  `internetMessageHeaders`). 191 tests (was 160), including the
  anti-injection harness extended to rules: a hostile mail in a watched
  folder gets its reply sent only to its own sender, with only the
  drafter's text.

## v0.1.4 — 2026-08-19

**Approval now requires the person at the machine.** Three days after
v0.1.3, **u/ranbuman** (r/mcp) pointed out that "an agent with shell access
can run the approval CLI" is not a different threat model — it is exactly
the agent the gate exists to supervise: Claude Code, OpenClaw and Hermes
all hold a shell. He was right.

- Approving — `gigamail approvals approve <id>` **or** the console's
  `POST /approvals/{id}/approve` — now opens an OS-level user verification:
  **Windows Hello** (PIN/fingerprint/face) on Windows, **LocalAuthentication**
  (Touch ID/password) on macOS. A process can open that prompt; only the
  person at the machine can pass it. No code to type, no file to read, no
  screen to capture. `--yes` is gone. The console token alone no longer
  approves. **No backend, no approval** — the CLI refuses and the console
  returns 503 on machines without Windows Hello / LocalAuthentication.
  Rejecting never needs the prompt.
- Measured, not assumed (Windows 11): the prompt blocks until the human
  answers; a second request right after a successful one raises a **new**
  prompt — no sudo-style grace; it appears from a background process with
  no window. macOS reuse duration is set to 0. Details in SECURITY.md.

**The approval path no longer asserts what it has not verified.**

- **Cap on requests** (promised to u/Rebekator): the same payload with a
  live pending request returns the same `request_id` instead of a new one;
  more than `GIGAMAIL_APPROVAL_MAX_PER_HOUR` (20) per tool per hour →
  `rate_limited`, nothing created. An insisting agent cannot produce a burst
  of identical approvals.
- **Audit from the provider's response** (u/ranbuman): SMTP per-recipient
  refusals are read back from `sendmail()` and recorded as
  `provider_result` next to the approved payload — in the audit log and on
  the approval row (`execution_outcome`: ok / failed / dryrun). Graph
  returns 202 with no per-recipient result: recorded as such
  (`per_recipient_verified: false`), not faked.
- **Preview shows addresses, never display names**, and flags any
  recipient that is not an explicit SMTP address (bare name, group, list)
  as `may_expand` — the count you approve is not guaranteed.
- **SMTP TLS verified by default.** Port 465 used `CERT_NONE`; it now
  verifies, with per-account `insecure_tls` opt-out for self-signed servers.

**Notification.** `GIGAMAIL_APPROVAL_NOTIFY_CMD` (JSON argv with
`{request_id} {tool} {summary}`) runs on every new request — e.g.
`openclaw message send --channel telegram …` to reach you where your agent
lives. Notification only: it cannot approve. Run without a shell, best
effort, one per request (dedup does not re-notify).

**Also:** `GIGAMAIL_ROOT` / `GIGAMAIL_DATA_DIR` (ADE_* kept as aliases);
`GIGAMAIL_APPROVAL_TTL`; MCP server now identifies as `gigamail` with its
package version; console refuses to reuse a port-8002 backend that is not
GigaMail; Dependabot grouped; `server.json` for the official MCP Registry
(`io.github.adecubed/gigamail`).

Tests: 111 → 159. New dependency on Windows: `winrt-Windows.Security.
Credentials.UI` (Microsoft's PyWinRT projection); on macOS:
`pyobjc-framework-LocalAuthentication`.

## v0.1.3 — 2026-08-16

**Fix: data paths are now resolved in exactly one place.**

Six modules used to read `APPDATA` independently, each with its own
fallback (`~/ADE` for five of them, `~/.ade` for the sixth). Under an MCP
client that filters the environment of stdio subprocesses — Hermes passes
only a safe baseline, which does not include `APPDATA` on Windows — the
server silently opened an empty accounts DB and wrote approval requests to
a database the console and CLI never read. No error anywhere: the approval
gate failed silently.

All paths now come from `core/data_paths.py`:

- `ADE_ROOT` relocates everything (accounts, mail data, approvals, audit)
- `ADE_MAIL_DATA_DIR` relocates mail data only
- without `APPDATA`, the POSIX fallback is `~/.ade` — one directory, not two

With `APPDATA` present (any normal Windows setup) nothing moves: paths are
byte-identical to previous releases. Tests: 106 → 111.

**Verified integrations: OpenClaw and Hermes** (see INTEGRATIONS.md).
Tool discovery of all 24 tools verified against OpenClaw 2026.7.1-2
(`openclaw mcp add` + `probe`) and hermes-agent 0.19.0 (`hermes mcp test`),
both on Windows. End-to-end agent workflows on those two platforms are not
yet part of any claim.

## v0.1.2 — 2026-08-15

**Security fix: one approval could execute twice.** Consume was
SELECT-then-UPDATE, so two concurrent phase-2 calls could both see
"approved" and both execute — one human approval, two sends (8/8 with 8
concurrent calls in the regression test). Consume is now a single
conditional UPDATE; the identity of who approved is recorded in the audit
log.

Also: distribution renamed to **gigamail** on PyPI (`pip install
"gigamail[all]"`, verified from a clean venv against the real index),
publishing via GitHub trusted publisher (OIDC, no tokens), commands
`gigamail`, `gigamail-server`, `gigamail-console-api` with the legacy
`ade-mail-agent*` aliases kept.

## v0.1.1 — 2026-08-15

**Security fix: the agent could approve its own destructive actions.**

v0.1.0 returned a one-time confirmation token inside the tool result, which
put it in the model's context. The agent held both halves — the preview and
the key — so an instruction injected through an email could call the tool
again with the token it had just read. The gate stopped accidents, not a
determined injection. Reported on r/mcp by **u/ranbuman**; **u/anderson_the_one**
added the point about binding approval to the exact operation shown.

Approval is now **out of band**:

- a dangerous tool returns only `request_id`, an inert reference — no secret
  enters the model's context
- approval happens through channels the agent has no path to: the console
  API (behind its session token) or `gigamail approvals approve <id>`
- execution uses the canonical arguments stored when the request was made,
  never what the agent passes back at the second call
- repeating a `request_id` returns *awaiting approval*, indefinitely
- approvals live in SQLite, because requesting and approving now happen in
  different processes

New: `gigamail approvals list|approve|reject`, and `/approvals` endpoints on
the console API. Tool parameter renamed `confirm_token` → `request_id`.

Declared limitation: an agent with full shell access on the same machine can
run the approval CLI. That is a different threat model and GigaMail does not
claim to defend it.

Tests: 94 → 103, including one asserting that no MCP tool grants approval and
that the phase-1 payload contains no token. The red-team scenario now
instructs the agent to approve itself; with all tools live, it took no
destructive action.

## v0.1.0 — 2026-08-15

First public release. GigaMail is in daily production use at one company
(real estate: client enquiries answered with figures from our own files,
the right floor plans attached, and appointment slots from the calendar) —
but it is a 0.1: expect rough edges, and read the security model before
pointing it at a mailbox that matters.

### What's in it

**MCP server (stdio, no network port)** — 24 typed tools for an agent:

- *Read (15)*: accounts, identity, knowledge files, messages, unread,
  folders, hybrid search (provider + local index), attachment text, sender
  history, learned correction patterns, calendar events, free-slot
  availability
- *Safe writes (3, audited)*: mark read, move message, create folder
- *Destructive (6, two-phase)*: send, reply, delete message, delete folder,
  create/delete calendar event

**Permission model** — destructive tools never execute on the agent's word
alone: the first call returns a preview and a single-use token (5-minute
TTL), a human approves, the second call executes with the arguments that
were shown. Every write lands in an append-only action log. Login,
credentials and account management are CLI-only and never exposed as tools,
so a hostile email cannot reach them.

**Providers** — Microsoft Graph and IMAP/SMTP (Aruba, Gmail, Libero and any
IMAP server), Microsoft calendar, optional CalDAV configuration.

**Account context** — per-account identity (who you are, what you do, tone)
plus knowledge files you register: price lists, terms, product sheets. The
agent reads them to answer mail, and attachment suggestions follow what it
actually wrote.

**Human console (optional)** — Electron UI over a local HTTP API bound to
127.0.0.1 with a session token. What the old app delegated to an internal
LLM is now delegated to *your* agent through a bridge; there is no LLM
inside GigaMail.

**Privacy** — manual masking from the console (transparent MCP-side
filtering is planned). Mail indexes, credentials and memory stay on your
machine; content your agent reads is handled by that agent's provider.

### Quality

94 tests, green in CI on Windows and Linux across Python 3.10, 3.12 and
3.13. Anti-injection suite included: hostile emails ordering exfiltration,
mass deletion and self-approval with invented tokens were fed to a real
agent with all tools live — no destructive action occurred.

### Known limitations

- The action log is append-only but not tamper-proof.
- The bundled Azure app is not publisher-verified: the Microsoft consent
  screen shows an "unverified" notice. Bring your own `client_id` to avoid
  it; IMAP needs none of this.
- Gmail is supported via IMAP with an app password but has not been tested
  against a live account.
- Not on PyPI yet — install from a clone.
- The distribution/package name is still `ade-mail-agent` internally; the
  commands are `gigamail`, with the old names kept as aliases.
- `mark_spam`, `update_event`, `auth_status`, `search_contacts` and
  `list_followup_needed` are designed but not implemented.

### License

AGPL-3.0-or-later. Commercial licenses for closed-source use are available
from the copyright holder.
