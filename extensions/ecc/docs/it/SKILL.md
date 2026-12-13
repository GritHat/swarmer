Usa `sciame ecc status` per vedere se ECC è assente, installato al pin, parziale, a un'altra versione o ambiguo, e i
conflitti con le garanzie di swarmer. `ecc install --plan` stampa che cosa eseguirebbe e cambierebbe l'installatore
ufficiale di ECC, voce per voce, prima del sì dell'utente. `ecc update --check` mostra un nuovo pin con il suo diff.

swarmer-ecc 1.0: il ponte consiglia e non decide nulla; installare ECC è fatto dai comandi dell'utente (swarmer non
lancia mai l'installatore di ECC); verificato solo su Linux. Primo uso, ogni comando con `sciame ecc`: `sync --from
DIR --commit C`, `pin --move C --yes`, `ledger --from DIR`, poi `check` e `route VOCE`; un comando che si ferma
nomina il passo mancante e il comando che lo fornisce. Che cosa contiene la 1.0, che cosa arriva dopo (i record del
proprietario e gli opt-in, i certificati, l'assemblatore dei brief e i controlli appresi nel passo 5.5, lo strato
dei provider, un'installazione guidata) e come si installa l'estensione: ECC.md.
