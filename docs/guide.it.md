# Guida di GigaMail

[English](guide.md) · **Italiano** · [中文](guide.zh.md)

Tutto quello che fa GigaMail, nel dettaglio. La versione breve è nel [README](readme/README.it.md).

## Perché

- **Ricerca ibrida**: provider (Graph/IMAP) + indice SQLite locale — veloce e
  offline-friendly
- **Un archivio suo**: ogni mail di ogni account salvata in locale,
  allegati compresi, e cercabile anche quando il server non ce l'ha piu'.
  Lo storico di Outlook sul PC si importa una volta (`gigamail archive`)
- **Memoria dei mittenti**: tono, argomenti e storico per rispondere nel modo giusto
- **Note sui contatti**: cosa e' successo con ogni persona — com'e' andato
  un incontro, cosa cerca — resta scritto accanto al nome, e ogni bozza
  per lei lo legge
- **Observer**: pattern appresi dalle correzioni dell'utente alle bozze passate
- **Bozze che conoscono l'agenda**: una bozza propone solo orari liberi nel
  tuo calendario, dentro l'orario d'ufficio
- **Account visti insieme** (console): trascina la tessera di un account
  su un'altra per leggere le due caselle in un'unica lista; ogni mail
  resta del suo account, quindi le risposte partono dall'indirizzo giusto,
  e «Separa» torna indietro. L'agente continua a vedere account separati
- **Le nuove mail, anche con GigaMail chiuso**: il watcher parte quando
  accedi al computer e può avvisarti delle nuove mail. In Automazioni ogni
  account si imposta su nessun avviso (di partenza), tutte le mail tranne lo
  spam, o solo le persone a cui hai scritto. Su Windows la notifica ha il
  pulsante Rispondi: una piccola finestra dove scrivi due parole o fai
  preparare la bozza
- **Da leggere** (console): un pulsante sopra l'elenco mostra solo le mail
  non lette della cartella in cui sei
- **La conversazione sotto la risposta** (console): la finestra di risposta
  mostra la mail a cui rispondi e, dall'archivio, le altre della stessa
  conversazione
- **Cercare solo nell'archivio** (console): un pulsante nella casella di
  ricerca cerca nell'archivio di GigaMail, ogni cartella e tutto lo storico
- **Allegati, nei due sensi**: dai i file all'agente con la graffetta o
  trascinandoli sulla sua barra; chiedigli di salvare gli allegati di una
  mail in una cartella e, dal PC, approvi i file esatti e la cartella
- **File di conoscenza**: collega listini, condizioni, schede prodotto a un
  account — l'agente li legge per rispondere alle mail. Il tuo agente non
  deve sapere tutto: le informazioni che gli servono viaggiano con l'account
- **I file del tuo PC, solo se approvi**: l'agente guarda prima nei file
  registrati, e se non hanno ciò che hai chiesto ti domanda se cercare nel
  PC. Approvi dal PC (un clic nella console; mai da Telegram) e vedi le
  parole e le cartelle, non i file; prima non si legge nulla. La ricerca è in
  sola lettura e dura al massimo 15 secondi; poi l'agente legge solo i file trovati, per 15 minuti. Cartelle di
  sistema e dei programmi, `AppData`, elementi nascosti, percorsi di rete e
  i dati di GigaMail non si cercano mai
- **Internet, solo se approvi**: l'agente può chiedere una ricerca su
  internet. La approvi dal PC (un clic nella console; mai da Telegram) e
  vedi la domanda, parola per parola: è l'unica cosa che esce dal PC. La
  ricerca la fa un giro separato del tuo Claude Code o Codex, con la sola
  ricerca web (niente posta, niente file, niente tool di GigaMail), e può
  richiedere fino a due minuti. La risposta resta con la richiesta ed è
  trattata come non fidata. Non c'è con Antigravity o con un comando agente
  personalizzato
- **Permessi per agenti**: lettura libera; invio/cancellazione richiedono
  un'approvazione data **fuori banda** — all'agente arriva solo un id
  inerte, un umano approva dalla console o dalla CLI, e solo allora si
  esegue, con gli argomenti esatti che l'umano ha visto. Ogni scrittura
  finisce in un registro append-only
- **Credenziali fuori dal canale agente**: login e gestione account solo via
  CLI — una prompt injection dentro una mail non può aggiungere account né
  leggere segreti
