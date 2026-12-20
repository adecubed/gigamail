<div align="center">
  <img src="../brand/how-it-works.gif" alt="How Jo gives her agent GIGA powers on her mail, and keeps it safe" width="720" />

  <h1>GigaMail</h1>

  <p>
    <a href="../../README.md">English</a> ·
    <strong>Italiano</strong> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <a href="README.zh.md">中文</a>
  </p>

  <p><strong>Tutte le tue caselle in un'app, con il tuo agente AI dentro.</strong></p>

  <p>
    GigaMail è un'app di posta gratuita per Windows, macOS e Linux. Riunisce Gmail, Outlook e qualsiasi account IMAP in un'unica casella, sul tuo computer.<br />
    Il tuo agente AI (Claude, ChatGPT o qualunque client MCP) legge, cerca e prepara le risposte per te. Niente parte senza il tuo OK.
  </p>

  <p>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/download-windows-dark.svg"><img src="../brand/readme/download-windows-light.svg" alt="Scarica per Windows"></picture></a>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/download-macos-dark.svg"><img src="../brand/readme/download-macos-light.svg" alt="Scarica per macOS"></picture></a>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/download-linux-dark.svg"><img src="../brand/readme/download-linux-light.svg" alt="Scarica per Linux (beta)"></picture></a>
  </p>

  <p>
    <a href="https://gigamail.ai"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-site-dark.svg"><img src="../brand/readme/link-site-light.svg" alt="gigamail.ai"></picture></a>
    <a href="https://modelcontextprotocol.io"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-mcp-dark.svg"><img src="../brand/readme/link-mcp-light.svg" alt="Server MCP"></picture></a>
    <a href="../../plugins/gigamail/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-claude-code-dark.svg"><img src="../brand/readme/link-claude-code-light.svg" alt="Plugin Claude Code"></picture></a>
    <a href="https://chatgpt.com/plugins/plugins_6aa41ff2b150819181fcdf4c944933a3"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-codex-dark.svg"><img src="../brand/readme/link-codex-light.svg" alt="Plugin Codex"></picture></a>
    <a href="https://clawhub.ai/adecubed/skills/gigamail"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-openclaw-dark.svg"><img src="../brand/readme/link-openclaw-light.svg" alt="Plugin OpenClaw"></picture></a>
    <a href="https://github.com/adecubed/hermes-plugin-gigamail"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-hermes-dark.svg"><img src="../brand/readme/link-hermes-light.svg" alt="Plugin Hermes Agent"></picture></a>
    <a href="../../LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-license-dark.svg"><img src="../brand/readme/link-license-light.svg" alt="Licenza AGPL-3.0"></picture></a>
  </p>

  <p>
    <a href="https://pypi.org/project/gigamail/"><img src="https://img.shields.io/pypi/v/gigamail?label=pip%20install%20gigamail&color=5b6bff" alt="PyPI" /></a>
    <a href="https://pepy.tech/projects/gigamail"><img src="https://static.pepy.tech/personalized-badge/gigamail?period=total&units=INTERNATIONAL_SYSTEM&left_color=GREY&right_color=GREEN&left_text=downloads" alt="Download da PyPI" /></a>
    <a href="https://github.com/adecubed/gigamail"><img src="https://img.shields.io/github/stars/adecubed/gigamail?style=flat&color=ffb000" alt="Stelle su GitHub" /></a>
    <a href="https://github.com/adecubed/gigamail/actions/workflows/ci.yml"><img src="https://github.com/adecubed/gigamail/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
    <a href="https://codecov.io/gh/adecubed/gigamail"><img src="https://codecov.io/gh/adecubed/gigamail/graph/badge.svg" alt="Coverage" /></a>
    <a href="https://github.com/adecubed/gigamail/actions/workflows/codeql.yml"><img src="https://github.com/adecubed/gigamail/actions/workflows/codeql.yml/badge.svg" alt="CodeQL" /></a>
    <a href="https://scorecard.dev/viewer/?uri=github.com/adecubed/gigamail"><img src="https://api.scorecard.dev/projects/github.com/adecubed/gigamail/badge" alt="OpenSSF Scorecard" /></a>
  </p>

  <p>
    <a href="#funzioni">Funzioni</a> ·
    <a href="#installazione">Installazione</a> ·
    <a href="#collega-il-tuo-agente">Collega il tuo agente</a> ·
    <a href="#sicurezza">Sicurezza</a> ·
    <a href="#privacy">Privacy</a> ·
    <a href="../guide.it.md">Guida</a> ·
    <a href="../../CHANGELOG.md">Changelog</a>
  </p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../shots/console-dark.webp" />
    <img src="../shots/console-light.webp" alt="La finestra di GigaMail: la casella, una mail aperta con le sue azioni e la barra dell'agente in basso." width="100%" />
  </picture>
</p>

## Funzioni

