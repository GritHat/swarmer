# Le convocazioni dello sciame: otto strategie

**Stato.** Versione 6.0: sigle inglesi per ogni ruolo e nucleo, e le regole 4 dei cancelli (§«Che cosa cambia»). La versione 5.4 (swarmer) aggiunge le voci di costo di cost-policy-design come requisiti, non come risparmi dimostrati: la corsia rapida, l'istantanea dei criteri, le righe di costo di un giro di replica e la revisione dopo le sue controprove (§«La corsia rapida, l'istantanea dei criteri e le righe di costo»). Versione 5.3: le regole 3 dei cancelli, che leggono l'ordine di f4 dai sigilli, e i giri di un
ramo e della chiusura (§«Le regole dei cancelli», §«I rami, gli spazi di lavoro e la chiusura»); le sentinelle di f2,
f3 e f4 con la consegna scritta dal motore (§«La sentinella»), un registro solo delle K# di una convocazione, e un
canarino per braccio di una gara. Versione 5.2: le
regole 2 dei cancelli, con ogni cancello approvato prima ancora valido. Versione 5.0 del 16 novembre 2026: le strategie e le regole sono quelle della 4.0, con
i nomi inglesi accanto agli italiani (§«Che cosa cambia»). La 4.0 aggiunse alle quattro strategie della 3.1 (singolo, classica, completa, auto)
aggiunge:
- la **giuria**, che decide una proposta con un voto;
- la **plenaria**, per i passaggi di fase e le scelte d'impatto enormemente importante;
- il **ventaglio**, che divide un lavoro in fette parallele o mette più agenti in gara sulla stessa consegna;
- l'**esperto nuovo**, che convoca una competenza che lo sciame non ha ancora e la fa crescere quando serve davvero.

I ruoli sono **professionisti** (le competenze generali) e **sottoprofessionisti** (le loro specializzazioni), in un
database unico, `db/professionals.json`. La sua forma pubblica è inglese: ogni voce ha i testi inglesi completi, le
altre lingue sono facoltative. Una voce senza la lingua dell'installazione si genera dal testo inglese ed è segnata
`translation-pending: <lingua>`; il coordinatore la traduce la prima volta che la convoca
(`bash sciame/sciame.sh traduci <sigla> <file.json>`), e la traduzione resta nella sovrapposizione locale
della cartella dello sciame, `locale/traduzioni/<lingua>/<sigla>.json`, mai distribuita né pubblicata, che sopravvive agli aggiornamenti.
Se più avanti il database pubblico porta la sua traduzione, vale quella pubblica, salvo che la locale sia stata
modificata a mano.

| strategia | che cosa fa | quando | quanti agenti | costo |
|---|---|---|---|---|
| **singolo** | un solo specialista, il più adatto | domanda chiara di un campo, compito piccolo, ruolo nominato | 1 | basso |
| **ventaglio** | N agenti in parallelo: fette di un lavoro, oppure una gara con la regola di scelta dichiarata prima | copertura larga, lavori divisibili, più tentativi indipendenti | 2–16 | basso o medio |
| **classica** | la pipeline a grafo: contratto, due corsie cieche, triage, torneo, squadre per ipotesi, prove, verdetti | decisione, progetto, difetto, prova, alternative, rischio | 6–15 | medio |
| **giuria** | una proposta, una giuria che vota: consenso approva, maggioranza rivede, minoranza respinge | decidere fra opzioni già istruite, il testo di un atto, una regola | 7–11 | medio |
| **completa** | tutto lo sciame insieme in una tornata cieca, senza voto; il consolidamento entra nella classica | domanda strategica o aperta, molti campi, «tutti i punti di vista» | tutti i professionisti più la classica | alto |
| **plenaria** | completa, convocazione usuale, passata critica, due arbitri, voto finale con consenso | passaggi di fase, scelte enormemente importanti, irreversibili | 60–80 e oltre | molto alto |
| **esperto** | un esperto che non esiste ancora, con una scheda provvisoria; la richiesta si registra | manca una competenza | 1 più la scheda | basso |
| **auto** | sceglie il coordinatore fra le altre, e i ruoli | sempre, quando non si sa | secondo la scelta | secondo la scelta |

I blocchi fra i segni `<!-- strategia:… -->` sono il testo che il generatore copia nelle skill di convocazione e nel
catalogo: vanno tenuti completi e brevi. Il resto del documento li spiega e li motiva.

<!-- brief -->
## La consegna, in ogni strategia

Ogni agente parte da zero: la consegna basta da sola. Contiene sempre:
- **il ruolo** e la fase;
- **lo scopo**, in una frase, e il **criterio di fatto**: il controllo che dice se il lavoro è finito e buono, scritto
  prima;
- **gli ingressi**: il testo della richiesta per intero e i percorsi assoluti dei file da leggere;
- **lo spazio di scrittura**: la sola cartella in cui l'agente scrive, diversa per ogni agente che scrive;
- **lo spazio vietato**: che cosa non tocca, non legge o non esegue;
- **la verifica**: il comando o il controllo che l'agente esegue prima di consegnare, se ha gli strumenti;
- **la forma della risposta**, con in testa una delle tre parole d'esito:
  - **FATTO**: il criterio di fatto è soddisfatto, con le prove;
  - **PROBLEMI**: il lavoro c'è, ma con difetti elencati, uno per riga, ciascuno con la prova;
  - **BLOCCATO**: non si può andare avanti, con la causa e che cosa servirebbe;
- **i limiti**: tempo, lunghezza, risorse.

Il rapporto di un agente è un'evidenza, non una prova: il coordinatore riesegue i controlli promessi sul risultato
integrato prima di dichiararlo. Un agente che si ferma o non risponde si dichiara: il lavoro prosegue senza di lui e
la sua parte resta scoperta, scritta come tale. Non si dice mai che un agente, una revisione o una prova ha lavorato
se l'ambiente non lo ha riportato.
<!-- /brief -->

<!-- strategy:single -->
## Singolo, in breve

Quando: la richiesta è di un solo campo ed è chiara (una spiegazione, una revisione, una traduzione, un calcolo, un
compito piccolo), oppure l'utente nomina il ruolo.
1. Scegli il ruolo più adatto, dal suo «in breve» e dalle sue parole chiave. Se l'utente ne nomina uno, è quello.
2. Scrivi una consegna completa, perché lo specialista non vede niente altro:
   - la domanda;
   - gli ingressi, compreso il testo della richiesta per intero;
   - il risultato atteso e la sua forma;
   - i limiti e i divieti.
3. Lo specialista lavora e si rilegge con le sue «domande che si pone sempre».
4. Tu controlli il risultato contro la domanda. Se manca qualcosa o c'è un errore evidente, fai una sola ripresa,
   con la richiesta precisa.
5. Rispondi con il risultato, con la parola d'esito (FATTO, PROBLEMI, BLOCCATO) e ciò che non è verificato.
<!-- /strategy:single -->

<!-- strategy:fan-out -->
## Ventaglio, in breve (N agenti in parallelo)

Quando: il lavoro si divide in parti indipendenti (file, moduli, capitoli, casi, fonti), oppure servono più tentativi
indipendenti dello stesso compito per sceglierne uno.
1. **La forma**, scritta prima di lanciare:
   - **fette:** ogni agente ha una parte diversa; la copertura richiede un esito per ogni fetta;
   - **gara:** tutti hanno la stessa consegna; la **regola di scelta** è dichiarata prima: il primo che soddisfa il
     criterio di fatto, la classifica di tutti con il criterio scritto, oppure il migliore di N;
   - **mista:** fette, e su qualcuna una gara.
2. **N** è il numero totale di agenti, non quanti girano insieme: al più cinque alla volta. Il ruolo di ogni agente
   viene dal profilo, o è quello nominato; in una gara fra ruoli o modelli diversi, ogni braccio è dichiarato prima.
3. **Le consegne** seguono «La consegna, in ogni strategia», con la fetta o il braccio della gara. Ogni agente che
   scrive ha la sua cartella, `.sciame/<convocazione>/agente-<n>/`, oppure un ramo o una copia di lavoro sua. In una
   gara (e in un ventaglio misto) la consegna di ogni braccio comincia con un canarino suo, che conosce solo la mappa
   delle corsie: il G1 rifiuta una consegna che non comincia con il suo canarino o contiene quello di un altro braccio,
   e vuole la fotografia delle letture (`fotografa C`) presa appena i bracci hanno consegnato, prima di leggerli.
4. **La raccolta.** Leggi solo gli esiti finali:
   - nelle fette, ogni fetta deve avere un esito; quelle senza esito sono scoperte e lo dici;
   - nella gara applichi la regola dichiarata, mai un'altra scelta dopo.
5. **La risposta** è una tabella, una riga per fetta o per braccio (esito, prova, file); poi i problemi, uno per riga
   con la prova; poi le parti scoperte; poi, nella gara, la regola applicata. Niente copia dei rapporti grezzi.
6. **La verifica finale** la fai tu sul risultato integrato: un'evidenza degli agenti non è una prova.
<!-- /strategy:fan-out -->

<!-- strategy:classic -->
## Classica, in breve (la pipeline a grafo, ampliata)

Quando: c'è da decidere, progettare, correggere, dimostrare o misurare; ci sono alternative; un errore costa; c'è un
rischio da controllare. I ruoli di ogni fase vengono dal profilo del compito (tabella «Profili»).

**f0, il contratto (tuo).** Contiene:
- la domanda, una sola;
- il criterio che decide se la risposta è buona: una misura o un controllo, mai un meccanismo;
- gli ingressi;
- i principi e i vincoli del progetto, e le esclusioni;
- la quota di agenti e di tempo, divisa in tre terzi;
- il profilo.

Se la richiesta è ambigua, l'analista dei requisiti la chiarisce. Se il criterio è una misura, il metrologo controlla
che misuri ciò che dice.

**f1, due corsie cieche, in parallelo.** Ciascun ruolo riceve solo la sua consegna e il contratto.
- La corsia A, conservativa, ha uno o due specialisti del profilo: diagnosi, vincoli, due proposte con i
  controesempi possibili.
- La corsia B, divergente, ha il creativo (al più quattro idee tradotte) e il rovesciatore (al più due rovesciamenti).
- Ogni idea porta l'enunciato, il guadagno atteso, i vincoli, chi la può provare e il falsificatore più economico:
  al più cinque minuti, con l'esito atteso scritto prima.