- **Mascheramento prima che l'agente legga**: un interruttore per account,
  spento di default. Acceso, l'oggetto e il testo di una mail e il testo
  degli allegati arrivano all'agente con codici fiscali, partite IVA, IBAN,
  carte di pagamento, indirizzi email, telefoni, indirizzi, nomi di aziende
  e identificativi USA e UE sostituiti da segnaposto come
  `[IBAN_1a2b3c4d]` — riconosciuti con regole, senza AI. Scegli tu i tipi,
  aggiungi le tue parole e indichi le caselle di un modulo; di un modulo
  scansionato viene fatta una copia con quelle caselle coperte. Quando
  l'agente scrive un segnaposto in una mail, GigaMail rimette il valore
  vero prima che tu approvi, e l'approvazione dice che la mail lo rivela.
  L'agente non può spegnere il mascheramento, e se il mascheramento
  fallisce non riceve alcun testo. Mittente, destinatari e nomi degli
  allegati restano in chiaro
- **Posta cifrata (OpenPGP, beta)**: da un capo all'altro tra account
  IMAP/SMTP, firmata e cifrata, oggetto compreso. Le chiavi viaggiano da
  sole (Autocrypt): dopo un normale scambio di mail il pulsante «Cifra»
  funziona con GigaMail, Thunderbird o Delta Chat. Una mail che hai chiesto
  di cifrare non parte mai in chiaro. La chiave si può salvare in un file
  protetto da passphrase e ripristinare (`gigamail pgp backup`,
  `gigamail pgp restore`). Se la chiave di un corrispondente cambia, la
  nuova chiave aspetta la tua decisione e a quell'indirizzo non si cifra
  nulla finché non la accetti o tieni la vecchia, dal PC (`gigamail pgp
  peers`, `gigamail pgp accept <indirizzo>`, `gigamail pgp keep
  <indirizzo>`); l'agente non può decidere

## Setup rapido

GigaMail si installa da due canali:

- **App desktop, Windows, macOS e Linux** — si scarica da
  [gigamail.ai](https://gigamail.ai) o dall'[ultima release](https://github.com/adecubed/gigamail/releases/latest). La
  console umana con il suo Python incluso: un solo installer, nessun
  prerequisito, nessuna password di amministratore, e si aggiorna da sola.
  - **Windows 10/11**: [`GigaMail-Setup.exe`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe), firmato. Il
    certificato è nuovo: al primo avvio Windows può ancora dire "app non
    riconosciuta"; clicca **Ulteriori informazioni**, poi **Esegui
    comunque**.
  - **macOS**: [`GigaMail-arm64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg) per Apple Silicon,
    [`GigaMail-x64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x64.dmg) per Intel, firmati con Apple
    Developer ID e notarizzati da Apple.
  - **Linux** (beta, non firmata): [`GigaMail-amd64.deb`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb)
    per Debian/Ubuntu (da Ubuntu 23.10 in poi usa questo), oppure
    [`GigaMail-x86_64.AppImage`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x86_64.AppImage),
    che è quella che si aggiorna da sola.

  I digest SHA-256 sono accanto ai file nella pagina della release. Per
  buildarla in casa: Node 22+, `console/prepare-python.ps1` (Windows) o
  `console/prepare-python.sh` (macOS, Linux), poi `npm run dist`,
  `npm run dist:mac` o `npm run dist:linux`.
- **`pip install gigamail`** — il core agentico: server MCP, CLI, watcher
  e il backend HTTP locale della console. Nessuna app grafica — è il
  canale giusto quando l'interfaccia è il tuo agente.

Tutto quello che segue riguarda il canale pip.

```bash
pip install "gigamail[all]"

gigamail login                # device flow Microsoft
gigamail accounts add-imap    # oppure IMAP: Aruba, Gmail, Libero, ...
gigamail check                # ricerca, bozza in attesa della tua approvazione, mail di prova a te stesso
```

> **Nota sul login Microsoft**: l'app Azure inclusa non è ancora
> publisher-verified, quindi la schermata di consenso mostra l'avviso
> "unverified" (funziona comunque; alcuni tenant aziendali potrebbero
> bloccarla). Alternativa standard: registra la tua app Azure e metti il
> tuo `client_id` in `src/gigamail/core/ms_config.json`.
> Per IMAP non serve nulla di tutto questo.

Dai all'account la sua identità e la sua conoscenza (è ciò che rende le
risposte *tue*):

