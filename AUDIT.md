# AUDIT — Age Evolution

Audit ohne Code-Änderungen (einzige neue Datei: diese). Priorisiert nach
**Aufwand** (S ≤ ½ Tag · M = 1–3 Tage · L = > 3 Tage / riskant) und **Nutzen**
(Hoch/Mittel/Niedrig) für Korrektheit, Reproduzierbarkeit, Sicherheit und
Spielbarkeit.

| | |
|---|---|
| Datum | 2026-12-12 |
| Basis | Checkout `integration/codex-recovery`, HEAD `7a28cb6` („feat(ui): recover the six verified Codex candidates…“, 2026-12-10), Arbeitsbaum vor dem Audit sauber |
| Umfang | 3.153 getrackte Dateien, 245,2 MB im Git-Tree (ohne `tools/` ≈ 26 GB und `game/export/`, beide ignoriert) |
| Methode | `git ls-files`-Inventar + SHA-256-Hashvergleich aller PNG/WAV/GIF, AST-Importscan aller Python-Dateien, Referenzgrep (Szenen/Skripte/Suites), Abgleich README/ARCHITECTURE/DEPENDENCIES/DEV_STATE/BACKLOG/PRD gegen den Tree. **Keine Suite wurde in diesem Audit ausgeführt** — die Runner schreiben `reports/`-Artefakte und würden damit gegen den Auftrag „keine Änderungen außer AUDIT.md“ verstoßen. Alle Teststatus unten sind daher die zuletzt dokumentierten (`docs/DEV_STATE.json`, Stand 2026-12-10), nicht neu verifiziert. |
| Grenzen | „Veraltet“ bei Dependencies bedeutet in diesem Bericht **driftend/unpinned oder intern widersprüchlich**, nicht „es gibt ein neueres Upstream-Release“ — eine Upstream-Versionsrecherche war nicht Teil des Auftrags und die Pins (Godot 4.7.2, Pillow 13.0.0, Python 3.15.2) liegen jenseits des öffentlich Prüfbaren. Sicherheitsaussagen zur Historie beschränken sich auf den getrackten Tree von HEAD. |

> **Befund 0 — Der geprüfte Branch ist veraltet (P0, Prozess).**
> `integration/codex-recovery` ist ein Ancestor von `master` (46 Commits
> dahinter) und 11 Commits hinter `origin/master`; `git diff HEAD master`
> umfasst ≈ 4.042 Dateien. Dieser Bericht beschreibt HEAD `7a28cb6`
> wahrheitsgetreu — aber **keine** der Maßnahmen unten sollte auf diesem
> Branch umgesetzt werden, bevor `master` integriert und die Befunde
> revalidiert sind. Stichprobe: Die README-Status-Tabelle und die
> Provenienz-Behauptung („locally generated“, §6) sind auf `master`
> unverändert falsch; andere Befunde können dort bereits anders aussehen.
> Aufwand: M (Integration mit Konfliktbereinigung). Nutzen: Hoch — ohne
> diesen Schritt ist jede Folgearbeit auf einem überholten Snapshot riskiert.

## Kurzurteil

| Kategorie | Urteil in einem Satz |
|---|---|
| Architektur (Spiel) | Solide datengetrieben und deterministisch entworfen, aber `battle.gd` ist ein 2.099-Zeilen-Gottobjekt, das Simulation, View-Bau, Effekte, Audio-Cues, KI und Fingerprint in einer Klasse mischt. |
| Architektur (Factory) | Die Asset-Pipeline ist historisch pro Phase gewachsen (phase02…phase08 als Skript-Generation); nur `ae_metrics.py` ist gemeinsamer Kern, der Rest dupliziert Manifest-/Staging-Logik je Phase. |
| Tote Dateien | Kein massenhafter Leichnam, aber klar abgrenzbare Cluster aus Phase 01/02 (Preview-Szenen, Skeletal-Rig, `game/assets/phase02`, `sprites/`) sowie 77,7 MB byte-identische Duplikate durch die (absichtlich so gebaute) Sync-Kopie `assets/phase0x → game/assets`. |
| Fehlende Tests | Lokal stark (gestufte Suites, Golden Match, Duel-Matrix, Controller-Check), aber: keine CI, `-Suite all` lässt `controller`/`artq`/`base_defence` weg, mehrere Prüfer sind Handwerkzeuge ohne Runner, und die mächtigsten Factory-Module haben keine Unit-Tests. |
| Dependencies | Teilgepinnt mit einer Lücke, die Reproduzierbarkeit kippt: kein Lockfile, `scipy/numpy/requests/torchaudio` unpinned, lokale venv enthält undokumentierte Pakete, LICENSES und DEPENDENCIES widersprechen sich bei PyTorch. |
| Sicherheit | Für ein privates Offline-Projekt insgesamt gut (keine Secrets im Tree, localhost-only, list-form subprocess, Fail-closed-Datenlayer). Die Supply-Chain beim Bootstrap (Downloads ohne Hashprüfung) und der checksum-tolerante Template-Fetch sind die echten Risiken. |
| README | Als Einstieg irreführend veraltet: widerspricht sich selbst zur Art-Abnahme, behauptet pauschal lokale Herkunft für auch extern erzeugte Plates, endet beim Phase-03-Stand und enthält keine Steuerung, keine Voraussetzungen und keine Export-Anleitung. |

**Was der letzte dokumentierte Stand hergibt** (`docs/DEV_STATE.json`,
2026-12-10): 11 Suites PASS (smoke 717, sim 85, balance 328, assets 666,
export 20, duel 40, perf 14, probe 12, acceptance 44, controller 44,
artq 912 Checks), 76 definierte Requirements, davon 67 `TEST_VERIFIED`,
5 `RUNTIME_VERIFIED`, Backlog 86/90 Tasks `done`. Das ist ein ungewöhnlich
guter Belegstand für ein Prototyp-Projekt — die Befunde unten sind deshalb
fast alle Wartbarkeits-, Reproduzierbarkeits- und Ehrlichkeitsprobleme,
keine akuten Funktionsdefekte.

## Priorisierte Maßnahmen (Gesamtliste)

