# AUDIT — Age Evolution (Codex-Checkout, read-only)

**Datum:** 2026-12-12 · **Geändert durch dieses Audit:** ausschliesslich diese Datei (`AUDIT.md`, neu).
**Basis:** Branch `codex/integration-rehearsal`, HEAD `efffda7` (2026-12-10, 100 Commits).
**Working Tree beim Audit (vorbestehend dirty, vom Audit unverändert gelassen):**
7 modifizierte Dateien (`game/data/balance.json`, `game/scenes/credits.gd`, `game/scenes/main_menu.gd`,
`game/scripts/audio_director.gd`, `game/scripts/battle.gd`, `game/scripts/hud.gd`, `game/tests/scene_smoke.gd`;
+406/−22 Zeilen) plus untracked `game/scripts/presentation_settings.gd(+uid)`, `integration/` (17 Dateien, 0,5 MB)
und `research/` (5 044 Dateien, 577,8 MB). Zeilenzahlen sind, wo markiert, Working-Tree-Werte;
HEAD-Werte stehen in Klammern. Der Audit-Zustand wurde nach den frischen Testläufen per `git status`
gegengeprüft: unverändert (plus diese Datei).

## 1. Urteil pro Bereich

Status-Skala: `PASS` / `FAIL` / `NOT VERIFIED` (nicht gemessen ist nie PASS).

| Bereich | Status | Begründung in einem Satz |
|---|---|---|
| Sicherheit (Secrets, Code-Patterns) | **NOT VERIFIED** | Manuelle Pattern-Suche sauber (s. §6), aber keine Scanner-Engine (gitleaks/osv/semgrep) gelaufen; Remote-Privatsphäre in diesem Checkout nicht prüfbar (kein Remote konfiguriert). |
| Tests (vorhandene Suites) | **NOT VERIFIED** (Teil-PASS) | `balance` (328) und `assets` (666) heute frisch PASS, Exit 0 (s. §7). Die Godot-Suites wurden nicht neu gefahren (würden getrackte Reports/Caches schreiben; Auftrag: keine Änderung ausser `AUDIT.md`). Letzter dokumentierter Lauf: `docs/DEV_STATE.json`, 2026-12-09/10. |
| Tote Dateien / Repo-Hygiene | **FAIL** | Tote Szenen/Assets werden mit exportiert (AUD-04); 578-MB-Fremdbaum untracked und nicht ignoriert (AUD-05). |
| Dependencies / Reproduzierbarkeit | **FAIL** | Kein Lockfile, Kern-Pakete floating, Bootstrap-Läufe ohne Prüfsumme, Clean-Machine-Pfad per eigenem Header `NOT VERIFIED` (AUD-02/03). |
| README / Doku-Wahrheit | **FAIL** | Belegbare Falschaussagen in README + ARCHITECTURE (AUD-01/12), inkonsistente Ledger-Zahlen (AUD-13). |
| Architektur (Spiel) | **PASS mit Auflagen** | Datengetrieben, fail-closed, deterministisch testbar — aber `battle.gd`-Monolith und HUD-Kopplung (AUD-08). Gate-Wert: PASS, Schulden als P2, nicht als Blocker. |
| Release-Bereitschaft gesamt | **FAIL** | Komposit: blockierende Gates oben sind FAIL/NOT VERIFIED; Windowed-Render ist laut DEV_STATE `PENDING` (AUD-09). |

## 2. Inventar (gemessen)

- Getrackt: **3 124 Dateien, 255,7 MB** Arbeitskopie; Git-Pack 108,94 MiB + 4 761 lose Objekte / 130,23 MiB.
- Top-Level getrackt: `assets/` 1 948, `game/` 957, `reports/` 96, `pipelines/` 47, `docs/` 19, `scripts/` 17, `tests/` 15, `units/` 14.
- Endungen: `.png` 2 008, `.wav` 398, `.gif` 395, `.json` 155, `.py` 45, `.md` 37, `.gd` 29 (+29 `.uid`).
- Textzeilen (grob): Python 11 184, GDScript 10 837, PowerShell 1 104, Shell 250.
- Backlog (`docs/BACKLOG.json`): 90 Tasks — 86 `done`, 2 `pending` (T-K05 Icon/Glyphen, T-M03),
  1 `in_progress` (T-M02 Repo-Registrierung), 1 `blocked` (T-M04 Development Factory).
- Requirements (`docs/DEV_STATE.json`): 72 verifiziert (67 TEST + 5 RUNTIME), 5 offen
  (`REQ-J01` NOT_STARTED ohne Task/PRD-Definition, `REQ-K05`, `REQ-M02/M03/M04`).

## 3. Priorisierte Findings (Aufwand × Nutzen)

Aufwand: XS ≤1 h · S 1–4 h · M 0,5–2 Tage · L >2 Tage (inkl. Verifikation).
Nutzen: H hoch (verhindert falsches Grün / Rechtsrisiko / teure Überraschung) · M mittel · L niedrig.