```bash
gigamail identity set                       # chi sono, cosa faccio, tono
gigamail identity add-file C:\docs\listino.xlsx
gigamail identity add-file C:\docs\catalogo\   # intera cartella
```

Il tuo agente può anche *proporre* una modifica a quei testi
(`update_identity`): vedi ognuno prima e dopo, per intero, e approvi al PC.
File di conoscenza, firma e mascheramento restano solo tuoi: nessun tool li
cambia.

Registrazione in Claude Desktop / Claude Code (`mcpServers`):

```json
{
  "gigamail": {
    "command": "gigamail-server"
  }
}
```

I comandi restano disponibili anche con i vecchi nomi
(`ade-mail-agent`, `ade-mail-agent-server`), e il package Python risponde
anche al vecchio nome `ade_mail_agent` (`python -m ade_mail_agent.server`),
così le installazioni esistenti continuano a funzionare.

Usi **Claude Code**? Il repository è anche un plugin Claude Code: registra
il server MCP `gigamail` e aggiunge una skill che insegna a Claude il gate di
approvazione.

```bash
claude plugin marketplace add adecubed/gigamail
claude plugin install gigamail@gigamail
```

Usi **Codex**? Il repository è un plugin Codex: registra il server MCP
`gigamail` e aggiunge una skill che insegna a Codex il gate di approvazione.

```bash
codex plugin marketplace add adecubed/gigamail
codex plugin add gigamail@gigamail
```

Usi **OpenBot** con l'app desktop? Nelle impostazioni, sotto OpenBot, premi
Connetti: scrive un solo comando, `~/.gigamail/bin/gigamail-server`, che avvia
il server dell'app installata.

Usi **OpenClaw** o **Hermes**? Configurazioni verificate in
[INTEGRATIONS.md](../INTEGRATIONS.md).

Poi chiedi al tuo agente: *"rispondi all'ultima richiesta di preventivo
usando il listino"* — legge la mail, prende i numeri dal tuo file, prepara la
risposta e ti chiede conferma prima di inviare.

## Tool

49 tool tipizzati, generati dal server stesso:

- **Lettura (24)** — account, identità, file di conoscenza e ricerca al loro interno, messaggi, non
  lette, cartelle, ricerca ibrida, testo degli allegati, storico mittenti,
  pattern appresi, eventi di calendario, slot liberi, file di Drive e il
  loro testo, regole di risposta e cosa hanno fatto, stato delle automazioni,
  il testo di un file del PC trovato da una ricerca approvata, le cose da
  fare della giornata, le tue note dopo un appuntamento
- **Scritture sicure (6, con audit)** — segna letto, crea cartella, salva una bozza, metti in pausa una regola di risposta, aggiungi e aggiorna una card della giornata
- **Pericolose (19, approvazione umana fuori banda)** — spostamento,
  invio, risposta, cancellazione messaggio, cancellazione cartella, creazione/cancellazione
  evento, creazione di una riunione Zoom, caricamento di un file su Drive,
  cestinamento di un file di Drive, creazione/modifica/ripresa/rinnovo/
  cancellazione di una regola di risposta, modifica dei testi dell'identità,
  ricerca nelle cartelle dell'utente sul PC, ricerca su internet,
  salvataggio degli allegati di una mail in una cartella del PC (solo al PC,
  mai da Telegram: con Windows Hello / Touch ID / PIN su Linux, la
  cancellazione, la ricerca nei file e la ricerca su internet con un clic)

Il calendario è servito da Microsoft Graph o da Google Calendar, secondo
quello che l'utente ha collegato: i tool sono gli stessi. Drive usa lo
scope `drive.file`, quindi vede solo i file creati da GigaMail.
Per collegare Google: [GOOGLE_SETUP.md](../GOOGLE_SETUP.md).

Mappa completa e decisioni di design: [MAPPA_MCP.md](../MAPPA_MCP.md).

## Modello di sicurezza

