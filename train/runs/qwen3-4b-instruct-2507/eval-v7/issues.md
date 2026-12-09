# Run v7 (focused mix) - Problem- und Abweichungsdokumentation

Datum: 2026-12-09. Dieser Lauf dokumentiert alle Infrastruktur-, Serving- und
Modellprobleme, die während Datenaufbereitung, Training und Kaltwertung des
v7-Adapters (Qwen3-4B-Instruct-2507, Mix-Profil "focused", Korpus da1e0051)
aufgetreten sind.

## 1. Datenaufbereitung (CPU, erwartungskonform)

Keine Probleme. `TRAIN_MIX_PROFILE=focused MODEL_TOKENIZER=<nativ> PREP_OUT=<dir> training/pipeline5.sh`
zweimal ausgefuehrt (einmal CPU-Pod EU-NL-1, einmal GPU-Pod) mit identischem Ergebnis:
1199 Train / 48 Dev, 374.722 supervised Train-Tokens, Retention-Budget-Verletzungen {},
Shape-/Lineage-Overlaps leer, BARE_PARITY ALL_PASS. Das focused-Protokoll
(deduplicated_targets: 14 entfernte Dubletten, quarantine-dev 10) liegt in
split-qualification.json.

## 2. GPU-Kapazitaet (RunPod Community)

- A100-SXM4-80GB (v6-GPU) mehrfach verfuegbar laut Katalog (LOW), aber jeder
  create-Versuch endete in 400 "no longer any instances available". L40S, A40
  und H200 verschwanden im Minuten- bzw. Sekundentakt (Katalogflackern,
  capacity vanished mid-provisioning wie schon bei v5/v6).
- Verwendet: RTX PRO 6000 Blackwell 96GB (1.69 USD/h). Abweichung zur v6-GPU
  (A100 SXM 80GB); Rezept, Seed und Daten unveraendert, daher kein
  Trainingsvergleichsrisiko, aber dokumentationspflichtig.
- Blackwell-Hosts benoetigten fuer das 25-GB-Devel-Image 10-20 Minuten
  "container is starting"; zwei Pods wurden nach >14 Minuten abgebrochen,
  bevor klar war, dass der Pull nur langsam ist.

## 3. Globales Volume haengt Blackwell-Container-Start

- Globales Volume (vc-adapters-4b, id cmxg80v65000107kzbmxc0pj3) mountet
  einwandfrei auf CPU-Pods (EU-NL-1), haengt aber auf allen getesteten
  Blackwell-Hosts den Container-Start im 409-Zustand (>18 Minuten, keine
  Erholung). Nach-mount auf laufendem Pod loeste einen Restart mit demselben
  Symptom aus.
- Folge: Training lief ohne Volume; die Adapter-Archivierung erfolgte zunaechst
  nur lokal in /workspace/adapters. Die Speicherung im globalen Volume
  (4B-Backup-Regel: letzten zwei Adapter gesichert halten) muss per
  HTTP-Transfer ueber einen CPU-Pod nachgezogen werden.
- Lektion: auf Blackwell-Community-Hosts Volume-mount weglassen und
  Volume-Sync als separaten CPU-Schritt planen.

## 4. Serving-Stack-Zwangsumbau (Abweichung gegenueber v6)

v6 lief mit vllm 0.34.0. Auf dem Blackwell-Host (Treiber 570.211, CUDA 12.8)
nicht reproduzierbar:

- vllm 0.34.0 zieht torch 2.14.0 (CUDA-13-Build). Der Host-Treiber 570
  unterstuetzt nur CUDA 12.8 -> RuntimeError "NVIDIA driver too old" bereits
  beim Merge.
- Rueckbau auf torch 2.8.0+cu128 und vllm 0.11.0; transformers musste auf
  4.56.2 festgelegt werden (transformers 5.x inkompatibel mit vllm 0.11,
  u.a. Qwen2Tokenizer.all_special_tokens_extended entfernt,
  SPECIAL_TOKENS_ATTRIBUTES-Format geaendert).
- Der von transformers 5.27 gespeicherte Adapter-Tokenizer ist unter
  transformers 4.56 nicht ladefaedig; Serving laeuft daher mit dem
  Original-Basis-Tokenizer des Basismodells (--tokenizer <base-tokenizer-dir>).
  Chat-Template ist identisch (beide 2630 Bytes, Standard-Qwen3-Template).
