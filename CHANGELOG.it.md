# Registro delle modifiche

*[English](CHANGELOG.md)*

## 6.0.0

Le sigle inglesi. 99 ruoli e 7 nuclei hanno una sigla inglese in ogni lingua dell'installazione (`arbitro` → `arbiter`), e `aggiorna` ci porta il
progetto con un piano, l'elenco di ciò che lo ferma e una via del ritorno. incroci passa alla 1.3; swarmer-ecc resta 1.0.1
(cambiano un messaggio e due frasi della sua pagina) e swarmer-propolis 1.0 (cambiano solo i suoi test, che leggono le due generazioni di sigle).

### Cambiamenti incompatibili
- **Gli agenti cambiano nome**: `sciame-arbitro` ora è `sciame-arbiter`, e così via. Le sigle precedenti valgono ancora dove le scrivi (`--ruoli`,
  `modelli`, `--responsabile`, l'avvio, `traduci`), con una nota; ciò che fuori da swarmer nomina un file d'agente lo devi cambiare tu.
- **Una convocazione nata sulla 6.0 non si continua sulla 5.x**: il suo manifesto ha `"sigle": 2` (`"ids": 2` in inglese), che le versioni dalla
  5.4 alla 5.6 rifiutano. Una convocazione più vecchia tiene i nomi delle cartelle, le regole e i cancelli, qualunque motore la continui.
- **Uno `swarmer.sh` più vecchio non si esegue su un progetto 6.0.** Su una 6.0 finita l'`aggiorna` delle versioni dalla 5.4 alla 5.6 rifiuta e non
  scrive nulla; su un `aggiorna` o un `ripristina` della 6.0 non finito può proseguire (vedi i limiti dichiarati). Per le versioni dalla 5.0 alla
  5.3 vedi la riparazione più sotto.
- `incroci decidi --autore arbitro` scrive `BY arbiter`, quindi lo stesso comando dà un record con un'altra sigla rispetto alla 1.2. Nessun record
  viene riscritto.

### Novità
- **La migrazione** (`engine/migrate.py`): `aggiorna --prova` fa ogni controllo e stampa il piano; `aggiorna` prova tutto il cambiamento in una copia privata,
  salva il punto di ripristino `<cartella dello sciame>.before-6.0/` e scrive un giornale; `ripristina` restituisce il progetto byte per byte. Si ferma,
  prima di scrivere, davanti a un incarico in sospeso che nomina un agente della 5.x, a un tuo file o una tua scheda che una sigla rinominata catturerebbe, a un collegamento
  simbolico su un percorso che swarmer scrive, a una cartella non scrivibile, alla posta in uscita dell'agente, o a una migrazione precedente non finita. I
  collegamenti tuoi nelle cartelle di agenti e skill sono elencati e lasciati come sono. Se il sistema la ferma a metà (disco pieno), stampa il
  `ripristina` da eseguire: fino alla fine quel comando è un secondo script, `<cartella dello sciame>/MIGRATION_6.0.swarmer.sh`. Ciò che nel frattempo hai
  scritto in un file che `ripristina` rimette com'era è salvato prima in `<cartella dello sciame>.saved-6.0/`, e nominato: non mettere quella cartella sotto git.
- **Ciò che `aggiorna` stampa per un incarico in sospeso è tra virgolette per la shell**, anche con uno spazio o un altro segno in un percorso; i limiti
  dichiarati dicono quando è rifiutato.
  Dove nessun comando potrebbe funzionare (il manifesto della convocazione è danneggiato, o un nome nel riferimento ha uno spazio) dice di consegnare
  l'incarico o di chiudere la sua convocazione, e la nomina.
- **Un `config.json` che non è JSON** ferma `aggiorna` con un messaggio che nomina il file; prima era un errore di Python senza il nome.
- **Un blocco solo per progetto**: installa, aggiorna, ripristina, rigenera e gli altri comandi che scrivono gli agenti non girano mai insieme.
- **Le regole 4 dei cancelli**, solo per le convocazioni nate sulla 6.0: un collegamento assoluto dentro la convocazione è legato al suo percorso interno,
  quindi una copia si verifica dopo un cambio di base. Contengono le regole 3.
- **La riga dell'agente**: un cancello rifiuta un brief la cui riga Agente dà un nome nudo (`Planner`) invece di quello completo (`sciame-planner`).
- **Il blocco dell'assemblatore legge l'archivio del proprietario**: una fonte ammessa da un record che hai approvato con `owner approve` è servita; ogni altra è
  trattenuta, con il motivo. `build` lo chiede di nuovo, quindi un'ammissione scritta a mano in ASSEMBLY_LOCK.json non è servita.
- **incroci 1.3**: legge le due generazioni di sigle, un nodo per ruolo; richiede swarmer 6.0.

### Cambiato, dichiarato
- `incroci mostra` di una sigla sconosciuta non scrive nulla. La vista del grafo si ricava di nuovo una volta dopo l'aggiornamento.
- Una verifica su una convocazione fuori dalla cartella di stato non registra nulla: lo dice una riga (B4c dei limiti dichiarati della 5.6).
- `aggiorna` non riscrive un file che ha già gli stessi byte: un secondo aggiornamento scrive 0 file.
- Se uno `swarmer.sh` più vecchio ha lasciato un ruolo due volte nel database, resta la voce della 6.0; un testo del progetto nell'altra è conservato in
  `db/dropped_entries.json`, e l'aggiornamento lo nomina.
- Il preambolo di ogni agente dice `creative-2` dove diceva `creativo-2`.
- La CI scarica la storia e i tag, quindi lì girano i controlli sulle vere versioni precedenti.

### Limiti dichiarati
- Il cancello legge la riga Agente di un brief; non vede quale agente lo strumento lancia poi, e un brief senza quella riga passa.
- La 5.6 non rifiuta una giuria in inglese nata sulla 6.0 (`jury.json` con `"ids": 2`): il suo `jury count` la conta, con gli stessi byte della
  6.0. Finiscila sulla 6.0. Su un progetto 6.0 il `gate` e il `jury count` della 5.6 scrivono anche i propri record su ciò che è nato sulla 5.x,
  come fanno in un progetto 5.6.
- Una copia del progetto fatta di collegamenti fisici (`cp -al`, certe istantanee) fa rifiutare `ripristina`, con 0 file scritti: togli quella
  copia, poi rilancia lo stesso comando.
- Solo l'uid del proprietario serve le fonti ammesse, con Python 3.10 o successivo; all'uid dell'agente sono trattenute.
- I comandi di convocazioni, giurie ed estensioni non si fermano mentre un `aggiorna` o un `ripristina` non è finito: esegui il comando stampato prima di
  ogni altro. Una convocazione fatta in quello stato può essere da rifare. Un'interruzione di corrente durante le scritture non è provata.
- Un punto di ripristino senza il suo giornale, fatto da un altro progetto, è accettato e poi tolto quando tutto ciò che contiene è identico in questo;
  uno diverso è rifiutato.
- Il punto di ripristino trova i danni, non è un'autenticazione: chi può scrivere sia quello sia il giornale li può falsificare.
- L'`aggiorna` delle versioni dalla 5.4 alla 5.6 su una migrazione non finita può essere accettato: il progetto è allora un misto delle due, e il punto di
  ripristino prende il nome `<cartella dello sciame>.before-6.0.retired-<ora>/`, con il giornale dentro. Esegui prima il `ripristina` stampato. Per tornare
  indietro dopo, rinomina la cartella `<cartella dello sciame>.before-6.0`, sposta `MIGRATION_6.0.json` da lì alla cartella dello sciame ed esegui
  `ripristina` con lo `swarmer.sh` della 6.0.
- Il motore delle versioni dalla 5.4 alla 5.6, eseguito a mano dal proprio albero sorgente (`engine/swarmer.py --swarm …`), non rifiuta tutto: il suo
  `remove` toglie un'installazione 6.0. Il loro `swarmer.sh` non ci arriva.
- Un tuo collegamento il cui nome comincia come quelli degli agenti di swarmer (`swarmer-`, `sciame-`, il tuo prefisso) ferma l'aggiornamento, anche quando
  nessun ruolo ha quel nome.
- Un tuo file d'agente con una sigla della 5.x sotto l'altro prefisso (`swarmer-logico.md`) accanto all'agente generato di quel ruolo non diventa una
  sostituzione: dopo il cambio di nome stampato l'aggiornamento chiede un altro nome, per esempio `logician-local`. Il tuo testo resta.
- Solo un sì chiaro alla domanda di un incarico in sospeso lo sblocca: l'opzione scelta è «sì», «si», «yes» o «y» e nessun'altra parola. Ogni altra
  risposta continua a fermare l'aggiornamento, anche un sì con altre parole («sì, aggiorna», «(y) aggiorna»): in quel caso esegui il comando stampato
  così com'è. Una tale risposta ritira un sì precedente solo con `--supersedes <sigla del sì>`. La regola è in `docs/it/README.md`.
- L'etichetta davanti a un sì è una lettera dalla a alla z: `(è) sì` resta in sospeso.
- Quando il nome della cartella dello sciame comincia con un trattino, i comandi stampati non partono, compreso il `ripristina` dopo un'interruzione:
  metti `./` davanti alla cartella (`bash './-my swarm/swarmer.sh' …`). Per `aggiorna` e `ripristina`, un nome senza spazi vuole anche
  l'opzione: `bash swarmer.sh aggiorna --cartella ./-dash`; per tornare indietro, lo script stampato, con `./` davanti, poi `ripristina --cartella ./-dash`.
- Un `close-branch` stampato può essere rifiutato, se il manifesto della convocazione ha un campo sbagliato, o se il suo cancello G3 o G5 è danneggiato
  o non regge più: consegna l'incarico, o registra con `crossroads decide` un sì che lo nomina.
- Un `close-branch` stampato che riesce può aprire un incarico nuovo, per l'arbitro che chiude il ramo: a sua volta ferma l'`aggiorna` successivo, che ne
  stampa il `crossroads decide`. Per lasciare andare un incarico vecchio senza chiuderne il ramo, usa `crossroads decide`.
- Un `crossroads decide` stampato è rifiutato con «AUTHORITY user è rifiutata per questo uid» quando questo computer è stato predisposto per il canale del
  proprietario e tu ora non hai una cartella del proprietario: hai eseguito `owner uninstall`, o il setup l'ha fatto un altro utente del computer. Non viene
  scritto nulla: riesegui lo stesso comando con ` --authority recommendation` in fondo, poi `aggiorna`.
- Il `crossroads decide` stampato si esegue nella cartella del progetto, anche dopo `aggiorna` con `-C <progetto>` da un'altra cartella.
- Dopo un aggiornamento finito, un `aggiorna` successivo con un'altra 6.0, o `destinazioni --aggiungi`, `estensioni --aggiungi`, `lingua`, `modelli` o
  `importa-schede`, fa rifiutare `ripristina`, 0 file scritti. Conserva lo `swarmer.sh` della 6.0.0: il suo `aggiorna`, poi `ripristina`, torna indietro da un'altra 6.0; per gli altri
  comandi la via è in `docs/it/README.md`. Nel punto di ripristino un nome che comincia con un punto ha `dot` davanti (`.swarmer` è `dot.swarmer`), e
  `SKILL.md`, `CLAUDE.md`, `AGENTS.md` e `GEMINI.md` hanno `.bak` in fondo: cerca quei nomi prima di togliere un file.
- Una convocazione i cui cancelli seguono le regole 1 lascia passare i suoi incarichi quando il suo G5 regge, anche se la sua chiusura dice «non chiuso».
- Ciò che scrivi in un file nell'istante fra l'ultimo sguardo di `aggiorna` o `ripristina` e la sua scrittura non è visto.
- Un file danneggiato può far finire `aggiorna` o `ripristina` con un traceback di Python invece di un messaggio, e nessun file va perso: un `config.json`
  con un valore del tipo sbagliato (`"local": 3`, `"models": []`), uno non UTF-8, o un `config.json` o `MANIFEST.json` con migliaia di livelli annidati.
  Ripara quel file, o rimettilo com'era, poi riesegui il comando.
- Un `close-branch` stampato è rifiutato anche per la cartella di un ramo fatta a mano che la convocazione non ha mai selezionato: usa `crossroads decide`.
- Nessun comando torna dalla 5.6.1 alla 5.2: `ripristina` torna alla versione 5.x che `aggiorna` ha trovato.
- Verificato solo su Linux. La via del ritorno è stata provata dopo un'interruzione a ogni scrittura fatta mentre il giornale dice `started`, su un progetto
  inglese con la destinazione claude e Python 3.14; alle altre scritture, e in italiano, dopo un campione di interruzioni. Sulle altre destinazioni è
  stata provata solo senza interruzioni, e sugli altri Python solo dalle batterie di test. L'elenco degli agenti che uno strumento
  mostra dopo l'aggiornamento non è stato guardato in uno strumento vero.

### Se uno swarmer.sh precedente è passato su un progetto 6.0
Uno swarmer.sh dalla 5.0 alla 5.3 non conosce la 6.0: il suo `aggiorna` si ferma a metà e lascia le sigle di entrambe (su una
6.0 finita, dalla 5.4 alla 5.6 rifiuta e non scrive).
Non usare `ripristina` per questo. Metti lo swarmer.sh della 6.0 nella radice del progetto ed esegui, da lì:
```
bash swarmer.sh aggiorna
bash sciame/sciame.sh controlla
rm swarmer.sh
```
Il progetto torna come la 6.0 lo aveva lasciato; schede, record e convocazioni non sono toccati, e `ripristina` funziona come prima.

## 5.6.1

Solo test e CI: il motore, le estensioni e gli agenti installati sono quelli della 5.6.0.

- La CI della 5.6.0 è fallita su `main` e sul tag. Su una macchina dove AppArmor non limita gli user namespace,
  `test_owner` dava comunque quella restrizione come motivo degli SKIP a due uid, e `test_open56` lo rifiuta. Il motivo
  ora è letto dalla macchina.
- Il controllo di quegli SKIP in `test_open56` eseguiva `test_owner` su una copia senza `swarmer.sh`, dove una riga falliva
  sempre, e quel fallimento restava nascosto dietro l'uscita 1 attesa. Ora la copia è completa e nessun fallimento è
  accettato.
- `test_owner` non fallisce più su una macchina senza `bwrap`: quel controllo della corsia è uno SKIP. La corsia in sé
  era, ed è, rifiutata.
- L'uid finto di `swarmer-agent` in `test_owner` non è mai quello che esegue la batteria: era 1001 fisso, che è proprio
  quello della macchina della CI, e due righe sul proprietario estraneo confrontavano il proprietario con sé stesso.
- La CI installa `bubblewrap`, quindi l'isolamento di rete di una corsia lì viene provato davvero; esegue tutte le
  batterie anche dopo un fallimento, e tutte le versioni di Python anche se una fallisce.

## 5.6.0

La versione del canale del proprietario: gli agenti possono girare sotto un utente Unix tutto loro (`swarmer-agent`), e i
record che valgono come del proprietario vengono solo da un archivio del proprietario che l'uid degli agenti non può
scrivere. incroci passa alla 1.2; swarmer-ecc resta 1.0.1 e swarmer-propolis 1.0. Compatibile all'indietro per i file
che un'installazione scrive, tranne la modifica dichiarata di `incroci decidi` qui sotto. Costruita e verificata nelle
convocazioni del laboratorio swarmer-56-baseline, -build (-l4, -l6), -merge, -verify (chiusa), -fix, -fix2, -recheck,
-fix3, -recheck2, -finish, -fix4, -recheck3, -fix5, -recheck4 e -closure (chiusa); 29 batterie sotto `tests --strict` su
Python 3.8, 3.10, 3.11, 3.13 e 3.14 (le batterie cambiate dall'ultima correzione rieseguite su tutte e cinque); la prova
del proprietario con uid reali (configurazione, avvio, importazione, approvazione, piano di disinstallazione) e le sette
sonde a due uid superate sulla macchina dell'utente.

### Novità
- **Il canale del proprietario** (`engine/owner.py`, docs/it/OWNER.md): `sciame.sh owner setup|uninstall|launch|import|approve|page`.
  `owner setup --dry-run` stampa i controlli, il passo di root riga per riga con il suo sha256 e il piano di
  disinstallazione, e non scrive nulla; `owner setup` scrive il passo di root e stampa l'unica riga sudo da digitare (che
  ricontrolla lo sha256). Il passo di root crea l'utente `swarmer-agent` (senza gruppi supplementari), il lanciatore,
  `lane-run`, le cartelle di scambio e di uscita, l'archivio del proprietario `/var/lib/swarmer/<utente>` e una sola
  regola NOPASSWD per il solo lanciatore, controllata da visudo. setup riusa solo una `<base>/<utente>` di root, vuota o
  nella forma lasciata da uninstall, e rifiuta per nome una cartella set-id, sticky o con ACL; `owner uninstall`
  controlla ogni passo, toglie per prima la regola sudoers e per ultimo il record di setup, conserva l'archivio del
  proprietario e restituisce la sua cartella a root 0700.
- **`owner launch`**: una shell di login come `swarmer-agent` tramite l'unica regola, con un profilo Chrome suo (mai i
  tuoi accessi); il codice delle corsie gira tramite `lane-run`, `bwrap --unshare-net`, e non parte se bwrap non riesce
  a creare lo spazio dei nomi.
