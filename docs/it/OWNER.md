# Il proprietario e l'utente degli agenti (swarmer 6.0)

Gli agenti di programmazione possono girare con un utente Unix tutto loro, `swarmer-agent`, così che quello che fanno (e
quello che una pagina o un documento dato loro li spinge a fare) non possa leggere né cambiare i tuoi file. Il
proprietario resti tu: lo configuri una volta, avvii gli agenti, riporti indietro il loro lavoro e approvi i record che
solo tu puoi decidere. Ogni passo è un comando che scrivi al tuo terminale: `bash sciame/swarmer.sh owner …`. Niente
passa per la rete.

## Configurazione: un solo passo da root, il tuo
- `owner setup --dry-run` stampa tutto il piano e non scrive nulla: i controlli fatti come te (i permessi della tua home,
  le cartelle del motore tue e scrivibili da nessun altro utente, la tua cache, bwrap, git), il passo da root riga per
  riga con il suo sha256, l'unica riga che scriverai e il piano di disinstallazione.
- `owner setup` scrive quel passo in `~/.local/state/swarmer-owner/` (0600) e stampa la stessa riga. La scrivi tu:
  `/usr/bin/sudo /bin/sh -c '…'` (fish: `command /usr/bin/sudo …`). Prima di eseguirlo, root confronta lo sha256 del
  file con quello che hai letto. swarmer non esegue mai sudo da sé.
- Il passo da root crea l'utente `swarmer-agent` (senza gruppi in più), il lanciatore
  `/usr/local/libexec/swarmer/agent-launch` e `lane-run` (root, 0755), `/var/lib/swarmer-agent/{exchange,outbox}`, il tuo
  store del proprietario `/var/lib/swarmer/<tu>/owner/` (tuo, 0700) con il record di configurazione `setup.json` (root,
  0644), e una regola sudoers controllata prima da `visudo -c`: puoi eseguire il lanciatore, senza argomenti, come
  `swarmer-agent`, senza password.
- Ogni comando `owner` tranne le due prove a secco rifiuta, prima di scrivere qualsiasi cosa, con qualunque uid diverso
  da quello registrato dalla configurazione: l'utente degli agenti non può mai approvare.
- `owner uninstall --dry-run` stampa l'annullamento, in quest'ordine: prima la regola sudoers (nessuna regola sopravvive
  all'utente), il lanciatore, i processi dell'agente (per uid), il suo crontab e la posta, l'utente e le sue righe
  subuid/subgid, lo scambio, l'elenco di quel che l'agente ha lasciato in /tmp, /var/tmp e /dev/shm, e per ultimo il
  record di configurazione. Il tuo store del proprietario resta.

## Il lavoro di ogni giorno
- `owner launch` passa il tuo progetto all'agente come bundle git nello scambio (la tua home non la può leggere), poi
  avvia la sessione dell'agente come `swarmer-agent` attraverso l'unica regola, con un suo profilo di Chrome (mai i tuoi
  accessi).
- Il codice delle corsie (test, script che gli agenti eseguono) passa da `lane-run`: `bwrap --unshare-net`, rete, IPC e
  sessione propri, il sistema in sola lettura, /tmp e HOME privati. Così si chiude ECC K-115 (un excepthook di Python
  che apre un socket con la 3.14) per il codice delle corsie: in una corsia nessuna connessione è possibile. Gli agenti
  tengono la rete che serve loro.
- Quando bwrap non riesce a creare lo spazio dei nomi, la corsia non parte: non gira mai con la rete. Su Ubuntu con
  `kernel.apparmor_restrict_unprivileged_userns = 1`, bwrap ha bisogno del profilo AppArmor che lo consente; i test
  chiamano quel caso «SKIP AppArmor userns restricted», mai un successo.

## Riportare il lavoro: `owner import`
- L'agente lascia un bundle git nella sua outbox. L'importazione lo apre senza seguire collegamenti, controlla che sia un
  file dell'agente, lo copia, e lascia leggere a git solo la copia (git 2.38 o più recente: le versioni precedenti sono
  rifiutate).