- Le corsie non si leggono fra loro, e tu non leggi niente finché non hanno consegnato tutte.

**f2, traduzione, firme, triage, torneo, selezione.**
1. Un ruolo senza idee in gara (il traduttore del profilo) scrive una scheda per idea:
   - l'oggetto;
   - l'enunciato preciso;
   - il tipo;
   - i rischi;
   - l'ipotesi critica e il controesempio candidato;
   - come la si verifica.

   Niente fusioni: due idee sono la stessa solo se enunciato e tipo coincidono.
2. Ogni autore firma le schede delle sue idee: «fedele» oppure «si perde: …», e chi «si perde» ha la sua versione
   come scheda a parte.
3. L'arbitro fa il triage: assegna gli H# con una classe fra TESTARE, RIFORMULARE, APERTA e SMENTITA (solo con una
   prova), e mette in ordine le prime tre.
4. L'avversario esegue il falsificatore di ogni H# TESTARE o APERTA (senza strumenti, lo svolge a ragionamento).
   Una smentita vale per l'idea solo se la decide un controllo che non condivide il prototipo.
5. L'arbitro propone al più tre H# più una radicale, e tu decidi.

**f3, una squadra per H# scelta.** Ogni ramo è indipendente dagli altri.
- Il responsabile scrive la soluzione: passi, invarianti, costo, «dipende da», «invalidata se cambia».
- Un altro ruolo scrive la prova o la verifica.
- Il metrologo scrive il piano delle misure, con le soglie, prima delle prove.
- L'avversario prepara l'attacco.
- Se serve, si stima il costo (analista economico, sistemista delle prestazioni).

**f4, le prove, dalla più economica.** Le classi di prova:
1. a mano, o esaustiva su un caso piccolo (al più cinque minuti);
2. con un oracolo indipendente;
3. una prova realistica;
4. una prova su scala;
5. una prova a pagamento o irreversibile, solo con il sì dell'utente.

La classe k parte solo dopo l'esito della k−1. L'ordine dei compiti:
- prima le controprove dell'avversario;
- poi il debugger sulle anomalie e, se le controprove reggono, le misure;
- poi lo statistico sui numeri.

Un fallimento ferma il ramo e ne conserva il controesempio.

**Le previsioni di f4** vanno nel `PREVISIONI.md` della cartella del ruolo, sigillate (`sigilla C FILE`) prima della
prova che decidono. Sono di due tipi, e con le regole 3 il G4 ordina ciascuna con le ore dei sigilli di
`SIGILLI.jsonl`, mai con l'mtime di un file, che una copia o un touch spostano:
- **prima delle controprove:** quelle della cartella dell'avversario (`01-`), sigillate prima che `CONTROPROVE.md` sia
  sigillato la prima volta;
