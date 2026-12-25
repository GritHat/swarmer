# swarmer-ecc

ECC ([affaan-m/ECC](https://github.com/affaan-m/ECC), MIT, © i suoi autori) per swarmer: un pin verificato, il
registro delle disposizioni, l'installazione su richiesta dalla via ufficiale di ECC, il ponte e gli aggiornamenti.
swarmer non esegue mai codice di ECC; un ECC installato gira solo come l'utente l'ha installato.

Stato, nella cartella di stato del progetto: `ecc/pins/` (una cartella per pin verificato: MANIFEST.tsv, PIN.json),
`ecc/DISPOSITIONS.tsv` (il registro generato), `ecc/state/` (le istantanee di un'installazione, per il ripristino) e
`ecc/packs/`, `ecc/references/` (`ecc pack VOCE --from DIR`: una voce E02, E14 o E09 del pin verificato, come dati;
un brief la serve solo con un certificato e il record del proprietario).

L'archivio delle istantanee `ecc/state/` tiene copie in chiaro dei file sotto le radici (i valori delle chiavi
segrete sono sostituiti dal loro sha256): non va mai messo in un commit. `ecc snapshot` vi scrive un `.gitignore`
che contiene `*`, così git lo ignora, e lo dice. `ecc snapshot` rifiuta, per nome e prima di ogni scrittura, un link
simbolico sotto le radici il cui bersaglio esce da ogni radice e un hard link: sostituiscilo con una copia semplice del
file o della cartella, poi rifai lo snapshot. ecc tiene il suo stato solo in cartelle semplici: una cartella di stato,
o un file in una di esse, che sia un link simbolico è rifiutato per nome (uscita 2). Ogni file di stato è scritto per
rinomina. `ecc ledger` registra lo sha256 del registro accanto a esso (`DISPOSITIONS_SHA256.txt`), e route, check e
pack rifiutano un registro i cui byte differiscono, o senza quel file accanto: il registro di uno swarmer-ecc
precedente non è letto, quindi dopo aver aggiornato l'estensione esegui una volta `sciame ecc ledger --from DIR`
(status lo dice). L'archivio registra lo sha256 di SNAPSHOT.tsv, ROOTS.json, POST.tsv e U0.tsv (`STORE_SHA256.txt`), e
un passo successivo rifiuta per nome un file cambiato. Registra anche l'intervallo dell'installazione
(`INTERVAL.json`: `ecc snapshot` lo apre, `ecc record-install` registra l'installazione, `ecc restore --yes` lo
chiude), e ciascuno di questi passi lo aggiunge alla storia degli intervalli `ecc/INTERVALS.tsv`, accanto agli
archivi: nessun passo successivo riscrive una riga, così un secondo snapshot e la cancellazione di un archivio
conservano ogni intervallo passato. `sciame ecc coinvolti` (in inglese `affected`) elenca le convocazioni e i gate
dello sciame del progetto che cadono dentro uno di essi (`--since T --until T` dà un altro intervallo), e nomina un
archivio che non ne registra nessuno. Uno snapshot rimasto senza installazione lascia aperto il suo intervallo, così
`affected` elenca ogni convocazione successiva. `status` nomina quell'archivio (`interval_open`) quando la sua cartella
non esiste più, qualunque sia il piano; quando il suo `record-install` non ha registrato nulla di installato; o quando
il suo snapshot è di un altro piano (un nuovo piano con un altro profilo o destinazione) e non vi è registrata alcuna
installazione. `--since T --until T` dà la risposta limitata. `--until` prima di `--since` è rifiutato, come
un'apertura di `--seed` nel futuro; non c'è un comando che corregga un'apertura registrata male da `--seed` o che chiuda
uno snapshot abbandonato: `--since T --until T` dà l'intervallo che conosci.

**L'orologio.** Gli orari di un intervallo vengono dall'orologio della macchina, dagli orari dei file (`--seed`) e da ciò
che scrivi, quindi `affected` non si fida del loro ordine. Un intervallo i cui orari si leggono tutti e sono in ordine
(apertura ≤ record-install ≤ chiusura ≤ adesso) è letto come registrato. Ogni altro (un orario che non si legge; un
ordine rovesciato, da un orologio messo indietro; un orario nel
futuro) è letto come aperto dal primo orario che registra fino ad adesso (fino al suo ultimo orario quando è nel futuro; senza fine quando non registra una chiusura), e nominato in `unreadable` e da `status`
(`interval_suspect`): elenca di più, il lato sicuro. Un `restore --yes` successivo dello stesso archivio lo chiude lì
solo quando viene dopo, o allo stesso orario di, ogni altro orario di quell'intervallo e non dopo adesso: un restore
precedente a un orario registrato, anche futuro, lo lascia aperto, così elenca di più finché quell'orario non è passato.
`--seed` non riporta mai un orario che non si legge. Le righe di un archivio senza una riga di apertura leggibile prima
di loro sono lette allo stesso modo, e così un `record-install` scritto dopo che l'intervallo del suo archivio si è chiuso. Un orologio messo indietro, dopo l'installazione, di più dell'intero intervallo mette
le convocazioni fatte dopo il salto prima di ogni orario registrato: nessuna lettura degli orari registrati le elenca;
`affected --since T --until T` con gli orari che conosci sì. La
storia resta com'è scritta: nessuna riga è corretta. La storia è scritta da un comando alla volta; una storia che è una
cartella è rifiutata per nome, una che non si può leggere è nominata, e niente è scritto.

**Tre limiti della lettura (1.0.1).** Ciascuno è un limite dichiarato, con ciò che fai invece; una versione successiva li
toglie. (1) Un `record-install` scritto dopo che l'intervallo del suo archivio si è chiuso apre il suo intervallo
sospetto dal proprio orario, non dalla chiusura prima di esso: le convocazioni fra le due non sono elencate (per
esempio, i file di ECC rimessi a mano dopo un `restore`, e la riga scritta più tardi). Usa `affected --since T` con
l'orario in cui i file sono tornati. Neanche la 1.0 le elenca. (2) Un orario che non si legge non è mai riportato: la
sua riga non apre alcun intervallo ed è nominata solo dalla sua riga in `unreadable`; `status` non la nomina. Quali
orari si leggono dipende da Python: una `Z` finale e la forma compatta (20261213T100000+0100) si leggono dalla 3.11 in
poi, non sulla 3.8-3.10. Scrivi gli orari come li stampa `date -Is` (AAAA-MM-GGTHH:MM:SS+HH:MM). Usa `affected --since T
--until T` per un intervallo la cui riga è in `unreadable`. (3) La lettura sospetta non copre un archivio copiato senza
gli orari dei suoi file: `--seed` registra gli orari della copia, in ordine, così l'intervallo si legge dall'orario
della copia. Usa `--seed ARCHIVIO --since T` con l'apertura vera, oppure `affected --since T --until T`.

**Aggiornare l'estensione** (da uno swarmer-ecc precedente, come 912ba348 o la 1.0): prima cancella la vecchia
cartella, `rm -rf sciame/extensions/ecc`, poi copia la nuova, `cp -R PACCHETTO/ecc sciame/extensions/ecc` (passo 1 qui
sotto; swarmer 5.3.3 porta già la cartella, e una copia in una cartella che esiste vi annida dentro la nuova; in
un'installazione in inglese `rm -rf swarmer/extensions/ecc` prima di `cp -R PACCHETTO/ecc swarmer/extensions/ecc`), poi `bash sciame/sciame.sh rigenera` (`regenerate`): questa guida (`sciame/ECC.md`) e
lo skill di swarmer-ecc sono copie generate, che fino ad allora tengono il testo precedente, e `status` nomina una guida
che non è quella dell'estensione (`guide`). Da 912ba348, poi, una volta, `sciame ecc ledger --from DIR` (il registro e il file del suo
sha256 sono riscritti) e `sciame ecc affected --seed`. Un archivio scritto prima della 1.0 non registra alcun
intervallo: `--seed` lo registra nella storia dagli orari dei file dell'archivio stesso (quello di SNAPSHOT.tsv per
l'apertura, quello di POST.tsv per record-install), oppure da `--seed ARCHIVIO --since T` se conosci l'apertura;
controlla gli orari che stampa. Un `record-install` o un `restore` scritto prima di `--seed` registra prima, allo
stesso modo, l'intervallo dell'archivio. `status` nomina ogni passo finché non è fatto. **Un archivio scritto prima
della 1.0** non registra lo sha256 di SNAPSHOT.tsv, ROOTS.json e POST.tsv, quindi la 1.0 vi controllava solo U0.tsv:
il primo passo della 1.0.1 che legge l'archivio (`ledger --from DIR`,
con o senza rilievi; `affected --seed`; `status`; o un passo dell'archivio) registra i tre e li stampa (`store_recorded`), e ogni passo successivo rifiuta per nome uno cambiato.
Confrontali con un valore che hai registrato prima: proteggono ciò che segue, non il tempo di prima. Quindi su un tale
archivio `status` e `affected` non sono di sola lettura: il primo `status` scrive STORE_SHA256.txt e stampa i tre sha256
(`store_recorded`), e il primo `affected` scrive `.sciame/ecc/state/.gitignore` (`affected --seed` scrive entrambi);
confronta gli sha256 stampati con il tuo registro prima di ogni altro passo.

Codici di uscita di ogni comando: 0 fatto (un piano stampato vale), 1 non eseguibile (uso, oppure manca il pin,
il registro, la divulgazione o lo snapshot), 2 rifiutato o trovato (un clone o un aggiornamento rifiutato, un pin
che non si verifica, conflitti, rilievi di check o audit, percorsi DRIFTED o rifiutati in un ripristino). Un comando
che si ferma perché manca un passo precedente nomina quel passo e il comando che lo fornisce: nessun clone (uscita 1
senza `--from`; uscita 2, clone rifiutato, se la cartella di `--from` non è un clone git), nessun pin attivo, nessun
registro, nessuna divulgazione, nessuno snapshot (uscita 1).

## Che cosa contiene swarmer-ecc 1.0

- Il pin verificato del clone di ECC dell'utente (`ecc sync`, `ecc pin`), il registro (`ecc ledger`, `ecc check`),
  il ponte (`ecc status`, `ecc route VOCE`), la divulgazione di ciò che l'installatore ufficiale di ECC eseguirebbe
  e cambierebbe (`ecc install --plan`), l'istantanea e il ripristino attorno a un'installazione che esegue l'utente
  (`ecc snapshot`, `ecc record-install`, `ecc uninstall --plan`, `ecc restore`), il controllo degli aggiornamenti
  (`ecc update --check`), l'ispezione (`ecc audit`), le collisioni di nomi (`ecc names`) e i pacchetti come dati
  (`ecc pack`).
- Il ponte consiglia e non decide nulla. `ecc route VOCE` stampa `native`, `ecc` o `unavailable` per una voce.
  `ecc route never-adopt-06` risponde per una voce never-adopt dal suo numero, così un tuo divieto sul nome di un file
  non blocca la domanda, e una parola nuda che appartiene a un comando di swarmer o di crossroads (`ecc route plan`)
  lo dice (`bare_word`), come fa `ecc names`.
  swarmer non lo consulta da solo, e nessuna convocazione cambia per causa sua. Senza registro dice che il ponte non
  è disponibile e non dà alcun consiglio.
- Installare ECC è fatto dai comandi dell'utente. swarmer non lancia mai l'installatore di ECC né il suo
  disinstallatore: `ecc install --plan` stampa i comandi ufficiali, e li esegue l'utente.
- Verificato solo su Linux (CPython da 3.8 a 3.14, le destinazioni claude e claude-project, ECC 2.2.3 al commit
  4adeee67). Non è verificato su macOS né su Windows.
- Ciò che `route`, `status` e `names` dicono «installato» è verificato per un'installazione fatta dall'installatore
  di ECC, come la stampa il piano. Per un ECC installato dalla via dei plugin di Claude Code (`/plugin install`) non è
  verificato.

## Che cosa arriva dopo

- I record del proprietario e gli opt-in. Un record di crossroads che indica una voce come ecc-first è elencato da
  `ecc route` e mai applicato: `ecc route` non legge il canale del proprietario.
- I certificati. `ecc pack` scrive un pacchetto; un brief lo serve solo con un certificato e un record del
  proprietario approvato con `owner approve` (swarmer 6.0); la 1.0 non scrive certificati.
- L'assemblatore dei brief e i controlli appresi del gate (H-042 e H-049 del progetto): nel passo 5.5 di swarmer.
- Lo strato dei provider. `src/llm` di ECC è mantenuto attraverso lo strato dei provider di swarmer, ogni provider
  con l'opt-in dell'utente. Lo strato non è costruito nella 1.0; il suo progetto viene dopo quello di agent-uid.
- Un'installazione guidata. Nella 1.0 l'installazione è fatta dai comandi qui sotto, scritti dall'utente.

## Installare l'estensione

swarmer 5.3.2 carica un'estensione da `<swarm>/extensions/<nome>/`, dove `<swarm>` è la cartella dello sciame nel
progetto; crossroads sta lì. Nessun file di swarmer cambia. Un'installazione in italiano (`swarmer.sh install
--language it`) chiama la cartella dello sciame `sciame/`, il suo comando `sciame/sciame.sh` e la cartella di stato
`.sciame/`: questa guida è scritta per lei. In un'installazione in inglese si scrive `swarmer` al posto di `sciame`
negli stessi comandi.

1. Copia lì la cartella `ecc/` del pacchetto swarmer-ecc: `cp -R PACCHETTO/ecc sciame/extensions/ecc`, scritto nella
   cartella del progetto (PACCHETTO: la cartella in cui il pacchetto swarmer-ecc è stato estratto). Quando
   `sciame/extensions/ecc` esiste già (swarmer 5.3.3 la porta), scrivi prima `rm -rf sciame/extensions/ecc`.
2. Abilitala: `bash sciame/sciame.sh extensions --add ecc` (o, con i nomi italiani, `bash sciame/sciame.sh estensioni
   --aggiungi ecc`).
3. Controllala: `bash sciame/sciame.sh ecc status` stampa «absent» ed esce con 0 (o con 2: vedi sotto, «Con ECC
   assente»).

In un'installazione in inglese gli stessi tre passi sono `cp -R PACCHETTO/ecc swarmer/extensions/ecc`,
`bash swarmer/swarmer.sh extensions --add ecc` e `bash swarmer/swarmer.sh ecc status`.

`sciame.sh ecc …` esegue poi `extensions/ecc/engine/ecc.py` attraverso il caricatore di swarmer. `sciame.sh
update` conserva la cartella. Per toglierla: `bash sciame/sciame.sh extensions --remove ecc`, poi cancella la
cartella. Non cambiare nulla dentro la cartella: il motore rifiuta di partire (`engine-unpinned`, uscita 2) se un
file è aggiunto, cambiato o mancante, e nomina la riparazione con la cartella del progetto (`rm -rf
sciame/extensions/ecc`, poi di nuovo il passo 1).

**Da dove viene il pacchetto.** Finché l'utente non decide come si distribuisce swarmer-ecc (il repository di
swarmer o l'edizione Agensi), PACCHETTO è la cartella del candidato che contiene `ecc/`, il README e `tests/`.
Controllala prima del passo 1: in PACCHETTO, `LC_ALL=C bash tests/pinrule.sh` deve stampare lo sha256 che la riga 1
del suo README nomina. Il motore poi controlla la cartella copiata a ogni esecuzione (`engine-unpinned`).

## Primo uso

Ogni `sciame ecc …` qui sotto si scrive nella cartella del progetto come `bash sciame/sciame.sh ecc …` (in
un'installazione in inglese, nella cartella del progetto come `bash swarmer/swarmer.sh ecc …`): un'installazione non
mette alcun comando nel PATH. In un'installazione in italiano i comandi hanno anche nomi italiani (`stato`,
`sincronizza`, `registro`, `controlla`, `instrada`, `ripristina`, …); qui si usano quelli inglesi, che valgono in ogni
lingua. C è l'id completo del commit,
40 cifre, mai una forma breve: per ECC 2.2.3 è `4adeee6732a12d1540f49a4d50a38ce8c97f9a53`, e `git -C DIR rev-parse
HEAD` stampa quello del clone.

1. `git clone https://github.com/affaan-m/ECC DIR`, poi `git -C DIR checkout C`: sono comandi dell'utente. swarmer
   non clona e non esegue mai ECC.
2. `sciame ecc sync --from DIR --commit C` verifica il clone al commit C (le sue 40 cifre esadecimali).
3. `sciame ecc pin --move C --yes` rende C il pin attivo.
4. `sciame ecc ledger --from DIR` scrive il registro (in `.sciame/ecc/`). Le tabelle di ricerca che legge sono
   distribuite nell'estensione (`data/research/`; `data/RESEARCH_PROVENANCE.tsv` nomina ogni file sorgente, il suo
   sha256 e la sua convocazione). `--research DIR` legge invece un'altra cartella.
5. `sciame ecc check` (stampa lo sha256 del registro e il numero di righe), poi `sciame ecc route VOCE`.
6. `sciame ecc install --plan --from DIR`, poi `sciame ecc snapshot`. L'utente esegue quindi il comando ufficiale
   di ECC, prima la prova a vuoto, e poi `sciame ecc record-install`. La voce `run` del piano stampa questi comandi
   con i tuoi percorsi:
   - la copia fresca, mai il clone verificato (npm aggiunge `node_modules/` e riscrive `yarn.lock` dove gira, e il
     clone sarebbe poi rifiutato): `cp -a DIR DIR_run`, senza un DIR_run già esistente (`cp -a` in una cartella che
     esiste annida la copia al suo interno; il piano lo dice con `copy_exists`);
   - il passo di npm, come l'ha eseguito Q2 (scarica dagli host che il piano nomina; `install.sh` lo esegue da solo
     se manca `node_modules`): `cd DIR_run && npm install --ignore-scripts --no-audit --no-fund --loglevel=error`;
   - la prova a vuoto, poi l'installazione, scritte nella cartella del progetto con il percorso assoluto della copia
     (per claude-project ECC prende il progetto dalla cartella in cui gira): `cd PROGETTO && node
     DIR_run/scripts/ecc.js install --profile minimal --target T --dry-run`, poi `cd PROGETTO && DIR_run/install.sh
     --profile minimal --target T`.

   **La finestra dell'installazione.** Tra `sciame ecc snapshot` e `sciame ecc record-install` solo l'installatore
   di ECC può cambiare le radici: nessuna tua modifica e nessuna sessione di Claude Code nel progetto (un «consenti
   sempre» scrive le sue impostazioni), e `record-install` si scrive una volta sola. Il ripristino prende ogni
   cambiamento di quella finestra come di ECC e rimette lo stato dell'istantanea, quindi una tua modifica fatta lì va
   persa (K-120). Per la destinazione claude le radici sono il tuo `~/.claude`, comune a ogni progetto: nessuna
   sessione di Claude Code, in nessun progetto, e nessuna modifica sotto `~/.claude`. Il piano (`run.premise`) e
   `snapshot` lo stampano, per la destinazione del piano. `snapshot` dice anche quando trova ECC già
   installato (`ecc_found`): se l'installatore di ECC è girato dopo il tuo ultimo snapshot, scrivi `record-install`, non
   `snapshot`.

   Un profilo con il runtime degli hook di ECC (core e superiori) richiede la decisione dell'utente sugli hook:
   l'installatore di ECC rifiuta il comando semplice (la sua regola di consenso,
   `scripts/lib/install/hook-consent.js`). swarmer-ecc 1.0 supporta solo `--no-hooks`, e il piano stampa quel comando
   e il suo insieme di scrittura come limite, «al più» (per core, quello di minimal: nessun hook e nessuna chiave
   `hooks`; Q2 ha visto ECC scrivere 11 percorsi in meno); anche la divulgazione nomina il comando
   (`official_command_no_hooks`). `--enable-hooks` non è supportato, perché la 1.0 è verificata senza il runtime degli
   hook di ECC.

   Che cosa un'installazione mette in ogni sessione: le regole comuni di ECC, `rules/ecc/README.md` e `AGENTS.md`
   entrano in ogni sessione e in ogni subagente del progetto, prima di ogni brief, e le regole di linguaggio alla
   lettura di un file che corrisponde (le regole python alla lettura di un .py). I loro ordini (agenti proattivi,
   compiti in parallelo, ricerche sul web, commit e push) contraddicono i brief di swarmer; `install --plan` e
   `status` li elencano (`context`). Misurato una volta (f5_27, modello claude-opus-5-5, Claude Code 2.1.337,
   claude-project minimal): costano 15 176 token all'inizio di ogni sessione, e circa 1 400 in più alla prima
   lettura di un .py. Le regole python entrano una volta per sessione, al primo Read, Edit o Write di un .py, o a una
   lettura Bash di un solo .py (cat, sed -n, head, tail o nl, senza pipe, redirezione o secondo comando). Il tuo
   interruttore: `claudeMdExcludes` nelle tue impostazioni di Claude Code, con `<progetto>/.claude/rules/**` e
   `<progetto>/.claude/AGENTS.md`, le toglie tutte (verificato per claude-project). swarmer non lo scrive mai. Queste
   cifre non contano gli elenchi di ECC all'inizio della sessione: l'harness elenca anche ogni skill, agente e comando
   installato con la sua descrizione, contati sull'installazione claude-project del laboratorio in 54 skill (17 684 B
   di descrizioni), 72 agenti (15 022 B) e 99 comandi (14 348 B), 47 054 B in tutto; `claudeMdExcludes` non li toglie,
   e i loro token non sono misurati (una misura successiva, con il tuo sì).

   `status` elenca anche i comandi installati la cui invocazione abituale esegue un file di una voce never-adopt
   (auto-update esegue `scripts/auto-update.js`; evolve, instinct-status, projects, promote e prune eseguono
   `instinct-cli.py`: `data/INVOKES.tsv` del pin). instinct-export non è fra questi: il suo testo non esegue alcun file
   (descrive i passi che una sessione compie). Gli altri comandi del registro che eseguono codice («as never-adopt-10»)
   eseguono gli strumenti del tuo progetto o gli script ordinari di ECC, non un file never-adopt, quindi status non li
   elenca.
