# issues: eval-v8 Lauf

## 1. vLLM auf L40S-Community-Host unbrauchbar (CUDA-Host-Treiber 12.4)
- pip install vllm zog torch 2.14+cu130 und brach die Umgebung (ABI-Reste
  torch_c_dlpack_ext, fehlendes torch.float8_e8m0fnu); auch vllm 0.8.5 mit
  torch 2.6.0+cu124 lief nicht sauber.
- Workaround: schlanke transformers-Chat-Completion-Server (serve8.py,
  ~23 tok/s bf16 auf L40S) ist fuer den 4B-Eval voellig ausreichend
  (50 Tickets in ~75 min, 0 Infra-Fehler, keine Timeouts bei 049/050).

## 2. Pod-Datenverlust durch update_pod (wichtigste Lektion)
- update_pod (nur Hinzufuegen eines weiteren Ports!) deployte den
  Container neu; die ephemeral Container-Disk wurde dabei komplett
  gewischt. Alle nicht gesicherten Run-Artefakte (Adapter, Merged-Modell,
  Logs, Skripte) waren verloren. Kosten: ~1 GPU-Stunde + kompletter
  Re-Run.
- Regeln: Ports/NICHT-invasive Pod-Aenderungen nur vor dem Start;
  Adapter nach dem Training SOFORT vom GPU-Pod weg sichern.

## 3. Runpod-Proxy und Transfer-Pfade
- Der HTTPS-Proxy routet nur Ports, die bei der Pod-Erstellung
  exponiert waren (spaeter hinzugefuegte Ports liefern 403/404 bis zum
  Neustart).
- Interne 100.65.*-IPs sind zwischen Rechenzentren nicht erreichbar.
- Bewaehrter Adapter-Backup-Pfad ohne Volume am GPU-Pod: CPU-Pod mit
  global volume (python:3.12-slim kennt kein curl!), kleiner
  POST-Empfaenger (recv.py) auf exponiertem Port, GPU-Pod pusht das
  Tarball per curl -X POST --data-binary ueber die CPU-Pod-Proxy-URL.

## 4. Kleinigkeiten
- runpod exec_pod: max. 25 s Timeout, Kommando als argv, max 4096
  Zeichen pro Argument; laengere Jobs mit nohup + Logdatei.
- Prod02-Docker: nur allowlistete docker-run-Muster; Skripte via
  file_write + docker run python <skript>.
- Pipeline5-Prep auf dem Pod dauert <2 min; Training 608 Steps ~20 min
  auf L40S.
