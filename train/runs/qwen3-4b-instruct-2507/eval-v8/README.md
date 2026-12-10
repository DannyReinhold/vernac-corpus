# eval-v8: v6-Rezept auf wiederhergestelltem qualified-Mix

Lauf v8 wiederholte das v6-Rezept auf Corpus 4c08e002 ("Restore the
qualified v6 training mix": die 14 deduplizierten Beispiele sind
zurueck, mix_profile "qualified", identisch zum v6-Trainingsmix).

**Ergebnis: 20/50 passed** (v6: 25/50, v7 focused: 3/50).
Implementation 13/40, Repair 5/5, Grounded Verdict 2/5.

## Vorfall (Pod-Datenverlust)
Der erste v8-Anlauf (Adapter 90f76928, train_loss 0.1131) lief sauber
(9/9 erste Eval-Tickets bestanden), ging aber verloren, als ein
runpod update_pod (Port-Nachtrag) den Container neu deployte und die
ephemerale Container-Disk loeschte. Dieser Lauf ist das komplette
Re-Run auf identischem Corpus mit identischem Rezept und Seed; der
Adapter (f0dc6e7d) unterscheidet sich durch Kernel-Nichtdeterminismus.

## Inhalt
- results-cold.jsonl / .protocol.json - Cold-Eval 50 SHORT-Tickets (grounded verification)
- raw/cold/ - 50 Roh-Captures (JSON)
- run8.json - Lauf-Metadaten, Adapter-Receipt, Basis-Revision
- mix-audit.json, split-qualification.json, tokenization.json, loss-history-v8.txt
- training-provenance.json, archive-receipt.json
- revision.txt - Corpus- und Base-Revisionen
- configs/ - prod02-Modellkonfiguration (Cold)
- scripts/ - reproduzierbare Setup-/Eval-Skripte (prod02 + GPU-Pod)
- issues.md - dokumentierte Probleme (vLLM/CUDA, Pod-Disk-Loss, Proxy-Routing)
- report.txt - Zusammenfassung

Headline: **20/50 passed** - unterhalb von v6 (25/50), deutlich ueber
v7 (3/50). v6 bleibt Referenz-Adapter; die Wiederherstellbarkeit des
gesamten Laufs aus dem Repo ist damit gezeigt.