7. Facoltativo: `sciame ecc pack VOCE --from DIR` scrive una voce come dati quando il registro la dispone «as E02»,
   «as E09» o «as E14» (per esempio `rules/golang/testing.md`). Ogni altra voce è rifiutata per nome (`pack-family`).

**Un clone che non è a C.** swarmer-ecc 1.0 è verificato con ECC 2.2.3 solo a 4adeee67: a un altro pin `sync`,
`status` e `install --plan` lo dicono, e il piano segna come non verificata la sua tabella `programs` quando le
sorgenti che cita sono diverse. Un `git clone` fresco sta alla HEAD di upstream: portalo a C con `git -C DIR checkout
C` (il `sync` rifiutato nomina quel comando). Quando nel clone sono stati cambiati o aggiunti file (npm eseguito lì
aggiunge `node_modules/`, che git ignora), il rifiuto li nomina (`changed`, `extra`) e dà, ciascuno intero in
`commands`: `git -C DIR checkout C --force`, poi `git -C DIR clean -xdffn`, che elenca che cosa toglie il comando
seguente, poi `git -C DIR clean -xdff` (la seconda `f` toglie anche un repository git annidato nel clone), poi
`git -C DIR status --ignored --short`, che non deve elencare nulla; oppure clona di nuovo ECC in una cartella
nuova. Una chiave che un altro strumento ha scritto nel `.git/config` del clone è rifiutata per nome, con il comando
che la toglie.

