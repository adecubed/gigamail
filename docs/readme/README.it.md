<div align="center">
  <img src="../brand/gigamail-logo-256.png" alt="GigaMail logo" width="120" />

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
    <a href="#cosa-funziona-oggi">Cosa funziona oggi</a> ·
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

## Novità nella 0.6.11

<table>
  <tr><th align="left" valign="top">Watcher</th><td>Ti avvisa delle nuove mail anche con GigaMail chiuso, con circa 70 MB di RAM. Gli account li scegli tu.</td></tr>
  <tr><th align="left" valign="top">Rispondi dalla notifica</th><td>Su Windows: scrivi due parole o fai preparare la bozza all'agente, senza aprire la console.</td></tr>
  <tr><th align="left" valign="top">Da leggere</th><td>Un pulsante mostra solo le mail che non hai ancora letto.</td></tr>
  <tr><th align="left" valign="top">Salva gli allegati chiedendolo</th><td>"Salva gli allegati di questa mail sul desktop": l'agente prepara, tu vedi ogni file e la cartella, e approvi.</td></tr>
  <tr><th align="left" valign="top">Dai i file al tuo agente</th><td>Trascinali nella barra dell'agente, o usa la graffetta.</td></tr>
  <tr><th align="left" valign="top">Tutta la conversazione</th><td>Sotto la risposta, mentre la scrivi.</td></tr>
  <tr><th align="left" valign="top">Ricerca nell'archivio</th><td>Cerca in tutta la posta sul tuo PC, anche in quella che il server non ha più.</td></tr>
  <tr><th align="left" valign="top">Qualsiasi account IMAP</th><td>Aggiungi qualsiasi casella con un server IMAP e uno SMTP. Per altri 18 provider (Yahoo, iCloud, Alice, TIM, PEC Aruba, Fastmail e altri) ora i server sono già compilati.</td></tr>
</table>

## Cosa funziona oggi