| ID | Prio | Befund (Kurz) | Aufwand | Nutzen |
|----|------|---------------|---------|--------|
| AUD-01 | **P1** | README/AGENTS behaupten „alles lokal generiert“ + „kein Asset approved, Spiel lädt keines“ — beides falsch (s. §8). Eigentümer-Wortlaut (OA-3) steht aus. | S nach Entscheid | H |
| AUD-02 | **P1** | Kein Dependency-Lockfile; `scipy/numpy/requests/torchaudio` floating; Ist-Freeze nirgends dokumentiert. | S | H |
| AUD-03 | **P1** | Bootstrap lädt Godot/uv ohne Prüfsumme/SIgnatur (anders als Fetch-Templates mit SHA512). | S | H |
| AUD-04 | **P1** | Export enthält tote Szenen/Assets (`all_resources`, Exclude nur `tests/*`). | S | M |
| AUD-05 | **P1** | `research/` (578 MB, fremde Toolchains/Binaries) untracked & nicht in `.gitignore` — Fehl-Commit-Risiko. | XS | M–H |
| AUD-06 | **P1** | `-Suite all` läuft nicht alles (ohne controller/artq/base_defence/probe_*); `base_defence` nirgends verdrahtet. | XS–S | H |
| AUD-07 | **P1** | Keine CI (`.github/` fehlt); Suites nur auf Owner-Maschine mit Windows-Pfaden lauffähig. | M | H |
| AUD-08 | P2 | `battle.gd` God-Object (HEAD 2 005 Zeilen, 116 Funktionen); HUD 62 Direktreferenzen; `scene_smoke.gd` Spiegel-Monolith. | L (inkrementell) | M–H |
| AUD-09 | P2 | Windowed-Render/Screenshot/Audio-Hören weiterhin `PENDING` (DEV_STATE P-1/P-2/P-4); 40/60 Zyklen PROVISIONAL (OA-1). Release-Claim seit 2026-12-10 unverändert unbelegt fürs Fenster. | S (Owner-Session) | H |
| AUD-10 | P2 | 24 Pipeline-Python-Dateien + Shell-Skripte ohne Unit-Tests (nur nachgelagerte Gates). | M | M |
| AUD-11 | P2 | Kein Lint/Format-Tooling (GDScript/Python): keine Config im Repo. | S | M |
| AUD-12 | P2 | `ARCHITECTURE.md` + README-Layout/Status veraltet (10 Ages/40 Units/Tech-Tree/`postprocess.py`/„Audio absent“). | S | M |
| AUD-13 | P2 | Ledger-Drift: `REQ-J01` Waise; `DEV_STATE.totalChecks` 2 875 ≠ Summe der Suite-Zahlen 2 882. | XS | M |
| AUD-14 | P2 | 20× absolute `C:/Users/jensg/…`-Pfade in getrackten Docs. | S | L–M |
| AUD-15 | P2 | Plattform-Claim (Windows/Linux/macOS/Browser) vs. Realität: 1 Windows-Preset, hartkodierter `win64_console`-Pfad. | M | M |
| AUD-16 | P2 | `-ExecutionPolicy Bypass` an 35 Stellen (inkl. `develop.py:340` als Prozessaufruf). | S | L–M |
| AUD-17 | P3 | Godot 4.8 (10.12.2026, godotengine.org) verfügbar; Pin 4.7.2 ist bewusst verifiziert — Upgrade nur als Revalidierungs-Projekt. | M–L | L–M |
| AUD-18 | P3 | 80,9 MB redundant doppelt getrackt (Staging + Sync-Kopien); lose Git-Objekte 130 MB. | M | M |
| AUD-19 | P3 | `MODEL_MANIFEST`: 6,54 GB ungenutzte Gewichte; LoRA „used“ (Tabelle) vs. „ungenutzt“ (Text) widersprüchlich; HF-`main`-URLs mutabel. | XS–S | L |
| AUD-20 | P3 | Export unsigniert (kein `signtool`/Authenticode im Repo) — SmartScreen-Reibung bei Verteilung. | S–M | L–M |
| AUD-21 | P3 | `cleanup.sh` löscht relativ (`rm -rf`, `find .`) ohne CWD-Guard. | XS | L |
| AUD-22 | P3 | `REQ-K05`/T-K05 offen: `application/icon=""` im Export-Preset — Build ohne eigenes Icon. | S–M | M |
| AUD-23 | P3 | Legacy-Audio-Fallback (9 WAVs) + shadowierte Phase-05-Platten (5,6 MB) — bewusste Retention? Entscheid dokumentieren. | S | L |

**Reihenfolge zum Abarbeiten:** AUD-05/06 (klein, sofort) → AUD-02/03/04 (S, hoher Schutz) →
AUD-01 (Owner-Entscheid abwarten, dann S) → AUD-07 (CI) → Rest nach obiger Tabelle.

## 4. Architektur

**Was trägt (gut, gemessen):**

- Daten-getriebenes Spiel: 5 Eras, 12 Units, 5 Strukturen in `game/data/*.json`;
  `balance_check.py` verbietet hartkodierte Balancing-Werte im Code und wurde heute frisch PASS (328 Checks).
- Sim/presentation-Trennung im Kern: `Battle.step(delta)` (`game/scripts/battle.gd:690`) ist der einzige
  Simulationspfad, Headless-Suites fahren denselben Code wie der Spieler; FX nutzen einen eigenen
  `_fx_rng` (REQ-H01), Signale `match_ended/refused/era_advanced` entkoppeln Battle→HUD teilweise.
- Fail-closed Daten: `GameData` validiert und verweigert den Start bei defekten Daten
  (`game/scripts/game_data.gd`, `fatal_data.gd`; REQ-H05).