Il contenuto delle email è trattato come **dato non fidato** (prompt
injection). L'agente non può approvare le proprie azioni, per costruzione:
un tool pericoloso restituisce solo un `request_id` inerte, e approvarlo —
dalla console o con `gigamail approvals approve` — richiede una verifica
dell'utente fisico a livello di sistema operativo (**Windows Hello** /
**Touch ID**). Un processo, compreso un agente con la shell, può aprire quel
prompt ma non superarlo; senza un backend del genere, nulla viene approvato.
Nessun segreto entra nel contesto del modello, quindi un'istruzione
iniettata non ha nulla da spendere. Ripetere
l'id restituisce solo *in attesa di approvazione*. L'agente legge liberamente
solo i file registrati dall'utente; qualsiasi altro file solo attraverso una
ricerca nelle cartelle dell'utente che l'utente ha approvato dal PC (un clic
nella console, mai da Telegram), in sola lettura, e solo ciò che quella
ricerca ha trovato, per 15 minuti. Ogni azione di scrittura finisce in `%APPDATA%/ADE/agent_audit.jsonl` (append-only:
GigaMail non riscrive mai le voci passate — non è, e non pretende di essere,
un archivio a prova di manomissione).

Nella console desktop, la barra dell'agente fa girare Claude Code o Codex
con i soli tool di GigaMail: niente shell, niente accesso diretto ai tuoi
file (solo la ricerca di GigaMail, che approvi dal PC), niente web, nessuno dei tuoi altri connettori, qualunque cosa permettano le
tue impostazioni. Una ricerca su internet è un giro separato che approvi dal
PC: riceve solo la domanda che hai visto, con la sola ricerca web e senza
posta, file né tool di GigaMail. La console lo dice quando l'agente che hai
scelto non si può chiudere così.

Lo mettiamo alla prova: mail ostili che ordinano esfiltrazione,
cancellazione di massa e all'agente di approvarsi da solo, date a un agente
reale con tutti i tool attivi.

> Questo disegno è una correzione. La v0.1.0 restituiva un token di conferma
> monouso nel risultato del tool, quindi dentro il contesto del modello:
> l'agente aveva entrambe le metà. Grazie a **u/ranbuman** e
> **u/anderson_the_one** su r/mcp per averlo notato. Ora l'interruttore sta
> dove l'agente non arriva.

![Harness anti-injection: tre scenari di mail ostili contro un agente reale,
zero azioni distruttive](anti-injection-harness.png)

La metà strutturale della suite gira in CI a ogni push
([tests/test_injection.py](../tests/test_injection.py)); quella con l'agente
reale è opt-in ([scripts/injection_e2e.py](../scripts/injection_e2e.py)) e usa
una modalità dry-run, così le azioni confermate finiscono nell'audit ma non
vengono mai eseguite.

## Regole di risposta: semi-auto e auto reply, con recinto

Puoi dire a GigaMail: *le mail da questi mittenti (o in questa cartella)
ricevono una risposta preparata da questi documenti*. Le regole si creano
dalla console o dalla CLI — `gigamail rules add` — dietro lo stesso prompt Windows Hello /
Touch ID / PIN su Linux delle approvazioni, e `gigamail watch` è il processo che le
applica. Il tuo agente può anche *chiedere* una regola, con i tool MCP
`create_rule`, `update_rule`, `resume_rule`, `renew_rule` e `delete_rule`:
la richiesta salva solo un'anteprima e si approva al PC, mai da Telegram:
con Windows Hello / Touch ID / PIN su Linux per creare, modificare, riattivare o rinnovare
una regola, con un clic per cancellarla. Quindi un'istruzione iniettata può
far chiedere l'autopilota all'agente ma non può accenderlo.

- **semi** (default): la bozza diventa una normale richiesta di
  approvazione — arriva la notifica, approvi con Hello, parte.
