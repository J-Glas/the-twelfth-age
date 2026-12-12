# AUDIT — Age Evolution

**Datum:** 2026-12-12 · **Gegenstand:** HEAD `742a457` (Branch `integration/art-1c35567`, Arbeitsbaum sauber)
**Auftrag:** Architektur, tote Dateien, fehlende Tests, veraltete Dependencies, Sicherheit, README-Lücken — priorisiert, mit Aufwand und Nutzen.
**Änderungen durch diesen Audit:** keine außer dieser Datei.

## Methode und Grenzen

- Deterministischer Scan: Engineering Health Audit `scan --mode standard`
  (Run `20261212-142822`, Bericht außerhalb des Repos unter
  `~/.agents/audits/age-evolution-art-int-19d9e0/runs/20261212-142822/report.md`)
  plus gitleaks 8.30.1, syft 1.57.2, osv-scanner 2.7.1.
- Manuelle semantische Prüfung: vollständiges Datei-Inventar (3.306 getrackte Dateien),
  Referenzsuche für jede Szene/jedes Skript, Import- und Security-Greps (nur Fundstellen,
  keine Inhalte), Abgleich README/ARCHITECTURE/DEPENDENCIES gegen `DEV_STATE.json`,
  `BACKLOG.json` und die tatsächlichen Daten in `game/data/`.
- **Nicht ausgeführt:** Die Projektsuiten wurden in diesem Audit nicht erneut gelaufen
  (einige schreiben getrackte Reports; der Export-Lauf dauert ~7 min). Letzte belegte
  Ergebnisse: `docs/DEV_STATE.json` vom 2026-12-10 (smoke 847, sim 85, balance 328,
  assets 686, export 20 u. a. PASS). Frische Werte sind also `NOT VERIFIED` (Stand 2026-12-10).