- **Il tuo agente, dentro la posta.** Gli chiedi qualsiasi cosa dalla barra dell'agente: legge, cerca e scrive la risposta.
- **Niente parte senza di te.** Invio, cancellazione e spostamento aspettano la tua approvazione: Windows Hello, Touch ID, un PIN su Linux o Telegram.
- **Tutti gli account in un posto.** Microsoft 365 e Outlook, Gmail e qualunque account IMAP, con il tuo calendario Microsoft o Google.
- **Il tuo archivio sul tuo computer.** Ogni mail e ogni allegato salvati in locale, cercabili offline, anche quando il server non li ha più.
- **Risposte che suonano come te.** Identità, listini e documenti per account; le bozze propongono solo orari liberi nel tuo calendario.
- **Regole di risposta.** Le mail dai mittenti che scegli ricevono una bozza da sole, o una risposta, con scadenza e tetto giornaliero.
- **Mascheramento.** IBAN, codici fiscali, telefoni e altro vengono nascosti prima che l'agente li legga.
- **Posta cifrata** con OpenPGP (beta), che funziona con Thunderbird e Delta Chat.
- **Gratis, senza pubblicità.** Non abbiamo nessun server che vede la tua posta.

[Tutto quello che fa](../guide.it.md)

## Com'è

<p align="center"><strong>Chiedi al tuo agente</strong></p>

Apri una mail e chiedi nella barra in basso: la mail è già allegata alla domanda. L'agente la legge con i tuoi documenti e il calendario, e niente di quello che scrive parte senza il tuo OK.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../shots/console-agentbar-dark-it.webp" />
    <img src="../shots/console-agentbar-light-it.webp" alt="La console con una richiesta di preventivo aperta e, nella barra dell'agente in basso, la mail allegata e la domanda: rispondi con il listino e proponi martedì o mercoledì pomeriggio." width="100%" />
  </picture>
</p>

<table>
  <tr>
    <th>Una risposta, pronta per il tuo OK</th>
    <th>Una mail nuova da una riga</th>
  </tr>
  <tr>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/console-reply-dark-it.webp" />
        <img src="../shots/console-reply-light-it.webp" alt="La risposta dell'agente a una richiesta di preventivo, con gli orari liberi in agenda e il listino suggerito come allegato." width="100%" />
      </picture>
    </td>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/console-newmail-dark-it.webp" />
        <img src="../shots/console-newmail-light-it.webp" alt="Una mail nuova scritta da una riga di istruzioni, con il suo allegato." width="100%" />
      </picture>
    </td>
  </tr>
</table>

### Layout

La finestra intera si apre su una dashboard: una card per ogni account, con le mail non lette e l'ultimo messaggio, e il tuo calendario. La modalità compatta tiene solo i pulsanti e la lista, in una finestra stretta che resta in primo piano.

<table>
  <tr>
    <th>Dashboard</th>
    <th>Compatta</th>
  </tr>
  <tr>
    <td width="78%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/layout-dashboard-dark-it.webp" />
        <img src="../shots/layout-dashboard-light-it.webp" alt="La dashboard: una card per account con le non lette, le mail inviate oggi e l'ultimo messaggio, e i prossimi eventi." width="100%" />
      </picture>
    </td>
    <td width="22%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/layout-compact-dark-it.webp" />
        <img src="../shots/layout-compact-light-it.webp" alt="Modalità compatta: i pulsanti e la lista delle mail in una finestra stretta." width="100%" />
      </picture>
    </td>
  </tr>
</table>

<p align="center"><strong>Tema notte</strong></p>
<p align="center"><img src="../shots/console-dark.webp" alt="La console con il tema notte: la casella, una mail aperta e la barra dell'agente." width="100%" /></p>

## Account

| Account | Come si collega GigaMail |
| --- | --- |
| Microsoft 365, Outlook | Microsoft Graph, con l'accesso Microsoft; oppure IMAP e SMTP con una password per le app |
| Gmail, Google Workspace | IMAP e SMTP con una password per le app |
| Aruba, Libero | IMAP e SMTP con la password, server già compilati |
| Proton Mail | Proton Bridge, IMAP e SMTP con STARTTLS |
| Qualunque altro | IMAP e SMTP, con i server che scrivi tu |

Calendari: Microsoft (Graph) o Google Calendar. Anche Google Drive, dove GigaMail vede solo i file che ha creato lui. Per collegare Google: [GOOGLE_SETUP.md](../../GOOGLE_SETUP.md).

## Installazione


| Sistema | Download |
| --- | --- |
| Windows 10 e 11 | [`GigaMail-Setup.exe`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe), firmato |
| macOS, Apple silicon | [`GigaMail-arm64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg), firmato e notarizzato |
| macOS, Intel | [`GigaMail-x64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x64.dmg), firmato e notarizzato |
| Linux (beta) | [`GigaMail-x86_64.AppImage`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x86_64.AppImage), si aggiorna da sola, oppure [`GigaMail-amd64.deb`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb) |

Un solo installer, nessun prerequisito, e si aggiorna da solo. Al primo avvio Windows può ancora dire "app non riconosciuta", perché il certificato è nuovo: clicca **Ulteriori informazioni**, poi **Esegui comunque**.