- Asset-Governance: genau ein Sync-Pfad `scripts/sync_game_assets.py` (Phase-Reihenfolge 05→06→07,
  später gewinnt), `--check`-Modus wird von der `assets`-Suite gefahren (heute PASS, 666) —
  Status wird aus `reports/human_acceptance_phase03.json` abgeleitet, nie von Hand autorisiert.
- Controller (`scripts/develop.py`, 1 156 Zeilen, 48 Funktionen): Lock, Pfad-Budget (Warnung 40 /
  Revert 150), Secret-Scan vor Staging (`develop.py:599–624`, Patterns `:71–77`), `--max-price 0`;
  abgesichert durch `tests/controller_check.py` (44 Checks laut DEV_STATE). 0 TODO/FIXME im Code.

**Befunde:**

- **AUD-08 God-Object.** `battle.gd` (HEAD 2 005 Zeilen, WT 2 099; 116 Funktionen) vereint Ökonomie,
  KI, Kampf-Simulation, Spawning, View-Aufbau/-Zeichnen (ab ~Z. 870/1 320), Effekt-/Audio-Hooks und
  Preferences (`save_preferences`, `battle.gd:654`). Extraktionen sind begonnen (Background 504,
  AudioDirector, ArtLibrary, RosterCard, UITheme, FatalData; im WT entsteht `presentation_settings.gd`),
  aber der Kern ist unverändert monolithisch; `hud.gd` (HEAD 690 Zeilen) greift 62× direkt auf
  `battle.` zu (WT-Zählung) statt Signale/Polling-Schnittstelle. `scene_smoke.gd` spiegelt die Grösse
  (HEAD 1 787 Zeilen). Praktische Folge: parallele Checkouts der Repo-Familie kollidieren an genau
  diesen Dateien (im WT durch die uncommittete Settings-Extraktion sichtbar: WT-`battle.gd` referenziert
  die noch untracked `presentation_settings.gd` — HEAD+WT teilcommittet wäre kaputt). Empfehlung:
  Extraktion in der begonnenen Reihe fortsetzen (Settings → View-Builder → KI-Policy), je Schritt
  `smoke+sim` als Gate; keine Big-Bang-Spalten.
- **Szene-Architektur ist Code-Architektur.** `.tscn`-Dateien sind 6-zeilige Root+Script-Hülsen
  (D47), der Baum entsteht in GDScript. Das ist konsistent und testbar, macht aber Diffs in
  `battle.gd`/`hud.gd` zu den einzigen Review-Flächen — mit AUD-08 der Engpass.
- **AUD-15 Plattform.** `game/project.godot` ist Compatibility/Web-tauglich, aber:
  `game/export_presets.cfg` enthält genau 1 Preset (Windows Desktop, `icon=""`),
  `tests/run_suites.ps1:70` hartkodiert `Godot_v4.7.2-stable_win64_console.exe`,
  Templates nur `windows_x86_64` (`docs/DEPENDENCIES.md:58`). AGENTS.md ("Windows/Linux/macOS/browser")
  und README (`--path game` mit Win-Pfad) versprechen mehr, als gebaut/getestet wird.
  Empfehlung: entweder Presets+Harness für Linux/Web ergänzen oder die Claims auf „Windows, experimentell Web" zurückstufen.
- **Stärken der Pipeline-Seite:** deklarative Unit-Specs (`units/specs*`), deterministische
  Nachbearbeitung inkl. Frame-Registrierung Phase 03, Provenance-Manifeste pro Phase inkl.
  `origin`-Feld — die Trennung Spiel/Fabrik (ARCHITECTURE §Production) ist real gelebt;
  nur ihre Dokumentation hinkt (AUD-12).

## 5. Tote / überflüssige Dateien

Methode: Referenzgraph über alle getrackten Textdateien (Basename + `class_name`-Nutzung +
Szenen-Ressourcenpfade), manueller Gegenbeweis pro Kandidat. `PaletteLayer` ist z. B. **kein** Fund
(Nutzung über `class_name` in `battlefield_background.gd`) — die unten als „bestätigt“ markieren
wurden einzeln widerlegt-sucht.

**Bestätigt nicht erreichbar im Spielpfad** (Hauptszene = `main_menu.tscn`; ein Weg über Menü/Battle existiert nicht):

| Pfad | Beleg |
|---|---|
| `game/scenes/main.gd` + `main.tscn` (Phase-01-Platzhalter, 6 Zeilen) | Referenzen nur in Alt-Doku; Hauptszene ist `main_menu.tscn` (`project.godot:12`). |
| `game/scenes/preview.gd` + `preview.tscn` + `game/assets/sprites/*` (6 getrackt, 0,33 MB) | Sprite-Pfad wird nur von `preview.gd` genutzt. |
| `game/scenes/phase02_preview.gd/.tscn` + `game/scripts/skeletal_rig.gd` (223 Zeilen) + `game/data/rigs/*` (5 Dateien) + `game/assets/phase02/*` (42 getrackt; vor Ort 75 Dateien/2,77 MB inkl. `.import`) | `SkeletalRig`-Klasse wird ausschliesslich von der Preview-Szene verwendet; Menü/Battle laden nichts davon. |