| Prio | ID | Maßnahme | Aufwand | Nutzen |
|---|---|---|---|---|
| P0 | B0 | `master` in diesen Branch integrieren, Audit-Befunde revalidieren | M | Hoch |
| P0 | S1/S2 | Bootstrap-Downloads (uv, Godot) mit gepinnten SHA-256-Hashes verifizieren; Template-Fetch bei Hash-Fehler **fail-closed** machen | S–M | Hoch |
| P0 | S5 | `.env`, `*.key`, `*.pem`, `*.bundle` in `.gitignore`; Secret-Patterns im Controller verbreitern | S | Hoch |
| P1 | R1–R3 | README korrigieren: Status auf Alpha/Milestone-Stand, Provenienz-Satz (Owner-Entscheid OA-3), Steuerung, Voraussetzungen, Export-Weg | S | Hoch |
| P1 | Dp1 | Lockfiles erzeugen (`pip freeze` aus der laufenden venv), `scipy/numpy/requests/torchaudio` pinnen, LICENSES-PyTorch korrigieren | S–M | Hoch |
| P1 | T1/T2 | CI für die schnellen Suites (mind. balance/assets/controller) + `controller` in `-Suite all` aufnehmen oder die Ausnahme dokumentieren | M | Hoch |
| P1 | A5 | `docs/ARCHITECTURE.md` vom Zielbild-Modus auf Ist-Stand bringen (5 Ären/12 Units/5 Structures, kein `techs.json`, Audio existiert, aktuelle Asset-Flow) | S | Mittel–Hoch |
| P1 | S3 | `%APPDATA%`-Fallback für Export-Templates entfernen oder laut warnen | S | Mittel |
| P1 | D5 | Tote `revert_work()`-Funktion in `scripts/develop.py` löschen (enthält `reset --hard`/`clean -fd`) | S | Mittel |
| P2 | A1/A2 | `battle.gd` schrittweise zerlegen: `Fighter` als eigene Klasse, View-Builder und Effekte auslagern — je Schritt durch smoke/sim gedeckt | L | Hoch (langfristig) |
| P2 | T3/T4 | `validate_assets.py`/`phase03_anatomy.py` als Suites verdrahten, `run_phase03.sh`-`|| true` bei QA/Anatomy entfernen, Fixture-Tests für `sync_game_assets.py` und `ae_metrics.py` | M | Hoch |
| P2 | D2/D3 | Phase-01/02-Preview-Cluster aus dem Export ausschließen (Preset-Filter); Archivierung im Repo erst nach Owner-Entscheid | S (Export) / M (Repo) | Mittel |
| P2 | T5 | Windowed-Render-Verifikation (P-1/P-2 in DEV_STATE) einmal interaktiv fahren und REQ-E02-Evidenz ehrlich machen | S | Hoch |
| P3 | D6 | Asset-Duplikate (77,7 MB) angehen: nur mit Owner-Entscheid zu LFS/History/Sync-Neudesign — **nicht** durch Löschen der Sync-Ziele | L | Mittel |
| P3 | A4 | Factory-Pipelines phase05–08 zu einem Paket mit geteilter Staging-/Manifest-Bibliothek konsolidieren | L | Mittel |

Details und Evidenz je Befund in den folgenden Abschnitten. IDs:
A = Architektur, D = tote/Dateien-Ballast, T = Tests, Dp = Dependencies,
S = Sicherheit, R = README/Doku.

---

## 1. Architektur

### Stärken (beibehalten)

- **Deterministische Simulation über `step(delta)`** in `game/scripts/battle.gd:9-12`:
  `_process` ruft nur `step()`, Headless-Suites fahren exakt den Spielcode (D48).
  FX-RNG ist seit T-H05 von der Sim-RNG getrennt (REQ-H01) — Vorbild für
  Entkopplung.
- **Datengetrieben mit echtem Gate**: Alle Tuning-Zahlen in `game/data/*.json`,
  `tests/balance_check.py` schlägt bei hartcodierten Zahlen an (REQ-B09).
  `game/scripts/game_data.gd` validiert Typen/Pflichtfelder aller Kern-Dateien
  und verweigert kaputte Daten den Start (REQ-H05, `fatal_data.gd`).
- **Eine sanktionierte Sync-Grenze für Art** (`scripts/sync_game_assets.py`):
  Status wird aus `reports/human_acceptance_phase03.json` abgeleitet, nie von
  Hand autorisiert (D50/D51); `--check`-Modus wird von `tests/asset_integrity.py`
  gefahren. Das ist die stärkste Architekturentscheidung des Projekts.
- **Getrennte Bausteine, wo sie gelungen sind**: `battlefield_background.gd`
  (504 Z., reine Command-Listen), `audio_director.gd` (Cue-Tabelle als Daten),
  `presentation_settings.gd`, `fatal_data.gd`. Kein Autoload — statischer
  `GameData.shared()`-Zugriff hält MainLoop-Tests möglich (D47).

### Befunde

| ID | Befund (Evidenz) | Aufwand | Nutzen | Risiko bei Nichtstun |
|---|---|---|---|---|
| A1 | **Gottobjekt `battle.gd`**: 2.099 Zeilen, 116 Funktionen — Ökonomie, Kauf-Logik, KI (`_tick_ai/_ai_decide`), Bewegung/Zielwahl, Projektile, Schadens-/XP-Logik, **View-Bau** (`_build_unit_view/_build_base_view/_build_turret_view`, ~30 Funktionen), Effekte, Audio-Cue-Wahl, Fingerprint. Die innere Klasse `Fighter` (Z. 63–104) hält Simulationszustand **und** View-Nodes (`node`, `anim`, `health_fill`, `transition_ghost`) auf demselben Objekt — Sim und Präsentation sind datenmäßig verschränkt, auch wenn `step()` sie zeitlich trennt. | L | Hoch | Jede Änderung (z. B. neuer Effekt, neue Struktur) berührt dieselbe Datei; Merge-Konflikte und stille Sim-Nebenwirkungen häufen sich. Auf `master` ist die Datei noch gewachsen. |
| A2 | **`hud.gd` (761 Z., 43 Funktionen)** ist der zweite Knoten: baut Roster-Karten, Pause-Sheet, End-Panel, Einstellungen-Menüs, Tastatur-Handling und persistiert Settings — und wird aus `battle.gd:416` per `load("res://scripts/hud.gd")` dynamisch instanziiert. HUD↔Battle-Kopplung läuft über öffentliche Methoden + Signale (gut), aber HUD kennt Battle-interne Zustände wie `_blocked_by_pause`, Fokus-Karten (`RosterCard`-`class_name` global). | M | Mittel | UI-Änderungen erfordern Battle-Verständnis; Fehlerketten schwer zu lokalisieren. |
| A3 | **`GameData` als globaler, mutabler Singleton**: statisches `_shared` + `install_for_test()` (`game_data.gd:40,76-82`) ist ein dokumentierter Test-Seam, bleibt aber globaler Zustand pro Prozess. Zusätzlich Fallback-Maskierungen: `palette_for_era()` fällt auf die **erste** Palette zurück (Z. 385–388), `projectile_style()` auf `"plain"` (Z. 402), `palette`/`visuals` werden nicht-fatal geladen (Z. 94–95) — fehlende Ära fällt optisch auf eine andere Ära zurück statt aufzufallen; nur die Smoke-Suite fängt das. | S–M | Mittel | Test-Reihenfolge kann über `_shared` lecken; fehlende Daten sehen „falschnormal“ aus statt laut zu scheitern. |
| A4 | **Factory-Architektur per Phase akkumuliert**: `pipelines/` (27 Py-Dateien, 5.693 Z.) + `scripts/phase0x_*` sind nummerierte Einmal-Generationen (phase02, 021, 03, 04, 05, 06, 07, 08). Gemeinsamer Kern ist nur `pipelines/ae_metrics.py` (von 12 Dateien importiert). Jede Phase 05–08 implementiert Staging/Manifest/Provenance erneut (`phase05_prepare.py`, `phase06_prepare.py`, `phase07_audio_prepare.py`, `phase08_import_ready_batches.py`); `scripts/sync_game_assets.py` kennt die Phasen als hartcodierte Pfade (`PHASES`-Tupel Z. 54–55). | L | Mittel | Neue Art-Epoche = neue Skript-Familie statt Konfiguration; Fehler (z. B. Provenienz-Vergessen) wiederholen sich pro Phase. |
| A5 | **`docs/ARCHITECTURE.md` beschreibt Ziel als Ist** (Z. 10–15: „10 ages“, „40+ units“, „30+ structures“, `techs.json` — im Spiel existieren 5 Ären, 12 Units, 5 Structures, keine Tech-Datei; Z. 54–55: „audio (absent by design)“ — 199 WAVs shippen). Der Asset-Flow (Z. 58–59) zeigt den veralteten `postprocess.py`→`approved`-Weg, der Repository-Boundary-Table (Z. 103) behauptet `assets/approved/` shippe — tatsächlich syncen phase03/05/06/07/08, und `approved/` (8 Dateien) erreicht nur die Preview-Szene. Der ehrliche „Implemented layout“ (Z. 19–32) steht erst weiter unten. | S | Mittel–Hoch | Neue Mitarbeiter/Agenten planen gegen nicht vorhandene Systeme (10 Ären, Tech-Tree) und falsche Asset-Wege. |
| A6 | **Export shippt zu viel**: `game/export_presets.cfg` mit `export_filter="all_resources"`, `exclude_filter="tests/*"` — Preview-Szenen (`preview`, `phase02_preview`), deren Assets (`game/assets/phase02` 42 Dateien/2,6 MB, `game/assets/sprites` 6 Dateien) und das Skeletal-Rig landen im PCK, obwohl nur `main_menu→battle→credits` das Spiel ist. `encrypt_pck=false`. | S | Mittel | Größerer Build (128 MB), Angriffs-/IP-Fläche (siehe S8), Verwirrung beim Review. |
| A7 | **Portabilität nur behauptet**: AGENTS.md verspricht Windows/Linux/macOS/Browser; real gibt es genau ein Windows-Export-Preset, und alle `.sh`-Skripte hardcoden `tools/venv/Scripts/python.exe` (Windows-Layout) — sie laufen nur in Git-Bash auf Windows. `project.godot` ist Compatibility (web-tauglich) abgeheftet, ein Web-Export wurde nie gebaut (T6). | M | Mittel | „Funktioniert auf Linux“ ist ungeprüfte Behauptung; jeder Portierungsversuch findet Win-Pfade im Bash-Mantel. |
| A8 | **Teamfarben hartcodiert trotz Daten-Regel**: `TEAM_COLOURS` in `battle.gd:30-33` (und eine zweite Kopie in `skeletal_rig.gd:26`) statt in `palette.json`/`visuals.json`. Klein, aber es bricht die eigene REQ-B09-Erzählung („kein hardcodiertes Tuning“), und der Balance-Checker whitelistet es offenbar still. | S | Niedrig–Mittel | Zwei Farb-Wahrheiten; Palette-Änderung ohne Effekt auf Team-Identität. |