- **`owner import`**: il bundle di uscita dell'agente entra come UN SOLO commit del proprietario, solo l'albero (git ≥
  2.38), sopra il tuo HEAD; i percorsi fuori da `.swarmer/owner_allow.txt` aspettano una conferma digitata.
- **`owner page` e `owner approve U-…`**: il record mostrato in verticale, ogni riga numerata, con il suo sha256
  (K-012); approve chiede una conferma digitata al terminale (una risposta da pipe è rifiutata) e scrive il record
  nell'archivio del proprietario. La radice di fiducia è l'integrità in scrittura di quell'archivio più una
  registrazione onesta (K-013), scritta in OWNER.md.
- **incroci 1.2**: AUTHORITY owner si legge solo dai record approvati dall'archivio del proprietario; `decidi
  --autorita owner` è rifiutato a un uid senza cartella del proprietario su una macchina configurata per il canale
  (l'uid degli agenti), senza scrivere nulla. Un record che sostituisce uno approvato con un'autorità di cui l'archivio
  non si fa garante non viene applicato, e `incroci controlla` lo dice. `decidi --ammette/--recupero` scrivono le righe
  ADMITS e RECOVERY (K-057), solo nei record del proprietario; un NUL è rifiutato.
- **L'assemblatore per i coordinatori**: `assemble.py lock` e ASSEMBLY_LOCK.json sono documentati nel blocco del
  coordinatore, in PIPELINE e nell'aiuto (en e it). R-jury, R-check e R-block di test_assemble ora discriminano fra
  stati ECC, R-ext.validate morde da solo e R-agensi.on è provato direttamente.
- **Cancelli e prove**: una chiusura (G5) controlla ogni cancello precedente della sua catena, così un G5 nuovo il cui
  G1 non regge più è rifiutato, e `cancello f5 --verifica` di una chiusura esistente avvisa con il codice d'uscita
  invariato (C-1); `tests --strict` rifiuta una batteria che dichiara M = 0 (C-2) e nomina solo la clausola che fallisce
  (C-4); un'ora di sigillo senza fuso fallisce chiusa in ogni fuso orario (C-3); la riga del totale dice «(n checks, k
  skipped)» (C-5); test_engine532 ha posti fissi per gli interpreti, così la sua M non dipende più dalla macchina (C-6);
  `tests` non scrive nulla sotto `~/.cache/swarmer` (C-7).
- Le prove del proprietario che richiedono due uid reali stampano «SKIP AppArmor userns restricted …» e non contano mai
  come superate; girano in tests/real_uid/ (non installato), lo script del proprietario.

### Modifiche dichiarate
- `incroci decidi` senza `--autorita` ora scrive AUTHORITY user (la 1.1 scriveva owner): lo stesso comando scrive byte
  diversi e un id di record diverso rispetto alla 1.1 (U-7f983ff94a16). Il rango owner e user va solo ai record
  approvati dall'archivio del proprietario (T9).
- Il lock dell'assemblatore non legge alcun canale del proprietario nella 5.6: l'archivio del proprietario esiste, ma il
  lock non ne riceve attestazioni, quindi ogni record del proprietario è trattenuto («owner records fail closed»), e il
  suo messaggio lo dice. Il canale attraverso il lock è lavoro della 6.0 (U-a3d412cadc9e).

### Correzioni (durante la verifica della 5.6)
- `owner uninstall` si ferma (rc 1, nulla dopo) se l'account dell'agente esiste ma `id -u` fallisce, o se getent o pgrep
  danno un errore; un account assente salta i suoi passi.
- `owner uninstall` rimuove lo spool di posta dell'agente e le sue righe di /etc/subuid e /etc/subgid anche quando
  l'account dell'agente non c'è più, e modifica ciascuno di quei file solo dove esiste: un file mancante è saltato; un
  sed che fallisce su un file esistente ferma ancora il passo, nominando quel file.

### Limiti noti
- B4c, la riscrittura della catena del fire-log fuori dalla cartella di stato, è per la 6.0 (U-9d134f3fdbdb).
- A un solo uid: un processo dell'uid del proprietario può sopravvivere a uninstall (A3); l'agente può scrivere i byte
  del motore (rifiutati come non fissati, fallisce chiuso per l'autorità). Entrambi si chiudono con due uid.
- Nessun canale di proposta dall'agente (T16; le approvazioni a distanza passano a dopo la 6.0, D1); il ~/.bashrc
  dell'agente non è sorvegliato (T3); nessun rifiuto di un motore lanciato da un albero scrivibile dall'agente (T1); i
  limiti da 1 GiB di T20 non sono verificati.
- `owner uninstall` rimuove setup.json prima di restituire `<base>/<utente>` a root. Se quel chown o chmod fallisce si
  ferma con rc 1 e dice che la cartella NON è stata restituita; si corregge a mano con `chown root:root <base>/<utente>`
  e `chmod 00700 <base>/<utente>`: uninstall non si può ripetere, perché non trova più il record di setup
  (U-32ba28335eb4).
- `owner uninstall` è stato eseguito davvero solo con stub e radici di prova; la verifica del proprietario con uid reali
  ne ha eseguito il piano (prova a secco). Il piano stampato elenca la rimozione di /var/lib/swarmer-agent prima
  dell'elenco di ciò che resta; il passo di root fa prima l'elenco (e solo se l'account esiste).
- `owner setup` rifiuta set-id, sticky e ACL solo su `<base>/<utente>`; le ACL di owner/ e owner/records in una cartella
  riusata non sono controllate.
- `owner launch` e `owner import` non passano GIT_CEILING_DIRECTORIES; il progetto è il repository git che racchiude la
  cartella corrente.
- Un record che SUPERSEDES un record approvato dal proprietario, anche di un agente, ritira la riga di controllo che
  ammetteva («rows not certified»): fallisce chiuso e visibile.
- `incroci mostra <id>` con un id sconosciuto, su un archivio senza vista derivata, scrive i file della vista derivata
  (.sciame/crossroads/.gitignore, log/, view/) prima di rifiutare; sono rigenerabili. Così anche nella 1.1; per la 6.0.
- ecc.py e un commento di checks.py dicono ancora che i record del proprietario falliscono chiusi «finché» il canale
  non esiste; il messaggio del lock è aggiornato.
- La guardia delle batterie sull'archivio dell'host osserva un elenco fisso di percorsi letterali sotto
  /var/lib/swarmer; gli altri percorsi lì sotto sono coperti solo dalla lettura del codice.
- Su un'installazione italiana, `tests` fallisce test_migration K.4d, K.1 e I.5 (la batteria crea local/ accanto alla
  locale/ installata e conta l'AGENTI.md generato come inglese); lo stesso nella 5.5.0; un difetto della prova, per la
  6.0.
- test_engine532 esegue i suoi insiemi di interpreti solo su 3.8, 3.10 e 3.14.
- Le convocazioni i cui cancelli vincolano collegamenti assoluti non sono ancora ricollocabili: il collegamento
  relativo aspetta il cambio di formato della 6.0.

## 5.5.0

La versione che chiude i limiti noti della 5.4 e porta nel nucleo due prototipi ECC: l'assemblatore dei brief e i
controlli appresi dei cancelli. Compatibile all'indietro per i file che un'installazione scrive: nessun id scritto
cambia. incroci resta 1.1, swarmer-ecc 1.0.1 e swarmer-propolis 1.0. Costruita e verificata nelle convocazioni del
laboratorio swarmer-55-baseline, -build, -merge, -verify (chiusa), -fix, -merge2, -recheck (chiusa) e -gates48; 26
batterie piene su Python 3.8, 3.10, 3.11, 3.13 e 3.14.

### Novità
- **`cancello --verifiche`** (`gate --checks`, `engine/ecc_core/checks.py`): i controlli appresi dei cancelli girano solo
  su righe certificate, con dei tetti. Un file di righe non certificato non viene eseguito e stampa una riga; ogni avviso
  rispetta la GRAMMAR documentata, e un passo di log fallito stampa una riga GRAMMAR e non registra nulla (K-117). La
  tabella di fedeltà delle righe nomina i tre mancati dichiarati di c-stdlib e c-no-network: K-111, K-112 e K-114.
- **`cancello X --verifica` ricontrolla X stesso**: riapplica le regole e i ruoli non consegnati registrati, rifiuta se i
  file di X differiscono dal registro, e funziona sui round precedenti di un ramo (`f4_1/H-004` mentre esiste `f4_2`).
  Un'impronta che contraddice un sigillo posteriore al cancello è rifiutata; se il sigillo che la contraddice è
  anteriore al cancello avvisa e il codice d'uscita non cambia. Le voci con collegamenti assoluti sono nominate «non
  ricollocabile».
- **`unisci-arbitro C H`** (`merge-arbiter`) sostituisce la riga di shell stampata per due cartelle
  dell'arbitro (P04): rifiuta una collisione nominandola, cambia 0 file e non richiede una shell.
- **`criteri --alla-data T`** (`criteria --as-of`) tiene solo le fonti sigillate per la prima volta entro T;
  `criteri C --check SNAPSHOT` elenca quelle escluse.
- **`tests` ha un terzo stato, SKIP**: una batteria saltata non conta più come superata; ogni batteria dichiara la sua M
  e il totale mostra i salti. `tests --strict` esce con un codice diverso da zero a ogni salto, quando l'ultima riga non è
  nella forma piena «N/M checks passed; FAIL f, ERROR e, SKIP k», o quando controlli superati e saltati non fanno la M
  dichiarata.
- I lettori di sigilli, cancelli e manifest limitano la lunghezza delle righe prima di leggerle, così le bombe di
  annidamento e di cifre rispondono entro 1 s su Python 3.8 come su 3.14 (K-050).
- Alias italiani `--verifiche`, `--alla-data`, `unisci-arbitro`.

### Correzioni
- `Countersigns:` è letta come riga solo ASCII (uno spazio non separabile davanti è rifiutato).
- test_engine531_diff fa fallire una chiave Unicode nominata che non corrisponde a nessuna voce (la vecchia eccezione
  non c'è più).
- test_engine532 trova un Python 3.8 fuori dal PATH tramite `SWARMER_TEST_PYTHONS`; ogni batteria che esegue
  `bash swarmer.sh` usa lo shim 3.8 quando gira sotto 3.8.

### Modifiche dichiarate
- `cancello X --verifica` può ora dare rc 1 su una convocazione che la 5.4 accettava, quando i file di X si sono
  scostati dal registro.
- L'assemblatore ECC (`engine/ecc_core/assemble.py`) è solo nel motore: nessun blocco del coordinatore, skill o aiuto lo
  nomina; è pensato per il canale del proprietario della 5.6.

### Limiti noti
- R-jury, R-check e R-block di AT-042-6 in tests/test_assemble.py sono controlli di regressione semplici, non un
  confronto fra stati ECC; R-ext.validate non ha un morso indipendente e R-agensi.on è un'approssimazione.
  tests/test_checks.py è la batteria che discrimina X-7 e X-8..X-10.
- Le convocazioni i cui cancelli vincolano collegamenti assoluti non sono ricollocabili.
- `tests --strict` fa passare una batteria che stampa «0/0 checks passed»; un'ora di sigillo scritta senza fuso orario
  viene letta nel fuso dell'host invece di essere rifiutata (solo righe di sigillo scritte a mano); il messaggio di
  fallimento di --strict ha una formulazione fissa «o … o». Il totale `(N checks)` conta solo i controlli saltati.
- `tests` scrive sotto `~/.cache/swarmer`.
- `cancello --verifica` fa passare una chiusura (G5) il cui G1 non regge più, come nella 5.4 (una domanda per la 5.6).
- Il canale del proprietario e la configurazione agent-uid non sono nella 5.5: passano alla 5.6.

## 5.4.0

La versione lettrice degli identificativi inglesi, e incroci 1.1. Legge entrambe le grafie di ogni ruolo e nucleo
(l'id italiano della 5.x e il suo `former` inglese) e scrive esattamente ciò che scrive la 5.3: nessun id scritto da
un'installazione cambia. Costruita e verificata nelle convocazioni del laboratorio swarmer-54-baseline, -build, -merge,
-verify (chiusa) e -finish.

### Novità
- **Un risolutore** (`engine/resolver.py`): ogni ruolo e nucleo è letto da una sola funzione con il controllo del tipo;
  ogni voce del database porta `former`, l'id inglese che scriverà la 6.0. Cancelli, giurie, controfirme, sentinelle e
  il `who:` di incroci confrontano id canonici, quindi un contenitore scritto con l'una o l'altra grafia si legge uguale.
- **Rifiuti prima di ogni scrittura**: `installa`, `aggiorna` e `rigenera` rifiutano una sorgente il cui
  `requires.swarmer` è più nuovo del motore, un'estensione attiva il cui requisito non è soddisfatto e un contenitore
  marcato `"ids": 2` (scritto dalla 6.0). Una carta locale con il nome di un id `former` è rifiutata; una sovrascrittura
  con lo stesso id rigenera come nella 5.3.
- **La corsia rapida** (`convene.py lane check|record`, alias `corsia`) per le piccole correzioni: prefiltro, un record
  dell'utente che nomina il diff esatto, al massimo 40 righe, un punto di ritorno e un registro dei debiti; non scrive mai
  un verdetto, un cancello o un sigillo.
- **`convene.py criteria`** (alias `criteri`): un'istantanea dei criteri per ramo con le righe `Supersedes:` (solo
  correttezza).
- **Disciplina dei costi nei cancelli**: il PREDICTIONS.md di un giro di replica fissa metrica, pesi e un controllo con la
  stessa regola prima di ogni esecuzione; `seal` rifiuta un REVISION.md sigillato prima delle controprove del giro.
- **La carta `generalist`**: un ruolo semplice senza personaggio, per i lavori rapidi e la corsia rapida.
- **incroci 1.1**: `who:` letto dal risolutore; le chiavi di marcatura sono rifiutate invece che raccolte; `BY user` si
  scrive una volta sola (niente più `who:who:user`). Richiede swarmer 5.4.
- **Avvio più rapido**: `sciame.sh` aggiunge circa 0,05 s prima di un comando del motore invece di circa 0,2 s.

### Corretti
- Python 3.8: un'unione di dizionari in `conditions` faceva fallire `gate --verify` sulle convocazioni con un emendamento
  (K-007 della 5.3).
- Il ritiro non perde più un giornale quando due ritiri cadono nello stesso secondo (K-006); il database è scritto con
  un a capo finale, quindi un'installazione dal pacchetto è uguale a una dalla sorgente (K-008).

### Cambiati, dichiarati
- Il `generalist` entra nei sorteggi delle sentinelle e nella squadra f1 delle convocazioni `full`: con lo stesso seme
  una convocazione può sorteggiare una sentinella diversa dalla 5.3 (19 fixture del laboratorio per lingua).
- Unicode nelle espressioni nuove: le righe dei costi e l'impronta della corsia sono più rigorose; la divisione in parole
  del risolutore legge gli spazi Unicode; `Countersigns:` accetta solo uno spazio o una tabulazione ASCII.

### Limiti noti
- `propoli trova` tramite `sciame.sh` dopo una modifica a 20 000 file: p90 0,51-0,55 s (carico 1,0-2,8); il resto è il
  motore di propolis, da ridurre in propolis 1.1.
- `tests` conta come superata una suite saltata (test_engine531_diff senza la cronologia git, test_open54 senza le sue
  fixture, la parte Python 3.8 di test_engine532 quando python3.8 non è nel PATH): un terzo stato arriva nella 5.5.
- `gate --verify` controlla solo l'ultimo giro di un ramo; i cancelli dei giri precedenti non sono riverificati (5.5).
- Il comando di riparazione stampato per due cartelle dell'arbitro (P04) è per sh e non fa nulla se la destinazione
  esiste (5.5).

## 5.3.6

Una versione che porta swarmer-propolis 1.0. Compatibile all'indietro: nessun cambiamento dei cancelli, dei manifesti o
dei formati del nucleo; la versione del motore resta 5.3, incroci resta 1.0 e swarmer-ecc resta 1.0.1.

- **swarmer-propolis 1.0** (`extensions/propolis`, opzionale: `bash sciame/sciame.sh estensioni --aggiungi propoli`):
  navigazione sui file invariati (`propoli trova|mostra|mappa|controlla`), così un coordinatore legge i byte che gli
  servono e non documenti interi, più il selettore degli L-id. Richiede incroci 1.0. I file negati (chiavi, `.env` e
  simili) sono elencati solo per nome e dimensione e mai letti; anche un collegamento fisico di un file negato è negato.
  Nessuna chiamata a fornitori o alla rete. Python 3.10 o successivo (sotto, il file d'ingresso esce con 6 e una riga).
  Adottata a «supportata dai dati» dopo le convocazioni propolis-p1-merge, -p1-fixes e -p1-verify; i suoi limiti sono
  dichiarati in `PROPOLIS.md`.
- Il README elenca propolis tra le estensioni.

## 5.3.5

Una versione che stacca l'edizione Agensi. Compatibile all'indietro: nessun cambiamento del motore, dei cancelli, dei
manifesti o dei formati; la versione del motore resta 5.3 e swarmer-ecc resta 1.0.1.

- **L'edizione Agensi esce dal progetto principale.** `agensi/`, `.github/scripts/agensi.py`, `mdhtml.py`,
  `docs_ui.*.md` e il workflow `agensi.yml` sono tolti da `main`; l'edizione resta congelata com'era nella 5.3.4 sul
  branch `agensi`, senza aggiornamenti. Il catalogo e le pagine di documentazione già su GitHub Pages restano come
  pubblicati e non sono più rigenerati. swarmer va avanti su GitHub con le sue estensioni: swarmer-crossroads,
  swarmer-ecc e swarmer-propolis.
- La CI non costruisce più il pacchetto Agensi; i test che lo controllavano sono tolti.

## 5.3.4

Una versione che contiene swarmer-ecc 1.0.1. Compatibile all'indietro: nessun cambio di cancelli, manifesti o formati di
file, e la versione del motore resta 5.3. Il file `extension.json` dell'estensione dice ancora «1.0»: la 1.0.1 è
nominata qui e dal suo pin.

### Che cos'è la 1.0.1
- La cartella `extensions/ecc` (31 file: i 30 della 1.0 più `data/INVOKES.tsv`) è identica byte per byte al pin
  verificato `823d0723bf4135544cc654391a3a76672d0c3a33bd02152897c516ce04304d22` (112 file con i suoi test;
  ENGINE_MANIFEST a518173a, aiutante dei percorsi 8d8e3c86 invariato). Verificata per swarmer da 5.3.0 a 5.3.3, con ciò
  per cui era verificata la 1.0 (Linux, CPython da 3.8 a 3.14 con `-I -B`, ECC 4adeee67 e il suo registro bb9cca7d,
  installazioni minimal a mano, target claude e claude-project).
- **`affected` legge l'orologio in modo prudente.** Un intervallo i cui orari sono tutti leggibili e in ordine è letto
  come registrato. Uno invertito, nel futuro o comunque sospetto è letto come aperto dal suo orario più vecchio e nominato
  in `unreadable` e da `status` (`interval_suspect`): elenca di più, il lato sicuro. Un `restore --yes` successivo lo
  chiude solo se viene a o dopo ogni altro orario di quell'intervallo e non dopo adesso. Questo corregge il limite
  dell'orologio della 1.0.
- `status` ora nomina un intervallo aperto il cui store è stato cancellato (l'erratum di ECC.md della 1.0, corretto
  anche nella guida).
- **Uno store scritto prima della 1.0** (da 912ba348, per esempio): il primo passo della 1.0.1 che lo legge (`ledger
  --from DIR`, `affected --seed`, `status`, o un passo dello store) registra lo sha256 di SNAPSHOT.tsv, ROOTS.json e
  POST.tsv e li stampa (`store_recorded`). Quindi su uno store così il primo `status` scrive STORE_SHA256.txt e il primo
  `affected` scrive `.swarmer/ecc/state/.gitignore`: confronta gli sha256 stampati con un valore registrato prima.
- Nessun traceback quando un file di stato è sostituito da una cartella o da una FIFO; la guida nomina gli elenchi di
  ECC a inizio sessione.
- `affected --since` sui 92,8 MB di cancelli del lab ora richiede circa 0,26 s (1.0: da 0,51 a 0,55 s).

### Aggiornamento
- Con questo sciame.sh, `install` e `update` portano la nuova cartella. A mano: prima `rm -rf sciame/extensions/ecc`,
  poi `cp -R PACCHETTO/ecc sciame/extensions/ecc` (una copia in una cartella che esiste già annida la nuova dentro).
- Poi `bash sciame/sciame.sh rigenera` (ECC.md e la skill swarmer-ecc sono copie generate), poi `ecc status`.

### Limiti dichiarati (in ECC.md, «Tre limiti della lettura»)
- Un `record-install` digitato dopo che l'intervallo del suo store si è chiuso apre il suo intervallo sospetto dal
  proprio orario: le convocazioni fra la chiusura e quella riga non sono elencate. Usa `affected --since T`. Nemmeno la
  1.0 le elenca.
- Un orario illeggibile non apre nessun intervallo ed è nominato solo in `unreadable`; quali orari si leggono dipende da
  Python (una `Z` finale e la forma compatta si leggono dalla 3.11, non dalla 3.8 alla 3.10). Scrivi gli orari come li
  stampa `date -Is`.
- Uno store copiato senza gli orari dei file si legge dall'ora della copia: usa `--seed STORE --since T` o `affected
  --since T --until T`.
- Tre frasi di ECC.md dicono ancora più di quanto il codice faccia, da correggere nella prossima versione: il paragrafo
  sull'orologio nomina anche i casi dei primi due limiti fra quelli sicuri; «elenca di più finché quell'ora non è
  passata» richiede un `restore --yes` successivo, a o dopo quell'ora; «ogni passo successivo rifiuta per nome uno
  cambiato» non vale per `status`, che tace su un POST.tsv cambiato.
- Un orologio spostato indietro di più dell'intero intervallo non è ancora rilevato: la risposta è `affected --since T
  --until T` con gli orari che conosci.

## 5.3.3

Una versione che contiene swarmer-ecc 1.0. Compatibile all'indietro: nessun cambio di cancelli, manifesti o formati di
file, e la versione del motore resta 5.3.

sciame.sh ora contiene l'estensione `ecc` (swarmer-ecc 1.0) accanto a crossroads. Nulla cambia finché non la attivi:
`bash sciame/sciame.sh estensioni --aggiungi ecc`, poi `bash sciame/sciame.sh ecc status` stampa «absent». La guida è
`ECC.md` nella cartella dello sciame (`swarmer/ECC.md` in inglese).

### Che cos'è la 1.0
- La cartella `extensions/ecc` (30 file) è identica byte per byte al pin verificato
  `e7c017b6ba5bc0fdb063f1474ba3ae57c15dda176a20dbb0979e803c865638e4` (108 file con i suoi test; ENGINE_MANIFEST
  005df998, aiutante dei percorsi 8d8e3c86). Il motore controlla i propri file a ogni esecuzione (`engine-unpinned`,
  uscita 2).
- Verificata per: swarmer da 5.3.0 a 5.3.2; Linux, CPython da 3.8 a 3.14 con `-I -B`; ECC 2.2.3 al commit 4adeee67 e il
  suo registro bb9cca7d (5 156 righe); installazioni fatte a mano con i comandi ufficiali di ECC, come li stampa `ecc
  install --plan`; profilo minimal (destinazioni claude e claude-project), e profilo core solo con `--no-hooks`. Le
  dichiarazioni: minimal 0501bf8bde95 (claude) e a5f96d817a21 (claude-project); core 6425dfc4586b (claude) e
  3cd16c19c9bd (claude-project); full 88710994a51d (claude).
- Non verificati: ECC installato dalla via dei plugin di Claude Code, `--enable-hooks` (non supportato), macOS, Windows.

### Installare e aggiornare
- Con questo sciame.sh, `install` e `update` portano `extensions/ecc`: il passo 1 di «Installare l'estensione» in
  ECC.md (copiare la cartella) e il suo paragrafo sulla provenienza del pacchetto valgono solo per uno sciame con un
  sciame.sh precedente.
- Da uno swarmer-ecc precedente (per esempio 912ba348): una volta `ecc ledger --from DIR`, poi `ecc affected --seed`;
  `status` nomina ogni passo finché non è fatto.
- Dopo l'aggiornamento esegui anche `bash sciame/sciame.sh rigenera` (`regenerate`): ECC.md e la skill sciame-ecc nella
  cartella dello sciame sono copie generate e fino ad allora restano col testo precedente (il testo d'aggiornamento di
  ECC.md non nomina questo passo; la 1.0.1 lo aggiunge, e `status` nominerà una guida vecchia).

### Errata e limiti dichiarati
- **ECC.md sbaglia in un punto** (inglese righe 26-27, italiano righe 29-30): dice che `status` nomina l'archivio di uno
  snapshot poi cancellato. Non lo fa: quando l'archivio del piano corrente viene cancellato dopo uno snapshot senza
  installazione, `status` non dice nulla e `affected` elenca ogni convocazione successiva. `affected --since T --until
  T` dà la risposta limitata. Corretto nella 1.0.1.
- **Le tue premesse.** La finestra d'installazione (K-120): tra `ecc snapshot` e `ecc record-install` nulla tranne
  l'installatore di ECC cambia le radici, perché il ripristino prende ogni cambio della finestra come di ECC. ECC.md
  dice «nessuna sessione di Claude Code nel progetto»; per la destinazione claude le radici sono il tuo `~/.claude`,
  comune a ogni progetto, quindi va letto come nessuna sessione di Claude Code in *alcun* progetto: un agente utente
  creato lì nella finestra viene rimosso da `restore --yes`, e una chiave di impostazioni aggiunta lì può andare persa
  con uscita 0 e senza riga DRIFTED. La via del ritorno: tra `ecc uninstall --plan` e `ecc restore` nulla tranne il
  disinstallatore di ECC cambia le radici.
- **L'orologio.** Un orologio dell'host spostato indietro tra snapshot e ripristino, o tempi invertiti presi dai file
  da `--seed`, possono lasciare un intervallo che chiude prima di aprirsi; `affected` allora non elenca nulla per esso.
  Nella 1.0.1 un intervallo così è letto come aperto e nominato (elenca di più, la direzione sicura).
- **Un archivio scritto prima della 1.0** (per esempio da 912ba348): i suoi SNAPSHOT.tsv, ROOTS.json e POST.tsv non
  hanno lo sha256 registrato, e `restore` controlla solo U0.tsv. La 1.0.1 registra i tre al primo passo della 1.0 che
  legge l'archivio.
- **Costo di contesto.** Le regole sempre attive di ECC costano 15 176 token in ingresso a ogni avvio di sessione, e
  circa 1 400 in più alla prima lettura di un file `.py` (Claude Code 2.1.337, claude-opus-5-5, claude-project
  minimal). Queste cifre non contano l'elenco di skill, agenti e comandi di ECC all'avvio (non misurato).
- **Costo di `affected`.** Sui 92,8 MB di gate del lab, `affected --since` richiede da 0,51 a 0,55 s di CPU (processo
  intero, macchina libera, 7 prove), poco sopra il limite di progetto di 0,5 s; il risultato non cambia.
- K-115 (la rete degli agenti) è un limite dell'host.
- Il README dell'albero di verifica dice «109 files» alla riga 1; il pin ne conta 108 (il README in cima è fuori
  dall'hash).

## 5.3.2

Una versione di correzione: ciò che `python3 -I -B` garantisce quando il motore carica i propri moduli (K-100 e S18
dell'atto ECC). Compatibile all'indietro: nessun cambio di cancelli, manifesti o formati di file, e la versione del
motore resta 5.3.

### Il motore
- La cartella del motore non va più in testa a `sys.path`, prima della libreria standard: ogni modulo del motore la
  mette subito dopo la libreria standard (`compat.engine_path`), e `extensions.entry` fa lo stesso con il
  `<sciame>/engine` dello sciame nominato e con la cartella dell'estensione, come crossroads lanciato da solo. Un file
  con il nome di un modulo della libreria standard (`difflib.py`, `secrets.py`, …) accanto al motore, o nella cartella
  del motore dello sciame che `--swarm` nomina, non è mai eseguito al posto di quello della libreria standard.
- Il motore compila i suoi moduli dal sorgente, mai dal bytecode: `-B` impedisce a Python di scrivere un `.pyc`, non di
  eseguirlo, e un `.pyc` a marca temporale in `__pycache__` con la dimensione e l'mtime del suo sorgente era eseguito al
  suo posto. Un path hook limitato alle cartelle del motore e delle estensioni carica solo i loro file `.py`, compilati
  dal sorgente (nessun `.pyc`, nessun modulo di estensione); `extensions.entry` carica allo stesso modo il modulo di
  ingresso. La libreria standard tiene il proprio bytecode in cache. Ogni modulo carica `compat.py` dal sorgente prima
  di tutto.
- `sciame.sh aiuto` esegue `engine/swarmer.py` dal sorgente (importava il modulo); `generate_agents.py` lancia il
  motore con `-B`, così non scrive più `engine/__pycache__`.

### I test
- `tests/test_engine532.py` mette un file con il nome di un modulo della libreria standard, e un `.pyc` con la
  dimensione e l'mtime del suo sorgente, nelle cartelle del motore e dell'estensione, e controlla che nessuno dei due
  sia eseguito e che le uscite non cambino, in ogni forma di lancio (swarmer.sh, un comando attraverso
  `extensions.entry`, gli script dei moduli e i wrapper installati, crossroads lanciato da solo, il repository, e tra
  sciami diversi), su python3.8, 3.10 e 3.14 quando sono nel PATH; e che un'esecuzione pulita di ogni forma non scriva
  nessun `.pyc`.

## 5.3.1

Una versione di correzione: quattro difetti del motore che l'atto ECC (D5) assegna alla 5.3 o alla 5.3.1, e due test
che davano un falso fallimento. Compatibile all'indietro: nessun cambio di cancelli, manifesti o formati di file, e la
versione del motore resta 5.3.

### Il motore
- G5 senza `f5/CHIUSURA.md`, o con una chiusura senza la riga dell'esito, segnala solo questo; non aggiunge più
  «Outcome: closed but no H# proven», che nominava un esito che nessuno aveva scritto.
- Ogni espressione degli identificativi del motore legge solo cifre ASCII (`[0-9]`, o `re.ASCII` dove l'espressione
  non ha `\s`, `\b` o `\w`): `H-٠٣٥` e `H-０３５` a tutta larghezza non sono più `H-035`, né `D١` il `D1` di una
  giuria, `K-٠٠١` una K#, `agente-٣`, `giro_٢` o `EMENDAMENTO_١.md` i nomi dei file di una convocazione o di una giuria.
  `norm_id` li rifiuta come malformati, e così `seleziona`, `finanzia`, `chiudi-ramo` e `rifissa`. Dove la 5.3.0
  leggeva un numero così, la 5.3.1 lo rifiuta con un errore e non lo salta mai: una cartella di ruolo `٠٣-statistico`
  sotto `f3` o `f4`, una H# di una selezione o di un triage, una K# di una chiusura, un file di emendamento, di
  cancello o di esito, una riga di sigillo 4.0 su `giro_١`, una scheda locale `### ٢.` e il `VERSION` dello sciame sono
  errori, un token K# come `K-٠٠٧` resta segnalato come non allocato, e il controllo di riservatezza segnala ancora un
  percorso della macchina scritto con cifre non ASCII. Gli spazi e i
  confini di parola restano Unicode, come nella 5.3.0: una riga di giuria come «VOTO D1 no» con uno spazio non
  separabile, o «PREFERISCO D١ (c)», resta una riga quasi conforme e un errore del conteggio, e «Risultati: <da
  compilare>» con uno spazio non separabile resta un campo da compilare.