Wegen `export_filter="all_resources"` + `exclude_filter="tests/*"` (`export_presets.cfg:9–11`)
**landen diese Inhalte im Build** — sie sind nicht nur Repo-Ballast, sondern ausgelieferter Ballast (AUD-04).
Fix: `exclude_filter` um `scenes/main.*`, `scenes/preview.*`, `scenes/phase02_preview.*`,
`assets/phase02/*`, `assets/sprites/*` erweitern oder die Stücke aus `game/` nach `pipelines/`/`tools/` ziehen.

**Vermutet tot / manuelle Einzelskripte (kein Referenzeintrag, aber mögliche Werkzeuge):**

- `pipelines/phase03_gallery.py`, `pipelines/phase06_evidence.py` — null Referenzen in Code/Doku/Shell.
  Entweder als dokumentierte Manuell-Werkzeuge ins README der Pipeline oder löschen.
- `pipelines/postprocess.py` — nur noch von der veralteten ARCHITECTURE-Flowbeschreibung zitiert;
  durch `phase021_refine.py`/`phase03_*` abgelöst (Verdacht, kein Gegenbeweis geführt).
- `game/assets/audio/*.wav` (9 Legacy-Dateien, Phase-05-Synthese): Fallback in
  `audio_director.gd:141` (`_play_from_legacy`) ist dokumentiert gewollt (Graceful Degradation),
  greift aber nur, wenn Cue fehlt/Stream lädt nicht. Retention-Entscheid offen (AUD-23).

**Bewusste, aber teure Duplikation (AUD-18):** 857 inhaltsgleiche Binärgruppen, **80,9 MB redundant** —
Phase 07→`game/` 56,0 MB/190 Dateien, Phase 03→`game/` 11,3 MB/552, Phase 06→`game/` 8,0 MB/15,
Phase 05→`game/` 2,3 MB/45, Phase 02→`game/` 2,7 MB/36. Das ist das Sync-Modell selbst (Staging +
Versandkopie, beides reviewbar committet) und durch `sync --check` abgesichert; Preis ist Clone-Grösse.
Optionen: Git-LFS für `*.wav/*.png` (Migration M), oder Versandkopien generieren statt committen
(ändert Review-Fläche), oder bewusst akzeptieren und hier als Entscheid festhalten.
Dazu: `assets/phase05/battlefield/*` (10 Dateien, 5,58 MB) wird von Phase 06 überschrieben —
Staging-Reste, in DEV_STATE (BL-1) dokumentiert, aber ohne Lösch-/Retention-Entscheid im Backlog.

**Untracked im WT (kein Git-Befund, aber Repo-Hygiene):**

- `research/codex/` — 5 044 Dateien/577,8 MB: komplette fremde Godot-Projekte inkl. `.godot`-Caches,
  `godot.zip`, `node.exe`, Python-Venv. In `.gitignore` nicht abgedeckt (AUD-05).
- `integration/` — 17 Dateien: laufende Integrations-Rehearsals (passend zur WT-Lage, s. Deckblatt).
- Einordnung: Beides gehört nicht in den Baum; `research/` mindestens ignorieren oder auslagern.

**Kein Fund:** keine `__pycache__`/`*.pyc`/`.import` getrackt; `.gitignore` deckt `tools/`, `game/.godot/`,
`game/export/`, `assets/generated/`, `reports/_*`, `reports/autonomous/` ab. Im vorliegenden Checkout
existiert `game/export/` leer (kein `AgeEvolution.exe` vor Ort) — der DEV_STATE-Build-Beleg stammt
aus dem Produktions-Checkout der Repo-Familie, hier `NOT VERIFIED`.

## 6. Fehlende Tests

Heute frisch gelaufen (read-only Python, Exit 0, `git status` danach unverändert):
`tests/balance_check.py` → `{"suite":"balance","checks":328,"status":"PASS"}`;
`tests/asset_integrity.py` → `{"suite":"assets","checks":666,"status":"PASS"}` (inkl. `sync_game_assets.py --check`).
Alle übrigen Suite-Zahlen unten sind der letzte dokumentierte Stand (`docs/DEV_STATE.json`, 09./10.12.2026),
in diesem Audit **nicht** neu gemessen.

Vorhanden und gut: `smoke` 717, `sim` 85 (Golden-Fingerprint prozessübergreifend stabil, CRLF-Härtung D75),
`duel` 40 (144 Paarungen ×3 Seeds), `perf` 14 (Gate mean ≤2 ms/p95 ≤4 ms), `probe` 12 + `acceptance` 44
(fremde OpenCode-Suiten, korrekt als Fehler-reproduzierend geführt), `controller` 44, `artq` 912,
`export` 20 (SelfTest im Artefakt). Fail-closed-Verhalten ist explizit getestet (kaputte Daten → Verweigerung).

**Lücken (priorisiert):**

1. **AUD-06 „all“ lügt.** `tests/run_suites.ps1:110–114`: `all` = balance, assets, smoke, sim, duel,
   perf, probe, acceptance, export. **Fehlen:** `controller`, `artq` (bewusst aus `all` herausgenommen,
   Kommentar Z. 214–218 — legitim, aber dann heisst die Suite falsch), `base_defence` und die
   Einzel-Proben `probe_pause/probe_turret/probe_xp`. `base_defence.gd` (281 Zeilen) hängt zudem
   weder in DEV_STATE-Tests noch in irgendeinem `verify` des Backlogs — die T-H09-Evidenzsuite ist verdrahtungslos.
   Fix XS–S: `all` um controller+base_defence+probe_* ergänzen (artq getrennt lassen, aber benennen:
   z. B. `-Suite all` vs. `-Suite code`), `base_defence` in DEV_STATE aufnehmen.