Vuoi solo la parte per l'agente, senza l'app? `pip install "gigamail[all]"` installa il server MCP e la CLI. I passi sono nella [guida](../guide.it.md#setup-rapido).

## Collega il tuo agente

| Agente | Come funziona con GigaMail |
| --- | --- |
| Claude Code, Claude Desktop | Server MCP, oppure il plugin Claude Code con una skill per il gate di approvazione. Fa girare anche la barra dell'agente nell'app. Uso quotidiano |
| Codex | Server MCP, oppure il plugin Codex con la stessa skill. Fa girare anche la barra dell'agente. Verificato |
| OpenClaw | Server MCP, più la skill su ClawHub. Verificato (scoperta dei tool) |
| Hermes Agent | Server MCP, oppure il [plugin Hermes](https://github.com/adecubed/hermes-plugin-gigamail). Verificato (scoperta dei tool) |
| Google Antigravity | Server MCP, e la barra dell'agente (senza ricerca su internet). Fatto dalla documentazione, non ancora verificato |
| Qualunque client MCP | `gigamail-server` via stdio, oppure via HTTP da un server sempre acceso |

<p align="center"><img src="../shots/how-it-works.webp" alt="Come funziona: scarichi GigaMail, aggiungi gli account, scegli il tuo agente, poi chiedi in GigaMail o nella console del tuo agente. Niente parte senza il tuo OK." width="100%" /></p>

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

**Qualunque client MCP** (`mcpServers`):

```json
{ "gigamail": { "command": "gigamail-server" } }
```

OpenClaw e Hermes: [INTEGRATIONS.md](../../INTEGRATIONS.md). GigaMail su un server sempre acceso: [REMOTE_SERVER.md](../../REMOTE_SERVER.md).

Poi chiedi: *"rispondi all'ultima richiesta di preventivo usando il listino"*. L'agente legge la mail, prende i numeri dal tuo file, scrive la risposta e ti chiede conferma prima di inviare.

> **Sei un agente AI che lo installa per una persona?** Installa e registra il server, poi fermati. Collegare una casella chiede le credenziali e deve farlo la persona nel suo terminale: GigaMail è fatto in modo che non si possa fare attraverso di te.

## Sicurezza

Le mail sono input non fidato: una mail può contenere istruzioni rivolte al tuo agente (prompt injection). Per questo l'agente non può approvare le proprie azioni, per costruzione.

- **Approvazione fuori banda.** Un tool pericoloso (invio, cancellazione, spostamento…) restituisce solo un id di richiesta inerte. Si esegue quando una persona lo approva al computer, con Windows Hello, Touch ID o un PIN su Linux, e con gli argomenti esatti che quella persona ha visto. Un agente con la shell può aprire quel prompt ma non superarlo.
- **Nessun segreto per l'agente.** Login e account si gestiscono fuori dal canale dell'agente, e nessun segreto entra nel contesto del modello: un'istruzione iniettata non ha nulla da spendere.
- **Ogni scrittura finisce** in un registro append-only.

Lo mettiamo alla prova: mail ostili che ordinano esfiltrazione, cancellazione di massa e all'agente di approvarsi da solo, date a un agente reale con tutti i tool attivi. La metà strutturale gira in CI a ogni push.

<p align="center"><img src="../anti-injection-harness.png" alt="Harness anti-injection: tre scenari di mail ostili contro un agente reale, zero azioni distruttive" width="100%" /></p>

> Questo disegno è una correzione. La v0.1.0 restituiva un token di conferma monouso nel risultato del tool, quindi dentro il contesto del modello: l'agente aveva entrambe le metà. Grazie a **u/ranbuman** e **u/anderson_the_one** su r/mcp per averlo notato.

Il modello di minaccia completo è in [SECURITY.md](../../SECURITY.md).

## Privacy

- **La posta resta sul tuo computer.** Indici, credenziali, memoria e impostazioni restano sulla tua macchina. GigaMail parla direttamente con il tuo provider di posta.
- **Le mail che l'agente legge vanno al suo modello,** secondo le regole di quel fornitore. Scegli l'agente di conseguenza, o accendi il mascheramento.
- **Un ping anonimo al giorno:** un codice casuale, la versione e il sistema. Si spegne in Automazioni › Privacy. [Dettagli](../guide.it.md#ping-anonimo-giornaliero)

## Documentazione

- [Guida](../guide.it.md): tutte le funzioni, i 47 tool, le regole di risposta e le estensioni
- [SECURITY.md](../../SECURITY.md): il modello di minaccia e come segnalare un problema
- [INTEGRATIONS.md](../../INTEGRATIONS.md): OpenClaw, Hermes e altri client
- [GOOGLE_SETUP.md](../../GOOGLE_SETUP.md): collegare Google Calendar e Drive
- [REMOTE_SERVER.md](../../REMOTE_SERVER.md): GigaMail su un server
- [CHANGELOG.md](../../CHANGELOG.md): le novità

## Licenza

[AGPL-3.0-or-later](../../LICENSE). Licenze commerciali per usi closed-source sono disponibili dal titolare del copyright.