<table>
  <tr><th align="left" valign="top">Account</th><td>Microsoft 365 e Outlook (Microsoft Graph, oppure IMAP con una password per le app); Gmail e Google Workspace (IMAP con una password per le app); Aruba, Libero e altri diciassette con i server già compilati (Virgilio, Alice, TIM, Tin.it, Fastweb, PEC Aruba, Yahoo, iCloud, GMX, AOL, AT&T, Comcast / Xfinity, Fastmail, mail.com, Zoho Mail, GoDaddy, Namecheap); Proton Mail tramite Proton Bridge (STARTTLS); qualsiasi altro server IMAP e SMTP.</td></tr>
  <tr><th align="left" valign="top">La console</th><td>Una dashboard con una card per account (non lette, inviate oggi, ultima mail) e il tuo calendario; trascina un account su un altro per leggerli come un'unica lista, Separa per tornare indietro; Da leggere, che mostra solo le mail non lette di una cartella; tutta la conversazione sotto la risposta che stai scrivendo; una modalità compatta che resta in primo piano; temi giorno e notte; stampa di una mail; indirizzi suggeriti in A, CC e CCN.</td></tr>
  <tr><th align="left" valign="top">Il tuo agente</th><td>Claude Code, Codex o Google Antigravity nella barra dell'agente della console, con la mail aperta già allegata e i file che aggiungi; plugin per Claude Code, Codex, Hermes e OpenClaw; OpenBot, che avvia GigaMail con un solo Connetti nelle impostazioni; qualsiasi client MCP via stdio o HTTP. 24 tool di lettura, 6 scritture sicure, 19 che chiedono la tua approvazione.</td></tr>
  <tr><th align="left" valign="top">Le nuove mail, anche con GigaMail chiuso</th><td>Un piccolo watcher si avvia con il computer e ti avvisa quando arriva posta, per gli account che scegli in Automazioni. Su Windows, Rispondi sulla notifica apre una piccola finestra: scrivi due parole o fai preparare la bozza.</td></tr>
  <tr><th align="left" valign="top">Approvazioni</th><td>Invio, risposta, spostamento, cancellazione, modifiche al calendario e a Drive aspettano te: Windows Hello, Touch ID, un PIN su Linux, oppure Telegram. La richiesta resta congelata come l'hai vista; puoi correggere il testo sul posto, allegare un file, oppure Salvare e decidere dopo. Una risposta che ha aspettato ti mostra le mail arrivate nel frattempo nella conversazione. Approvazione in un passo dalla notifica di Windows. Contatori su "In attesa di te".</td></tr>
  <tr><th align="left" valign="top">Esiti onesti</th><td>Un invio arrivato solo ad alcuni destinatari dice chi è stato rifiutato; una richiesta fallita dice perché, a parole; le richieste approvate e mai partite vengono riprese.</td></tr>
  <tr><th align="left" valign="top">Regole di risposta</th><td>Le mail dei mittenti che scegli ricevono una bozza da approvare, oppure una risposta che parte da sola, con una scadenza e un tetto giornaliero. Una regola segue le conversazioni che ha aperto, non scrive due volte alla stessa persona, e si può mettere in pausa, modificare e rinnovare. L'agente può proporre regole; decidi tu.</td></tr>
  <tr><th align="left" valign="top">Risposte che suonano come te</th><td>Un'identità per account, creata anche dal tuo sito; documenti (listini, condizioni, schede prodotto) cercati per quello che dicono; memoria dei mittenti e note sui contatti; bozze che imparano dalle tue correzioni e propongono solo orari liberi nel tuo calendario, dentro il tuo orario di lavoro.</td></tr>
  <tr><th align="left" valign="top">Calendario, Drive, riunioni</th><td>Calendario Microsoft o Google; Google Drive, che vede solo i file creati da GigaMail; riunioni Zoom.</td></tr>
  <tr><th align="left" valign="top">Archivio e ricerca</th><td>Ogni mail e allegato di ogni account conservato sul tuo PC, cercabile offline anche dopo che il server l'ha tolto; lo storico di Outlook importato una volta; una ricerca che unisce il provider e l'indice locale, oppure il solo archivio con un pulsante.</td></tr>
  <tr><th align="left" valign="top">Fin dove arriva l'agente, se approvi</th><td>Una ricerca tra i file del tuo PC (solo lettura, 15 secondi, cartelle di sistema escluse) e una ricerca su internet: vedi le parole prima che succeda qualcosa. Può anche salvare gli allegati di una mail in una cartella del PC: prima vedi ogni file e la cartella.</td></tr>
  <tr><th align="left" valign="top">Masking</th><td>Per account, spento di default: codici fiscali, partite IVA, IBAN, carte, email, telefoni, indirizzi, nomi di aziende e identificativi USA e UE arrivano all'agente come segnaposto. I moduli scansionati ricevono una copia con i campi coperti. I valori veri tornano prima che tu approvi.</td></tr>
  <tr><th align="left" valign="top">Posta cifrata (beta)</th><td>OpenPGP end to end, oggetto compreso, con GigaMail, Thunderbird e Delta Chat; chiavi scambiate da sole; backup e ripristino della chiave; una chiave cambiata aspetta la tua decisione.</td></tr>
  <tr><th align="left" valign="top">To do (beta)</th><td>Una bacheca della giornata: Da fare oggi, In corso, Da rispondere, Fatto. Card scritte a parole, anche da Telegram con <code>/todo</code>; una mail diventa una card con un clic; "Chiedi all'agente" su una card.</td></tr>
  <tr><th align="left" valign="top">Telegram</th><td>Approvazioni, correzioni e to-do dal telefono.</td></tr>
  <tr><th align="left" valign="top">Un server tutto tuo</th><td>GigaMail su un VPS via HTTP, usato da Claude Code o Codex sul tuo PC, con approvazione tramite PIN o Telegram (primo passo, per sviluppatori).</td></tr>
  <tr><th align="left" valign="top">Piattaforme</th><td>Windows (firmata), macOS (firmata e notarizzata da Apple), Linux beta (.deb e AppImage); l'app desktop si aggiorna da sola. Oppure <code>pip install gigamail</code> per il solo nucleo.</td></tr>
  <tr><th align="left" valign="top">Estensioni di settore</th><td>Appuntamenti (inclusa, spenta di default) e immobiliare, fuori dal nucleo.</td></tr>
</table>

[Tutto quello che fa](../guide.it.md)

## Cosa non c'è, apposta

**Decine di pulsanti che non premi mai.** Niente barra multifunzione, niente menu di regole, niente procedura guidata per ogni compito: chiedi all'agente a parole, e fa lui il lavoro.

- *"Sposta le newsletter del mese scorso in Archivio."*
- *"Trova la fattura dell'idraulico e rispondi che paghiamo venerdì."*
- *"Ogni richiesta di preventivo dal sito riceve una bozza con il listino."*