2. **AUD-07 Keine CI.** Kein `.github/` im Repo. Jede Suite setzt lokales `tools/godot/*win64_console.exe` +
   `tools/venv` voraus. Fix M: Workflow (Windows-Runner genügt) mit gepinntem Godot-Download + venv,
   Suites `balance, assets, smoke, sim, duel, perf, controller` in einem PR-Gate.
3. **AUD-09 Runtime-Lücke bleibt offen.** DEV_STATE P-1 (Windowed Export), P-2 (frischer Screenshot),
   P-4 (menschliches Audio-Hören) `PENDING`; REQ-C01/C04/E01/E03/E04 sind RUNTIME_VERIFIED aus
   früheren Läufen (Headless-SelfTest erreicht Renderer nie — AGENTS.md sagt das selbst).
   Eine interaktive Session (Owner) schliesst das; bis dahin ist jede „spielbar“-Aussage fürs Fenster NOT VERIFIED.
4. **AUD-10 Pipeline-/Skript-Unit-Tests fehlen.** Von 45 Python-Dateien laufen nur 4 als Suites
   (balance_check, asset_integrity, controller_check, phase03_qa). Ungetestet u. a.:
   `sync_game_assets.py` (Prune-Pfade `unlink` Z. 163/268), `phase03_register.py`-Idempotenz über den
   Gate-Lauf hinaus, `phase05/06/07_prepare.py` (nur Abnahme über Manifeste), `structure_import_check.py`,
   alle `.sh`-Skripte inkl. der destruktiven (`cleanup.sh`, `backup_git_bundle.sh`).
   Empfehlung: pytest für die reinen Funktionen (Sync-Plan/-Check, Import-Screen-Schwellen, Register),
   Shell-Skripte mindestens mit `--dry-run`/Status-Modus.
5. **AUD-11 Kein Lint.** Keine `pyproject.toml`/Ruff/GDScript-Lint-Config (Repo-weite Suche: leer).
   Sichtbare Folge z. B. `game/scripts/selftest.gd:159–160` (vermengte Tabs im Zeilenumbruch-Ausdruck).
   Fix S: `ruff` (Python) + `gdformat/gdlint` (GDScript) als optionale lokale Gates.
6. **Manuelle Harnesses ohne Suite-Anschluss:** `capture.gd` (Screenshot, braucht Fenster) und
   `ui_layout_dump.gd` (fand historisch 2 reale Defekte, Commit-Historie) — Letzterer als Suite
   `ui_layout` registrieren (S), Capture bleibt dokumentiert-interaktiv.
7. **Daten-Fuzz dünn:** genau ein defekter-Datensatz-Fall (T-H08). Kein Property/Fuzz über
   `game_data.gd`-Validatoren/`balance_check.py` hinaus. Nutzen L–M, Aufwand M — hinter 1–4 zurückstellen.
8. **Plattform-Tests fehlen** (s. AUD-15): kein Linux-/Web-Export, kein Test dafür.

## 7. Sicherheit

**Positiv (gemessen, Pattern-Suche über alle getrackten Textdateien <600 KB):**

- **Keine Secrets:** 0 Treffer für `AKIA…`, `ghp_…`, `github_pat_…`, `sk-…`, Private-Key-Marker,
  `api_key/secret/password/token=`-Zuweisungen. Zusätzlich Gate im Controller (`develop.py:71–77, 622–624`):
  Secret-förmiger Diff wird vor dem Commit verweigert.
- **Kein gefährlicher Code:** 0× `eval/exec/pickle/yaml.load/torch.load/allow_pickle`,
  0× `shell=True/os.system`; alle `subprocess`-Aufrufe (23 Stellen) als Argv-Listen ohne Shell;
  alle HTTP-Clients (`urllib`, nur `phase05_environment.py`) mit Timeout gegen `127.0.0.1:8188`.
- **Netzwerk minimal:** ComfyUI startet mit `--listen 127.0.0.1` (`scripts/start_comfyui.sh:8`);
  im Spiel-GDScript 0× `HTTPRequest/WebSocket/Server`/URL — das Spiel ist faktisch offline.
- **Export ehrlich:** `encrypt_pck=false`, `seed=0` — kein Security-Theatre; Metadaten/NOTICE werden
  im Artefakt geprüft (SelfTest, REQ-H03/H08).

**Befunde:**

- **AUD-03 Unverifizierte Downloads im Bootstrap.** `scripts/bootstrap.ps1:91` (uv-ZIP) und `:145`
  (Godot-ZIP) laden per `Invoke-WebRequest` ohne Hash/Signaturprüfung und führen danach aus/extrahieren.
  Gegenstück im selben Repo: `fetch_export_templates.ps1:92–104` verifiziert SHA512 via `certutil`
  vor dem Löschen — das Muster existiert, der Bootstrap nutzt es nicht. Fix S: SHA256-Pins der beiden
  Dateien in der `$Pin`-Tabelle + Prüfung vor `Expand-Archive`.
