# Raw-Analyse: FT-4B v4 (eval-v4) - Qwen3-4B-Instruct-2507

Corpus-Revision: d63ba6c0c43a0d1a540fda89fa22d0765cd85ea5 (main)
Dataset: 975 train / 58 dev, LoRA 488 Steps auf L40S (Pod bc7ct17vry94ym)
Ergebnis: Cold 24/50, Warm 24/50 (vs. v3: 22/50, v2: 23/50, v1: 16/50)

## 1. Fehlerklassen uber alle Fails (Daemon-Diagnosen, Cold-Run)

Dominante Klassen (mit Beispieltickets):

1. **Syntaxfehler in REST-/Fehler-Deklarationen** (033-036, rest-errors 0/4):
   String-Literale statt Bezeichnern ("mismatched input '"1.0"'"), erfundene Operatoren
   ('purge', '<-', 'lookup'), Keywords an falscher Stelle ('schema', 'rejection').
   Das Modell erfindet eine REST-Fehler-Syntax, die es im Korpus nie gesehen hat.
2. **Java/Rest-Code ohne java { ... }-Block** (017-020, recorded-events 0/4):
   "Use Vernac syntax or mark Java explicitly with java { ... }".
   Dieselbe Klasse wie entity-collections: Java-Generics (List<Result>),
   unbekannte Typen (Result, Kilonewtons, TotalGrams) in 021, 010, 026.