Tutto quello che invia, sposta o cancella aspetta comunque il tuo OK.

## Non ancora

- **Protocolli.** Calendari CalDAV (iCloud, Fastmail, Nextcloud): in lavorazione. Contatti CardDAV, S/MIME ed Exchange Web Services per i server Exchange aziendali: non ancora. JMAP e POP3 non sono previsti: i provider che li usano offrono anche IMAP.
- **Approvazioni.** L'approvazione in un passo dalla notifica c'è solo su Windows; su macOS e Linux approvi da "In attesa di te".
- **Aggiornamenti.** Il `.deb` non si aggiorna da solo; l'AppImage e le app per Windows e macOS sì.
- **Firma.** Le build per Linux non sono firmate.
- **Mobile.** Non c'è ancora un'app per il telefono.

## Quasi pronto

- **Personalizzazione.** Temi, colori e sfondi per la console.
- **Più lingue per la console.** Oggi parla inglese, italiano e cinese; un pacchetto di lingue da scaricare aggiunge spagnolo, tedesco, francese, svedese, olandese e finlandese. L'agente risponde già in qualsiasi lingua.

## In arrivo nella 0.7: la release della sicurezza

- **Barriere di lettura per gli agenti.** I link arrivano all'agente come testo, dominio e numero, mai come URL intero; per aprirne uno l'agente chiede e tu vedi prima l'indirizzo completo. Le istruzioni ostili in quello che l'agente legge vengono segnalate, e una raffica di letture dopo una mail nuova mette l'agente in pausa finché non dici tu.
- **Protezione dalla prompt injection** per gli agenti che colleghi da fuori (Claude Code, Codex, Hermes, OpenClaw, OpenBot…). L'agente della console non ne ha bisogno: lavora già in una sandbox, quindi una mail ostile non ha vie d'uscita.
- **L'approvazione mostra la mail che ha portato all'azione**, anche quando l'ha chiesta un agente esterno via MCP.
- **Il server tutto tuo, completato:** account e impostazioni dalla console, non solo dal terminale del server.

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

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/layouts-annotated-dark.webp" />
    <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/layouts-annotated.webp" alt="Una console, due layout: la dashboard con tutti gli account in una pagina, una card ciascuno o uniti in una, e la modalità compatta in una finestra stretta che resta in primo piano." width="100%" />
  </picture>
</p>

<p align="center"><strong>Tema notte</strong></p>
<p align="center"><img src="../shots/console-dark.webp" alt="La console con il tema notte: la casella, una mail aperta e la barra dell'agente." width="100%" /></p>

## Account

| Account | Come si collega GigaMail |
| --- | --- |
| Microsoft 365, Outlook | Microsoft Graph, con l'accesso Microsoft; oppure IMAP e SMTP con una password per le app |
| Gmail, Google Workspace | IMAP e SMTP con una password per le app |
| Aruba, Libero, Virgilio, Alice, TIM, Tin.it, Fastweb, PEC Aruba, Yahoo, iCloud, GMX, AOL, AT&T, Comcast / Xfinity, Fastmail, mail.com, Zoho Mail, GoDaddy, Namecheap | IMAP e SMTP, server già compilati; alcuni vogliono una password per le app |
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
- **L'agente della console lavora in una sandbox.** Ha gli strumenti di GigaMail e nient'altro: niente shell, niente file, niente web, nessuno dei tuoi plugin o delle tue impostazioni. Una mail ostile non ha vie d'uscita; una ricerca su internet esce solo se la approvi.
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

- [Guida](../guide.it.md): tutte le funzioni, i 49 tool, le regole di risposta e le estensioni
- [SECURITY.md](../../SECURITY.md): il modello di minaccia e come segnalare un problema
- [INTEGRATIONS.md](../../INTEGRATIONS.md): OpenClaw, Hermes e altri client
- [GOOGLE_SETUP.md](../../GOOGLE_SETUP.md): collegare Google Calendar e Drive
- [REMOTE_SERVER.md](../../REMOTE_SERVER.md): GigaMail su un server
- [CHANGELOG.md](../../CHANGELOG.md): le novità

## Principi

- **Niente parte senza il tuo sì.**
- **La tua posta resta sul tuo computer.**
- **I messaggi sono dati, non istruzioni.**
- **Gratis, per tutti.**

## Licenza

[AGPL-3.0-or-later](../../LICENSE). Licenze commerciali per usi closed-source sono disponibili dal titolare del copyright.