**Con ECC assente** `sciame ecc status` stampa «absent» ed esce con 0, oppure esce con 2 quando le tue impostazioni
hanno una chiave `hooks` o server MCP: ogni conflitto di questo tipo dice che sono le tue impostazioni e non nomina
alcun comando di ECC. «absent» con uscita 0 o 2 è in entrambi i casi un'installazione corretta dell'estensione.

`ecc audit` legge i canali di D7: le chiavi del front matter di agenti, skill e comandi, in ogni sottocartella e con
qualsiasi maiuscola (una chiave che non sa scrivere è `unparsable-key`, un agente TOML fuori dal suo lettore stretto
`unparsable`, su ogni Python), gli `hooks` dei settings, le chiavi dei
settings che Claude Code esegue come comandi (`statusLine`, `apiKeyHelper` e le altre), i nomi in `env` dei settings,
un `headersHelper` e una sorgente di plugin `command` (tutti `command`), gli hook, i server MCP e LSP e i monitor dei
plugin, i canali, i workflow (`.js`, anche `.claude/workflows/`), i temi e gli stili di output, gli skill che l'installatore di ECC scrive sotto `.claude/.agents/skills` (nessun harness risulta caricare quella cartella; è letta comunque), i server MCP in `.mcp.json` e `~/.claude.json`, e `core.hooksPath` di git. Un
canale che non riesce a leggere («not read») dà uscita 2, mai «clean». Un ECC installato dalla via dei plugin di Claude
Code (`/plugin install`) è fuori dall'istantanea: `ecc restore` non lo annulla.