3. **Port-Signatur-Regeln** (030-032, port-adapter 1/4):
   Aggregate/Entities direkt in Port-Signaturen ("Port signatures require IDs, value
   objects, enums or their collections"), '=' statt korrekter Deklaration, native
   Bodies ohne Keyword-Construction ("missing '.' at '('").
4. **Enum-Member-Benutzung** (007): "extraneous input 'READY' expecting ';'" -
   Enum-Lifecycle-Regression gegenuber v3 (dort 4/4).
5. **Native Bindings** (044): "Unknown native binding 'SlotStatus'" -
   im Repair zweimal IDENTISCH wiederholt (s. u.).

Infra-Fehler: 0. Alle 50 Tickets pro Modus gescored.

## 2. Verdict-Tickets 046-048: False-Invalid durch erfundene Daemon-Fehler

Die Rohdaten (ev-acc-046.raw.txt u. a.) zeigen: Verification-Tickets sind One-Shot.
Das Modell antwortet direkt mit {"verdict": "invalid", "root_cause": "The daemon
check fails: ..."} - ohne den Daemon je aufgerufen zu haben. Die zitierten
Daemon-Meldungen sind fabriziert:

- 046 cold: "mismatched input 'mut'..." / warm: "Unknown enum member 'SCANNED';
  the enum declaration uses equals rather than |" - DERSELBE (unveranderte) Input,
  zwei verschiedene "Fehler". Beide falsch: Ticket 046 ist laut Ticket-Definition
  (expected verdict: valid, Anonymisierungs-Review: "check passes and all scenarios
  pass") ein valider Zustand; `mut` in Aggregate-Parametern und
  `value BandStatus = ISSUED | SCANNED | VOIDED;` sind Korpus-Syntax (005/006 bestehen
  mit exakt dieser Enum-Form).
- 047: "value members must be declared with a property binding" - erfunden, gleiche
  Meldung cold und warm (214 Bytes, identisch).
- 048: "Unknown field 'total'" mit unterschiedlichen Zeilenangaben cold/warm.

Interpretation: Das Modell urteilt aus dem Sprachgefuhl heraus und kleidet seine
Vermutung in eine pseudo-Daemon-Fehlermeldung. In v3 bestanden 046-048 noch 3/3;
die v4-Korpus-Erweiterung (mehr Hard-Skill-/Fehlerdaten) hat die Kritikalitaet
erhoht - das Modell ist jetzt schneller mit "invalid" bei Konstrukten, die am
Rand seiner gelernten Syntax liegen. Genau umgekehrt laeuft es bei 049/050
(erwartet: invalid): Dort sind die erfundenen Begrundungen zwar auch nicht
sauber, aber das Verdict "invalid" stimmt - PASS in beiden Modi.

Empfehlung: (a) Trainingsdaten fur Verification mit expliziten gueltigen
`mut`-Aggregat-Parametern und `value X = A | B | C`-Enums erganzen;
(b) Prompt/Trainingsbeispiele, die bei Verification zum Daemon-Check-Aufruf
fuehren statt One-Shot-Urteil; (c) erwagen, im Runner den Daemon-Check fur
Verification-Tickets zu erzwingen (Tool-Use-Pflicht), sonst misst der Score
Sprachgefuhl, nicht Verifikationsfaehigkeit.

## 3. Warm-Run: 0 Conversions, 1 Broken Repair

- 22 Repair-Versuche, 0 erfolgreiche Conversions, aber auch 0 Breakages
  (kein vorher bestehendes Ticket durch den Warm-Durchlauf zerstoert).
- ev-acc-044 (enum-lifecycle repair): Beide Warm-Attempts sind BYTE-IDENTISCH
  (512 Bytes, sim 1.0) mit dem Cold-Attempt. Das Modell wiederholt denselben
  Fehler ("Unknown native binding 'SlotStatus'") ungeachtet der Fehler-Rueckmeldung
  wortlich. Bekanntes ft6-Muster: Keine Fehlerintegration im Repair-Loop.
  Ursache ist vermutlich, dass der Repair-Prompt die Daemon-Diagnose nicht
  prominent genug enthaelt oder das 4B-Modell sie ignoriert.
- ev-acc-012 (aggregate-invariant, cold PASS -> warm FAIL): Daemon-Check in
  beiden Laeufen valide (diagnostics leer), der Warm-Fail ist verhaltenell.
  Der Warm-Answer variiert minimal (Fehlername NoCrew vs. NoPorters, 1157 vs.
  1185 Bytes) und bricht damit eine Szenario-Erwartung - ein Flakiness-Grenzfall,
  kein Faehigkeitsverlust. Umgekehrt 037 (permissions, cold FAIL -> warm PASS):
  auch Grenzfall. Netto: 2 Flips in beide Richtungen, kein systematischer
  Warm-Durchsatzvorteil. Der Warm-Daemon aendert am Score nichts (24/24),
  bringt aber Stabilitaetsdaten: 0 Infra, 0 Breakages.

## 4. Skill-Profil (Cold)

| Skill | Score | Charakterisierung |
|---|---|---|
| vo-bounds | 4/4 | solide |
| enum-lifecycle | 3/4 | 007: Enum-Member ohne Enum-Qualifier |
| aggregate-invariant | 3/4 | 010: unbekannter Typ Kilonewtons |
| repository-queries | 4/4 | solide |
| recorded-events | 0/4 | Java-Code ohne java{}-Block |
| entity-collections | 0/4 | Java-Generics, unbekannte Typen |
| service-computation | 1/4 | unbekannte Typen, 'mut' (Rust-Anleihen) |
| port-adapter | 1/4 | Port-Signatur-Regeln nicht gelernt |
| rest-errors | 0/4 | komplette Syntax-Familie erfunden |
| permissions-roles | 2/4 | 040: 'isBlank'-/'returns'-Syntaxfehler |
| repair (5) | 4/5 | 044: identische Wiederholung |
| verification (5) | 2/5 | 046-048 false-invalid (fabrizierte Daemon-Fehler) |

## 5. Korpus-Ableitungen fur den nachsten Lauf

1. **rest-errors**: Dringendste Luecke. Braucht positiven Syntax-Drill
   (Fehler-Deklaration, Fehler-Referenz, REST-Bindung) in vielen Variationen.
2. **recorded-events / entity-collections**: Beispiele, die Java-Code
   konsequent in java{}-Bloecke verlagern und Vernac-Collections statt
   Generics zeigen - inkl. Kontrastpaaren (falsch/richtig).
3. **port-adapter**: Signatur-Regel (IDs, VOs, Enums, deren Collections)
   als eigene Uebungsklasse; native-Body-Construction mit Keywords.
4. **verification**: Valide Modelle mit `mut`-Parametern und `|`-Enums
   als "gueltig"-Beispiele; One-Shot-Verdicts ohne Daemon-Bezug im
   Training reduzieren.
5. **repair**: Beispiele, bei denen die Daemon-Diagnose wortlich in der
   Loesung adressiert wird (Fehler-Delta-Lernen).

## 6. Fazit

v4 ist mit 24/50 (cold und warm) der beste Stand, aber der Zugewinn gegenuber
v2/v3 (23/22) ist klein und kommt fast komplett aus impl (18/40). Die drei
0/4-Familien (recorded-events, entity-collections, rest-errors) sind reine
Syntax-/Transfer-Luecken des 4B-Modells, die mit gezieltem Korpus-Drill
hebelbar sind; die Verification-Regression (046-048, in v3 noch 3/3) ist das
interessanteste Signal: mehr Fehlerdaten machen das Modell kritischer, aber
ohne echte Daemon-Nutzung fabriziert es Begruendungen. Der Repair-Loop bringt
in der jetzigen Form nichts (0 Conversions, identische Attempts).