- Keine Prüfung der GitHub-Sichtbarkeit des Remotes (lokaler Clone kann „private" nicht belegen).

### EHA-Ergebnis eingeordnet (60/100, „C")

Die 145 Findings bestehen aus 112 Complexity-Hinweisen (überwiegend
`main()`-Funktionen der Artefakt-Pipelines, siehe AR-04), 34 geschluckten Exceptions,
15 Test-Info-Hinweisen und **3 „Highs", die nach Gegenprüfung falsch sind**:
`urllib` (`pipelines/phase05_environment.py:24`) und `importlib`
(`tests/asset_integrity.py:23`, `tests/controller_check.py:27`) sind Stdlib, keine
undeklarierten Dependencies. Ebenso falsch-positiv: „Netzwerk ohne Timeout"
(`phase05_environment.py:37,45,116` übergibt `timeout=` explizit; Ziel ist
`http://127.0.0.1:8188`). Gravierender ist die Gegenrichtung: `tests`, `build`,
`dependencies` = `NOT APPLICABLE`, weil der Scanner Godot/PowerShell nicht kennt —
sein `release-ready = PASS` ist damit **kein** Release-Freigabe-Beleg (siehe T-07).

## Stärken (belegt, nicht behauptet)

- Deterministische Suiten mit Golden Match (`docs/GOLDEN_MATCH.json`), Duel-Matrix und
  plattformstabiler Hash-Kanonik (`.gitattributes:68-69`, D75) — Refactoring hat ein Sicherheitsnetz.
- Fail-closed bei defekten Spieldaten (`game/scripts/fatal_data.gd`, REQ-H05), Pause-Guards,
  getrennte FX-/Sim-RNG (REQ-H01, durch `probe_*`/`acceptance` belegt).
- Keine Secrets im Repo (gitleaks PASS, 0 Treffer); kein `shell=True`, `os.system`, `eval/exec`,
  `pickle` oder unsicheres YAML in 50 Python-Dateien; `subprocess` durchgehend als Argv-Liste;
  Netzwerk nur gegen `127.0.0.1` (ComfyUI), keine `0.0.0.0`-Binds.
- null TODO/FIXME/HACK im gesamten Tree; Herkunfts-Manifeste pro Artefakt (`origin`-Feld,
  SHA-Listen), menschliche Freigabe strikt von Skripten getrennt.
- Kern-Pins aktuell: Pillow 13.0.0 ist die neueste PyPI-Version (2026-10-16),
  Godot 4.7.2 die neueste Patch-Version der 4.7-Linie.
- `.gitignore` wirkt: 0 getrackte `*.import`, 0 getrackte Export-Binaries, `tools/` (26 GB)
  und `assets/generated/` außerhalb von Git.

---

## Priorisierte Findings

Aufwand: **S** ≤ ½ Tag · **M** 1–3 Tage · **L** > 3 Tage. Nutzen = Risikosenkung × Reichweite.

### P1 — zuerst angehen (hoher Nutzen, geringer Aufwand)

| ID | Finding | Beleg | Aufwand | Nutzen |
|---|---|---|---|---|
| A-01 | **Bootstrap lädt Binaries ohne Integritätsprüfung.** uv- und Godot-ZIP werden per `Invoke-WebRequest` geladen und sofort entpackt/ausgeführt — kein SHA256/Hash-Vergleich. Potenzielle Kompromittierung etabliert sich bei der Installation dauerhaft auf der Maschine. | `scripts/bootstrap.ps1:91,145` | S | Hoch |
| A-02 | **Kein Dependency-Manifest/Lockfile.** `scipy`, `numpy`, `requests` (Projekt-venv) und `torchaudio` (Comfy-venv) sind unpinned; das Projekt-venv entsteht mit dem zufällig vorhandenen System-Python (`python -m venv`, `bootstrap.ps1:107`, Doku behauptet 3.15.2). Folgen: frische Installation ≠ geprüfter Stand (Ist: scipy 1.18.1, numpy 2.5.5, requests 2.34.2); osv-scanner kann keine CVE-Prüfung laufen lassen (`NOT APPLICABLE`); die tatsächlich installierte venv enthält zusätzlich *nicht deklarierte* Pakete (gdtoolkit, ruff, radon, PyYAML). | `bootstrap.ps1:47-48`, `docs/DEPENDENCIES.md:42`; kein `requirements.txt`/`pyproject.toml` im Repo | S | Hoch |
| A-03 | **`-Suite all` ist nicht „all".** `all` umfasst 9 der 17 definierten Suiten. Ausgeschlossen: `controller` (44 Checks, reine Python-Loads), `artq` (bewusst, dokumentiert), `base_defence`, `probe_pause/probe_turret/probe_xp` (nur über `-Only`-Filter), `fresh_import_check.py` (Cold-Import — die realistischste Prüfung) und `structure_import_check.py`. README:68 präsentiert `-Suite all` als *die* Verifikation. Wer „all = grün" liest, übersieht Controller-Invarianten und Cold-Import. | `tests/run_suites.ps1:110-114`, `README.md:68` | S | Hoch |
| A-04 | **README und ARCHITECTURE.md sind sachlich überholt und widersprechen dem Code.** README:25 „`game/` loads none of it" vs. spielbar mit synchronisierten Assets (README:48–56); Statustabelle endet bei Phase 03-rev (Ist: Milestone L, Alpha-Stand); Layout nennt nur `phase02–04` (Ist: bis `phase08` plus `spriteforge_styles/`); Architektur behauptet 10 Ages/40+ Units/30+ Strukturen/`techs.json` (Ist, gezählt: 5 Eras, 12 Units, 5 Strukturen, keine Tech-Datei) und „Audio absent by design" (`ARCHITECTURE.md:55`, Ist: 190-Cue-Soundscape, REQ-L06); der „only path `assets/approved/`" (`ARCHITECTURE.md:59,86`) ist durch den mehrphasigen Sync ersetzt. Da dieses Projekt Doku als Source of Truth behandelt, ist Drift hier ein Defekt, kein Kosmetikthema. | `README.md:22-56`, `docs/ARCHITECTURE.md:10-14,55,59,86` vs. `game/data/*.json` | S–M | Hoch |
| A-05 | **Herkunftsbehauptung vs. externe Plates (bereits OA-3).** README/AGENTS sagen „all art locally generated mit Apache-2.0/MIT-Modellen"; die fünf Schlachtfeld-Plates stammen von einem gehosteten Service (`origin: external_cloud` in `game/assets/art_manifest.json`). Die ehrliche Herkunft ist im Manifest belegt, die Projekt-Eigenbehauptung deckt sie nicht — vor jeder Veröffentlichung Owner-Entscheidung nötig (Positionierung/Lizenz). Kein Code-Thema, aber Release-Blocker für die öffentliche Selbstdarstellung. | `docs/DEV_STATE.json` OA-3, `README.md:3-5` | S (Wording) | Hoch (bei Release) |
| A-06 | **Windowed Rendering ist bis heute nicht verifiziert.** `scripts/verify_export.ps1 -Interactive`, Screenshot und Audio-Anhörung stehen als `PENDING` (P-1/P-2/P-4) im Ledger. Die eigene Definition of Done verlangt pro Milestone einen interaktiven Durchlauf; headless PASS ist ausdrücklich *kein* Beleg, dass das Spiel zeichnet. Dies ist die größte einzelne Evidenzlücke für „spielbar". | `docs/DEV_STATE.json` pending P-1/P-2/P-4 | S (eine Owner-/Agent-Session mit `-Interactive`) | Hoch |
| A-07 | **Branch-Auseinanderlauf.** Geprüft wird auf `integration/art-1c35567` — 8 Commits vor / 1 hinter `origin/master`; lokales `master` ist 43 Commits zurück, dazu existiert ein fremdes `origin/devin/release-kit` und eine zweite Worktree (`integration/codex-recovery`). Ohne dokumentiertes Integrationsmodell (README schweigt zum Branch-Workflow) droht stiller Merge-Verlust — genau das Muster, das REQ-M03 bereits als offenes Thema führt. | `git rev-list` (s. o.), `docs/PRODUCT_REQUIREMENTS.md` REQ-M03 | S (Modell dokumentieren + aufräumen) | Hoch–Mittel |

### P2 — Architektur & Tests (mittlerer Aufwand, spürbarer Nutzen)

| ID | Finding | Beleg | Aufwand | Nutzen |
|---|---|---|---|---|
| AR-01 | **`battle.gd` ist ein God Object:** 2.099 Zeilen, 116 Funktionen — Simulation, Ökonomie, KI, Spawning, Effekte, Struktur-/Feedback-Zeichnung in einer Datei. `hud.gd` ruft ~25 Battle-Methoden direkt auf, Battle ruft 4× zurück in die HUD. Jede Änderung berührt zwangsläufig das Gesamtspiel. Abmilderung: Golden Match + `sim`/`duel` machen eine schrittweise Zerlegung (Economy / AI / Combat / Presentation) messbar sicher. | `game/scripts/battle.gd`, `game/scripts/hud.gd` (Counter-Analyse) | L (inkrementell, hinter Golden Match) | Mittel–Hoch |
| AR-02 | **Test-Monolith:** `scene_smoke.gd` hat 2.173 Zeilen; die längste Funktion (`_test_generated_art`) 287 Zeilen. Fehler lokalisieren heißt die halbe Datei lesen; neue Checks verlängern Monolithe statt Suites. | `game/tests/scene_smoke.gd` | M | Mittel |
| AR-03 | **Vierfach kopierter Harness-Block** in `tests/run_suites.ps1` (duel/base_defence/perf/controller: identisches „fehlt → BLOCKED"-Muster, je ~13 Zeilen). Eine Suiten-Liste mit generischem Runner ersetzte das ohne Verhaltensänderung. | `run_suites.ps1:147-213` | S | Niedrig–Mittel |
| AR-04 | **Komplexität konzentriert sich im Gate-Code selbst.** EHA: `tests/phase03_qa.py` `cycle_qa` Komplexität 136, `tests/balance_check.py` `main` 80 (270 Zeilen), `tests/asset_integrity.py` `main` 76 (192 Zeilen), `scripts/develop.py` `_run_loop` 52 (211 Zeilen, 8× geschluckte Exceptions), `sync_game_assets.py` `plan_art` 29. Für die einmaligen Evidence-Skripte ist das vertretbar; für Checker, Sync und Controller ist es das zentrale Wartbarkeitsrisiko — diese Dateien entscheiden über PASS/FAIL und Repo-Integrität. Empfehlung: nur diese vier behandeln, Rest als akzeptiertes Risiko vermerken. | EHA-Befunde §8 (IDs EHA-QUA-1f68c23f, -e967c519, -97dbf026, -4590c767, -036318fa) | M | Mittel–Hoch |
| T-01 | **Keine Unit-Tests für Python-Module.** Die 50 Python-Dateien werden von Checkern *benutzt*, aber die kritischen Bibliotheks-Funktionen (`sync_game_assets.plan_art` — die einzige Grenze, über die Artefakte ins Spiel gelangen; `ae_structure_contract.judge`) haben keine isolierten Tests. Ein Defekt dort produziert falsche PASS/FAIL in allen Suiten. | `scripts/sync_game_assets.py`, `pipelines/ae_structure_contract.py`; kein `pytest`/`unittest` | M | Hoch–Mittel |
| T-02 | **Installierte Lint-Tools laufen nicht.** gdtoolkit, ruff und radon sind in der venv vorhanden, aber weder verdrahtet noch konfiguriert (keine `.editorconfig`, kein Ruff-/gdlint-Aufruf in Suiten oder CI). EHA bestätigt: lint/typecheck = `NOT APPLICABLE`. Als beratende (nicht blockierende) Suite `lint` einhängen. | `pip list` der venv; `tests/run_suites.ps1` | S | Mittel |
| T-03 | **Bootstrap nie end-to-end verifiziert** (Eigenangabe `bootstrap.ps1:16-20`: „NOT executed end-to-end on a clean machine"). − Dazu ist der Hash-Schritt des Template-Fetches beim Erstlauf fehlgeschlagen und der Beweis nur über exakte Byte-Größe geführt (`docs/DEPENDENCIES.md:62-67`). Ein Clean-Room-Lauf in ein Temp-Verzeichnis (ohne Modelle, nur `-Step tools`) schließt A-01/A-02-Gegenprobe und diese Lücke zugleich. | `scripts/bootstrap.ps1`, `docs/DEPENDENCIES.md:62-67` | M | Hoch |
| T-04 | **Suiten außerhalb von `all` brauchen einen festen Platz.** Siehe A-03: `controller` gehört in `all` (billig, Python-only); `fresh_import_check` und `structure_import_check` mindestens als dokumentierte Pflicht vor Release/Artefakt-Integration. | `tests/fresh_import_check.py`, `tests/structure_import_check.py` | S–M | Mittel–Hoch |
| T-05 | **Render-Performance ungemessen.** Die `perf`-Suite misst nur den Simulations-Schritt (0,36 ms Mittel); ob der Compatibility-Renderer bei voller Population mit allen Partikeln/Effekten im Budget bleibt, ist unbelegt. | `game/tests/perf.gd`, `docs/DEV_STATE.json` performance | M | Niedrig–Mittel |
| T-06 | **EHA meldet falsche Sicherheit.** Wegen fehlendem Test-/Build-Kommando sind die Gates `NOT APPLICABLE`, der zusammengesetzte Gate `release-ready` aber `PASS`. Bei einem künftigen Scan ist dieser PASS irreführend. Abhilfe: `.eha/config.json` mit `commands` auf `run_suites.ps1` zeigen lassen (siehe T-07). | EHA-Report §4 | S | Mittel |
| T-07 | **Kein CI.** (Siehe P2 unten — zusammen mit A-07 zu entscheiden.) | — | M–L | Mittel |

### P2b — Sicherheit im Detail

| ID | Finding | Beleg | Aufwand | Nutzen |
|---|---|---|---|---|
| S-01 | **Release-Preset enthält Dev-Oberfläche.** `export_filter = "all_resources"` bei einzigem Ausschluss `tests/*`: Damit landen `scenes/main.tscn` (Phase-01-Platzhalter, nur `print`), `preview.tscn` und `phase02_preview.tscn` samt `skeletal_rig.gd` im Spiel-Pack. `scripts/verify_export.ps1` prüft den Pack-Inhalt nicht auf Ausschlüsse. Umfang klein, aber es ist ausgelieferte, nie getestete Angriffs-/Fehlerfläche und widerspricht dem erklärten Release-Schnitt („ships the former, never the latter"). Fixes: `exclude_filter` um `scenes/preview*`, `scenes/phase02_preview*`, `scenes/main.*` erweitern + Packlisten-Assert in der Export-Suite. | `game/export_presets.cfg:9-11`, `game/scenes/main.gd:3-6` | S | Mittel |
| S-02 | **Modell-Downloads über mutable `main`-URLs.** `docs/MODEL_MANIFEST.md` verlinkt HuggingFace-`resolve/main`-Pfade; ein stiller Austausch der Dateien bliebe unbemerkt, obwohl SHA256-Werte dokumentiert sind — der Bootstrap vergleicht sie nicht (Forge-`setup` lädt eigenständig). Vor externer Weitergabe Revisionen pinnen und Hashes im Bootstrap/Doctor prüfen. | `docs/MODEL_MANIFEST.md:26-32`, `scripts/bootstrap.ps1:151-156` | S | Mittel |
| S-03 | **Debug-Konsole im Release.** `debug/export_console_wrapper=1` im einzigen Preset; `encrypt_pck=false`. Für einen privaten Prototyp vertretbar; auf die Release-Checkliste vor Publikum: Wrapper aus, dann ggf. PCK-Verschlüsselung als Hürde (kein echter Schutz) bewusst entscheiden. | `game/export_presets.cfg:17,25` | S | Niedrig (jetzt) |
| S-04 | **`-ExecutionPolicy Bypass` ist Normalität geworden** (35 Fundstellen in Doku/Skripten). Lokal ohne Admin-Kontext vertretbar; der Bootstrap-Header nutzt bereits `pwsh -File`. Empfehlung für README: Bypass nur für den eigenen Aufruf nennen, nicht als Dauerzustand. | u. a. `README.md:68,74,77` | S | Niedrig |
| positiv | **Keine echten Security-Findings im Code:** 0 Secrets (gitleaks), keine Shell-Injection-Muster, `OS.execute` nur im Test-Harness (`game/tests/match_sim.gd:703`, per Fingerprint-Vergleich über Prozesse, nicht exportiert), ComfyUI fest auf `127.0.0.1:8188`, Zeitlimits überall gesetzt, Controller mit `--max-price 0` und Pfad-Budget (T-J06/T-J07, per `controller`-Suite belegt). Remote-Sichtbarkeit „private" ist vom Clone aus **nicht verifizierbar** — einmalig per `gh repo view --json visibility` belegen und im Release-Report vermerken. | div. (s. Methode) | S | — |

### P3 — tote Dateien, Dependencies, Dokumentationsreste

**Tote bzw. unreferenzierte Dateien** (Referenzsuche über alle getrackten Textdateien; falsch-positive Kandidaten wurden per `class_name`-Suche ausgeschlossen):

| Datei | Urteil | Beleg |
|---|---|---|
| `game/scenes/main.tscn` + `main.gd` | **Tot.** Phase-01-Platzhalter („Real gameplay starts in Phase 02"), 6 Zeilen `print`. Wird mit exportiert (S-01). Löschen oder ins Archiv. | `main.gd:3`; nur Doku-Altlasten referenzieren sie |
| `pipelines/phase03_gallery.py` | **Vermutlich abgelöst** (0 externe Referenzen; nur der eigene Docstring). Vor Löschen gegen `run_phase03.sh` bestätigen. | Referenzsuche = 0 |
| `pipelines/phase06_evidence.py` | dito (0 externe Referenzen). | Referenzsuche = 0 |
| `pipelines/postprocess.py` | Von keinem Skript importiert/aufgerufen (Idle ruft `phase021_refine.py:36`); `ARCHITECTURE.md:58` nennt ihn noch im Fluss. Entweder als Archiv markieren oder Doku korrigieren. | Grep über `pipelines/`, `scripts/` |
| `game/scenes/preview*`, `phase02_preview*`, `game/scripts/skeletal_rig.gd` | Kein Dead Code im engeren Sinn (Rig-Vorschau, in der Asset-Pipeline-Doku verlinkt), aber **Dev-Werkzeug, gehört nicht ins Produkt-Pack** (S-01). Entscheidung: behalten + ausschließen, oder nach `tools/` verschieben. | `docs/ASSET_PIPELINE.md`-Referenzen |
| `game/tests/capture.gd` | Absichtlich manuell (fenstergebunden, daher nie in `run_suites`); legitimes Werkzeug für P-2. Nur dokumentieren (steht im Kopfkommentar, nicht in README/run_suites). | `capture.gd:9-11` |
| `AUTONOMOUS_RUN_REPORT.md`, `REPOSITORY_SETUP_REPORT.md` (Root) | Historische Berichte im Root statt in `reports/`; leicht verwechselbar mit aktueller Doku. | Root-Listing |
| `assets/phase05/`-Plates | Dokumentiert behalten (BL-1: durch Phase 06 ersetzt, nicht gelöscht). Kein Handlungsbedarf außer der Größenentscheidung unten. | `docs/DEV_STATE.json` BL-1 |

**Ausdrücklich *nicht* tot** (Basename-Suche allein täuschte): `game/scripts/palette_layer.gd`
(lebendig via `class_name PaletteLayer`, `battlefield_background.gd:362`) und
`game/scripts/roster_card.gd` (`class_name RosterCard`, `hud.gd:672`, in `scene_smoke` geprüft).
Jede Löschliste muss `class_name`/`preload`-Pfade einbeziehen.

**Größe/Duplizierung:** 262 MB getrackte Inhalte, `.git`-Pack 308 MiB (8.073 Objekte).
Jedes synchronisierte Artefakt liegt zweifach im Repo (Staging `assets/phase0X/` +
`game/assets/`, stichprobenhaft SHA-identisch, z. B. Musik-Loops); `phase03` allein 1.476 Dateien.
Das ist für den Review-Workflow als Entscheidung dokumentiert — als *Entscheidung* festhalten
(kostenbewusst akzeptiert) statt still wachsen zu lassen; Optionen später: Staging nach Sync
entgittern (Hash bleibt im Manifest), Git-LFS oder Bundle-Archiv. Kein Schnellschuss.

**Dependencies — Stand heute:**

| Komponente | Ist | Urteil |
|---|---|---|
| Godot 4.7.2-stable | Aktuellste Patch-Version der Linie; **4.8-stable erschien am 2026-12-10** (zwei Tage vor diesem Audit) | Nicht „veraltet", aber Upgrade-Fenster: Evaluation erst *nach* der ausstehenden Windowed-Verifikation (A-06), sonst wird ein Fehlerursachen-Dreieck aufgebaut. Aufwand M, Nutzen Niedrig–Mittel (Bugfixes, keine benötigten Features). |
| Pillow 13.0.0 | Neueste PyPI-Version (2026-10-16) | OK |
| scipy / numpy / requests | Installiert: 1.18.1 / 2.5.5 / 2.34.2 — aber im Manifest **unpinned** (`bootstrap.ps1:48`) | Siehe A-02: Lockfile, nicht Versionsjagd |
| torch 2.9.1+cu128 / torchvision 0.24.1+cu128 | Gepinnt (Bootstrap); `torchaudio` unpinned (`bootstrap.ps1:47`) | Mitpinnen (A-02) |
| ComfyUI v0.47.5, Sprite Forge `3a398aa` | Tags/Commit gepinnt (Bootstrap); ComfyUI-`requirements.txt` mit `>=`-Bereichen (`docs/DEPENDENCIES.md:25`) liegt in `tools/` (nicht im Repo) | Aus dem Repo allein **nicht auditierbar** (`NOT VERIFIED`); `pip freeze` der Comfy-venv als Dokumentationsanhang erwägen |
| Python 3.15.2 (Projekt) / 3.12.16 (Comfy) | Projekt-venv folgt dem System-Python, nicht einem Pin | Über `uv python install` wie beim Comfy-Pfad pinnen (A-02) |
| uv 0.13.13, Export-Templates 4.7.2 | Gepinnt; Template-Integrität beim Erstlauf nur über Byte-Größe belegt | Hash-Pin ergänzen (A-01) |

**README-Lücken** (über A-04 hinaus, nach Nutzen):

1. **Keine Voraussetzungen:** Windows-first (alle Pfade/`Scripts/python.exe`), PowerShell 5.1/7,
   ~26 GB `tools/`-Platz, 8-GB-GPU nur fürs Art-Pipeline-Setup. Die ersten Kontakte scheitern
   sonst an `tools/godot/... not found`.
2. **Keine Spielanleitung:** Steuerung (Shortcuts stehen in `balance.json`), Ziel, Era-Fortschritt — fürs „spielbar jetzt" (README:48) ist das die Kerninformation.
3. **Kein Troubleshooting:** Bootstrap-Status-Befehl existiert, wird aber erst unter „Quick start" versteckt; typische Fehler (fehlende Templates → Suite `export` BLOCKED) unerklärt.
4. **Kein Suiten-Katalog:** 17 Namen, `all` ≠ alle (A-03), `fresh_import`/`artq`/`controller` unerwähnt.
5. **Plattform-Wahrheit:** AGENTS nennt Windows/Linux/macOS/Browser als Roadmap; committed ist genau ein Windows-x86_64-Preset. README sollte „Windows-Port, Rest geplant" sagen statt Roadmap-Ebenen zu mischen.
6. **Versions-/Release-Angaben fehlen:** Spielversion 0.3.0 (`project.godot:9`) kommt im README nicht vor; der Export-Befehl (`scripts/export_windows.ps1`) fehlt; ein Screenshot (das vorhandene `reports/export_build_screenshot.png` ist lt. Ledger veraltet) fehlt — „looks right" ohne Bild widerspricht der eigenen DoD.
7. **Branch-/Integrationsmodell fehlt** (siehe A-07) und eine Root-`LICENSE`-Datei existiert bewusst nicht — GitHub zeigt dann keine Lizenz; falls Absicht, einen Satz in der README, der auf `docs/LICENSES.md` + `game/THIRD_PARTY_NOTICES.txt` verweist, statt die Abwesenheit wirken zu lassen.

---

## Empfohlene Reihenfolge (Quick Wins zuerst)

1. **A-06 + T-03 (eine Session):** interaktive Verifikation (-Interactive, Screenshot, Audio-
   Anhörung) und Clean-Room-Bootstrap-Test. Schließt die zwei größten Evidenzlücken
   (Darstellung + Reproduzierbarkeit) in einem Arbeitsgang. *S–M.*
2. **A-01 + A-02 (ein Paket):** SHA256-Pins in `bootstrap.ps1`, `requirements.lock` aus der
   Ist-venv einfrieren, `torchaudio` pinnen, Projekt-Python per uv pinnen. *S.*
3. **A-03 + T-04:** `controller` in `-Suite all`; `fresh_import`/`structure_import` als
   benannte Pflichtgates vor Release/Artefakt-Integration in README und DoD verankern;
   den Harness-Block (AR-03) gleich mit generisch machen. *S.*
4. **S-01:** Export-Ausschlüsse für Preview-/Platzhalter-Szenen + Packlisten-Assert. *S.*
5. **A-04 + README-Lücken 1–7:** README und ARCHITECTURE auf den Ist-Stand ziehen (5/12/5,
   Audio vorhanden, Sync-Fluss, Suiten, Plattform, Steuerung, Version). *M.*
6. **A-07:** Branch-Modell dokumentieren (welcher Branch ist Integration, was ist mit
   `master` und `devin/release-kit`), ggf. `master` nachziehen oder als Archiv markieren. *S.*
7. **A-05:** OA-3-Wording durch Owner entscheiden (Blockiert jede externe Selbstdarstellung). *S.*
8. **T-01, T-02, AR-04 (nur Gate-Code):** Unit-Tests für Sync/Contract-Judge, Lint als
   beratende Suite, Komplexität in `balance_check`/`asset_integrity`/`develop.py` senken. *M.*
9. **Danach erst:** Godot-4.8-Evaluation (Templates, Export, volle Suiten, Windowed-Check)
   und die schrittweise `battle.gd`-Zerlegung (AR-01) hinter dem Golden Match. *M bzw. L.*
10. **Entscheidung ohne Eile:** Staging-Duplizierung/Git-Größe (308-MiB-Pack) und CI
    (Self-Hosted-Runner würde die 26-GB-Toolchain voraussetzen; lokale Pflicht-Gates sind
    bis dahin der ehrlichere Ersatz). *M–L.*

## Gesamturteil

Kein akuter Sicherheits- oder Datenverlust-Befund: Keine Secrets, keine Injection-Muster,
offline/lokal wie behauptet, Gate-Disziplin ist überdurchschnittlich (Golden Match,
Fail-closed-Daten, BLOCKED ≠ PASS). Die Risiken sind anderer Art: **Evidenz- und
Wahrheitslücken** (kein Windowed-Check, Bootstrap nie sauber gelaufen, `all` ≠ all,
Doku behauptet einen älteren Spielstand) und **Reproduzierbarkeit** (kein Lockfile,
Downloads ohne Hash). Beides ist mit kleinen, gut verifizierbaren Schritten schließbar —
die Reihenfolge oben ist genau darauf optimiert.

**Status dieses Audits:** `PASS` für die Prüfung selbst (alle sechs Auftragsbereiche abgedeckt,
Befunde mit Belegstellen), `NOT VERIFIED` für: frische Suitenergebnisse (letzter Stand
2026-12-10), Remote-Sichtbarkeit, ComfyUI-venv-Inhalte (in `tools/`, nicht im Repo),
Windowed Rendering und Audio-Qualität.