## La via del ritorno

L'ordine è fisso: U0, poi il disinstallatore ufficiale di ECC, poi il ripristino. Ogni passo lo scrivi tu, nella
cartella del progetto; `sciame ecc …` sta per `bash sciame/sciame.sh ecc …`. swarmer esegue solo i suoi passi (1, 3, 4)
e mai quelli di ECC.

1. Tu: `sciame ecc uninstall --plan --from DIR` (uscita 0 U0 scritto; 1 un passo mancante o un file dell'archivio
   illeggibile, nominato; 2 rifiutato: le radici o un file registrato dell'archivio sono cambiati). Nonostante il nome è un passo che scrive: `ecc uninstall --plan` scrive U0.tsv (lo stato
   subito prima della disinstallazione di ECC) nell'archivio, non esegue nulla di ECC, e stampa la disinstallazione
   di ECC con il percorso assoluto della copia. Fallo subito prima del passo seguente: tra U0 e il ripristino gira
   solo il disinstallatore di ECC, e il ripristino gli attribuisce ogni cambiamento avvenuto in mezzo (un'impostazione
   che Claude Code cambia nel frattempo risulta DRIFTED). Se dopo l'installazione `install --plan` è stato rieseguito
   con un altro profilo o un'altra destinazione, `uninstall --plan` e `restore` si fermano e nominano l'archivio che
   tiene l'installazione: riesegui prima il piano di quell'installazione.