---

## 2. Tote Dateien und Ballast

Methodik: Ein Datei-Cluster gilt hier als „tot für das Produkt“, wenn keine
Referenz aus Hauptszene (`main_menu.tscn`), Battle-Code oder einer in
`tests/run_suites.ps1` registrierten Suite existiert. Reine Doku-Erwähnung als
Historie zählt nicht als Lebendigkeit. Bestehende Git-Historie bleibt in allen
Fällen erhalten — „entfernen“ heißt hier: aus Export bzw. aktuellem Tree
nehmen, nicht History umschreiben (projektseitig ohnehin verboten).

| ID | Cluster | Umfang | Evidenz | Empfehlung | Aufwand | Nutzen |
|---|---|---|---|---|---|---|
| D1 | Phase-01-Platzhalter: `game/scenes/main.{tscn,gd}`, `game/scenes/preview.{tscn,gd}` | 4 Dateien, ~40 Zeilen | `project.godot` startet `main_menu.tscn`. `main.gd` sagt selbst „Placeholder main scene for Phase 01“. `preview.gd` lädt nur `game/assets/sprites/*` (Phase-01-Walk). Referenzen nur in Reports/Doku. | Aus Export ausschließen bzw. in ein `archive/`-Verzeichnis verschieben. | S | Niedrig–Mittel |
| D2 | Phase-01-Art: `game/assets/sprites/` (6 Dateien, 0,31 MB) + `assets/approved/` (8 Dateien, 0,34 MB) | 14 Dateien | Einzige Konsumenten sind `preview.gd` (sprites) bzw. niemand im Spiel (approved). Zusätzlich gibt es byte-identische Paare approved↔sprites (z. B. `walk_right_*.png` in beiden). „Approved“ ist hier historischer Phase-01-Status, nicht die heutige Abnahme (`human_acceptance_phase03.json` ist die maßgebliche Datei). | Mit D1 behandeln; approved als Report-Belege ggf. nach `reports/` verorten. | S | Niedrig |
| D3 | Phase-02-Rig-/Preview-Cluster **im Spiel**: `game/scenes/phase02_preview.{tscn,gd}` (310 Z.), `game/scripts/skeletal_rig.gd` (223 Z.), `game/data/rigs/*` (5 Dateien), `game/assets/phase02/**` (42 Dateien, 2,61 MB) | ~50 Dateien | Erreichbar nur über `scripts/run_phase02.sh` und Doku. Kein Pfad aus `main_menu`, Battle oder Suites. `skeletal_rig.gd` wird von keiner Spielszene geladen. Shippt aber im Export (A6). | Aus Export ausschließen (S). Repo-seitig erst nach Owner-Entscheid archivieren — der Cluster ist der Beleg für verworfene Rig-Entscheidung D44/D70-Kontext. | S/M | Mittel |
| D4 | `pipelines/postprocess.py` (176 Z.) | 1 Datei | Einzige externe Erwähnung: die veraltete Asset-Flow-Zeile in ARCHITECTURE.md:58. Kein Aufrufer in Skripten/Suites. | Löschen oder als historisch markieren; ARCHITECTURE-Zeile mit A5 korrigieren. | S | Niedrig |
| D5 | `scripts/develop.py:655-667 revert_work()` | 1 Funktion (~13 Z.) | Explizit als „Deprecated“ kommentiert, nirgends aufgerufen — enthält `git reset --hard` + `git clean -fd`, also genau die destruktive Operation, deren Abschaffung (D66) dokumentiert ist. Toter, gefährlicher Code, der bei versehentlicher Verdrahtung Fremdarbeit vernichtet. | Funktion entfernen (S). Beleg-Kommentar geht ins Git-Log. | S | Mittel |
| D6 | **Byte-identische Duplikate** | 862 Hash-Gruppen, 1.772 Dateien, **77,7 MB** Extra-Kopien (32 % der getrackten Bytes) | Größte Gruppen sind WAV-Schleifen (Musik/Ambience je 2× in `assets/phase07` + `game/assets`, bis 9,5 MB/Gruppe) und Battlefield-Plates. Paar-Zählung: 624× `assets/phase03 ↔ game/assets`, 198× `assets/phase07 ↔ game/assets`, 36× phase02, 33× phase05. Die Feld-Plates liegen sogar **dreifach** vor: `assets/source/phase06/battlefield/field_*.png` (11,7 MB) → `assets/phase06` → `game/assets/battlefield`. Das ist überwiegend **by design**: `sync_game_assets.py` kopiert Staging nach `game/`; `--check` würde gelöschte `game/assets`-Kopien als Fehler melden. | **Nicht** blind löschen. Optionen: (a) akzeptieren und Clone-Größe/245 MB als Preis der Reviewbarkeit dokumentieren; (b) Sync-Ziele beim Build erzeugen statt committen (bricht aktuelle `--check`-Erwartung, braucht neuen Import-/Export-Flow); (c) Git-LFS für `*.png/*.wav` (History bleibt groß, neue Clones schlank). Owner-Entscheid, L. | L | Mittel |
| D7 | Phase-02/02.1-Factory-Historie: `pipelines/phase02_*`, `phase021_*`, `scripts/run_phase02.sh`, `run_phase021.sh`, `scripts/phase021_*`, `tests/phase02_gates.py`, `phase021_*` | Teil der 240 „phase02*“-Dateien (inkl. Assets), 10,7 MB | Nur über die beiden Run-Skripte erreichbar, keine Suite. **Aber**: `scripts/phase02_generate.py` ist **nicht** tot — es wird von `phase03_produce.py` und `phase05`-Pipelines importiert (`from phase02_generate import build_argv, VramSampler`). Umbenennung/Generalisierung (`forge_runner.py`) wäre der richtige Schritt statt Löschen. | Run-Skripte + Einmal-Jobs als archivierte Historie kennzeichnen; `phase02_generate.py` generalisieren (M). | M | Mittel |
| D8 | Root-Artefakte `AUTONOMOUS_RUN_REPORT.md` (272 Z.), `REPOSITORY_SETUP_REPORT.md` (198 Z.) | 2 Dateien | Laufzeit-/Setup-Berichte liegen neben AGENTS.md statt unter `reports/` wie der Rest (97 Dateien). Sie altern still und werden als aktuelle Wahrheit gelesen (Setup-Report enthält u. a. den frischen Clone-Test vom Setup-Tag). | Nach `reports/` verschieben + vom Root-README als datierte Berichte verlinken (S). | S | Niedrig |
| D9 | Superseded-Evidenz `reports/phase05/battle_*.png` u. ä. | wenige MB | Phase-05-Plates wurden von Phase 06 ersetzt (DEV_STATE History). Als Vorher/Nachher-Belege bewusst behalten — **kein** Löschkandidat, aber in Reports/INDEX als superseded markieren (es ist in `reports/phase05/INDEX.md` teilweise getan). | Nur Kennzeichnung. | S | Niedrig |