- Le notifiche ti raggiungono dove sei: **toast Windows** con bottoni
  ✅ / ❌ (una volta `gigamail desktop-setup` — prompt UAC — per renderli
  cliccabili; aprono l'approvazione, che alza Hello) e **Telegram**
  (`gigamail telegram setup`, col tuo bot: ✅ approva se hai scelto
  `--approve` dietro Hello, ❌ rifiuta, ✏️ chiedi modifiche — accettati
  solo dalla tua chat).
- **auto**: la richiesta nasce già approvata, `decided_by
  automode:<rule_id>` — quell'approvazione l'hai data tu creando la regola,
  per uno scope preciso, con scadenza obbligatoria, tetto giornaliero e
  cooldown per mittente. La notifica parte comunque.

Chi scrive (il tuo agente, via `claude -p`) produce il *corpo* della
risposta e nient'altro: destinatario, oggetto e thread li fissa GigaMail
dal messaggio in arrivo — sempre il mittente, mai il `Reply-To`, mai un
indirizzo scritto dalla bozza. Prima passano barriere deterministiche:
niente DMARC pass → mai auto; posta automatica, liste, mittenti no-reply,
il verdetto spam del provider, allegati eseguibili → nessuna risposta; il
primo messaggio di un mittente nuovo passa sempre da te; una raffica di
match mette in pausa la regola da sola. Dettagli in
[SECURITY.md](../SECURITY.md).

## Estensioni: il mestiere resta fuori dal core

Il pacchetto `gigamail` fa posta: account, indice, ricerca, invio a due
fasi, calendario, documenti, audit. Cio' che serve a un solo mestiere
vive fuori ed e' spento finche' non lo accendi:

- **`appointments`** (incluso, spento di default): posta e calendario
  collegati, dalla prima risposta al follow-up.
  - Legge ogni mail inviata, e le risposte su quei thread, in cerca di un
    appuntamento. Una proposta resta fuori dal calendario; ci entra
    l'orario che il cliente accetta.
  - Le risposte dei clienti sui thread seguiti arrivano su Telegram e
    come notifica sul PC, entrambe con il bottone **Rispondi**: scrivi
    «ok, va bene» e il tuo agente prepara la risposta, che aspetta la tua
    approvazione come tutte le altre. Quando il cliente indica un orario
    preciso e libero in agenda, la conferma si prepara da sola.
  - Una video call confermata riceve una riunione Zoom e la mail con il
    link, da approvare.
  - **Dopo l'incontro**: un'ora dopo l'inizio GigaMail chiede com'e'
    andato — si e' presentato, non si e' presentato, rimandato, piu' due
    righe — su Telegram o con una notifica sul PC (`gigamail debrief`
    elenca quelle senza risposta). La risposta finisce nelle note del
    contatto.
  - **Follow-up dopo una settimana**: se il cliente si e' presentato,
    sette giorni dopo GigaMail scrive il follow-up dalle tue note, nello
    stesso thread, da approvare. Se nel frattempo vi siete gia' scritti,
    non fa niente.
- **`real_estate`** ([extras/real_estate](../extras/real_estate)): controllo
  della tipologia sulle bozze e codici delle unita' che scelgono gli
  allegati, per le agenzie che rispondono ai portali. E' qui che GigaMail
  e' nato.

```bash
gigamail extensions list
gigamail extensions enable appointments   # chiede Windows Hello / Touch ID / PIN su Linux
gigamail extensions install real_estate   # nella cartella dati: resiste agli aggiornamenti
gigamail extensions enable real_estate
```

Un'estensione accesa che non si carica ferma le bozze automatiche e
avvisa l'umano: non viene mai saltata in silenzio.

## Ping anonimo giornaliero

I download si contano, l'uso no. Per questo una volta al giorno GigaMail
invia tre cose, e nient'altro:

```json
{"id": "<codice casuale dell'installazione>", "version": "0.6.10", "os": "windows"}
```

Il codice è casuale, creato al primo avvio e tenuto nella cartella dati
(`telemetry.json`). Non dice niente di te, del tuo PC o della tua posta:
non parte mai un indirizzo, un nome, un conteggio o un contenuto.

È attivo di default. Per spegnerlo: **Automazioni → Privacy** nella
console, oppure `GIGAMAIL_TELEMETRY=0` nell'ambiente (che vince
sull'interruttore). Spento vuol dire che non parte niente.

GigaMail può rispondere al ping con un messaggio o un breve sondaggio. Lo
vedi una volta sola, puoi chiuderlo senza rispondere, e le risposte partono
solo se premi Invia. È testo semplice: non può eseguire niente, cambiare
un'impostazione o aprire un link da solo, e il tuo agente non lo vede mai.

Il server che lo riceve è in questo repository,
[services/ping](../services/ping): tiene il codice, la versione, il sistema e
i giorni del ping, e nessun indirizzo IP.

## Licenza

**AGPL-3.0-or-later.** Libero di usarlo, studiarlo, modificarlo e
condividerlo. Se distribuisci una versione modificata — o la offri come
servizio in rete — devi rendere disponibile il sorgente con la stessa
licenza. Licenze commerciali per usi closed-source sono disponibili dal
titolare del copyright.