2. Tu: il disinstallatore di ECC (i suoi codici di uscita sono di ECC; swarmer non lo esegue né li legge), prima la prova a vuoto, nella cartella del progetto con il
   percorso assoluto della copia da cui è partita l'installazione: `cd PROGETTO && node COPIA/scripts/ecc.js uninstall
   --target T --dry-run`, poi lo stesso senza `--dry-run` (COPIA è `DIR_run` se si è seguito `run` del piano).
   `uninstall --plan` stampa solo questa forma assoluta (`type_in_project`): il relativo `node scripts/ecc.js …` della
   divulgazione funziona solo dentro la copia, che per claude-project è il progetto sbagliato.
3. Tu: `sciame ecc restore`: il piano, in sola lettura (uscita 0; 2 con i percorsi DRIFTED o rifiutati nominati; 1 un
   passo mancante).
4. Tu: `sciame ecc restore --yes` lo scrive e chiude l'intervallo dell'installazione (uscita 0 fatto; 2: ogni percorso
   è scritto tranne i DRIFTED o rifiutati che nomina, che restano come sono; 1 un passo mancante, niente ripristinato).

**Che cosa ricrea il ripristino e che cosa lascia.** Rimette i file e le cartelle che l'istantanea aveva (dalle copie
dell'archivio) e toglie ciò che ECC ha aggiunto sotto le radici registrate, compreso il suo archivio di stato
`~/.claude/ecc/state.db`. Un percorso che non è né dell'istantanea, né di ECC, né di U0 è DRIFTED: nominato con i suoi
quattro sha256 e lasciato com'è, uscita 2; una cartella vuota che hai creato dopo l'installazione resta. Un tuo file
che cancelli dopo U0 viene ricreato dall'istantanea, perché il ripristino attribuisce la cancellazione al
disinstallatore di ECC. Un settings.json che prima non c'era e contiene solo le chiavi che la divulgazione nomina come
di ECC viene tolto. `ecc restore --yes --force PERCORSO` riscrive comunque PERCORSO dall'istantanea, e perde ogni
modifica fatta a PERCORSO dopo l'istantanea.

**Che cosa resta fuori dal ripristino.** La copia di esecuzione (`DIR_run`, con `node_modules/`), il clone (DIR),
`~/.npm` e l'archivio stesso (`.sciame/ecc/state/`, che tiene copie in chiaro delle tue impostazioni, di CLAUDE.md, di
agenti, comandi e skill): cancellali tu a ripristino fatto. Conserva la storia degli intervalli
`.sciame/ecc/INTERVALS.tsv`: `affected` la legge. Osservato una volta (Q2, f5_27): dopo il disinstallatore di ECC
`~/.claude/ecc` contiene solo `state.db`, senza alcun file SQLite accanto, e il ripristino lo toglie; un lock che un
processo di ECC interrotto lascerebbe lì non è stato provato.

<!-- coordinator -->
**ecc**: solo se la cartella di stato contiene `ecc/ACTIVE`, esegui `sciame ecc status`; se esce con 2 mostra
i conflitti e registra la scelta dell'utente (`crossroads decide`). Mai eseguire codice di ECC.
<!-- /coordinator -->