- `INPUTS.md` e `ASSEMBLY.json` accanto al `TASK.md` di una consegna sono viste derivate (H-042, riga 24 della sua
  revisione): con le regole 2 e 3 G4 non li conta più come il prodotto del ruolo (ENG-7a), e una chiusura anticipata
  rimuove una cartella di consegna che contiene solo loro accanto al `TASK.md` invariato. Senza un'estensione che li
  scrive non cambia nulla.

### I test
- `tests/test_crossroads.py` non copia più `ROOT` e `FACTORY.json` nel suo sciame giocattolo, così la batteria lanciata
  da uno sciame installato dà tutte le sue verifiche, non 179/180. La sua verifica di scala A22 misura ogni dimensione
  in 5 giri alternati e conta il più veloce, così una macchina carica non la fa più fallire; la soglia resta 2,5.
- `tests/test_skill.py` costruisce le copie del repository (lo ZIP di G3, il controllo di pubblicazione di Y6, …) dai
  file che git traccia o traccerebbe, mai da quelli ignorati, come la `.claude/` che un'installazione scrive alla
  radice di un checkout.
- `tests/test_engine531.py` copre le tre correzioni del motore, in inglese e in italiano, e gli spazi e le cifre non
  ASCII che i rilevatori delle righe quasi conformi e il controllo dei segnaposto devono ancora cogliere.
