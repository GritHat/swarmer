# FORMATI_PROPOLIS

I formati sono SF/2 di propolis-design (SHARED_FORMATS_2 della sua f4: SHARED_FORMATS + NOTE_1 +
le decisioni SF2-2..SF2-10); questa pagina li nomina.

<!-- addr -->
`repo:<pct(percorso)>@<sha12>` · `repo:<pct(percorso)>#L<a>-<b>@<sha12>` · `sym:<pct(percorso)>#<pct(nome)>[~k]@<sha12>`;
sha12 = sha256(byte del file)[:12]; le righe sono segmenti LF, un file vuoto ne ha 0; pct è pct/2 (SF2-3: un carattere
non ASCII resta tale se la sua categoria Unicode 3.2.0 non è C* né Z* e non è U+00AD), canonico e sicuro per la shell; la vecchia forma di riga con il blob di git è rifiutata con uscita 2 LEGACY-ADDR.
<!-- /addr -->

<!-- state -->
`<stato>/propoli/` (in inglese `propolis/`) ignora se stessa (`.gitignore` = `*`): `index/files.tsv`,
`index/x/<chiave>.json` (chiave = sha256 di `pnav-x4` TAB classe TAB sha256 del contenuto, SF2-2; la voce contiene la propria chiave nel campo `key`, e una voce
il cui `key` differisce dal nome del suo file è trattata come mancante ed estratta di nuovo),
`index/postings.tsv` (pnav-p4, disposable), `index/JOIN_STAMP`, `index/.lock`; `log/reads.jsonl`; `trace/TRACE.tsv` + `trace/SOURCES.tsv`; il registro dei codec
è distribuito come `engine/registry/codecs.tsv`. `extensions --remove propolis` lascia la cartella; `propolis purge`
la cancella.
Una cartella è un deposito di propolis solo se contiene sia `.gitignore` = `*` sia `index/files.tsv` con la sua
intestazione; il corpus scarta queste cartelle. Un percorso negato (DENY_FLOOR + `nav.deny`) è elencato solo per nome e
dimensione: il suo campo sha256 in files.tsv è `sha256("DENIED\0" + percorso + "\0" + dimensione)`, non un hash
del contenuto, e i suoi byte non sono mai aperti (né da `show`, `map`, `find`, `check`, `audit` o `why`, né da una
chiamata git: `why` tiene i percorsi negati, attuali o storici, fuori dal riconoscimento dei rinomi di git). Un percorso
che è un collegamento fisico (hard link) di un file negato (stesso dispositivo e inode, più di un collegamento, visto con
lstat) è negato anch'esso; lo è anche un collegamento fisico i cui altri nomi non si sono potuti trovare tutti
perché una cartella o un nome sotto l'albero di lavoro più esterno (quello di git per `--root`, allargato oltre ogni
repository che lo contiene: un repository annidato o un sottomodulo conta il suo superprogetto; senza git, `--root`) non
si poteva elencare o leggere con lstat (rifiutato invece che servito); i nomi di un file si cercano di nuovo quando
cambiano il suo numero di collegamenti o il suo tempo di modifica dello stato, e
una volta per comando (un solo percorso per tutti questi file) quando uno dei suoi nomi non è stato trovato sotto
quell'albero, con ogni cartella di quel percorso ricontrollata (lstat) prima di ogni lettura successiva e percorsa di
nuovo se è cambiata, quindi anche un collegamento o una rinomina del file, o una cartella spostata nell'albero, fatti
durante un comando sono rifiutati; e un file indicato con `--files`, `--policy` o `--realized` il cui nome è negato, o che è un
tale collegamento, è rifiutato con uscita 3 prima di essere aperto. Il codec attuale è us3: la riga 2 è `sha256 <originale>`, verificata a
ogni expand; us1 e us2 restano registrati e congelati.
Offerti alle altre estensioni (`provides`, nomi canonici; nell'installazione italiana la cartella è `propoli/`):
`propolis/index/files.tsv`, `propolis/index/x`, `propolis/index/postings.tsv`, `propolis/log/reads.jsonl`, `propolis/trace/TRACE.tsv`.
<!-- /state -->