- **AUD-16 `-ExecutionPolicy Bypass` (35 Treffer)** in README/Doku/Skripten, inkl. `develop.py:340`
  (`powershell -ExecutionPolicy Bypass -File …`). Prozess-lokal und für unsignierte lokale Skripte
  branchenüblich, gewöhnt aber das generelle Bypassen an. Fix S: Doku auf `pwsh` + einmaliges
  `RemoteSigned` (User-Scope) umstellen, Bypass nur noch als dokumentierte Ausnahme.
- **AUD-05 Fremdbinaries im Baum:** `research/codex/` enthält ausführbare Downloads (`node.exe`,
  Godot-EXE/ZIP, komplette Venvs) — falls je versehentlich committet: Repo-Bloat + AV-Fehlalarme +
  Supply-Chain-Frage. Fix XS: `research/` in `.gitignore` (oder besser: ausserhalb des Repos führen).
- **AUD-14 Absolute Nutzerpfade:** 20 Treffer `C:/Users/jensg/…` in `docs/BACKLOG.json`,
  `docs/DEV_STATE.json:397`, `REPOSITORY_REGISTRATION_PLAN.md`, `reports/*`. Privates Repo → Risiko klein,
  aber Doku wird auf fremden Maschinen falsch/unverständlich. Fix S: relative Pfade / `<checkout>`.
- **AUD-20 Unsignierter Export:** kein `signtool`/Authenticode/Code-Signing im Repo (Suche: 0).
  Für interne Builds egal; für jede Weitergabe erzeugt das Windows-SmartScreen-Warnungen.
  Fix erst bei Extern-Verteilung relevant (S–M inkl. Zertifikats-Entscheid = Owner).
- **AUD-21 `cleanup.sh:6–7`:** `rm -rf tools/comfyui/output/* …` + `find . -name __pycache__ -exec rm -rf {} +`
  ohne Arbeitsverzeichnis-Guard — aus falschem CWD ein Fussangel. Fix XS: Root-Anker wie in anderen Skripten.
- **Sync-Prune ist destruktiv per Design** (`sync_game_assets.py:163,268` löscht Dateien in
  `game/assets`, die der Plan nicht kennt). Durch `--check` und Plan-Transparenz beherrscht,
  aber als "kann löschen, was ein Mensch dort abgelegt hat"-Hinweis in der Doku führen (teil von AUD-10-Test).
- **Nicht geprüft (NOT VERIFIED):** EHA-Engine-Scanner (gitleaks/osv/semgrep/syft) wurden in diesem
  Audit nicht gelaufen; Dependency-Vuln-Scan (OSV) der venv-Transitives (s. §8) steht aus;
  Remote-Sichtbarkeit ("private") ist aus diesem Checkout ohne Remote nicht verifizierbar
  (`git remote -v` leer) — README-Behauptung daher ungeprüft in dieser Umgebung.

## 8. Dependencies — veraltet? driftend?

**Pins vs. Realität auf dieser Maschine (gemessen):**

| Komponente | Pin (Doku) | Ist (dieser Checkout) | Urteil |
|---|---|---|---|
| Godot | 4.7.2-stable `ed1daf0bf` (`DEPENDENCIES.md:8`) | Binary meldet `4.7.2.stable.official.ed1daf0bf` | pin-treu; **4.8 seit 10.12.2026 verfügbar** (godotengine.org) → AUD-17 |
| Pillow | 13.0.0 exakt | `pillow==13.0.0` | treu |
| Python (Projekt-venv) | 3.15.2 (System) | 3.15.2 | treu, aber **host-abhängig** (s. u.) |
| numpy/scipy/requests | „pinned in tools/venv“ (kein Stand) | numpy 2.5.5, scipy 1.18.1, requests 2.34.2 (+certifi 2026.11.20 u. a.) | **floating**, Ist nirgends dokumentiert → AUD-02 |
| torch/torchvision | 2.9.1+cu128 / 0.24.1+cu128 exakt | ComfyUI hier **nicht installiert** (`tools/` enthält nur `godot/` + `venv/`) | lokal NOT VERIFIED |
| torchaudio | unpinned (`bootstrap.ps1:47`) | — | floating gegen gepinnte Geschwister |
| ComfyUI / Sprite Forge / uv | Tag v0.47.5 / Commit `3a398aa…` / 0.13.13 | hier nicht installiert | Doku-gepinnt, lokal NOT VERIFIED |
| Modelle | SHA256 im Manifest (17,3 GB) | hier keine Gewichte | Manifest gut; 6,54 GB davon ungenutzt → AUD-19 |

- **AUD-02 Kernproblem ist nicht „alt“, sondern „floating“.** `scripts/bootstrap.ps1:48`:
  `ProjectPkgs = @('pillow==13.0.0', 'scipy', 'numpy', 'requests')` und `:108` installiert ohne Versionen;
  `DEPENDENCIES.md:42` wiederholt das. Ein Neuaufbau liefert heute andere Stände als die geprüfte venv
  oben — genau die Reproduzierbarkeit, die §Reinstall verspricht, geht verloren.
  Fix S: `pip freeze` der verifizierten venv als `requirements.lock.txt` committen,
  Bootstrap exakt daraus installieren, `DEPENDENCIES.md:15` korrigieren. Gleiches für `torchaudio`
  und die ComfyUI-`requirements.txt` (Upstream-Ranges wie `transformers>=4.50.3`, `DEPENDENCIES.md:25`):
  Lock erzeugen, pinnen, Abweichung als Entscheid dokumentieren.