**Falsch-positive, die ausdrücklich geprüft und als lebendig bestätigt wurden**
(nicht löschen): `game/scripts/palette_layer.gd` und `roster_card.gd` werden
nicht per Pfad referenziert, aber über `class_name PaletteLayer/RosterCard`
global genutzt (`battlefield_background.gd`, `hud.gd`). `create`- und
Die Prepare-Skripte unter `pipelines/phase05_*` sind über ihre `*_manifest.json`-
Kette mit dem Sync verbunden. `game/tests/fingerprint_scenario.gd` ist
Helper von sim/duel, kein eigenständiger Runner.

---

## 3. Fehlende und nicht verdrahtete Tests

Vorhandensein ist gut: 16 Suite-Namen in `tests/run_suites.ps1`
(`ValidateSet`), davon 9 in `-Suite all`; GDScript-Suiten in
`game/tests/` (smoke/sim/duel/perf/probe/acceptance/base_defence,
≈ 4.700 Zeilen) plus Python-Checker (balance/assets/controller/artq).
Folgende Lücken sind keine Kleinigkeiten:

| ID | Lücke (Evidenz) | Aufwand | Nutzen |
|---|---|---|---|
| T1 | **Keine CI.** Kein `.github/` (oder Äquivalent) im Tree; alle Verifikation ist lokaler PowerShell-Handlauf auf genau dieser Maschine. Ein zweiter Entwickler/Agent kann „grün“ behaupten, ohne dass je ein fremder Runner die Suites sah. Auch kein Lint: `ruff`/`gdtoolkit` existieren in der lokalen venv, sind aber weder deklariert noch in irgendein Gate verdrahtet (grep: 0 Referenzen im Repo). | M | Hoch |
| T2 | **`-Suite all` ist unvollständig und undokumentiert abweichend.** `run_suites.ps1:110-114` fährt balance/assets/smoke/sim/duel/perf/probe/acceptance/export. `controller` (44 Checks, REQ-F01/F06-Invarianten des eigenen Runners!) und `base_defence` fehlen ohne Begründung im Kommentar; `artq` ist mit Begründung ausgeschlossen (Z. 214–222). Dazu ist die Top-Level-Suitenliste in `docs/BACKLOG.json` („suites“: 7 Namen) veraltet, und `docs/DEV_STATE.json` listet noch einmal anders (11 Einträge). Drei Listen, drei Wahrheiten. | S | Hoch |
| T3 | **Nicht verdrahtete Prüfer.** `tests/validate_assets.py`, `tests/phase03_anatomy.py`, `tests/phase02_gates.py`, `tests/structure_import_check.py`, `tests/smoke_gpu.py` sind Handwerkzeuge ohne Suite-Eintrag. Besonders: `scripts/run_phase03.sh` fährt QA und Anatomy mit `\|\| true` (Z. 45, 48) und echo-maskiert auch Refine-Fehler (Z. 31) — das „Rebuild“-Skript kann mit roten Gates Exit 0 liefern. Der artq-Runner kennt dieses Problem und umgeht es durch Report-Auswertung (`run_suites.ps1:220-244`), das Rebuild-Skript nicht. `docs/DEFINITION_OF_DONE.md:19` verweist zudem auf den falschen Pfad `assets/validate_assets.py` statt `tests/validate_assets.py`. | S–M | Hoch |
| T4 | **Keine Unit-Tests für die Factory.** `pipelines/` (5.693 Zeilen Python) und `scripts/sync_game_assets.py` werden nur über ihre *Outputs* auf dem committeten Tree getestet (assets/artq). `ae_metrics.py` — von 12 Pipeline-Dateien importiert, misst u. a. die Gates, über die Artefakte freigegeben werden — hat keinen einzigen direkten Test. `sync_game_assets.py --check` erkennt fehlende/veraltete Zieldateien, aber **keine zusätzlichen Fremd-PNGs** im Ziel (`check()` Z. 178–192 iteriert nur geplante Operationen; das Pruning existiert nur im Schreibmodus `apply()` Z. 161–168) — eine handkopierte PNG im `game/assets`-Baum fällt durch beide Modi. `scripts/develop.py` (1.215 Z.) ist durch `controller_check.py` punktuell gut abgedeckt (44 Checks), hat aber keine Tests für Prompt-Bau, Task-Selektion-Edge-Cases oder Push-Pfad. | M | Hoch |
| T5 | **Windowed Rendering ist nie verifiziert** — vom Projekt selbst korrekt als PENDING geführt (DEV_STATE P-1/P-2/P-4: Export-Render, frischer Screenshot, Audio-Anhörung). Trotzdem steht REQ-E02 auf `RUNTIME_VERIFIED` und REQ-C01 belegt „render in a match“ per Screenshot-Verweis. Nach der eigenen Definition of Done („at least one match through the normal interactive path“, DEFINITION_OF_DONE.md:32-34) ist das überzogen. Headless PASS ist, wie das Projekt selbst sagt, kein Render-Beweis. | S (ein interaktiver Lauf) | Hoch |
| T6 | **Plattform-Tests fehlen komplett**: kein Web-Build trotz Compatibility-Behauptung (A7), kein Linux/macOS-Lauf, keine Export-Größen-/Speicher-Budgets (Build 128,3 MB aktuell, wachsend durch Audio/Plates). Der Perf-Gate misst nur den Sim-Step bei 24 Units (mean ≤ 2 ms/p95 ≤ 4 ms), keine Framezeit, keine Drawcalls, keine Ladezeit. | M | Mittel |
| T7 | **Die Prüfer selbst sind ungeprüft.** Negativtests existieren nur punktuell (kaputte Daten im Smoke, s. u. Positives in §7). `balance_check.py` hardcodiert „exactly 5 eras / 12 units“ — genau die Zahlen, die der Roadmap-Schritt „10 Ären“ ändern soll; der Checker wird dann ohne Design-Entscheid rot. `bootstrap.ps1` ist auf einer sauberen Maschine **nie** end-to-end gelaufen (REPRODUCIBILITY.md:11-12 sagt das ehrlich) — der wichtigste Reproduzierbarkeits-Beleg fehlt also. | M | Hoch |
| T8 | **Test-Monolithen**: `game/tests/scene_smoke.gd` (1.972 Z., 21 `_test_*`-Funktionen) und `match_sim.gd` (808 Z.) als einzige Heimat von ~30 Requirements. Ein Fehler früh in der Suite oder ein Umbau an einer Stelle macht die Lokalisierung teuer; parallelisierbar ist nichts. Aufspaltung nach Bereichen (data/menu/hud/combat/effects) wäre mit bestehendem Check-Zähler risikoarm möglich. | M | Mittel |