- Il lavoro entra come **un solo commit nuovo, tuo**, con genitore la tua HEAD e come albero l'unione della punta
  dell'agente con essa. La storia dell'agente resta nel suo clone: nulla di quel che ha cancellato arriva al tuo
  repository.
- Entrano senza domande solo i percorsi che elenchi in `.swarmer/owner_allow.txt` (uno schema per riga). Ogni altro
  percorso aspetta, e i percorsi di controllo aspettano sempre (`.swarmer/`, `.claude/`, `sciame/`, `swarmer/`, `.git*`,
  `.envrc`, collegamenti, sottomoduli, un bit di esecuzione cambiato, …): li approvi al tuo terminale scrivendo la
  sfida, altrimenti non si importa nulla.
- Quel che importi sono dati. Un certificato di gate o un record nell'albero dell'agente non è mai un'autorità:
  ricalcolalo come te.

## Approvare un record: `owner approve <U-id>`
- Il record è mostrato intero, ogni riga numerata. I caratteri di controllo, i code point bidirezionali e invisibili e le
  parole che mescolano scritture sono mostrati come `\u{…}`. Un a capo iniziale e un a capo finale mancante sono
  segnalati. L'ultima riga dice il numero di righe e lo sha256; la domanda viene dopo e li ripete.
- Scrivi `yes` e sei caratteri dello hash indicati dalla domanda, al tuo terminale (`/dev/tty`); un input da una pipe è
  rifiutato. Poi i byte del record vanno nel tuo store del proprietario, `records/<U-id>.md`, e una riga in
  `approved.jsonl`.
- `owner page <U-id>` mostra la stessa pagina e non scrive nulla.

## Il passaggio alla 6.0
- `aggiorna` e `ripristina` li esegui tu, con il tuo uid e nella tua copia del progetto, mai l'utente degli agenti.
- Prima importa o scarta la posta in uscita dell'agente: `aggiorna` rifiuta finché ce n'è. Dopo l'aggiornamento non
  importare mai un pacchetto che l'agente ha fatto prima: riporterebbe gli agenti e il motore della 5.x.
- L'aggiornamento non cambia nessun record e nessuna approvazione, e non chiede un nuovo `owner setup`.

## Su che cosa poggia la fiducia (K-013)
Nella 6.0 non c'è nessun segreto da proteggere (nessuna passkey, nessuna chiave): la radice di fiducia è (a) la
separazione degli uid, così che solo l'uid del proprietario registrato dalla configurazione esegua `owner approve`; (b)
l'integrità in scrittura dello store del proprietario, che l'utente degli agenti non può né scrivere né sostituire; (c)
l'integrità del motore che esegui, tuo e scrivibile da nessun altro utente; e (d) quello che vedi e scrivi al tuo
terminale. La registrazione nella 6.0 non esiste; torna con le approvazioni a distanza, dopo la 6.0.

## Limiti
- Il codice che esegui come te stesso è fuori dal confine, compreso il codice importato che esegui: eseguilo in una
  corsia.
- Root, il kernel e sudo-rs sono fidati. /proc mostra le righe di comando di ogni utente: mai un segreto in un argomento.
- Quando /tmp/.X11-unix/X0 è scrivibile da tutti, ogni utente locale può raggiungere il tuo display X.
- Un record che SUPERSEDES un record approvato dal proprietario, anche scritto da un agente, fa dire a checks che
  il record approvato è superato, e `gate --checks` dice «rows not certified»: un agente può ritirare un controllo
  che hai ammesso. Fallisce chiuso ed è visibile, mai aperto.
- I controlli a due uid (l'agente non legge la tua home, non scrive il tuo store, non approva) girano solo nella tua
  prova con uid reali (`tests/real_uid/`, mai distribuita e mai eseguita da un ruolo).
