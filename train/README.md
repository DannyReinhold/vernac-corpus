# train/ - SFT-Trainingspipeline (modell- und GPU-agnostic)

Wiederverwendbare Trainingspipeline fuer Feintuning-Laeufe auf RunPod-Pods
(funktioniert auf beliebigen GPUs und Basismodellen; erprobt auf H200 mit
Qwen4-35B-A3B und A100 80GB mit Qwen3-4B-Instruct-2507).

## Dateien
| Datei | Zweck |
|---|---|
| `pretokenize.py` | Rendert die SFT-Chat-Exports (`<group>.jsonl`) mit dem Chat-Template des Zielmodells, prüft den festen Train-/Dev-Split und schreibt Token-Hashes. Alle Pfade per CLI-Argument. |
| `train_lora.py` | LoRA-SFT auf pretokenisiertem jsonl. Basis/Tokenizer/Dataset/Output und alle Hyperparameter per Argument. Defaults spiegeln die Korpus-Laeufe (r=16, alpha=32, lr 1e-4, 2 Epochen, bf16). |
| `train_launch.sh` | Launcher fuer RunPod-Pods: Umgebungsvariablen MODEL_DIR, DATASET_DIR, RUN_DIR, LOG_DIR, RATE (Pod-Preis/h), CAP_USD, MAXLEN, EPOCHS, LR, MICRO_BS, GRAD_ACCUM. |
| `patch_transformers_kernels.py` | Idempotenter Per-Boot-Patch: entfernt transformers-Hub-Kernel-Mappings ohne torch-2.8-Builds (mamba-ssm, activation, rotary) zugunsten der nativen Implementierungen. |
| `prefetch_kernels.py` | Laedt benoetigte kernels-community-Kernels (liger-kernels v4, einops v1) in den HF-Cache, damit Training mit HF_HUB_OFFLINE=1 laeuft. |

## Vergleichbare Läufe

Siehe [Benchmark und gemeinsamer Korpus](../docs/paired-benchmark.md).
`pretokenize.py` nimmt den bereits assemblierten Split mit `--input` entgegen.
`train_launch.sh` startet das explizit gestagte Modell und verwendet den geprüften
Datensatz. Das Zeitlimit begrenzt den Trainingsprozess. Der Pod wird separat
gestoppt.

## runs/ - Rohdaten und Ergebnisse pro Modell
Jeder Lauf bekommt ein EIGENES Verzeichnis unter `train/runs/<modell-slug>/`
(damit Ergebnisse verschiedener Modelle sich nicht vermischen):

- `train/runs/qwen4-35b-a3b/`   - H200-Gen5-Lauf (35B)
- `train/runs/qwen3-4b-instruct-2507/` - A100-Lauf (4B)

Pro Lauf werden eingcheckt: `run.json` (Modell, GPU, Hyperparameter, Pfade,
Kostenrahmen), `seq-stats` (Tokenstatistik), Trainingslog-Auszug mit
Loss-Verlauf, trainer_state (checkpoints), spaeter Eval-Harness-Rohdaten und
-Ergebnisse. NICHT eingecheckt: Gewichte/Adapter und die pretokenisierten
jsonl-Datasets (reproduzierbar via pretokenize.py aus den Exports).

## Gelernte Stolpersteine (Stand 08.12.2026)
- transformers mappt RoPE auf kernels-community/rotary, das fuer torch 2.8/cu128
  keinen Build hat -> Patch entfernt das Mapping (nativer Fallback, verifiziert).
- liger-kernels v4 + einops v1 muessen VOR Training (online) geprefetched
  werden, sonst crash mit HF_HUB_OFFLINE=1 im ersten Forward-Pass.
- Gluster/NFS-Volume: chmod/Operation not permitted ist harmlos (Skripte via
  `sh script.sh` starten, kein +x noetig).