---

## 4. Veraltete / driftende Dependencies

Inventar (Ist): Importscan über alle getrackten `.py` findet als externe
Pakete: Pillow (31 Dateien), numpy (27), scipy (12), torch (1: `smoke_gpu.py`,
ComfyUI-venv), `spriteforge` (1, externes Tool). **`requests` wird von
keinem getrackten Python-Modul importiert** (Netz läuft über `urllib` nach
localhost in `pipelines/phase05_environment.py`) — trotzdem wird es in der
Projekt-venv installiert und in DEPENDENCIES als Dependency geführt.

| ID | Befund (Evidenz) | Aufwand | Nutzen |
|---|---|---|---|
| Dp1 | **Kein Lockfile, keine Manifest-Datei.** Im gesamten Tree gibt es kein `requirements.txt`/`pyproject.toml`/`uv.lock` (0 Treffer). Die einzige „Pin-Liste“ ist Prosa in `docs/DEPENDENCIES.md` plus das `$Pin`-Hashtable in `scripts/bootstrap.ps1:34-49`. Dort sind `scipy`, `numpy`, `requests` (Z. 48) und `torchaudio` (Z. 47) **nackte Namen** — ein frischer Install zieht die jeweils aktuellen Versionen. DEPENDENCIES.md:15 behauptet trotzdem „scipy / numpy / requests \| pinned in tools/venv“, ohne Versionen zu nennen. Gemessen in der lokalen (ignorierten) venv zum Audit-Zeitpunkt: numpy 2.5.5, scipy 1.18.1, requests 2.34.2, Pillow 13.0.0 (= Pin) — plus **undokumentierte** Pakete (ruff 0.17.7, gdtoolkit 4.5.0, radon, PyYAML, colorama, docopt-ng, lark, mando, regex, six …), die im Repo nirgends deklariert oder genutzt werden. Was auf dem Referenzrechner läuft, ist also nicht, was ein frischer Clone bekäme. | S–M | Hoch |
| Dp2 | **ComfyUI-Venv ist upstream-flott.** Installiert wird `tools/comfyui/requirements.txt` am Tag v0.47.5, dessen Schlüssel-Pins selbst Ranges sind (`transformers>=4.50.3`, `safetensors>=0.4.2`, DEPENDENCIES.md:25). Bootstrap klont per `--branch v0.47.5 --depth 1` (Tag, kein Commit-SHA) — eine Tag-Verschiebung oder ein PyPI-Release dazwischen ändert die Installation still. Sprite Forge wird immerhin per Commit-SHA gepinnt und ausgecheckt. | M | Mittel |
| Dp3 | **Widersprüchliche Versionsangaben.** (a) LICENSES.md:12 nennt „PyTorch 2.14.1“, DEPENDENCIES.md:17 und bootstrap.ps1:47 pinnen torch/torchvision 2.9.1/0.24.1+cu128 — in der Projekt-venv ist gar kein torch installiert, also ist eine der beiden Angaben ohne Kontext falsch. (b) Projekt-Python: DEPENDENCIES.md:13 „3.15.2 (system)“, REPRODUCIBILITY.md:67–68 „Python 3.9+“, bootstrap.ps1:107 `python -m venv` (was immer PATH liefert). ComfyUI nutzt parallel CPython 3.12.16. Ein frischer Rechner mit Python 3.12 erfüllt Repro-Doku, verletzt aber die DEPENDENCIES-Angabe — unklar, welcher Stand gemeint ist. (c) LICENSES.md:43 listet generierte Assets nur bis phase04/approved; phase05–08 fehlen. | S | Mittel |
| Dp4 | **Godot-Templates ohne verifizierten Digest** (vom Projekt selbst dokumentiert, DEPENDENCIES.md:62–67): Der erste Fetch konnte die SHA512-Prüfung nicht ausführen; Evidenz damals war Dateigröße. Das Skript wurde danach auf `certutil` umgestellt — aber als Gate bleibt es wirkungslos (S2). | S | Hoch (mit S2) |
| Dp5 | **Modelle werden von externem Tool geladen.** `forge.py setup` zieht Gewichte (FLUX, Qwen-Encoder, VAE, LoRA, BiRefNet, CLIP) in `tools/`; geprüft werden sie in diesem Repo nur über `docs/MODEL_MANIFEST.md` (Größe/SHA per Hand eingetragen). `z_image_turbo_int8_convrot.safetensors` ist als ungenutzt dokumentiert, liegt aber im Setup vor. Kein Dependabot/Renovate, kein Ablaufdatum-Check für irgendeinen Pin. | M | Niedrig–Mittel |