- `tests/test_engine531_diff.py` esegue ogni espressione che questa versione ha cambiato nel motore, e ognuna costruita
  da esse, contro il motore della 5.3.0 (letto con `git show` dalla storia dell'albero dei sorgenti; senza di essa il
  test non verifica nulla), su numeri in cifre ASCII, arabo-indiane, arabo-indiane estese, a tutta larghezza,
  devanagari e in apice, e su spazi Unicode: la 5.3.1 dà il risultato della 5.3.0 sulle cifre ASCII, e rifiuta le
  altre dove la 5.3.0 le leggeva.

## 5.3.0

Compatibile all'indietro: ogni cancello si ricalcola con le regole con cui è stato approvato, così ogni cancello
approvato prima resta valido. Le regole 3 dei cancelli valgono solo per una convocazione nuova e per un cancello dato
con `--regole 3`. La chiave `hooks` non fa parte della 5.3.

### Le regole 3 dei cancelli: l'ordine di f4 letto dai sigilli (ENG-19, COORD-1, ENG-21, COORD-2)
- Una convocazione nuova nasce con `regole_cancelli` 3; `cancello C FASE --regole 3` le applica a un cancello di una
  convocazione più vecchia.
- Con le regole 3, il G4 ordina f4 con le ore dei sigilli di `SIGILLI.jsonl`, mai con un mtime, che una copia o un
  touch spostano:
  - un `PREVISIONI.md` della cartella delle controprove (`01-`) si sigilla prima che `CONTROPROVE.md` sia sigillato la
    prima volta;
  - quello di un ruolo che lavora dopo le controprove (la revisione del responsabile, il debugger, le misure, V2,
    l'arbitro) si sigilla prima che l'uscita di quel ruolo sia sigillata la prima volta;
  - ogni blocco di un `PREVISIONI.md` ha un sigillo suo, le uscite rispetto a cui si ordina sono sigillate, e due
    sigilli nello stesso secondo non mostrano un ordine.
- Con le regole 3, il G4 rifiuta una `REVISIONE.md` che non è sigillata la prima volta dopo ogni `CONTROPROVE.md` e
  `DIFETTI.md` del suo giro.
- Le consegne di f4 nominano il tipo delle previsioni di ogni ruolo. Con le regole 1 e 2, che ordinano ogni
  `PREVISIONI.md` di f4 prima delle controprove, ai ruoli che lavorano dopo di esse si chiedono le previsioni in cima
  alla loro uscita, e la consegna del responsabile non chiede più un `PREVISIONI.md` che non potrebbe sigillare.

### I giri di un ramo (ENG-18, ENG-22)
- `rifissa C H-00x [--responsabile SIGLA]` (in inglese `repin`) apre il giro 2, poi 3, …, della f4 di un ramo
  finanziato, in `f4_2/<H#>/`. Scrive di nuovo ogni consegna di f4, con il giro precedente fra gli ingressi, e un
  dossier suo. Non cambia nessun file di un giro precedente, né `f3/<H#>/<H#>.md`, né un sigillo o un cancello.
- `cancello C f4/H-00x` è allora il G4 dell'ultimo giro del ramo, `GATE_f4_2_<H#>.json`. Segue solo le regole 3, e lega
  e conta solo i file del giro. Il G5 e `stato` leggono l'ultimo giro.
- Una seconda `seleziona` si rifiuta: scriveva la scheda vuota su un dossier completato e sostituiva la selezione
  registrata.

### Una chiusura successiva dopo un G5 «non chiuso» (E12)
- Dopo un G5 che regge e registra una non chiusura, `finanzia`, `chiudi-ramo` e `rifissa` agiscono di nuovo. Una non
  chiusura è «chiuso» falso con le regole 2 e 3, o una chiusura che dice «non chiuso» con le regole 1.
- Danno le consegne della chiusura successiva accanto alla prima, in `f5_2/` (poi `f5_3/`, …). Quando quella cartella
  esiste, `cancello C f5` controlla `f5_2/CHIUSURA.md` e la sua sentinella `f5_2/00-sentinella/SENTINELLA.md`, lega
  ogni file di `f5_2/`, e scrive `GATE_f5_2.json`, creato in esclusiva. `GATE_f5.json` e ogni file che lega restano
  identici byte per byte, e il primo G5 regge ancora.
- L'ultimo G5 è quello con l'ordinale più alto nel nome del file, cifre ASCII lette come intero; mai l'mtime più
  recente, l'ora del cancello o l'ultimo dei nomi ordinati.
- Ogni lettore del G5 legge l'ultimo: `finanzia`, `chiudi-ramo`, `rifissa`, `seleziona`, `stato` e `cancello f5`. Il
  blocco si apre solo su un ultimo G5 che regge e registra una non chiusura.
- Un file di cancello di f5 vuoto, che comincia con un BOM, non UTF-8 o non JSON ferma ogni lettore con uscita 1 e
  niente scritto. Così anche un secondo nome per un ordinale (`GATE_f5_02.json`).
- Prima che la chiusura successiva abbia le sue consegne, `cancello C f5 --verifica` controlla di nuovo l'ultimo G5,
  come nella 5.2, e un cancello f5 che scriverebbe sopra una non chiusura registrata si rifiuta.

### La catena fino al contratto (ENG-26)
- Con le regole 3 ogni cancello ricontrolla G0, non solo il cancello subito prima: un contratto o un file di `f0/`
  cambiato dopo G1 fa rifiutare ogni cancello successivo. Il cancello di un emendamento ricontrolla gli altri
  emendamenti approvati, come ogni altro cancello faceva già con le regole 2; un emendamento senza cancello non si
  aspetta.
- Con le regole 1 e 2 un cancello ricontrolla solo il cancello subito prima, come nella 5.2. `--regole` alza soltanto
  le regole di un cancello, mai sotto quelle della sua convocazione.

### Robustezza (ENG-13, ENG-24, ENG-25)
- Un nome di file che non è UTF-8 si lega con i suoi byte, come file di una fase e dentro uno spazio di lavoro, dove
  `_tree`, `_bind` e il JSON del cancello si fermavano con un UnicodeEncodeError. I file JSON di una convocazione
  scrivono un nome così come il suo escape JSON (`\udcff`), così restano UTF-8; ogni altro byte si scrive come prima,
  e ogni voce d'albero di un nome UTF-8 tiene la sua impronta.
- I cancelli, la foto, la mappa, una chiusura anticipata e il manifesto si scrivono in un file temporaneo accanto e poi
  si spostano al loro posto, così una scrittura che fallisce lascia il file vecchio com'era, mai un cancello di 0 byte.
  Un cancello f5 successivo, creato in esclusiva, si toglie se la sua scrittura fallisce.
- `giuria.py conta .` (o `..`) legge le giurie precedenti accanto alla cartella della giuria, non dentro: la cartella
  si rende assoluta prima di prenderne la madre. Una cartella assoluta le legge dove le leggeva.
- Una consegna, una chiusura o un contratto che si limita a citare il segnaposto `<da compilare>` (in un frammento di
  codice, in un blocco di codice recintato o rientrato o in una frase) è compilato. Il segnaposto da solo su una riga,
  come valore intero di un campo (`- Risultati: <da compilare>`, `Fetta 1 di 14: <da compilare>`) o come cella intera
  di una tabella lo lascia ancora da compilare, anche seguito da un segno di punteggiatura (`- Obiettivo: <da
  compilare>.`) e quando è rientrato come contenuto di una voce di elenco. È un allentamento, quindi vale con ogni
  regola.

### La versione (ENG-14)
- La versione dello sciame è scritta in un posto solo, `engine/generate.py` (5.3); il `VERSION` dello sciame, il
  catalogo, il manifesto di una convocazione nuova e `convoca --help` la leggono da lì. `plugin.json`, da cui il
  plugin di Claude Code e il pacchetto Agensi prendono la loro, è 5.3.0. Gli involucri, gli alias e le docstring del
  motore non dichiarano più una versione, e `tests/test_robustness.py` controlla che ogni documento che ne dichiara una
  sia d'accordo.
- La `versione` del manifesto non è una versione del formato: nessun motore la legge. Registra lo sciame che ha
  preparato la convocazione; la 5.0, la 5.1 e la 5.2 vi scrivevano tutte 5.0, e la 5.3 scrive 5.3.

### Le sentinelle di f2, f3 e f4, e la loro estrazione (ENG-17, ENG-16)
- Scelto con le prove: la PIPELINE resta, e il motore scrive le consegne delle sentinelle che descrive, invece di
  ridurre la PIPELINE alla f5. Quattro convocazioni classiche del laboratorio hanno fatto lavorare a mano sentinelle di
  f2, f3 e f4, in `<fase>/00-sentinel/` (convocazioni inglesi) senza consegna su disco (così la loro estrazione non si
  poteva verificare), e la sentinella di f4 di una di loro ha smentito i suoi tre G4 così com'erano.
- `prepara` scrive la consegna della sentinella di f2 in ogni classica e completa, `f2/00-sentinella/TASK.md`: i rami
  non si conoscono prima della selezione, e le schede e il triage sono ciò che ogni ramo eredita. Con le regole 3, il G2
  vuole la sua `SENTINELLA.md`, oppure `--non-consegnati <ruolo>`: il G2 lega ogni file di f2, quindi una sentinella
  consegnata dopo lo invaliderebbe.
- Con le regole 3, con almeno due rami finanziati, `seleziona` e `finanzia` scrivono le consegne delle sentinelle di f3
  e f4, `f3/00-sentinella/` e `f4/00-sentinella/`, una volta e prima di ogni G5. Il G3 e il G4 avvisano finché manca la
  loro. Il primo G5 le vuole entrambe, oppure «Dichiarato mancante: sentinella: <motivo>», e ne lega le cartelle, che
  nessun cancello di un ramo lega. Una chiusura successiva, e un giro aperto da `rifissa`, non hanno una sentinella di
  fase nuova: le legge la sentinella della chiusura. `sentinel_found` accetta la sentinella di una fase, e la consegna
  della chiusura elenca le loro consegne.
- Con le regole 3 ogni sentinella (di f2, f3, f4 e di ogni chiusura) si estrae con il seme della convocazione fra i
  ruoli liberi: nominati da nessuna consegna della convocazione e non convocati dal suo profilo. Fra questi vengono
  prima i ruoli adatti alla domanda (una loro parola chiave in essa, come la trova `ruoli --domanda`), i professionisti
  prima dei sottoprofessionisti; tutti i ruoli liberi quando nessuno è adatto. La consegna registra l'estrazione: il
  seme, l'insieme e le parole chiave del ruolo estratto, oppure che nessun ruolo libero era adatto. `finanzia` e
  `rifissa` rifiutano una sentinella come `--responsabile`. Con le regole 1 e 2 la sentinella della chiusura si estrae
  come nella 5.2.

### Le K# di una convocazione (ENG-15)
- `contraddizione C FILE… --domanda TESTO` (in inglese `contradiction … --question`) assegna la K# successiva della
  convocazione, `K-001`, `K-002`, …, in `CONTRADDIZIONI.jsonl` alla sua radice (`CONTRADICTIONS.jsonl` in una
  inglese), con la domanda binaria e i file dei suoi due lati. La numerazione è una sola per tutti i rami, dove la
  numerazione per verdetto di ramo aveva dato una K# sola a due domande. Uno scrittore alla volta, come per
  `SIGILLI.jsonl`: il coordinatore.
- Il motore lo legge. `stato` elenca le K#. Una riga che non è una K#, o una K# scritta due volte, ferma ogni lettore
  con uscita 1. Con le regole 3, il G5 vuole ogni K# assegnata nominata nella chiusura, risolta o aperta, e il G4 e il
  G5 avvisano di una K# citata e mai assegnata; le consegne del verdetto, della chiusura, del consolidamento e delle
  sentinelle nominano il registro.

### Le consegne (ENG-20, ENG-23, ENG-12)
- Ogni consegna di f3 chiede la riga «decide: sì|no» che il G3 vuole in ogni `PREVISIONI.md` di f3: quelle dei
  compagni (prova, piano delle misure, attacco) come quella del responsabile. Una classica i cui ruoli di f3 seguono le
  loro consegne passa il G3 senza righe aggiunte dopo.
- La consegna della chiusura dice che cosa controlla il G5 di una non chiusura: ogni ramo senza un G4 valido del suo
  ultimo giro né una chiusura anticipata, e una radicale mai finanziata né chiusa. Nomina i rami su cui lo controlla,
  dove prima diceva «ogni ramo senza verdetto» e non ne nominava nessuno.
- In un ventaglio a gara, e in uno misto, la consegna di ogni braccio comincia con un canarino suo, registrato nella
  mappa delle corsie. Il G1 lo controlla come controlla le corsie di una classica: una consegna senza il suo canarino o
  con quello di un altro braccio si rifiuta, e serve la fotografia delle letture. Un ventaglio a fette non ne ha, come
  prima. La mappa di una convocazione italiana scrive `agente-<k>`, come il suo manifesto.

### Che cosa vede un motore 5.2
- I giri si leggono dalle cartelle e dai file dei cancelli, e il manifesto tiene le chiavi della 5.2, così un motore
  5.2 carica ancora una convocazione della 5.3.
- Legge il G5 solo da `GATE_f5.json`. Una convocazione chiusa di nuovo da una chiusura successiva per lui è ancora «non
  chiusa», e `finanzia` e `chiudi-ramo` restano rifiutati. Un ramo chiuso dopo il primo G5 gli appare chiuso in
  anticipo, e ignora `f5_<n>/` e `f4_<n>/`, quindi un ramo rifissato gli mostra il suo giro 1.
- La 5.3 apre il blocco dopo un G5 delle regole 1 la cui chiusura dice «non chiuso», dove la 5.2 rifiuta dopo ogni G5.
- Su una convocazione nata con le regole 3, un motore 5.2 controlla un cancello con le condizioni delle regole 2 ma vi
  registra `regole` 3, e la 5.3 legge poi quel cancello come approvato. Una convocazione così si approva solo con la
  5.3.
- La 5.2 legge un file di cancello che la 5.3 ha scritto su un nome non UTF-8 legato come file, e lo tiene valido;
  uno spazio di lavoro che contiene un nome così ferma ancora la 5.2 con uscita 1, come prima. La 5.2 rifiuta ancora
  una consegna che si limita a citare il segnaposto, e da un cancello successivo non ricontrolla G0.
- Ignora le sentinelle di f3 e f4 e il registro delle K#, e non ha `contraddizione`; il suo G2 lega la cartella della
  sentinella di f2 senza richiederla. Un G5 che la 5.2 approva su una convocazione nata con le regole 3 lega solo f5,
  quindi la 5.3 lo legge come non più valido appena esistono le sentinelle di f3 e f4 (letto dal codice, non eseguito).
- Controlla il canarino di ogni braccio di una gara in una convocazione inglese, dalla mappa delle corsie. In una
  italiana non rilegge le chiavi `agente-<k>` della mappa, quindi controlla solo la fotografia delle letture (letto dal
  codice, non eseguito).
