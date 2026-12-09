# eval-v7: focused 4B mix (abgebrochener Lauf)

Lauf v7 testete `TRAIN_MIX_PROFILE=focused` (Corpus da1e0051) mit ansonsten
identischem v6-Rezept. Ergebnis: massive Regression auf 3/50 (v6: 25/50),
impl 0/40, repair 0/5. Der Lauf wurde daraufhin abgebrochen.

## Inhalt
- results-cold.jsonl / .protocol.json - Cold-Eval 50 SHORT-Tickets (grounded verification)
- probes-v7.jsonl - Lern-Probe-Suite, PARTIELL (5/9 Levels, abgebrochen)
- raw/cold/ - 50 Roh-Captures (JSON)
- run7.json - Lauf-Metadaten, Adapter-Receipt, Basis-Revision
- mix-audit.json, split-qualification.json, tokenization.json, training-provenance.json, loss-history-v7.txt
- configs/ - prod02-Modellkonfigurationen (Cold, Probes)
- scripts/ - reproduzierbare Setup-/Eval-Skripte (prod02 + GPU-Pod)
- issues.md - dokumentierte Probleme (Blackwell/vLLM/Serving/Modell)
- report.txt - Zusammenfassung und Entscheidung

Headline: **3/50 passed** vs v6 25/50 -> focused Mix verworfen,
v6 bleibt Referenz-Adapter.