- **dopo le controprove:** quelle di ogni ruolo che lavora dopo di esse (la revisione del responsabile, il debugger, le
  misure, V2, l'arbitro), ciascuna sigillata prima che l'uscita di quel ruolo (`REVISIONE.md`, `DIFETTI.md`,
  `MISURE.md`, `ASSUNZIONI_NASCOSTE.md`, `VERDETTO.md`) sia sigillata la prima volta.

Ogni blocco aggiunto dopo a un `PREVISIONI.md` ha il suo sigillo prima di quell'uscita, e gli esiti vanno nell'uscita,
non in `PREVISIONI.md`. Anche le uscite rispetto a cui si ordinano le previsioni e la revisione sono sigillate, e due
sigilli nello stesso secondo non mostrano un ordine. Con le regole 1 e 2 il G4 vuole ogni `PREVISIONI.md` nata in f4
sigillata prima delle controprove, quindi le consegne dei ruoli che lavorano dopo di esse chiedono le loro previsioni
in cima alla loro uscita, con l'ora.

**f5, verdetti e chiusura.**
- Per ogni H#, il dossier con lo stato per proprietà: correttezza, completezza, efficacia, costo.
- Ogni risultato fondante passa quattro verifiche:
  1. la rilettura;
  2. l'audit delle ipotesi nascoste, da un ruolo non coinvolto;
  3. i controesempi;
  4. il consolidamento dell'arbitro.
- L'arbitro chiude solo se ci sono queste tre condizioni:
  - almeno una H# provata (Correttezza dimostrata o verificata nel suo verdetto);
  - nessuna contraddizione aperta su una conclusione adottata;
  - ogni previsione risolta, o dichiarata non risolta con la prova che la deciderebbe.

**f6, l'integrazione (tua).** Integri solo ciò che la richiesta permette, e porti all'utente al più tre decisioni ad
alta leva.

**Sempre.**
- Un'anomalia va al debugger prima di essere usata.
- Una contraddizione K# va ai due ruoli che la sostengono e all'avversario, con una domanda binaria e al più due
  passaggi. Il suo numero viene dal registro della convocazione: `contraddizione C FILE… --domanda TESTO` assegna la
  K# successiva, così due rami non danno mai un numero solo a due contraddizioni.
- Al più cinque agenti alla volta.
- Speso il primo terzo della quota, passi al verdetto con ciò che c'è.
<!-- /strategy:classic -->

<!-- strategy:full -->
## Completa, in breve (tutto lo sciame, poi la classica)

Quando: la domanda è strategica o aperta, tocca molti campi, chiede tutti i punti di vista, oppure una classica non è
bastata.
1. **f0, il contratto**, come nella classica.
2. **f1 larga, la tornata globale.**
   - Ci sono tutti i ruoli dello sciame, salvo l'arbitro, a ondate di al più cinque.
   - Ognuno è cieco agli altri e ha la stessa consegna: il contratto, e un contributo dal proprio punto di vista di al
     più mezza pagina. Sono da una a tre osservazioni o proposte, ciascuna con la prova o il falsificatore.
   - Un ruolo che non ha niente da dire scrive «non pertinente: …» in una riga, e va bene.
3. **f1c, il consolidamento dell'arbitro.** Prima per nucleo, poi d'insieme:
   - i fatti F#, con lo stato;
   - le contraddizioni K#;
   - le idee candidate, con la loro origine;
   - le domande aperte.

   Non si vota.
4. **L'innesto nella classica.** Le idee candidate entrano in f2 come schede d'ingresso, e da lì si prosegue come
   nella classica: traduzione, firme, triage, torneo, selezione, f3, f4, f5, f6. La corsia A e la corsia B non si
   rifanno: la tornata globale le contiene.
<!-- /strategy:full -->

<!-- strategy:auto -->
## Auto, in breve (la scelta del coordinatore)

Scegli prima di lanciare agenti, e scrivi la scelta in una riga in testa alla risposta, per esempio: «Sciame: auto,
scelta classica, profilo codice (c'è da scegliere fra due correzioni).»
- **singolo:** la richiesta è chiara, di un solo campo, e un errore si vede e costa poco; oppure chiede una
  spiegazione, una traduzione, una revisione, un riassunto, un calcolo.
- **classica:** c'è da decidere, progettare, correggere, dimostrare o misurare; ci sono alternative; un errore costa;
  c'è un rischio da controllare.
- **completa:** la domanda è strategica o aperta, tocca almeno tre nuclei, chiede tutti i punti di vista, oppure una
  classica precedente non è bastata.
- **ventaglio:** il lavoro si divide in parti indipendenti, oppure servono più tentativi dello stesso compito.
- **giuria:** c'è una proposta già istruita, con opzioni chiare, da decidere; l'esito è una raccomandazione, salvo una
  delega scritta dell'utente.
- **giuria leggera:** la decisione è piccola e poco influente, oppure un errore si scopre con una prova veloce: tre
  giurati, la prova prima del voto, un giro solo, poi la giuria ordinaria se serve.
- **plenaria:** solo per un passaggio da una fase maggiore all'altra o per una scelta d'impatto enormemente
  importante (cambia un obiettivo, apre o chiude una linea, è irreversibile, impegna risorse oltre i limiti dati); la
  propone il coordinatore, la conferma l'utente.
- **esperto:** la richiesta chiede una competenza che nessun ruolo ha (lo dice la ricerca nelle parole chiave e negli
  «in breve»).

In dubbio fra due strategie, scegli la più economica che soddisfa il criterio di successo. Mai la completa per una
richiesta di poche righe con una risposta verificabile.

I ruoli sono quelli del profilo, più quelli le cui parole chiave compaiono nella richiesta. Un sottoprofessionista
si convoca al posto del suo professionista quando la richiesta cade nella sua specializzazione; altrimenti si
convoca il professionista.
<!-- /strategy:auto -->

<!-- strategy:jury -->
## Giuria, in breve (una proposta, un voto)

Quando: c'è da decidere una proposta già istruita: una scelta fra opzioni, il testo di un atto, una regola. Le
regole complete sono in `GIURIA.md`; qui c'è ciò che serve per convocarla.
1. **L'autorità.** Di norma l'esito è una **raccomandazione** all'utente. Diventa **vincolante** solo se l'utente ha
   delegato per iscritto, voce per voce. Le azioni a pagamento, irreversibili o verso l'esterno restano sempre
   all'utente.
2. **La giuria**, scritta in `giuria.json` prima di aprire la proposta, sigillata (`SIGILLO giuria.json <sha>` in `SIGILLI.md`, protocollo G2 di `GIURIA.md` §10) e da lì in poi immutata:
   - da 5 a 9 giurati, in numero dispari, almeno metà istanze nuove sull'oggetto;
   - sempre il garante dell'obiettivo e un avversario; il debugger se la decisione tocca codice, lo statistico se
     tocca numeri; in una giuria vincolante anche il logico e il debugger;
   - un relatore che scrive la proposta e non vota; un arbitro come cancelliere, che conta e non vota.
3. **La proposta**, sigillata, ha per ogni decisione `Dk` le righe `OPZIONI`, `OPZIONE`, `DISPOSITIVO` ed
   eventualmente `DIPENDE`, il testo dell'atto, la **clausola dell'obiettivo** (bersaglio, catena, controfattuale,
   costo, ciascuno con una prova) e la riga `PLENARIA no|sì` con il motivo.
4. **I voti**, ciechi e sigillati: per ogni `Dk` le righe `VOTO`, `REVISIONE` (per un no) o `CONDIZIONE` (per un sì),
   `CLASSE ordinaria|plenaria`, e facoltativa `PREFERISCO`. Ogni giurato riporta i propri sigilli nella risposta
   finale, e il cancelliere li scrive in `SIGILLI.md`.
5. **Il conto** lo fa `python3 -I -B sciame/giuria.py conta <cartella> <giro>`:
   - consenso totale: APPROVATA, o RACCOMANDATA se l'autorità è una raccomandazione;
   - maggioranza: REVISIONE, cioè un giro con una revisione piccola che non tocca le CONDIZIONE dei sì;
   - minoranza o consenso sul no: RESPINTA.
6. **Al più tre giri di revisione.** Una revisione che fa perdere un sì si scarta; una che porta i sì in minoranza
   respinge; dopo il terzo giro la decisione è NON_CONVERGENTE e torna all'utente.
7. **La risposta**: le decisioni con l'esito, i voti, le revisioni, i limiti dichiarati della procedura.
<!-- /strategy:jury -->

<!-- strategy:light-jury -->
## Giuria leggera, in breve (decisioni piccole, prova prima del voto)

Quando: una decisione piccola e poco influente (reversibile, locale, senza voci riservate), oppure una scelta in cui un
errore si scopre con una prova veloce, al più cinque minuti. Si preferisce provare prima e coordinare poco.
1. **La giuria**, in `giuria.json` con `"forma": "leggera"`: tre giurati, cioè il ruolo più competente per la funzione,
   un critico (avversario, rovesciatore o debugger) e il garante dell'obiettivo; più il relatore e il cancelliere.
2. **La prova prima del voto.** Per ogni `Dk` la proposta porta, oltre a `OPZIONI`, `OPZIONE`, `DISPOSITIVO` e alla
   clausola dell'obiettivo in breve:
   - `PROVA Dk <comando o controllo>`, con l'atteso scritto prima;
   - `ESITO-PROVA Dk passa|fallisce`, dopo averla eseguita e prima del voto.
3. **I voti** come nella giuria, con `CLASSE Dk leggera|ordinaria|plenaria`.
4. **Gli esiti** (`giuria.py conta`):
   - consenso e prova che passa: APPROVATA, o RACCOMANDATA;
   - prova che fallisce: RESPINTA, anche con il consenso;
   - maggioranza: un solo giro di revisione, poi **DA_GIURIA**, cioè la giuria ordinaria;
   - un giurato che scrive `CLASSE ordinaria` la manda subito alla giuria ordinaria (DA_GIURIA); `plenaria`, alla
     plenaria.
5. **Il costo** è di cinque agenti. Non vale per le voci riservate in forma vincolante, né per una plenaria.
<!-- /strategy:light-jury -->

<!-- strategy:plenary -->
## Plenaria, in breve (per le scelte più gravi)

Quando: solo per il passaggio da una fase maggiore all'altra di un progetto, o per una scelta d'impatto enormemente
importante. La propone il coordinatore con il motivo, e la conferma l'utente. Costa da 60 a 80 agenti e oltre:
dichiaralo prima.
1. **Livello 1, la completa:** tutti i professionisti, a ondate, ciechi, con un parere breve e le richieste di
   esperti; chi non c'entra scrive «non pertinente».
2. **Livello 2, la convocazione usuale** per l'oggetto: la classica, o la giuria se la domanda è una proposta già
   istruita. Se non converge, la plenaria si ferma e torna all'utente con le cause.
3. **Livello 3, la passata critica:** avversario, rovesciatore, debugger, creativo, garante e gli esperti dei sistemi
   toccati, sull'esito del livello 2.
4. **Livello 4, due arbitri** indipendenti scrivono ciascuno una convergenza; dove discordano su un fatto, una prova
   li separa, altrimenti la discordanza diventa un rischio dichiarato o due opzioni.
5. **Livello 5, il voto finale** con le regole della giuria e il consenso fra i votanti: votano istanze nuove dei
   professionisti che al livello 1 non hanno scritto «non pertinente»; un sottoprofessionista vota solo su delega del
   suo professionista, e mai insieme a lui.
<!-- /strategy:plenary -->

<!-- strategy:expert -->
## Esperto nuovo, in breve (una competenza che lo sciame non ha)

Quando: la richiesta chiede una competenza che nessun professionista né sottoprofessionista copre.
1. **Cerca prima**: `bash sciame/sciame.sh ruoli "<la richiesta>"` e gli «in breve». Se un ruolo la copre, usa
   quello.
2. **La scheda provvisoria**, scritta prima di leggere la domanda nel dettaglio, nel formato delle schede: nome,
   in breve, genitore (il professionista più vicino, se è una specializzazione), parole chiave, missione,
   competenze, domande, limiti. Si sigilla.
3. **Lancia** un agente generico con il preambolo e la scheda; il suo contributo è marcato [provvisorio].
4. **Registra la richiesta** in `sciame/RICHIESTE_ESPERTI.md`, con il motivo: quali ruoli hai guardato e perché non
   bastano. Lo stesso fanno gli agenti che, in una convocazione, chiedono un esperto che non c'è.
5. **La soglia.** `bash sciame/sciame.sh richieste` dice quali competenze sono arrivate alla soglia: tre ruoli nella
   stessa convocazione (cinque in una plenaria), oppure tre richieste in due convocazioni da due ruoli.
6. **L'approvazione.** Alla soglia proponi all'utente la creazione, con la scheda definitiva in inglese (obbligatorio per il database pubblico) e, se vuoi, nella lingua
   dell'installazione.
   Approvata, `bash sciame/sciame.sh approva <file della scheda>` la aggiunge al database, rigenera agenti, skill e
   `sciame.sh`, e prepara la proposta per il repository pubblico.
<!-- /strategy:expert -->

<!-- profiles -->
## Profili per tipo di compito

| profilo | nome | per | f1, corsia A | f1, corsia B | f2, traduce | f3, per H# | f4, per H# |
|---|---|---|---|---|---|---|---|
| `code` | codice | scrivere o cambiare codice | architect, developer | creative, inverter | logician | developer (soluzione), tester (verifica), adversary | adversary, debugger, tester |
| `defect` | difetto | bug, errori, anomalie | debugger, developer | inverter | logician | debugger (causa), tester (test che fallisce prima), adversary | adversary, debugger, performance se è lentezza |
| `architecture` | architettura | progetto di un sistema, scelte tecniche | architect, requirements | creative, inverter | logician | architect (soluzione), security-analyst, optimization, adversary | adversary, performance, economic-analyst |
| `test` | prova | matematica, logica, correttezza | formalist, mathematical-analyst | inverter | logician | formalist (prova), logician (rilettura), adversary | adversary |
| `data` | dati | analisi, statistica, misure, esperimenti | statistician, metrologist | creative, inverter | logician | data-engineer (soluzione), metrologist (piano), statistician, adversary | adversary, debugger, statistician |
| `ai` | ia | modelli, prompt, agenti, addestramento | llm, ml | creative, inverter | logician | llm o ml (soluzione), metrologist, security-analyst, adversary | adversary, statistician, debugger |
| `research` | ricerca | stato dell'arte, confronti | researcher, domain-expert | creative, machine-intelligence | logician | researcher (sintesi), sources, adversary | sources, adversary |
| `writing` | scrittura | testi, documenti, lettere | editor, domain-expert | creative, inverter | requirements | editor (testo), critical-reader, sources, adversary | critical-reader, sources |
| `study` | studio | spiegare, imparare, ripassare | teacher, domain-expert | creative, information-designer | editor | teacher (spiegazione), information-designer, critical-reader | critical-reader, adversary |
| `decision` | decisione | scegliere fra opzioni, acquisti, investimenti | requirements, economic-analyst | inverter, creative | logician | economic-analyst (confronto), regulatory, planner, adversary | adversary, statistician |
| `plan` | piano | progetti, organizzazione, calendari | planner, requirements | inverter | logician | planner (piano), economic-analyst, adversary | adversary |
| `security` | sicurezza | rischi, privacy, permessi | security-analyst, infrastructure | inverter, creative | logician | security-analyst (contromisure), regulatory, adversary | adversary, debugger |
| `device` | dispositivo | hardware, firmware, tablet, protocolli | embedded, infrastructure | creative, inverter | logician | embedded (procedura), security-analyst, metrologist, adversary | adversary, debugger, metrologist |
| `interface` | interfaccia | UX, pannelli, flussi, testi d'interfaccia | interaction, requirements | creative, inverter | logician | interaction (proposta), critical-reader, editor, adversary | critical-reader, adversary |
| `perception` | percezione | rilevare, segmentare e riconoscere da immagini e nuvole di punti | vision, point-clouds | creative, inverter | logician | vision (soluzione), perception-validation, metrologist, adversary | adversary, debugger, perception-validation, statistician |
| `motion` | movimento | scene che cambiano con il movimento: oggetti mobili, cambiamenti, eventi | dynamic-scenes, slam | creative, inverter | logician | dynamic-scenes (soluzione), perception-validation, object-tracking, metrologist, adversary | adversary, debugger, perception-validation, statistician |
| `estimation` | stima | stimatori dello stato, filtri di Kalman, fusione delle misure | kalman, sensor-fusion | inverter, creative | logician | kalman (soluzione), mathematical-analyst, metrologist, adversary | adversary, debugger, statistician |
| `tracking` | tracciamento | seguire più oggetti nel tempo: associazione, identità, previsione | object-tracking, kalman | creative, inverter | logician | object-tracking (soluzione), perception-validation, metrologist, adversary | adversary, debugger, statistician |
| `localization` | localizzazione | moto proprio, odometria, SLAM, mappe | slam, kalman | creative, inverter | logician | slam (soluzione), sensor-fusion, metrologist, adversary | adversary, debugger, statistician |
| `sensors` | sensori | scelta, montaggio, sincronizzazione e calibrazione di LiDAR, camere, radar, unità inerziali | lidar, perception-sensors | inverter, creative | logician | lidar (soluzione), sensor-fusion, metrologist, adversary | adversary, debugger, metrologist |
| `latency` | latenza | percezione in tempo reale: latenza, sincronizzazione dei flussi, calcolo a bordo | real-time, performance | creative, inverter | logician | real-time (soluzione), optimization, metrologist, adversary | adversary, debugger, performance |
| `general` | generale | tutto il resto | logician, machine-intelligence | creative, inverter | formalist | secondo il caso, metrologist, logician (prova), adversary | adversary, debugger, statistician |

Valgono in tutti i profili:
- in f2, le firme degli autori, il triage e la selezione dell'arbitro, il torneo dell'avversario;
- in f4, il debugger su ogni anomalia di qualunque fase;
- in f5, l'arbitro per la chiusura.

Il traduttore non deve avere idee in gara: se è già in corsia A, traduce il formalista, o il logico se il formalista è
in gara. Si aggiunge ogni ruolo le cui parole chiave compaiono nella richiesta, entro la quota. L'esperto di dominio
ha nella consegna il campo in cui parla.

Nei profili della percezione (`percezione`, `movimento`, `stima`, `tracciamento`, `localizzazione`, `sensori`,
`latenza`) il responsabile di f3 è il primo ruolo indicato. Se il compito è di un altro campo (una nuvola di punti nel
profilo `percezione`, una camera nel profilo `sensori`), lo cambi con `seleziona --responsabile`.
<!-- /profiles -->

---

## Perché otto strategie

Le prime versioni dello sciame conoscevano due modi.
- **Le tornate di v1**: tutti i ruoli sulla stessa domanda, e un arbitro che legge tutto. Erano costose: un solo punto
  aperto faceva rifare la tornata a tutti.
- **La convocazione a grafo di v2**: poche ipotesi separate, fermate presto quando cadono, con cancelli controllabili.

Le due servono a cose diverse, e nella maggior parte delle richieste quotidiane non serve nessuna delle due: basta lo
specialista giusto.
- **Singolo:** per le richieste piccole, una sola consegna ben scritta allo specialista giusto vale più di uno sciame.
- **Classica:** è la v2 resa generale. Separa le ipotesi, le mette alla prova dalla più economica e dichiara che cosa
  è provato.
- **Completa:** è la tornata globale di v1, senza voto. Serve quando non si sa ancora dove guardare, e il suo
  risultato non è una conclusione: entra nella classica come materiale da vagliare.
- **Auto:** fa la scelta al posto dell'utente, con le regole scritte sopra, e la dichiara.
- **Ventaglio:** quando il lavoro è grande ma divisibile, o quando conviene confrontare tentativi indipendenti. La
  regola di scelta scritta prima impedisce di scegliere dopo il risultato che piace.
- **Giuria:** una decisione già istruita non chiede altre ipotesi, ma un giudizio indipendente e verificabile. Il voto
  con il consenso, le revisioni piccole senza regressione e il limite dei giri lo rendono tale.
- **Plenaria:** le scelte più gravi meritano tutti i punti di vista, una prova critica e un voto, nell'ordine.
- **Esperto nuovo:** uno sciame fisso invecchia. Le competenze mancanti si chiedono con un motivo, e diventano ruoli
  solo quando più convocazioni le chiedono.

## Principi che non si negoziano

- **Il criterio prima del meccanismo.** Il contratto dice come si riconosce una buona risposta, mai quale soluzione
  adottare.
- **Le prove prima delle conclusioni.** Le regole del `PREAMBOLO.md`: stati distinti, previsioni con l'ora prima delle
  prove, numeri con il file.
- **L'indipendenza per classe d'errore.** Ogni controllo dichiara che cosa condivide con ciò che controlla. Solo un
  controllo che non condivide il difetto lo può escludere. Un modo comune (due controlli che sbagliano allo stesso
  modo) si chiude sulla classe, non sul singolo testimone.
- **Le previsioni congelate.**
  - Si scrivono prima della prova che le decide, con l'ora e la soglia.
  - Se cambia la premessa (versione, dati, configurazione), la previsione resta, segnata «premessa cambiata», e prova
    il modello, non il meccanismo.
  - Una prova decide solo se parte dopo la registrazione.
- **Le scritture.**
  - Gli agenti scrivono solo nello spazio della convocazione.
  - Integra il coordinatore, e solo ciò che la richiesta permette.
  - Le azioni irreversibili, a pagamento o verso l'esterno le decide l'utente.
- **La convergenza non si forza.** Una soluzione incompleta si dichiara con le cause. Un'accettazione per difetto
  (finito il tempo, si prende ciò che c'è) non è un «non risolto»: è una decisione mancante, e si dichiara.

## La strategia classica nei dettagli

Il grafo è f0 → f1 → f2 → un ramo f3 → f4 per ogni H# scelta → f5 → f6. Le dipendenze sono fra file e cancelli, non
fra nomi di ruoli: un compito parte appena i suoi ingressi sono congelati. I rami delle H# non si aspettano fra loro;
solo f5 aspetta tutti i rami.

### I cancelli

Ogni fase finisce con un cancello, che il coordinatore approva dopo aver letto i file. Con i file lo controlla
`convoca.py cancello`, che lega con lo sha256 i file della fase: un file cambiato dopo
l'approvazione rende il cancello non valido. Un cancello non si approva perché i file esistono.

| cancello | condizioni |
|---|---|
| G0 | contratto completo: domanda, criterio, ingressi, vincoli, quota, profilo |
| GA (per emendamento) | dopo il G0, l'emendamento sigillato e, con le regole 2, con la riga «Modifica: <campi del contratto>» (con le regole 1 la sua assenza è un avviso); lega solo l'emendamento, così il contratto e il G0 restano come sono |
| G1 | consegne di tutte le corsie (o «non consegnato» dopo due arresti), nessun canarino di una corsia nell'altra, la foto delle letture fatta prima di leggere |
| G2 | firme degli autori prima del sigillo del triage, sigillo prima del torneo, selezione solo fra gli H# del triage, controfirma dell'arbitro; con le regole 3, la consegna della sentinella di f2 (o il suo «non consegnato»), che il G2 lega |
| G3 (per H#) | soluzione, verifica, piano delle misure e previsioni congelati; le soglie raggiungibili e con una prova che le possa decidere; il dossier escluso (lo lega il G4) |
| G4 (per H#) | controprove prima di ogni costo; classi in ordine; previsioni sigillate prima delle loro prove; le anomalie spiegate o dichiarate; dossier completo e legato; con le regole 2, la riga «Correttezza: …» nel verdetto, una consegna da ogni ruolo con una consegna da svolgere (anche lo statistico) o il suo «non consegnato», e V2 (`ASSUNZIONI_NASCOSTE.md`) nella cartella di un ruolo fuori dalla squadra di f3 quando la correttezza è dimostrata o verificata; la riga solo nel verdetto dell'arbitro; con le regole 3, l'ordine di f4 letto dai sigilli: ogni previsione prima di ciò che deve precedere (§«f4» sopra) e `REVISIONE.md` sigillata dopo `CONTROPROVE.md` e `DIFETTI.md` |
| G5 | le condizioni di chiusura dell'arbitro e le quattro verifiche dei risultati fondanti. «Esito: chiuso» vuole almeno una H# provata (Correttezza dimostrata o verificata nel verdetto dell'arbitro) e ogni ramo con un G4 o una chiusura anticipata (con le regole 2 anche una radicale mai finanziata: chiusa come «non finanziato»); «Esito: non chiuso» si approva come non chiusura registrata che nomina i rami aperti, e la convocazione resta non chiusa. Con le regole 2, anche la sentinella (o «Dichiarato mancante: sentinella: <motivo>») e la prova decisiva di ogni ramo dichiarato non risolto. Con le regole 3, anche le sentinelle di f3 e f4 dove hanno avuto una consegna (la stessa riga ne dichiara una mancante), le cui cartelle lega il primo G5, e ogni K# di `CONTRADDIZIONI.jsonl` nominata nella chiusura, risolta o aperta. Dopo una non chiusura registrata che regge, la chiusura successiva (`f5_2/CHIUSURA.md`, …) ha un G5 suo (§«I rami, gli spazi di lavoro e la chiusura») |

**Le regole dei cancelli.** Le condizioni e i file che un cancello lega hanno una versione, la chiave
`regole_cancelli` del manifesto: una convocazione nuova nasce con le regole 4, e una chiave assente vale 1 (le
convocazioni della 4.0 e della 5.0). La `versione` del manifesto non è una versione del formato: registra lo sciame
che ha preparato la convocazione (dalla 5.0 alla 5.2 vi si scriveva 5.0), e nessun motore la legge. Ogni cancello registra le sue regole e si ricalcola sempre con quelle, così un
cancello approvato non diventa mai non valido perché si è aggiornato il motore. `cancello C FASE --regole 2` (o
`--regole 3`) applica quelle regole a un cancello nuovo di una convocazione più vecchia. Le regole 3 aggiungono alle
regole 2 l'ordine di f4 letto dai sigilli (§«f4» sopra), i giri (il G4 di un giro aperto da `rifissa` segue solo le
regole 3 o successive, `--regole 3` in una convocazione più vecchia, e lega e conta solo i file del giro) e la catena fino al
contratto: ogni cancello ricontrolla G0, non solo il cancello subito prima, così un contratto o un file di `f0/`
cambiato dopo G1 ferma ogni cancello successivo, e il cancello di un emendamento ricontrolla gli altri emendamenti
approvati; e le sentinelle di f2, f3 e f4 (§«La sentinella») e le K# nominate nella chiusura (§«Dossier e consegne»).
`--regole` alza soltanto le regole di un cancello, mai sotto quelle della convocazione. Gli allentamenti (un
campo che continua sulle righe dopo, le copie dentro uno spazio di lavoro, un segnaposto `<da compilare>` soltanto
citato in un frammento di codice, in un blocco di codice o in una frase) valgono con ogni regola; le condizioni più
strette solo con le regole 2 e successive, con un'eccezione: «Esito: chiuso» vuole una H# provata con ogni regola. Con le regole 1 un G4 valido il cui verdetto
non ha la riga Correttezza conta ancora come provato, con un avviso; con le regole 2 no, e la via d'uscita è
aggiungere la riga e approvare di nuovo quel G4 con `--regole 2`. Un emendamento scritto senza la riga «Modifica:»
passa il suo cancello con le regole 1, con un avviso, così i cancelli successivi di una convocazione più vecchia si
possono verificare con `--regole 2`.

**Le regole 4 (6.0)** sono le regole 3 con un solo cambio, il modo di legare un collegamento simbolico assoluto; ciò che
questi documenti dicono delle regole 3 vale anche per loro. Un collegamento la cui destinazione sta dentro la
convocazione si lega con il suo posto nella convocazione, e si controlla sempre sul file della copia che si ha davanti.
Un collegamento che esce dalla convocazione si lega con il testo della sua destinazione, come prima, ed è nominato «non
ricollocabile». Il cancello registra la cartella della convocazione all'approvazione (`radice`). Solo una convocazione
nata sulla 6.0 ha le regole 4: altrove `--regole 4` è rifiutato.

**Che cosa lega un cancello.** Con le regole 1, i file `.md` della fase, e i `.json` di f3 e f4. Con le regole 2, ogni
file della fase, di ogni tipo (codice, uscite grezze, archivi), tranne `GATE_*`, `__pycache__`, `*.pyc` e `.git`; un
collegamento simbolico si lega con la sua destinazione (lo sha256 del file, o l'albero della cartella, a cui punta).
Lo spazio di lavoro di un ruolo (una cartella `lavoro/`), una convocazione annidata (una cartella con il manifesto di
una convocazione; la cartella `NN-<ruolo>` di un ramo non lo è mai) o una cartella di stato annidata, e una cartella
affollata si legano ciascuno come una voce sola, lo sha256 del loro albero. Una cartella è affollata con più di 200
file in tutto il suo sottoalbero; la cartella della fase e le sue cartelle `NN-<ruolo>` solo con più di 200 file
propri. I file sotto uno spazio di lavoro o una convocazione annidata non sono del ramo: una
`PREVISIONI.md` copiata in un corpus non si prende per nata in f4.

**Limite noto: i formati condivisi.** I formati congelati in `SELEZIONE.md` (un record, una riga, un file che più
rami condividono) non hanno un registro proprio né una propagazione: un cambio fatto da un ramo non arriva agli altri,
e nessun cancello se ne accorge. Lo tratta l'estensione crossroads, non il motore.

### La cecità delle corsie

- Ogni corsia scrive in una cartella dal nome casuale. La mappa delle cartelle la conosce solo il coordinatore.
- Ogni consegna comincia con il canarino della sua corsia: G1 rifiuta se il canarino di una corsia compare nell'altra.
  Il canarino scopre una copia, non una lettura.
- Appena le corsie hanno consegnato, prima di leggere, `convoca.py fotografa` registra per ogni file se è stato letto
  dopo l'ultima scrittura. È un indizio, non una prova.
- Gli agenti sono tutti lo stesso utente: i permessi non impediscono di leggere, quindi la cecità sta
  nelle consegne, nei canarini e nella disciplina del coordinatore.
- Senza file (gli agenti senza strumenti), la cecità è data dal fatto che ogni agente riceve solo la sua consegna.

### La sentinella

Nelle classiche e nelle complete, in f2, f3 e f4 lavora un ruolo non convocato, estratto a caso (in f3 e f4 con almeno
due rami). Ha venti minuti in sola lettura e consegna:
- un presupposto condiviso, messo alla prova con un controllo esterno;
- le cifre e gli identificativi della fase, ricontati dai file.

Un suo K# entra solo con un file. Serve a trovare ciò che nessun profilo avrebbe convocato.

Con le regole 3 il motore scrive la consegna di ciascuna, e la consegna registra come è stato estratto il suo ruolo:
- **f2.** `prepara` scrive `f2/00-sentinella/TASK.md`: i rami non si conoscono prima della selezione, e le schede e il
  triage sono ciò che ogni ramo eredita. Consegna `f2/00-sentinella/SENTINELLA.md` prima del G2, che la lega con il
  resto di f2 e senza di lei si rifiuta, salvo `--non-consegnati <ruolo>`.
- **f3 e f4.** Con almeno due rami finanziati, `seleziona` (o `finanzia`) scrive `f3/00-sentinella/TASK.md` e
  `f4/00-sentinella/TASK.md`, una volta e prima di ogni G5. Il G3 e il G4 avvisano finché manca la loro, perché un ramo
  non aspetta una sentinella di tutta la convocazione; il primo G5 si rifiuta senza di loro, salvo che `CHIUSURA.md`
  abbia la riga «Dichiarato mancante: sentinella: <motivo>», e ne lega le cartelle.
- **L'estrazione.** Con il seme della convocazione, fra i ruoli liberi (che nessuna consegna della convocazione nomina
  e che il suo profilo non convoca) adatti alla domanda, con una loro parola chiave in essa come la trova `ruoli
  --domanda`; fra tutti i ruoli liberi quando nessuno è adatto. Ogni sentinella è un ruolo diverso, e `finanzia` e
  `rifissa` rifiutano una sentinella come responsabile.

`seleziona` (e `finanzia`) scrive anche la consegna della sentinella della chiusura in `f5/00-sentinella/TASK.md`, per
un ruolo estratto con il seme della convocazione fra quelli che non sono in nessuna corsia e in nessuna squadra (con le
regole 3, con l'estrazione qui sopra); consegna
`f5/00-sentinella/SENTINELLA.md`, e solo lì: la fase f5 la lega solo il G5, così la sentinella non invalida nessun cancello
precedente. Con le
regole 2, il G4 avvisa finché manca e il G5 rifiuta senza di lei, salvo che `CHIUSURA.md` abbia la riga «Dichiarato
mancante: sentinella: <motivo>». Un ramo mai finanziato non conta fra i due. Una chiusura successiva ha la sua
sentinella accanto, `f5_2/00-sentinella/SENTINELLA.md`: quella di una chiusura precedente non conta, e il ruolo
estratto non è nessuna delle sentinelle precedenti. Un giro aperto da `rifissa` non ha una sentinella sua: lo legge
quella della chiusura successiva. Con le regole 1 e 2 il motore scrive solo la consegna della sentinella della
chiusura, come nella 5.2.

### Le anomalie: il debugger

- **Che cos'è un'anomalia:**
  - un esito che contraddice una previsione;
  - un tempo o una memoria fuori scala rispetto a un caso vicino;
  - una divergenza fra due implementazioni o con un oracolo;
  - un errore, un «non deciso» o un valore di difetto che nessuno spiega.
- **Va al debugger** prima di entrare in un verdetto, con i soli file coinvolti, il sintomo con la cifra e il caso
  vicino che funziona.
- **Il debugger consegna** la causa provata: una riproduzione minima che fallisce prima della correzione e passa dopo.
  Consegna anche la classe del difetto, dove altro può esserci e la correzione con il suo test.
- **Senza causa provata** l'anomalia resta «non spiegata», e non sostiene nessuna affermazione.

### Le contraddizioni: i cicli locali

- Una K# va ai due ruoli che la sostengono e all'avversario, con i soli file coinvolti, una domanda binaria e la prova
  che la decide. Se è un'anomalia del codice, il terzo è il debugger.
- Si fanno al più due passaggi; poi la K# resta APERTA, con il costo dell'esperimento decisivo.
- Se tocca una conclusione adottata, l'adozione si sospende e la K# va all'utente.

### L'audit delle ipotesi nascoste

Si applica a ogni **risultato fondante**, cioè a un enunciato su cui poggia una certificazione, un'adozione o una
chiusura. Le quattro verifiche sono distinte:

| | verifica | chi | che cosa |
|---|---|---|---|
| V1 | la rilettura | un ruolo non autore | la validità dei passaggi rispetto alle premesse dichiarate |
| V2 | l'audit delle ipotesi nascoste | un ruolo non coinvolto né nella costruzione né in V1 (di norma il rovesciatore o un'istanza nuova del debugger) | le condizioni necessarie non dette: versioni, rappresentazioni dei dati, codifiche, cache e stato, ordine delle chiamate, bordi, domini vuoti, limiti operativi, differenze fra la teoria e il comportamento del sistema |
| V3 | i controesempi | un avversario non autore | casi minimi e limite, test metamorfici e differenziali, con le previsioni prima |
| V4 | il consolidamento | l'arbitro | lo stato, fra cinque: dimostrazione incondizionata; dimostrazione condizionata, con le premesse e il dominio; evidenza sperimentale, con l'insieme esaminato; controesempio certificato; questione aperta |

L'indipendenza è per istanza: un'istanza nuova di un ruolo, che non ha letto i giudizi degli altri, conta come
indipendente. Un audit negativo («nessuna ipotesi nascosta trovata») è un requisito procedurale, non una garanzia.

In ogni ramo `seleziona` scrive la consegna di V2 in `f4/<H#>/08-<ruolo>/`: il rovesciatore, se non è nella squadra di
f3, altrimenti un'istanza nuova del debugger. Consegna `ASSUNZIONI_NASCOSTE.md`; con le regole 2 il G4 la vuole, nella
cartella `NN-<ruolo>/` di un ruolo fuori dalla squadra di f3, ogni volta che il verdetto dice la correttezza dimostrata
o verificata.

### Il dossier

Ogni H# ha un ID stabile (H-001) e un dossier dal modello `SCHEDA_IPOTESI.md`, che l'arbitro completa con il verdetto,
campo per campo, con i rimandi ai file del ramo. Un campo vuoto si scrive «manca».
- **Campi su più righe.** Un campo può continuare sulle righe rientrate sotto di lui (un elenco, una tabella): non è
  vuoto. Con le regole 2 un campo lasciato esattamente come nel modello è vuoto.
- **Legato al G4.** L'arbitro completa il dossier in f4, perciò il G3 non lo lega e il G4 sì.
- **Provata.** Il verdetto dell'arbitro, `f4/<H#>/09-arbiter/VERDETTO.md`, ha la riga «Correttezza: dimostrata»,
  «verificata», «sostenuta», «smentita» o «non risolta». Per i cancelli, «provata» vuol dire dimostrata o verificata, e
  conta solo la riga dell'arbitro: con le regole 2 la riga in un altro `VERDETTO.md` del ramo fa rifiutare il G4.

### Gli emendamenti

Un cambio del contratto dopo il G0 non si scrive in `CONTRATTO.md`: è un emendamento, `EMENDAMENTO_<n>.md` alla radice
della convocazione (vale anche `EMENDAMENTO_A1.md`), con la riga «Modifica: Vincoli, Quota» che nomina i campi del
contratto che cambia. Il coordinatore lo sigilla (`sigilla C EMENDAMENTO_1.md`) e ne approva il cancello,
`cancello C A1`, che lega solo l'emendamento: il contratto e il G0 restano validi. Con le regole 2 nessun cancello
successivo passa finché un emendamento non ha un cancello valido, o finché un cancello lega un emendamento il cui file
non c'è più; le consegne scritte dopo leggono gli emendamenti approvati.

### La corsia rapida, l'istantanea dei criteri e le righe di costo

La versione 5.4 porta quattro requisiti di cost-policy-design (AMENDMENT_4). Nessuno è un risparmio dimostrato.

- **La corsia rapida** (`convene.py lane check|record DIFF`, alias `corsia`) è un prefiltro, mai un giudice. Mette in
  corsia da sola (`auto`) solo modifiche di spazi e di impaginazione della prosa Markdown, date come diff con il
  contesto intero (`git diff -U100000`), fuori da ogni titolo chiamato Limiti, Garanzie o un enunciato sigillato, e mai
  sotto il motore, il db, i registri (`.sciame/`), le schede degli agenti, le regole, PREAMBOLO, CLAUDE.md o AGENTI.md.
  Una modifica di al più 40 righe fuori da quei percorsi è `user`: entra in corsia solo con il sì esplicito
  dell'utente, un record U (KIND user, BY user) che nomina lo sha256 del diff. Tutto il resto, e tutto ciò che il
  prefiltro non sa leggere (un cambio di nome, un binario, un cambio di modo, un percorso fuori dal progetto), è
  `convene`. `lane record DIFF --pin COMMIT [--user U-…]` aggiunge una riga a `LANE_LEDGER.jsonl` nella cartella di
  stato, con il pin di ritorno e un debito aperto, pagato poi da un non-autore fresco con le previsioni sigillate
  prima. La corsia non scrive mai un verdetto, un cancello o un sigillo: un diff che tocca un cancello, SIGILLI.jsonl,
  un VERDETTO.md o una CHIUSURA.md è rifiutato, e ogni rifiuto cambia 0 file.
- **L'istantanea dei criteri** (`convene.py criteria C [RAMO] [--marks TSV]`, `criteria C --check ISTANTANEA`, alias
  `criteri`) stampa il testo vincolante di un ramo: il contratto e ogni emendamento, ciascuno sigillato con il suo
  sha256 attuale, alla lettera. Un emendamento esce dal testo solo con un emendamento successivo sigillato che porta
  la riga «Supersedes: AMENDMENT_<k>.md <prefisso sha256, 12+ hex>» (o «Sostituisce:»); un bersaglio ignoto,
  successivo o se stesso, o un hash sbagliato, è rifiutato con file:riga. Il coordinatore ridirige l'uscita in
  `CRITERIA_<ramo>.md` e la sigilla; `--check` la ricava di nuovo e fallisce a ogni differenza. È solo uno strumento
  di correttezza; `--as-of` non fa parte della 5.4.
- **Le righe di costo di un giro di replica.** Un giro la cui consegna (un TASK.md della sua cartella) ha la riga
  `Replica: sì` (o `Replay: yes`) rigioca lavoro registrato per misurare un costo. Con le regole 3 il suo cancello è
  rifiutato se un PREVISIONI.md del giro non ha le tre righe `Metrica:`, `Pesi:` e `Controllo a pari regola:`, o non
  è sigillato per primo rispetto a ogni altro file sigillato della sua cartella: la metrica, i pesi e il controllo si
  fissano prima della prova, mai dopo.
- **La revisione dopo le controprove.** Con le regole 3 `seal` rifiuta una REVISIONE.md di `f4[_k]/H-xxx/` finché
  la cartella delle controprove del giro non ha una CONTROPROVE.md sigillata: l'ordine delle regole 3 si legge dal
  primo sigillo, e una revisione sigillata troppo presto non si ripara più (cost-policy f4_2/H-028). Una consegna non
  può ordinarlo diversamente.

### I rami, gli spazi di lavoro e la chiusura

- **Il ramo radicale.** Con le regole 2 `seleziona` registra la H# radicale senza darle consegne, e
  `finanzia C H-00x` le dà il dossier e le consegne. Una radicale mai finanziata si chiude con `chiudi-ramo` come «non
  finanziato», senza prova; con le regole 2 il G5 non chiude finché non è né finanziata né chiusa. Dopo un G5 che
  chiude, o che non regge più, non girano né `finanzia`, né `chiudi-ramo`, né `rifissa`; dopo un G5 «non chiuso» che
  regge agiscono, e danno le consegne della chiusura successiva (sotto).
- **La chiusura anticipata** di un ramo finanziato è «non risolto dichiarato» e, con le regole 2, vuole
  `--prova-decisiva TESTO`, la prova che lo deciderebbe, e le cartelle del ramo che hanno solo la loro consegna intatta
  si tolgono (con le regole 1 restano, come nella 5.0). Una chiusura dichiarata non risolta senza la sua prova (5.0) la
  riceve con `chiudi-ramo C H-00x --motivo … --prova-decisiva TESTO`.
- **La revisione del responsabile.** In f4 il responsabile del ramo ha una consegna in `f4/<H#>/00-<responsabile>/`, e
  consegna `REVISIONE.md` dopo le controprove e i difetti. Con le regole 3 il G4 controlla quell'ordine con i sigilli:
  `CONTROPROVE.md` e `DIFETTI.md` sono sigillati prima di `REVISIONE.md`.
- **Una selezione sola.** `seleziona` gira una volta: una seconda si rifiuta, perché scriverebbe la scheda vuota su un
  dossier completato e le consegne sul lavoro dei rami.
- **Un giro nuovo di un ramo.** `rifissa C H-00x` apre il giro 2 della f4 di un ramo su un pin rivisto (poi 3, …), in
  `f4_2/<H#>/`: di nuovo ogni consegna di f4, il giro precedente fra gli ingressi, e un dossier suo,
  `f4_2/<H#>/<H#>.md`, dalla scheda. Non cambia nessun file del giro 1, né `f3/<H#>/<H#>.md`, né un sigillo o un
  cancello. `cancello C f4/H-00x` è allora il G4 dell'ultimo giro del ramo, `GATE_f4_2_<H#>.json`, con le regole 3 o
  successive: lega
  e conta solo i file del giro, e lo stato del ramo (G5, `stato`) è quello del suo ultimo giro.
- **Lo spazio di lavoro.** Un ruolo tiene i file di prova, le copie e i corpus in una cartella `lavoro/` dentro la sua
  cartella: i cancelli la legano come una voce sola, e i suoi file non si leggono come quelli del ramo.
- **La chiusura.** La consegna dell'arbitro, `f5/01-arbiter/TASK.md`, nomina come uscita `f5/CHIUSURA.md`, il file che
  legge il G5. I suoi ingressi sono il contratto con i suoi emendamenti approvati, la selezione, il dossier, la revisione e
  il verdetto di ogni ramo (o la sua chiusura anticipata), le sentinelle e i cancelli; la revisione e le sentinelle dove
  hanno avuto una consegna. Dice che cosa controlla il G5 di una non chiusura e nomina i rami su cui lo controlla: ogni
  ramo finanziato non chiuso in anticipo e una radicale né finanziata né chiusa, ciascuno a meno che allora il suo G4
  regga. `seleziona`, `finanzia` e `chiudi-ramo` la riscrivono, e così `rifissa`.
- **Una chiusura successiva.** Dopo un G5 che regge e registra «Esito: non chiuso», `finanzia`, `chiudi-ramo` e
  `rifissa` agiscono di nuovo e scrivono le consegne della chiusura successiva accanto alla prima, in `f5_2/` (poi
  `f5_3/`, …), mai in `f5/`, che il primo G5 lega. Quando quella cartella esiste, `cancello C f5` controlla
  `f5_2/CHIUSURA.md` e la sua sentinella `f5_2/00-sentinella/SENTINELLA.md`, lega ogni file di `f5_2/`, e scrive
  `GATE_f5_2.json`, creato in esclusiva: `GATE_f5.json` e ogni file che lega restano identici byte per byte. Fino ad
  allora `cancello C f5 --verifica` controlla di nuovo il primo G5, e un cancello f5 che scriverebbe si rifiuta: la
  registrazione di una non chiusura non si sovrascrive mai. L'ultimo G5 è quello con l'ordinale più alto nel nome del
  file (cifre ASCII, lette come intero), mai l'mtime più recente; un file di cancello che non si legge, o due nomi per
  un ordinale, fermano ogni lettore.

## La strategia completa nei dettagli

- **Le ondate.** Al più cinque agenti alla volta, nucleo per nucleo, in quest'ordine:
  1. il nucleo critico (senza l'arbitro);
  2. i nuclei del profilo;
  3. gli altri.

  Ogni agente vede solo la propria consegna.
- **La consegna** è la stessa per tutti, cambia solo il ruolo: il contratto, la richiesta, e «dal tuo punto di vista:
  al più tre osservazioni o proposte, ciascuna con la prova o il falsificatore; se il tuo campo non c'entra,
  "non pertinente" e perché, in una riga».
- **Il consolidamento dell'arbitro** si fa per nucleo e poi d'insieme. Contiene:
  - i fatti con lo stato;
  - le contraddizioni;
  - le idee candidate con l'origine (ruolo e file);
  - le domande aperte;
  - i ruoli da chiamare nelle fasi seguenti.
- **L'innesto.** Le idee candidate diventano schede d'ingresso di f2, e i loro autori le firmano come nella classica.
  Il traduttore deve essere un ruolo senza idee fra le candidate: di norma un'istanza nuova del logico.
- **I costi.** Una completa costa quanto una tornata di v1 più una classica. Per questo «auto» la sceglie solo nei casi
  scritti sopra.

## Risorse

- **La quota.** Il contratto fissa il numero di agenti e il tempo, e li divide in tre terzi:
  1. le fasi fino a f3;
  2. verdetto e risposta;
  3. una riserva per riprese e agenti fermati.

  Speso il primo terzo, si passa al verdetto con ciò che c'è.
- **I tempi massimi** di riferimento: singolo 15 minuti, classica 60, completa 120 (undici ondate, poi la classica).
  Li fissa il contratto, e l'utente può fermare in ogni momento.
- **Gli agenti** sono al più cinque alla volta. Un agente fermato si rilancia con la sua sola consegna e il suo
  `stato.md`; dopo due arresti la sua consegna è «non consegnata».
- **I processi pesanti** vanno uno alla volta per agente, con `timeout`. GPU e servizi a pagamento solo con il sì
  dell'utente.

## Come si svolge nei diversi ambienti

- **In un progetto, con i file.** Il coordinatore è la sessione dell'agente di programmazione (Claude Code, Codex,
  Antigravity, Gemini CLI, …) aperta nella radice del progetto, e gli agenti sono i suoi sottoagenti `sciame-<sigla>`.
  - La convocazione sta in `.sciame/<AAAAMMGG-HHMM>-<nome>/` dentro il progetto.
  - `sciame/convoca.py` prepara lo scheletro e controlla i cancelli.
  - I documenti completi sono in `sciame/`.
- **Senza shell o senza scritture.** Le fasi sono le stesse. Le consegne stanno nei prompt, le risposte degli agenti
  sono le consegne, e i cancelli li controlla il coordinatore con le condizioni scritte sopra.
- **Con un modello raggiunto per API,** che non lancia agenti: un programma proprio fa il coordinatore, una chiamata
  per ruolo, con i testi di `sciame/catalog.json` (`ISTRUZIONI_COORDINATORE.md` dice quali chiamate). Le fasi f3 e
  f4 sono condensate: niente esecuzioni, solo critiche e verifiche a ragionamento.
- **L'isolamento.** Gli agenti lavorano con i permessi della sessione che li lancia. Dove un compito esegue codice non
  fidato, installa pacchetti o tocca un dispositivo, la sessione va aperta in un ambiente isolato (un contenitore,
  una macchina a perdere): lo sciame non lo fa da sé.

## Dossier e consegne

- Le consegne non dicono «esamina il progetto». Danno:
  - gli ingressi, con il percorso assoluto o il testo;
  - il file d'uscita;
  - la prova minima, la soglia e il tempo;
  - la classe massima di prova;
  - i divieti e il destinatario.
- Gli ID provvisori portano il prefisso del ruolo (`creative-2`); gli H#, F# e K# definitivi li assegna l'arbitro, i
  numeri delle K# dal registro della convocazione: `contraddizione C FILE… --domanda TESTO` scrive la successiva, con
  la domanda e i file dei suoi due lati, in `CONTRADDIZIONI.jsonl`, che `stato` elenca; con le regole 3 il G5 vuole
  ogni sua K# nominata nella chiusura, e il G4 avvisa di una K# citata e mai assegnata.
- La risposta all'utente comincia con una riga «Sciame: <strategia>. Ruoli: <ruoli>.». Poi viene il risultato, con
  gli stati di ciò che afferma, gli aperti e al più tre decisioni che spettano a lui.

## I giri precedenti, la cartella dell'arbitro, i criteri a una data (5.5)

- `gate C f4_<k>/H-NNN --verify` e `gate C f5_<k> --verify` verificano un giro precedente (f4_1/H-NNN è il giro 1); senza
  `--verify` un giro precedente è rifiutato. Limite dichiarato: una chiusura precedente si verifica con le condizioni
  odierne di tutta la convocazione (per esempio una K# assegnata dopo), non con quelle del suo momento.
- `gate C X --verify` ricontrolla X stesso: riapplica le regole e i ruoli non consegnati registrati nel cancello di X
  (un `--rules` o `--not-delivered` esplicito, anche vuoto, prevale), rifiuta quando i file di X differiscono dal suo
  registro, e rifiuta un'impronta del registro che contraddice l'ultimo sigillo di quel file in `SIGILLI.jsonl` (un file
  senza sigillo non si può confrontare). Con le regole da 1 a 3 l'impronta di un collegamento simbolico
  contiene il testo della sua destinazione, quindi una convocazione i cui file approvati contengono un collegamento
  assoluto non si può spostare né copiare altrove e verificare ancora: il ricontrollo nomina ogni voce del genere «non
  ricollocabile». Con le regole 4 succede solo a un collegamento che esce dalla convocazione.
- Una convocazione copiata altrove si verifica solo dopo un ribasamento: i suoi file .json e .jsonl contengono percorsi
  assoluti, quindi in quelli al suo primo livello sostituisci il vecchio percorso della cartella con il nuovo. Una
  copia semplice non si verifica, con nessuna regola.
- La cartella dell'arbitro in due grafie si ripara con `merge-arbiter C H` (la riga `mkdir -p … && mv -n …` stampata dalla
  5.4 non c'è più): prima tutti i controlli, e una collisione è rifiutata senza cambiare alcun file.
- `criteria C --as-of T` (T un'ora ISO con il suo scarto ±HH:MM) è un'istantanea di rilettura; `criteria C --check
  ISTANTANEA` nomina le fonti che lascia fuori.
- L'intera riga Countersigns è solo ASCII: un U+00A0 prima o dopo è rifiutato.
- `tests [--strict]`: una riga per batteria, PASS, FAIL, ERROR o SKIP; un controllo saltato non è mai un successo; esce
  con 1 su FAIL o ERROR e, con `--strict`, anche su SKIP e su una batteria che non dichiara controlli (M = 0). La riga del
  totale conta ogni controllo: `(n checks, k skipped)`, n la somma degli M delle batterie.
- Un G5 ricontrolla ogni cancello precedente della sua catena (f0, f1, f2; f0, f1 per single e fan-out): un nuovo G5
  rifiuta se uno non regge più; `gate f5 --verify` lo nomina in una riga di avviso, senza cambiare il codice d'uscita.
- Un'ora di sigillo o di cancello senza fuso orario fallisce chiusa.

## VERIFICHE (5.5): verifiche apprese al cancello, `cancello C <fase> --note … --checks RIGHE`

`--checks RIGHE` esegue le righe di verifica di un CHECKS.tsv sulle cartelle di corsia della fase
(engine/ecc_core/checks.py, H-049, pin bbc31c90). Una riga è un dato in un vocabolario chiuso; non arriva mai a un
brief. I riscontri sono avvisi del cancello; il codice d'uscita non cambia. Senza `--checks` non gira nulla.

- **Girano solo righe certificate** (H-049 §6 proposta 1): ogni riga vuole un CHECKCERT.json scritto da
  `checks.py cert RIGHE LAB <cartella di RIGHE> --conv C --created T`, ammissibile, ammesso, e un record del
  proprietario del canale U-2 che nomina `ADMITS <id>`, riattestato al cancello. Altrimenti il cancello stampa
  `checks: rows not certified` e non esegue nulla.
- `--checks ""` stampa `checks: rows not read` e la riga di registro dice che le verifiche non sono girate (proposta 5).
- Un cancello approvato aggiunge una riga concatenata a `<stato>/checks/FIRES.jsonl` e la sigilla; `sigilla` rifiuta i
  file sotto `<stato>/checks/`. Un passo di registro fallito stampa una riga `checks: not logged (<Parola>)` e non
  registra nulla (K-117). Una convocazione fuori dalla cartella di stato non registra nulla: una riga
  `checks: not logged (Outside)`, 0 byte scritti (6.0).
- Python 3.10 o successivo: sotto, `cancello --checks` è rifiutato (rc 1, nulla scritto).
- **L'enunciato e la sua grammatica (X-7):** l'enunciato di H-049 è f3/H-049/H-049.md come lo riformula AMENDMENT_26;
  ogni riga stampata da `--checks` soddisfa `checks.GRAMMAR` (fullmatch).

### Fedeltà delle righe: i mancati noti di c-stdlib e c-no-network (dichiarati, stampati come `declared miss`)
| K# | righe | cosa sfugge | stampa |
|---|---|---|---|
| K-111 | c-stdlib | un import non della libreria standard servito da un `.py` omonimo nella cartella del file (l'esenzione) | `… declared miss: K-111 <percorso>` |
| K-112 | c-stdlib, c-no-network | un `.pyc` senza sorgente fuori da `__pycache__` (le righe leggono solo `**/*.py`) | `… declared miss: K-112 <percorso>` |
| K-114 | c-stdlib, c-no-network | una sottocartella con un TASK.md non vuoto che non è una corsia enumerata è potata, nulla vi è letto | `… declared miss: K-114 <cartella>` |
Nessun «0 fail-open» senza questo insieme.

### Limiti dichiarati (H-049 §6 proposte 2, 3, 4, 6, 7, 8; U-c3ccc34f3134)
2. «0 byte a un brief» non copre i file che un brief nomina (GATE_*.json contiene i riscontri).
3. AT-049-5 resta un muro di 8 s su uno stato dell'host (il budget è 15 s per costruzione).
4. I rifiuti nominati e le righe «error», «withheld» e «line refused» non hanno tetto.
6. Un file di cancello delle regole 1 sotto `--checks` può differire dalle chiavi della 5.0 (tiene gli avvisi).
7. Il cancello non legge un file di sigilli fuori dalla cartella di stato.
8. Nessun minimo per k nell'ammissione; `replay --unbound` resta com'è.

## ASSEMBLAGGIO (5.6): l'assemblatore dei brief, `assemble.py lock`

engine/ecc_core/assemble.py (H-042; solo motore nella 5.5) dà a ogni brief un file di input sigillato, costruito da un
blocco che G0 vincola. Una convocazione senza `f0/ASSEMBLY_LOCK.json` ha i brief della 5.4 byte per byte:
l'assemblatore non viene nemmeno caricato.

1. **Politica** (`.sciame/assemble/policy.json`, `"format": "swarmer-assembly-policy/2"`): un `default` e una lista di
   `rules`, ognuna con `kind`, `tier` (T0-T3), `class` (L o U), `render` (`pointer` o `verbatim`) e `cap` (byte); una
   regola aggiunge `re`, un modello di percorso in cui `{state}`, `{contract}`, `{ecc}` e `{crossroads}` valgono per quei
   nomi in ogni lingua e `<AMEND>` per gli emendamenti. Un percorso che nessuna regola prende ha il default.
2. **Candidati:** un file di righe `percorso<TAB>ruoli<TAB>fasi` (LF, senza virgolette, `*` per ogni ruolo o fase), ogni
   percorso relativo alla radice del progetto.
3. **Blocco, prima di G0:** `python3 -I -B sciame/engine/ecc_core/assemble.py lock . .sciame/<C> .sciame/assemble/policy.json CANDIDATI`
   scrive `f0/ASSEMBLY_LOCK.json` e `f0/blobs/<sha256>` e finisce con `locked N sources; K admitted; admission: …`.
   `cancello C f0` vincola il blocco.
4. **Brief:** dopo G0 ogni brief che il motore scrive per una fase servita dal blocco ha `INPUTS.md` (i dati dentro un
   recinto `--- data` … `--- end`) e `ASSEMBLY.json` accanto a `TASK.md`, e la riga `- Inputs: …` in TASK.md.
5. **Controlli** (uscita 2 su un rifiuto o un riscontro): `assemble.py verify-brief . .sciame/<C> BRIEF RUOLO FASE`
   stampa la riga di lancio ricostruita dal blocco (BRIEF il percorso di TASK.md dentro la convocazione, FASE la sua
   prima cartella); `assemble.py check-launch . .sciame/<C> BRIEF "RIGA"` accetta quella riga;
   `assemble.py verify . .sciame/<C> BRIEFS` (righe `brief<TAB>ruolo<TAB>fase`, una per ogni brief della convocazione che ha un INPUTS.md: uno non
   elencato è un riscontro) ricostruisce ogni coppia e stampa `verify: 0 findings`.
- `engine/ecc_core/` deve contenere esattamente ciò che elenca il suo MANIFEST.tsv: un file in più, o un pyc di un nome
  non elencato, fa rifiutare ogni comando di convoca su una convocazione con blocco prima della sua prima scrittura.
- **Ammissione (6.0):** una fonte di classe U (un pacchetto ECC) è servita solo se un record dell'utente, approvato con
  `owner approve`, cita un certificato che la ammette. Il blocco lo chiede all'archivio del proprietario, e così ogni
  brief costruito dal blocco: un'ammissione scritta a mano in `ASSEMBLY_LOCK.json`, o il cui record non è più approvato, è
  sostituito o è cambiato, è `refused`. L'uid dell'agente non ha un archivio del proprietario e un Python sotto la 3.10
  non lo legge: lì tutto è trattenuto, quindi un brief scritto dall'agente non ha fonti ammesse. Nessuna opzione e nessuna
  variabile d'ambiente indica l'archivio. Un contratto o un emendamento sigillato (classe L) è servito come puntatore.

## Che cosa cambia

**Le sigle inglesi (6.0).**
- **I nomi.** Ogni ruolo e ogni nucleo ha una sigla inglese, in ogni lingua: `arbitro` è `arbiter`, il nucleo `critico` è
  `critical`. Cambiano 99 ruoli e 7 nuclei; gli altri avevano già un nome così.
- **Le sigle della 5.x** valgono ancora se le scrivi (`ruoli=`, `--ruoli`, `--responsabile`, `--non-consegnati`,
  `modelli`, `traduci`, `proponi`), con una nota che nomina quella nuova. Non possono dare il nome a una scheda nuova.
- **La chiave `sigle`.** Una convocazione o una giuria nata sulla 6.0 porta `"sigle": 2` (`"ids": 2` in una inglese).
- **Le convocazioni precedenti** tengono le loro cartelle, i loro cancelli e i loro sigilli, e continuano con la 6.0. Una
  consegna nuova in una di loro nomina comunque l'agente con il nome nuovo, il solo installato.
- **Nessun ritorno per le convocazioni nuove.** swarmer 5.6 rifiuta una convocazione nata sulla 6.0: finiscila sulla 6.0.
- **Le regole 4 dei cancelli** (§«Le regole dei cancelli»).
- **La riga Agente.** Un cancello rifiuta una consegna la cui riga Agente non è `sciame-<sigla>` di un ruolo noto, e
  stampa il nome intero. Non vede quale agente lancia lo strumento.
- **L'aggiornamento e il ritorno:** `README.md`, §«Aggiornare».

**Le regole 3 dei cancelli (5.3).**
- **L'ordine di f4** si legge dalle ore dei sigilli di `SIGILLI.jsonl`: le previsioni prima delle controprove prima di
  `CONTROPROVE.md`, quelle dei ruoli che lavorano dopo di esse prima della loro uscita, ogni blocco aggiunto con il suo
  sigillo; `REVISIONE.md` dopo `CONTROPROVE.md` e `DIFETTI.md`. Le consegne di f4 nominano il tipo delle previsioni di
  ogni ruolo.
- **I giri.** `rifissa` apre un giro nuovo della f4 di un ramo in `f4_<n>/<H#>/`; dopo un G5 «non chiuso» la chiusura
  successiva va in `f5_<n>/`, con il suo cancello `GATE_f5_<n>.json`. Nessuno dei due tocca un file di un giro precedente.
- **Una selezione sola:** una seconda `seleziona` si rifiuta.
- **La catena fino al contratto.** Ogni cancello ricontrolla G0, e il cancello di un emendamento gli altri emendamenti
  approvati, non solo il cancello subito prima.
- **Le sentinelle di f2, f3 e f4** hanno la consegna scritta dal motore (`prepara`, `seleziona`, `finanzia`), estratte
  fra i ruoli liberi adatti alla domanda, con l'estrazione nella consegna; il G2 vuole quella di f2, il primo G5 quelle
  di f3 e f4, e le lega.
- **Le K#** di una convocazione vengono da un registro solo, `CONTRADDIZIONI.jsonl` (`contraddizione C FILE…
  --domanda TESTO`); il G5 vuole ciascuna nominata nella chiusura.
- **Con ogni regola:** ogni consegna di f3 chiede la riga «decide: sì|no» che il G3 vuole; la consegna della chiusura
  nomina i rami che una non chiusura deve nominare; una gara (e un ventaglio misto) ha un canarino per braccio, che il
  G1 controlla.
- **Compatibilità.** Una convocazione dalla 5.3 alla 5.6 nasce con le regole 3; ogni cancello approvato prima tiene le sue regole. I
  giri si leggono dalle cartelle e dai file dei cancelli, e il manifesto tiene le chiavi della 5.2: un motore 5.2 carica
  ancora una convocazione della 5.3, vede il giro 1 di ogni ramo e solo `GATE_f5.json`, quindi dà «non chiusa» una
  convocazione chiusa di nuovo da una chiusura successiva e tiene rifiutati `finanzia` e `chiudi-ramo`.

**Le regole 2 dei cancelli.**
- **Cancelli con la versione.** `regole_cancelli` nel manifesto, `--regole` su un cancello; ogni cancello si ricalcola
  con le sue regole, e le convocazioni nate prima tengono i loro cancelli approvati.
- **Il dossier** si lega al G4, dove l'arbitro lo completa; un campo che continua sulle righe dopo non è vuoto.
- **I file legati** sono tutti i file della fase, con uno spazio di lavoro o una cartella affollata come una voce
  d'albero; le copie di una convocazione dentro uno spazio di lavoro non si leggono più come quelle del ramo.
- **Il G4** vuole la riga Correttezza del verdetto, la consegna di ogni ruolo con una consegna, V2 su un risultato
  provato.
- **Il G5** distingue «Esito: chiuso» (una H# provata dal suo verdetto) da una non chiusura registrata, e vuole la
  sentinella e la prova decisiva di ogni ramo dichiarato non risolto.
- **Nuovi:** gli emendamenti con il loro cancello (GA), `finanzia` per il ramo radicale, le consegne della revisione del
  responsabile, di V2 e della sentinella, la consegna della chiusura con tutti i suoi ingressi.

**Rispetto alla 4.0.**
- **Il nome** è swarmer: lo script è `swarmer.sh` (`sciame.sh` resta come alias), il codice è in `engine/`, i
  documenti in `docs/<lingua>/`, il database in `db/professionals.json` (formato 2; il formato 1 si legge).
- **Due lingue piene.** Ogni comando, opzione e valore ha il nome inglese e quello italiano, e tutti e due valgono
  in ogni installazione; le abbreviazioni delle opzioni non valgono più. In un'installazione italiana tutto ciò che
  si scrive nel progetto è italiano: `sciame/`, `.sciame/`, `sciame-<sigla>`, `MANIFESTO.json`, `giuria.json`.
- **Le righe di protocollo** si leggono nelle due lingue (`GIURIA.md`, §11); le giurie già votate si ricontano
  identiche.
- **I profili** hanno l'id inglese (`code`, `defect`, …); il nome italiano vale come alias.

**Rispetto alla 3.1.**
- **Professionisti e sottoprofessionisti** in un database unico (`db/professionisti.json` nella 4.0), nelle lingue della skill;
  `AGENTI.md` è generato da lì.
- **Quattro strategie nuove:** ventaglio, giuria, plenaria, esperto nuovo; la completa resta l'esplorazione senza
  voto e diventa il livello 1 della plenaria.
- **La consegna comune** a tutte le strategie, con il criterio di fatto, lo spazio di scrittura e di divieto, la
  verifica e le tre parole d'esito.
- **Le lingue:** italiano e inglese, scelte con `bash sciame/sciame.sh lingua <codice>` o all'installazione; altre
  lingue si aggiungono con una proposta al repository.
- **L'installazione sovrapposta** in un progetto che ha già uno sciame proprio: non tocca i suoi file e i suoi agenti.
- **L'ambiente** (`AMBIENTE.md`): che cosa fare quando un ambiente non ha i sottoagenti, la shell o le scritture.

**Rispetto alla 3.0.**
- **È portabile.** Tutto sta nella cartella `sciame/` del progetto. Gli agenti e le skill si generano in `.claude/` (e, dalla 5.1, anche per le altre destinazioni).
- **Il nucleo della percezione.** Undici ruoli e sette profili: `percezione`, `movimento`, `stima`, `tracciamento`,
  `localizzazione`, `sensori`, `latenza`.
- **`convoca.py`.** Il comando `ruoli` e l'opzione `--responsabile` di `seleziona`.

**Rispetto alla v2.** I contenuti propri di un progetto sono usciti: al loro posto ci sono i principi che il contratto
di ogni convocazione dichiara. Restano i cancelli G0–G5, le corsie cieche con i canarini, i sigilli e la selezione
solo dal triage.