Korrekturpfad (klein): `pip freeze` der laufenden venv als
`requirements.lock.txt` committen, Namen in bootstrap.ps1/DEPENDENCIES auf
dieselben `==`-Versionen ziehen, `requests` streichen oder seinen Nutzer
benennen, PyTorch-Angabe in LICENSES auf den tatsächlichen ComfyUI-Stand
korrigieren, Python-Mindestversion einheitlich festlegen (Code nutzt
u. a. `str | None`-Annotationen und `Path.unlink(missing_ok=)` — 3.9+ aus
der Repro-Doku ist zu optimistisch und ungetestet).

---

## 5. Sicherheit

### Stärken (geprüft, keine Funde)

- **Keine Secrets im getrackten Tree**: Suche nach API-Key-/Token-Privatkey-
  Mustern findet nur das Wort „token“ (Prompt-Tokens) und die Muster-Listen
  selbst. Keine `.env`, keine Schlüsseldateien committet.
- **Netzwerk minimal**: ComfyUI bindet explizit `--listen 127.0.0.1`
  (`scripts/start_comfyui.sh:8`); Spielecode enthält kein HTTP; Python-HTTP
  geht ausschließlich nach `127.0.0.1:8188`.
- **Keine Shell-Injection-Oberfläche in Python**: 11 Dateien nutzen
  `subprocess`, ausnahmslos Listen-Form ohne `shell=True`; kein `eval/exec/
  pickle.load/torch.load` im Tree. GDScript: ein `OS.execute`-Aufruf
  (`game/tests/match_sim.gd:703`, Selbstaufruf des Test-Harness, per
  Export-Exclude `tests/*` nicht im Build) plus `OS.get_environment` nur im
  toten Preview-Code (D1).
- **Controller-Härtung**: `--max-price 0`, Token-/Zeit-Limits, Lock per
  `O_EXCL`, transaktionales Session-Revert nur für angefasste Pfade,
  Secret-Scan vor dem Staging (`develop.py:74-80, 602-632`) — und davon
  44 Checks in `tests/controller_check.py` verifiziert.
- **Datenlayer fail-closed** für Kern-Dateien (A3), keine dynamische
  Codeausführung aus Spieldaten (`load()` nur für feste `res://`-Pfade).

### Befunde

| ID | Befund (Evidenz) | Aufwand | Nutzen |
|---|---|---|---|
| S1 | **Bootstrap lädt ausführbare Binaries ohne Integritätsprüfung.** `scripts/bootstrap.ps1:91,145` zieht uv- und Godot-ZIP per `Invoke-WebRequest`, entpackt (`Expand-Archive -Force`) und führt `uv.exe` anschließend aus (Z. 95, 101, 123–126: `uv python install`, `pip install …`, `forge.py setup` lädt Modelle nach). Es gibt keinen SHA-256-Vergleich gegen die `docs/DEPENDENCIES.md`-Pins — TLS zu GitHub ist die einzige Vertrauensbasis. Wer das Skript auf einem neuen Rechner „wie beschrieben“ startet, führt ungeprüften Fremdcode aus. | M | Hoch |
| S2 | **`fetch_export_templates.ps1` degradiert lautlos auf „Größe genügt“.** Bei fehlgeschlagener Prüfung (Z. 113–115) oder fehlender Prüfsummen-Zeile (Z. 109–111) wird extrahiert und weitergemacht; eine bereits vorhandene (ggf. manipulierte) `SHA512-SUMS.txt` wird als vertrauenswürdig übernommen statt frisch geladen (Z. 91–93). Die eingebaute Schutzschwelle ist nur „< 500 MB = verdächtig“ (Z. 84–87). | S | Hoch |
| S3 | **Export nimmt still Templates aus dem Nutzerprofil.** `scripts/export_windows.ps1:73-77` fällt auf `%APPDATA%\Godot\export_templates\…` zurück — genau die globale Installation, die D56 vermeiden wollte. Ein veraltetes/fremdes Template wird ohne Warnhinweis verwendet; der Build „funktioniert“, ist aber nicht der gepinnte. | S | Mittel |
| S4 | **Controller-Push ohne Repo-/Branch-Prüfung.** `push_if_due`/`push_if_diverged` (`develop.py:670-701`) pushen den aktuellen Branch periodisch und am Run-Ende auf `origin`, geprüft wird nur SHA-Gleichheit nach dem Push — nicht, ob das Remote privat ist, ob der Branch freigegeben ist, oder ob der zu pushende Stand erneut secret-gescannt wurde (Scan läuft nur beim Staging, fünf schmale Muster Z. 74–80: `sk-`, `ghp_`, `github_pat_`, Private-Key-Header, `AKIA`). In Kombination mit `vibe --auto-approve --trust` (Z. 446–448) ist der Controller eine Design-Entscheidung mit Restrisiko: Backlog-Notizen/Prompts sind vertrauenswürdige Eingaben mit Shell-Rechten im Repo. Die Transaktions-/Scope-Guards (Pfad-Budget, Suite-Gate, Revert) begrenzen den Schaden, ersetzen aber keine Push-Freigabe. Empfehlung: Push nur auf erlaubtem Branch + Remote-Privacy-Check per `gh api`, Scan-Muster um gängige Formate erweitern (z. B. `gho_`, generische `password=`-Zuweisungen in `.env`-Dateien — siehe S5). | M | Mittel–Hoch |
| S5 | **`.gitignore` kennt keine Secret-Dateien.** `.env`, `*.pem`, `*.key`, `*.bundle`, `credentials*` fehlen; der Controller committet „geänderte Pfade“ des Arbeitsbaums (nur ignorierte Präfixe wie `tools/` sind ausgeschlossen). Eine lokal erzeugte `.env` mit echtem Secret könnte von einer autonomen Session mitgestaged werden — der schmale Scan (S4) fängt generische Passwörter nicht. | S | Hoch |
| S6 | **`stop_all.sh` killt ohne Identitätsprüfung.** Es beendet die PID aus `reports/comfyui.pid` (PID-Reuse nach Neustart möglich) und hilfsweise **jeden** Prozess, der auf Port 8188 lauscht (Z. 10–11). Lokal begrenzt, aber ein fremder Prozess auf 8188 wird ohne Nachfrage beendet. `cleanup.sh:7` löscht per `find .` auch unter `tools/` (26 GB Baum) nach `__pycache__` — langsam, aber harmlos; `backup_git_bundle.sh` nutzt sauber gequotete Temp-Pfade mit `trap … rm -rf`. | S | Niedrig |
| S7 | **Naive Argument-Quotierung in PowerShell-Runnern.** `tests/run_suites.ps1:47` und `scripts/export_windows.ps1:42` fügen Argumente per String-Join mit einfacher Quote-bei-Leerzeichen zusammen. Pfade mit Anführungszeichen brächen die Kommandozeile. Eingaben sind lokale, vertraute Pfade — praktische Ausnutzbarkeit gering, Robustheit gegen `'`/Unicode in Pfaden aber nicht gegeben. Alle Dokumentationen verlangen zudem `-ExecutionPolicy Bypass` — für ein privates lokales Projekt akzeptabel, sollte aber als bewusster Schritt mit „nur dieses Skript“ benannt sein. | S | Niedrig |
| S8 | **Asset-/IP-Exposition im Build.** PCK unverschlüsselt (`encrypt_pck=false`), `all_resources` (A6): Wer die EXE hat, kann Modelle/Plates/Audio praktisch verlustfrei extrahieren. Für ein proprietäres, nicht-OSS-Projekt ist das die zentrale kommerzielle Schutzfrage — keine Schwachstelle im klassischen Sinn, aber eine ungetroffene Entscheidung. (Godot-„Encryption“ ist ohnehin nur Hürde, keine Kryptografie-Garantie; die Entscheidung gehört dem Owner.) | M (Entscheid + ggf. Filter) | Mittel |
| S9 | **Maschinen-Pfade in committeten Dateien** (niedrige Privacy-Relevanz, Portabilitäts-Störung): `docs/BACKUP_AND_RECOVERY.md:10,54` und `assets/phase07/audio/GODOT_INTEGRATION.md:35` nennen absolute `C:\Users\jensg\…`-Checkout-Pfade; Phase-02-Manifeste enthalten Backslash-Pfade (`assets\phase02\…`). | S | Niedrig |
| S10 | **Kein `SECURITY.md`, kein Root-`LICENSE`** — beides ist für ein privates Repo mit proprietärem Status vertretbar und in LICENSES.md/THIRD_PARTY_NOTICES begründet (Wording laut LICENSES.md:77 vom Owner **nicht** geprüft). Als Hinweis vermerkt, nicht als Defekt gewertet. Die bei REQ-H03 bewusst nicht wiederholten 102 Godot-Drittrechte verweisen korrekt auf `Engine.get_copyright_info()`. | S | Niedrig |

