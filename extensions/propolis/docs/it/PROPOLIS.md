# propolis: strumenti di contesto per lo sciame (estensione 1.0)

propolis dà agli agenti la navigazione sui file invariati del progetto: `find` ordina gli intervalli, `show` ne serve
i byte esatti dopo averne fatto l'hash, `map` elenca gli intervalli di un file. Ogni riga è un addr
(`repo:<percorso>#L<a>-<b>@<sha12>`, `sym:<percorso>#<nome>[~k]@<sha12>`) che rimanda ai byte; nulla di ciò che un
agente legge è riassunto o riscritto (classe L-id per riferimento). grep e la lettura intera restano ammessi. I record
canonici non cambiano mai. Si servono solo i file del corpus del progetto (git: tracciati e non tracciati non
ignorati; niente link simbolici, niente cartella di stato); i nomi che sembrano segreti (chiavi, credenziali, file di
api key e token) sono elencati solo per nome e dimensione, e i loro byte non sono mai letti (uscita 3). propolis non fa chiamate di rete né a fornitori.

<!-- push:coordinator-block --> <!-- push:brief-line -->
<!-- coordinator -->
**propolis è attiva** (`bash sciame/sciame.sh propolis …`, skill `sciame-propolis`). La sua navigazione è opzionale e
spenta di default: solo finché un record U del titolare (una decisione di crossroads dell'utente) la abilita, usa tu
la riga di PROPOLIS.md#navigation e aggiungila ai brief (non certificata, L-rec). Senza quel record, non aggiungere nulla.
<!-- /coordinator -->

<!-- navigation -->
Trova il codice con `propolis find "<domanda>"`, leggi le righe esatte con `propolis show <addr>` (uscita 5: il file è cambiato, rifai find); grep resta ammesso.
<!-- /navigation -->

<!-- commands -->
find, show, map, check, audit, refresh, why, index, trace, codec, measure, block, purge, choose. Codici di uscita: 0 ok,
1 negativo, 2 uso o fuori dal corpus, 3 negato, 4 integrità, 5 non aggiornato, 6 strumento mancante, 7 interno. `why`
fuori da un albero di lavoro git dà 2 NO-REPOSITORY. `trace` riceve i suoi sette file sorgente come argomenti (`--gap3
--gap1 --slice14 --plan --closure --acceptance --contract`); non legge alcun percorso fisso.
<!-- /commands -->

<!-- limits -->
Limiti della 1.0, dichiarati:
- **CJK**: i termini si tagliano ai confini di parola, quindi il testo cinese, giapponese e coreano senza spazi si
  ordina male; `show` ne serve comunque i byte esatti.
- **Windows**: non supportato e non provato (il percorso di lettura usa `O_NOFOLLOW` e `fstat` POSIX).
- **Python < 3.10**: non supportato; il file d'ingresso esce con 6 e una riga.
- **Latenza dopo una modifica**: il primo `find` dopo una modifica rifà l'hash dei file cambiati; a 20 000 file il
  motore (nav.py) ha impiegato 0,46 s (p90 di 27 prove, una macchina Linux). Con `bash swarmer/swarmer.sh propolis find`
  l'avvio del nucleo aggiungeva circa 0,2 s nella 5.3.6 (p90 0,65 s); dalla swarmer 5.4 aggiunge circa 0,05 s
  (p90 0,51-0,55 s misurato da un non autore, carico 1,0-2,8, stessi 20 000 file); il resto è nav.py stesso, da ridurre in propolis 1.1.
- **ECC 1.0.1**: il suo registro nomina `ecc find` come ripiego E09 quando `propolis find` fallisce, ma ECC 1.0.1 non
  ha `ecc find`: non c'è ripiego, e i codici di uscita di propolis restano quelli sopra.
- **File negati per nome**: l'elenco dei negati confronta i nomi; una copia di un file negato con un altro nome, o un
  collegamento fisico di un file negato che sta fuori dal progetto o dentro `.git`, non è riconosciuto ed è indicizzato
  come ogni file. Il progetto è l'albero di lavoro più esterno: quello che git stesso trova per `--root` (con `GIT_DIR`,
  `GIT_WORK_TREE` e `core.worktree`), allargato oltre ogni repository che lo contiene, quindi un repository annidato o un
  sottomodulo conta il suo superprogetto (`GIT_CEILING_DIRECTORIES` ferma la salita come in git); senza git, `--root`
  stessa. Un albero più esterno molto ampio (una cartella home tenuta in git) è percorso tutto: non si serve nulla in
  più, ma il costo non ha limite. Un file del corpus con collegamenti fisici non tutti nel corpus fa scorrere a un
  comando i nomi del progetto (cartelle ignorate comprese) finché i suoi altri nomi non sono trovati; i file i cui altri
  nomi stanno tutti fuori sono cercati in un solo percorso per comando (l'elenco del corpus), e ogni lettura successiva di
  uno di questi file nello stesso comando ricontrolla prima ogni cartella elencata da quel percorso (un lstat per
  cartella), e percorre di nuovo se una è cambiata: con 300 tali file e 20 000 file ignorati, un `find` ha impiegato
  0,15 s contro 0,075 s senza collegamenti (una macchina Linux; 1,98× su Python 3.10, 1,72× su 3.14).
- **Collegamenti fisici, nucleo e mount**: un collegamento o una rinomina di un nome del file si vede dal tempo di
  modifica dello stato (ctime) del file, il che presuppone un ctime a grana fine (multigrain): Linux 6.13 o successivo su
  ext4, xfs, btrfs o tmpfs (provato su Linux 7.0, ext4). Su un kernel con ctime a grana grossa, una rinomina nello
  stesso tick dell'orologio della scansione del corpus può sfuggire per quel comando. Una cartella spostata nel progetto
  si vede dal tempo di modifica dello stato della cartella in cui arriva, o dal numero di collegamenti della cartella `x/`
  dell'archivio stesso, che btrfs non tiene (lì non si vede). I bind mount (un file sotto due
  percorsi del progetto) non sono verificati. Un collegamento o una rinomina fatti tra la verifica e la lettura, o
  durante il percorso dei nomi, non sono coperti (una corsa).
- **Scritture durante un comando**: la verifica qui sopra percorre di nuovo ogni volta che una cartella elencata è
  cambiata, quindi se un altro processo scrive nel progetto mentre gira un comando, ogni lettura successiva di un file
  collegato fuori percorre di nuovo i nomi del progetto: con 300 tali file e 20 000 file ignorati, un `find` ha impiegato
  3,4 s contro 0,14 s (una macchina Linux).
- **Espansione dei codec (`expand`)**: il decodificatore di un codec gira in un interprete figlio con limiti fissi (tempo
  di CPU, 1 GiB di spazio di indirizzi, uscita limitata); un decodificatore che li supera è rifiutato con uscita 4. Se i
  limiti che il comando eredita sono già più bassi di questi, ogni espansione è rifiutata (sicuro, ma non si serve
  nulla). Il controllo di ammissione dei codec rifiuta le fughe note e la ridefinizione delle funzioni predefinite; non è
  una sandbox: installate solo codec di cui vi fidate.
<!-- /limits -->