- vllm 0.11 lehnt max_tokens=16384 bei max-model-len=16384 ab (Input-Tokens
  kommen hinzu), vllm 0.34 liess das durch. Server daher mit
  --max-model-len 20480 betrieben; Antwortbudget unveraendert 16384/384.
  Das ist eine dokumentierte Protokollabweichung (Server-Kontextfenster),
  die aber keine Antwort truncation erzeugte (grounded verdicts bis auf eines
  mit finish_reason "stop").

## 5. Proxy-Timeouts (HTTP 524)

Der Runpod-HTTPS-Proxy bricht einzelne sehr lange Generierungen mit HTTP 524
ab (~100 s). Der Runner retryt (5 Versuche). Im Abschluss-Summary zaehlen
diese Tickets nicht als Infrastrukturfehler (infrastructure_errors: 0), die
entsprechenden Tickets sind als daemon-check-/parse-Fail gelistet. Die
524-Retry-Schleifen verlaengerten den Lauf spuerbar (einzelne Tickets >5 min).

## 6. Probe-Infrastruktur

- apt-Mirror (archive.ubuntu.com) lieferte waehrend eines Container-Starts
  inkonsistente Paketindizes ("Mirror sync in progress") -> einmaliger
  Abbruch, Retry erfolgreich.
- behavior_gate.py kompiliert die Oracle-Klassen (RuntimeChecks,
  PracticeChecks, ImplementationChecks) gegen VERNAC_TEST_CLASSPATH. Das in
  /vlib und /vcx enthaltene Klassenpaket enthaelt KEIN spring-test
  (ImplementationChecks benoetigt org.springframework.mock.env.MockEnvironment).
  Abhilfe: spring-test-7.0.10.jar aus dem lokalen m2-Repository
  (/home/danny/vibe/m2) in den Classpath aufgenommen. Fuer kuenftige
  Probe-Laufe sollte spring-test fest in die vc-libs aufgenommen werden.
- Eclipse-temurin:25-jdk enthaelt kein python3; der Container installiert
  python3/pip/requests per apt (wie in der Runplanung vorgesehen).

## 7. Kernbefund: starker Qualitaetsrueckgang des v7-Adapters

Kaltwertung (50 eingefrorene SHORT-Tickets, temp 0.2, 16384/384, ein Versuch,
--grounded-verification): **3/50** (v6: 25/50).

- Implementation 0/40 (v6: 17/40), Repair 0/5 (v6: 5/5), blinde Verdicts 3/5
  (046-048 pass, 049/050 false-valid; v6 identisch 3/5), Grounded-Labels 4/5
  (046-049 korrekt, 050 trunciert mit finish_reason "length"; v6: 5/5).
- Systematisches Fehlerbild: nahezu korrekte Loesungen mit wiederkehrenden
  Kleinfehlern - doppelte schliessende Klammern hinter value-/aggregate-
  Signaturen, fehlendes `vernac`-Schluesselwort in modify-Bloecken, fehlende
  Semikolons nach Aggregaten, dazu haeufige JSON-Parse-Fehler
  ("Expecting ',' delimiter").
- Dev-Loss 0.1302 (v6: 0.1102) hatte den Rueckgang nicht in diesem Umfang
  angedeutet.
- Gegencheck Serving-Stack: dasselbe Ticket (ev-acc-007) direkt mit
  transformers (bf16, GPU, ohne vllm) generiert reproduziert exakt dieselben
  Syntaxfehler. Der Befund ist damit modellseitig, nicht serving-seitig.
- Arbeitskonformitaet: Datenaufbereitung, Rezept (r16/alpha32/lr1e-4/2 Epochen/
  bf16/mb1/ga4/Seed 42/cosine/warmup 8), Basismodell-Revision
  cdbee75f17c01a7cc42f958dc650907174af0554 und Kontrollpunkte (niedrigster
  Dev-Loss) sind unveraendert; als einzige Datenveraenderung wurde
  TRAIN_MIX_PROFILE=focused gesetzt (14 Dedup-Entfernungen).

Vollstaendige Zahlen, Paarvergleich gegen v6 und Lern-Probe-Ergebnisse folgen
in README.md / report.txt dieses Verzeichnisses.