- **Bootstrap-Reibungspunkte (gemessen aus dem Skript):**
  `python -m venv` (`bootstrap.ps1:107`) nimmt das Host-`python` (Version maschinenabhängig,
  dokumentiert ist 3.15.2);
  Comfy-Venv hartkodiert `cpython-3.12.16-…` (`:123`), während `uv python install 3.12` (`:101`) einen
  neueren Patch installieren kann → Pfad bricht. Beides Fix-S-Klasse (Version aus uv-Query ableiten bzw. 3.12.16 exakt pinnen).
  Der Header gibt selbst zu (`bootstrap.ps1:16–20`): nie auf sauberer Maschine end-to-end gelaufen → Clean-Build bleibt `NOT VERIFIED` (DEV_STATE OA-2 deckt Backup/Clean-Bootstrap als offen ab).
- **AUD-17 Godot 4.8:** Am 10.12.2026 veröffentlicht (Web-Beleg godotengine.org, Abruf im Audit),
  Pin 4.7.2 ist vom Aug-2026-Maintenance-Stand. Da Engine-Pin + Templates + Golden-Match + Export
  ein verifiziertes Bündel sind (D11-Erfahrung mit Torch/GPU-Crashes zeigt die Kosten falscher
  Eile), ist 4.7.2 derzeit **kein** Mangel. Upgrade als eigenes Paket mit voller Suite + Re-Export
  (M–L), Nutzen L–M (2 Tage nach Release ohnehin zu früh für einen Produktions-Pinwechsel).
- **AUD-19 Modelle:** `docs/MODEL_MANIFEST.md` ist vorbildlich ehrlich (SHAs, Rollen, „not verified
  here“), aber: Tabelle nennt Pixel-Art-LoRA „used“ (Z. 18), Text sagt „Neither is used“ (Z. 39–41);
  `z_image_turbo_int8_convrot` (6,20 GB) + `ae.safetensors` (0,34 GB) sind ungenutzt und werden vom
  Forge-Setup trotzdem gezogen; alle Upstream-URLs zeigen auf `resolve/main` (mutabel) — SHAs im
  Manifest sind die einzige Bremse, werden aber weder vom Bootstrap noch von Forge gegengeprüft.
  Dazu CLIP im **User-**HF-Cache (`MODEL_MANIFEST.md:46`) bricht die „alles lokal“-Isolation für den
  erstmaligen Lauf (Netz + Fremdpfad). Fix XS–S: LoRA-Zeile korrigieren, Unused-Modelle aus dem
  Setup ausschliessen oder als bewusst mitgezogen dokumentieren, SHA-Abgleich als Bootstrap-Schritt.

## 9. README- & Doku-Lücken

**Belegbare Falschaussagen (nicht blosse Lücken):**

1. **AUD-01a Approval.** `README.md:22–25`: „The art direction is owner-accepted … No individual
   asset is approved for the game and game/ loads none of it.“ Gegenbeweis (heute PASS `assets`-Suite):
   `reports/human_acceptance_phase03.json` = **20 ACCEPTED / 40 PENDING**, `units_manifest.json`
   führt 20 ACCEPTED, das Spiel lädt sie. Dieselbe Datei sagt in Z. 54–56 korrekt das Gegenteil.
2. **AUD-01b Herkunft.** `README.md:3–5` + AGENTS.md: „locally generated with Apache-2.0/MIT models“.
   Gegenbeweis: `game/assets/art_manifest.json` — 15 Dateien `origin: external_cloud`
   (Phase-06-Platten/Boden/Mittelgrund je 5 Eras), Generator laut Provenance „Nano Banana (Google AI)“,
   `regenerable_here: false`; `docs/LICENSES.md:44` verlangt für fremde Assets schriftliche Klärung
   *vor* Ship. DEV_STATE OA-3 führt das korrekt als offene Owner-Entscheidung — README/AGENTS sind
   die Stellen, die den falschen Eindruck erzeugen. **Keine Code-Änderung nötig; Wortlaut-Entscheid des Owners, dann S.**
   (Recht/Positionierung = Owner-Kategorie; im Audit nur festgestellt.)
3. **AUD-12 ARCHITECTURE.md-Stand.** `docs/ARCHITECTURE.md:10–14` (10 Ages, 40+ Units, 30+
   Strukturen, `techs.json`) vs. Ist: 5 Eras, 12 Units, 5 Strukturen, keine Tech-Datei.
   `:52–55` „audio (absent by design)“ + keine Saves vs. Ist: 373-Zeilen-AudioDirector + 190-Take-Pack
   + Preferences-Persistenz. `:57–59` Asset-Flow über `postprocess.py`/`assets/approved` vs. Ist:
   Sync über Phase 03/05/06/07. `:19–28` Layout unvollständig (fehlen u. a. `palette/props/visuals/
   audio_cues.json`, Background/Props/AudioDirector/ArtLibrary/RosterCard/UITheme/FatalData, Credits-Szene).