Kein Befund zur Laufzeit des Spiels selbst (Offline-Singleplayer, kein
Multiplayer, keine User-Accounts): Die verbleibende „Angriffsfläche“ ist
die Toolchain (S1/S2) und der autonome Controller (S4), nicht das Spiel.

---

## 6. README- und Doku-Lücken

`README.md` (119 Zeilen) ist der erste Kontakt für jeden — auch jeden
Agenten — und beschreibt einen Stand, den es seit Phase 03 nicht mehr gibt.
Befunde in der Reihenfolge ihrer Schadwirkung:

| ID | Lücke / Widerspruch (Evidenz) | Aufwand | Nutzen |
|---|---|---|---|
| R1 | **Selbstwiderspruch zur Art-Abnahme.** Z. 25: „No individual asset is approved for the game and `game/` loads none of it.“ Z. 48–56 derselben Datei: „The game is playable now… 20 of 60 unit cycles are human-accepted“ — und sicher ist Letzteres richtig (verifiziert: 20 ACCEPTED / 40 PROVISIONAL in `human_acceptance_phase03.json` und `units_manifest.json`). Die Status-Tabelle (Z. 16–20) endet bei „03-rev“; Alpha 0.1, Milestones bis M, Version 0.3.0 (`game/project.godot:9`), 128-MB-Build kommen nicht vor. | S | Hoch |
| R2 | **Provenienz pauschal falsch.** Z. 3–5: „with locally generated original cartoon art“. Die fünf Battlefield-Plates stammen aus einer externen Auslieferung mit gehostetem Modell (`origin: external_cloud` in den Manifesten; `DEV_STATE.json` OA-3 führt das als offene Owner-Entscheidung: „that sentence does not cover them“). Gleiches gilt für den Satz in `docs/LICENSES.md:31`. Solange OA-3 offen ist, überzeichnet die README eine Herkunftsaussage — mit möglicher Store-Disclosure-Relevanz (LICENSES.md:33 nennt das selbst). | S (Formulierung) / Owner-Entscheid (Inhalt) | Hoch |
| R3 | **Keine Steuerung, keine Voraussetzungen, kein Export-Weg.** (a) Nirgends: Wie spielt man (Kürzel 1–?, Pause, Settings)? Die Anleitung existiert nur im Spiel-HUD. (b) Systemvoraussetzungen fürs **Spielen** (nichts nötig außer dem Build) und für die **Factory** (Win11/PS 5.1+, Git, Python-Version — widersprüchlich, Dp3; 8-GB-VRAM-GPU und ~26 GB `tools/` nur für Pipeline) sind vermischt bzw. fehlen. (c) Der Weg zur EXE fehlt: `fetch_export_templates.ps1` + `export_windows.ps1` werden im Quick-Start nicht erwähnt; stattdessen steht dort der GPU-Generierungs-Flow, als wäre er nötig, um zu spielen. (d) Kein Troubleshooting (fehlendes Godot/Python, `tools/` nicht vorhanden, `bash` aus Git-Bash). (e) „Linux/macOS“ aus AGENTS.md kommt in der README nirgends vor — zu Recht, denn es gibt keinen getesteten Weg (A7), aber die Lücke wird nicht ausgesprochen. | S–M | Hoch |
| R4 | **Falsche und fehlende Verweise.** Doc-Tabelle Z. 111 verlinkt `docs/GAME_DESIGN.md` — die Datei heißt `docs/GAME_DESIGN_DOCUMENT.md`. Die laut AGENTS.md verbindlichen Einstiege `docs/DEV_STATE.json`, `docs/BACKLOG.json`, `docs/PRODUCT_REQUIREMENTS.md`, `docs/DEFINITION_OF_DONE.md` fehlen in der README komplett; ebenso `CONTEXT_HANDOVER.md`, `GOLDEN_MATCH.json`, `REPOSITORY_REGISTRATION_PLAN.md`. Die Layout-Übersicht (Z. 35–42) kennt nur phase02/03/04 + approved; phase021/05/06/07/08, `spriteforge_styles/`, `spriteforge.json` und `game/data/rigs/` (D3) fehlen. Die für Beitragende wichtigste Regel — Art nur über `sync_game_assets.py`, nie per Hand kopieren — steht nicht in der README, nur in AGENTS.md. | S | Mittel–Hoch |
| R5 | **Kein Versions-/Gesundheitsstand.** Version, Build-Pfad/-Größe, „zuletzt verifiziert am …“, bekannte Einschränkungen (Blocker BL-2 `base_medieval`-Footprint, 40/60 Cycles PROVISIONAL, Windowed-Render PENDING, Audio nie angehört) fehlen. Eine Leserin kann nicht zwischen „ spielbare Alpha“ und „Phase-03-Snapshot“ unterscheiden — die Datei selbst schwankt zwischen beiden (R1). Auch Accessibility-Stärken (Text-Legende, reduzierte Bewegung, umschaltbare Effekte) werden nicht als Feature genannt; der datengetriebene Tuning-Weg („Ändere `game/data/*.json`“, S. 40+) — das Verkaufsargument des Projekts — wird nur implizit über Architektur-Doku erklärt. | S | Mittel |
| R6 | **Doku-Drift als Multiplikator.** ARCHITECTURE.md (A5), LICENSES.md (Dp3) und REPRODUCIBILITY.md (Z. 21 „phase02/03/04“, Z. 67 Python 3.9+) wiederholen README-Fehler an zweiter und dritter Stelle. Weil `tests/asset_integrity.py` die Art-Bible-Gates gegen die Doku prüft (vorbildlich), aber **keine** Suite README/ARCHITECTURE/DEPENDENCIES gegen den Tree prüft, driftet alles außer der Art-Bible unbeobachtet. Ein billiger „docs-are-true“-Check (Dateiexistenzen aus README-Tabelle, Era-/Unit-Zahlen aus JSON vs. ARCHITECTURE-Behauptungen) hätte R1/R4/A5 verhindert. | M | Hoch |