4. **README-Struktur:** Status-Tabelle endet bei „03-rev“ (Z. 14–28) — Phase 04–07, Milestone A–M,
   Export 0.3.0 fehlen; Layout (Z. 35–42) kennt keine Phase-05–07-Pipelines und keine Skripte
   (`develop.py`, `sync/fetch/verify`); Quick Start (Z. 70–93) setzt Git-Bash/`bash` auf Windows
   voraus, ohne es zu sagen, warnt nicht vor ~17 GB Modell-Download (`bootstrap -Step all`),
   nennt keine Systemanforderungen (VRAM/RAM stehen nur in AGENTS.md), keine Controls,
   keinen Export-Build-Pfad, keine Fehlerhilfe. Z. 111 verlinkt `docs/GAME_DESIGN.md` (**existiert
   nicht**, echt: `GAME_DESIGN_DOCUMENT.md`). Dokumentations-Tabelle (Z. 99–111) lässt ausgerechnet
   die Steuerungs-Dokumente weg: `PRODUCT_REQUIREMENTS.md`, `DEV_STATE.json`, `BACKLOG.json`,
   `DEFINITION_OF_DONE.md`, `CONTEXT_HANDOVER.md`, `GOLDEN_MATCH.json`.
5. **AUD-13 Ledger-Konsistenz:** `REQ-J01` existiert nur in DEV_STATE (NOT_STARTED, kein Task,
   keine PRD-Zeile; PRD hat keine J-Sektion) — Waise. `DEV_STATE.totalChecks = 2875`, Summe der
   eigenen Suite-Zahlen = **2882** (Differenz 7 = Smoke-Stand 710→717). `docs/PRODUCT_REQUIREMENTS.md:151–154`
   dokumentiert dagegen sauber, warum L02/L03 nur als Nummernlücke existieren — dort also kein Befund.
   Fix XS: J01 streichen oder definieren, totalChecks neu summieren; ideal: Abgleich PRD↔Ledger↔Backlog
   als Teil von `controller_check.py` (derzeit nur Backlog↔Ledger, Z. 386–404).
6. **Repo-Familie unerklärt:** README nennt nur `age-evolution`; vier Checkouts/Worktrees,
   Branch-Rollen und der Name dieses Checkouts (`age-evolution-codex` auf `codex/integration-rehearsal`)
   stehen nur in `REPOSITORY_REGISTRATION_PLAN.md` — für jeden neuen Leser (und jeden Agenten) die
   erste Orientierungsfrage. 3 Sätze in der README genügen.
7. **Root-Hygiene:** `AUTONOMOUS_RUN_REPORT.md` + `REPOSITORY_SETUP_REPORT.md` liegen als
   Einmal-Berichte im Root statt in `reports/` (mit AUD-05 ein kleiner Umzug, XS).

## 10. Was nicht geprüft wurde (Limits dieses Audits)

- **Godot-Suites nicht neu gefahren** (smoke/sim/duel/perf/probe/acceptance/controller/artq/export):
  Auftrag "keine Änderung ausser AUDIT.md" — mehrere schreiben getrackte Reports (`artq` z. B.
  `reports/phase03_qa.json`) oder Caches. Zitiert ist der DEV_STATE-Stand vom 09./10.12.2026 als solcher.
  Frisch belegt sind nur `balance` + `assets` (beide PASS, s. §6) sowie alle statischen Zählungen.
- **Keine Scanner-Engine** (EHA/gitleaks/osv/semgrep/syft) gelaufen — Sicherheits-PASS nur für die
  oben gelisteten manuellen Patterns; Dependency-Vuln-Status der venv-Transitives ist NOT VERIFIED.
- **Clean-Machine-Bootstrap nicht verifiziert** (hier fehlen ComfyUI/Forge/uv/Modelle komplett);
  **Remote-Privatsphäre nicht verifizierbar** (kein Remote in diesem Checkout);
  **Windowed Rendering/Audio/Optik menschlich nicht beurteilt** (DEV_STATE P-1/P-2/P-4, OA-1 offen).
- **Dirty-Working-Tree-Vorbehalt:** Alle WT-Zahlen (battle/hud/audio/scene_smoke) enthalten die
  uncommittete Integrationsarbeit; HEAD-Werte sind an den Stellen angegeben, wo sie abweichen.
  Findings gelten für beide Stände, ausser AUD-08-Teilbefund zur untracked Settings-Datei (WT-spezifisch).

## 11. Positivliste (was der Audit bestätigt)

Determinismus von Grund auf (Golden-Fingerprint, Duel-Matrix, Perf-Gate mit Baselines);
ehrliche Statuskultur (PENDING/BLOCKED werden nie grün gemalt, `NOT VERIFIED` wird benutzt);
fail-closed Datenpfad; einzige sanktionierte Asset-Einlassstelle mit Provenance;
Secret-Gate + Pfad-Budget + Lock im autonomen Controller; Hintergrund-Ausführung ohne Fenster-
Diebstahl konsequent in allen Runnern; vollständige Lizenz-/Modell-Manifestation inkl. der
unbequemen Stellen (external_cloud ist *dokumentiert*, nur die README-Sätze sind falsch);
0 TODO/FIXME/HACK-Marker; keinerlei Netz-Code im Spiel.

---
*Erstellt als read-only Audit. Keine Empfehlung dieses Berichts wurde umgesetzt; Umsetzung ist Owner-Entscheid
(P1-Punkte sind als Arbeitspakete formuliert, AUD-01b und AUD-20 sind Owner-Kategorie: Lizenz/Wortlaut bzw. Zertifikat.)*