---

## 7. Empfohlene Reihenfolge

**Schritt 0 — Basis klären (vor allem anderen).**
`master` (46 Commits voraus) in diesen Branch integrieren oder den Audit
auf `master` wiederholen, damit keine Maßnahme auf `7a28cb6` erbracht wird,
die es dort schon gibt. (Aufwand M, Nutzen Hoch.)

**Schritt 1 — Quick Wins, ein Tag (alle S).**
README R1/R2-Formulierung nach aktuellem Stand korrigieren (OA-3 als
offene Frage benennen statt zu behaupten), falschen Doc-Link R4 fixen,
`.gitignore`-Secret-Muster S5, `%APPDATA%`-Fallback S3 entfernen/warnen,
Template-Fetch fail-closed S2, `revert_work()` D5 löschen, Preview-Cluster
aus dem Export-Filter A6/D3 nehmen, Backlog-Suitenliste T2 angleichen,
REQ-J01-Orphan in DEV_STATE entfernen (einziges Requirement ohne Definition,
Task und PRD-Eintrag), LICENSES-PyTorch Dp3(a) korrigieren.

**Schritt 2 — Reproduzierbarkeit (2–4 Tage, M).**
Lockfile aus der laufenden venv (Dp1), Bootstrap-Hashprüfung S1,
Python-Versionen vereinheitlichen, `-Suite all` um `controller` ergänzen
oder die Ausnahme wie bei artq begründen (T2), CI für
balance/assets/controller (T1) — ein Windows-Runner, der gepinntes Godot
per Hash lädt; Kosten-/Runner-Frage ist Owner-Entscheid (keine bezahlten
Dienste ohne Freigabe). `validate_assets`/`anatomy` als Suites verdrahten
und `run_phase03.sh`-Maskierung entfernen (T3). Ein interaktiver
Windowed-Lauf für T5 mit Screenshot in `reports/` (nach D67 explizit
interaktiv, nicht aus dem Hintergrund-Controller).

**Schritt 3 — Struktur (1–3 Wochen, L, nur hinter Suites).**
`battle.gd` inkrementell zerlegen (A1: `Fighter` herauslösen, View-Builder
und Effekte als eigene Einheiten, Teamfarben nach `palette.json` A8),
`scene_smoke.gd` nach Bereichen splitten (T8), Fixture-Tests für
`ae_metrics`/`sync_game_assets` inkl. Fremd-PNG-Detektion (T4),
`phase02_generate.py` generalisieren und Phase-01/02-Cluster archivieren
(D1–D3, D7). Asset-Duplikate D6 und Factory-Konsolidierung A4 nur nach
Owner-Entscheid zu LFS/Build-Time-Sync.

**Owner-Entscheidungen, die dieser Audit nicht fällen kann:**
OA-3 (Provenienz-Wording für externe Plates), S8 (PCK-Verschlüsselung als
IP-Schutz vs. Aufwand), D6 (245-MB-Tree akzeptieren, LFS migrieren oder
Sync-Ziele ent-committen), CI-Runner/Kosten, Umgang mit dem stale
Integrations-Branch (B0).

---

## Anhang: Zahlen und Inventar

- **Dateien nach Typ (getrackt):** PNG 2.030 (116,8 MB), WAV 398 (109,0 MB),
  GIF 395 (16,1 MB), JSON 157, Python 48 (11.895 Zeilen: pipelines 27/5.693,
  scripts 6/2.375, tests 15/3.827), GDScript 30 (10.913 Zeilen inkl. Tests),
  Markdown 37. Code (`*.gd/*.py/*.ps1/*.sh`) = 91 Dateien ≈ 1,9 MB; Binär =
  2.827 Dateien ≈ 242 MB. Das Repo ist zu 99 % Asset-Archiv nach Bytes.
- **Größte Code-Dateien:** `game/scripts/battle.gd` 2.099 Z.,
  `game/tests/scene_smoke.gd` 1.972 Z., `scripts/develop.py` 1.215 Z.,
  `game/tests/match_sim.gd` 808 Z., `game/scripts/hud.gd` 761 Z.,
  `game/tests/duel.gd` 709 Z.
- **Größte Asset-Stränge:** `assets/phase03` 1.476 Dateien,
  `game/assets/units` 577, `assets/phase07` 202 (Audio), `game/assets/audio`
  199, `assets/phase02`+`game/assets/phase02` zusammen mit phase021 ≈ 240
  „phase02*“-Dateien / 10,7 MB.
- **Suites:** 16 Namen in `run_suites.ps1`, 9 in `all`, 7 in der
  (veralteten) BACKLOG-Liste, 11 zuletzt in DEV_STATE berichtet.
  Nicht in `all`: `controller`, `artq`, `base_defence`, `probe_*`
  (Teilprobes). Ohne Runner-Eintrag: `game/tests/capture.gd`,
  `game/tests/ui_layout_dump.gd` (Handwerkzeuge),
  `tests/validate_assets.py`, `tests/phase03_anatomy.py`,
  `tests/phase02_gates.py`, `tests/structure_import_check.py`
  (manuell, REQ-M01), `tests/smoke_gpu.py`, `tests/phase03_stress.py`,
  `tests/phase03_perf.py`, `tests/phase021_*.py` (Benchmarks).
  `tests/phase03_select.py` ist trotz Ablageort ein Pipeline-Schritt
  (Kandidatenwahl), kein Prüfer.
- **Bookkeeping-Drift (klein, aber symptomatisch):** `REQ-J01` nur in
  DEV_STATE (`NOT_STARTED`), ohne Definition/Task; `docs/BACKLOG.json`
  Suites-Liste veraltet (T2); DEV_STATE `currentTask: T-K05`/`currentMilestone: L`
  am Stand von `7a28cb6` bereits von den Commits `488f3c9` (Icon/Glyphs
  gelandet, Export-Re-Run ausstehend) und `9e1aae9` (Strukturen) überholt;
  Requirements-Zähler in DEV_STATE enthält den `_about`-String als
  Pseudo-Eintrag (für Konsumenten wie `develop.py` gefiltert, für Leser
  verwirrend).
- **Positives der Datenebene** (zur Einordnung der Backend-Befunde):
  `game/data/` enthält 14 JSON-Dateien mit `_about`-Vertragskopf je Datei;
  `balance_check.py` (328 Checks) und `asset_integrity.py` (666) decken
  Roster, Gate-Gleichheit mit der Art-Bible und die Sync-Grenze ab;
  `GOLDEN_MATCH.json` + LF-Pinning in `.gitattributes` schließen den
  bekannten CRLF-Hash-Fall (D75) sauber.
