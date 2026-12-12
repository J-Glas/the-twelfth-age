# AUDIT — Age Evolution

**Datum:** 2026-12-12 · **Gegenstand:** HEAD `b19064a` (2026-12-10) · **Auftrag:** Audit ohne
Änderungen ausser dieser Datei. Es wurde kein Code, keine Doku und kein State angefasst.

**Methode:** `docs/DEV_STATE.json`, `docs/BACKLOG.json`, `docs/DEFINITION_OF_DONE.md`,
`docs/ARCHITECTURE.md`, `docs/DEPENDENCIES.md`, `docs/LICENSES.md`, `README.md` gelesen;
`git ls-files` (2.951 Dateien), `git log`, `git grep` über alle Skripte, Szenen, Daten und
Tests; Versionsvergleich extern (Godot, Pillow, ComfyUI). Ausgeführt wurde in diesem
Checkout nur `python tests/balance_check.py` → **PASS, 230 Checks, 0 Fehler**.
`smoke`/`sim`/`assets`/`export` sind in diesem Checkout **NOT VERIFIED**: Es liegt weder
`tools/venv` noch eine Godot-Binary vor (`tools/` ist nicht Teil dieses Checkouts) — der
in `DEV_STATE.json` (Stand 2026-12-09) dokumentierte PASS-Lauf wird nicht als eigener
Beweis verbucht.

**Vorbefund (nicht Teil des Auftrags, vorgefunden):** Der Baum war bei Auditbeginn bereits
schmutzig — 4 modifizierte und 12 untrackte Dateien, ausschliesslich unter
`research/opencode/` (u. a. `simulator/age_sim/match.py`, `candidates/era-pool-floor/`,
`candidates/ranged-kiting/`). Nichts davon wurde angefasst; alle Zahlen unten referenzieren
den getrackten Stand.

## Gesamturteil

Das Spiel selbst ist klein, datengetrieben und vergleichsweise sauber: 18 GDScript-Dateien,
4.331 Zeilen, davon entfallen ~1.100 Zeilen auf eine einzige Datei (`battle.gd`).
Die eigentlichen Probleme liegen **ausserhalb** von `game/`: ein Sicherheitsvorfall in
getrackten Session-Protokollen (P0), ein nie verifizierter Export (E01/E02 `BLOCKED`),
ein Zustands-/Doku-Stand, der um zwei Entwicklungstage und zwei ganze Arbeitspakete
(Audio, Playtesting) hinter dem Code herhinkt, keine CI, kein Lockfile und ein
`research/`-Paralleluniversum (388 Dateien, eigener Python-Simulator, 191 WAVs,
READY-Kandidaten), das produktionsnah aussieht, aber nicht ins Spiel integriert ist.

---

## P0 — Sofort (vor jeder weiteren Veröffentlichung des Repos)

### A-01 · Zugangsdaten in getrackten Session-Journalen — `reports/autonomous/`

**Schwere: kritisch.** Sieben getrackte Dateien unter
`reports/autonomous/2026.../session-001-T-D02/` (Journale `*.jsonl`, Chunks, `export.json`,
Tool-Result) enthalten einen per Session-Hook injizierten Infrastruktur-Kontext eines
fremden(!) Servers in Klartext — Host-/Zugangsdetails, ein Hinweis auf passwortloses
`sudo`, Token-Pfade und Zugangsdaten einer Basic-Auth. *(Alle Werte in dieser Datei sind
bewusst redigiert; die Pfade oben sind die Fundstellen.)* Eingeführt mit `bea50b0`,
ignoriert erst mit `4613882` — die Dateien bleiben getrackt. Ob sie je auf GitHub lagen,
ist aus diesem Checkout **NOT VERIFIED** (das `origin` hier zeigt auf ein lokales
Schwester-Verzeichnis, nicht auf GitHub).

| | |
|---|---|
| **Aufwand** | M (Rotation der betroffenen Zugangsdaten: Owner, wenige Stunden) + Entscheidung zur Historiereinigung (L, falls nötig) |
| **Nutzen** | Hoch — einzige Massnahme, die einen echten Schaden verhindert |
| **Empfehlung** | 1) Betroffene Zugangsdaten rotieren (das ist der wirksame Schritt, nicht das Löschen). 2) `reports/autonomous/**` aus dem Index entfernen und per `.gitignore` + Secret-Scan-Gate (z. B. `gitleaks`) gegen Wiederholung sperren. 3) Owner entscheidet, ob die Historie bereinigt wird; falls das Repo bereits gepusht war, ohne Rotation wirkungslos. **Von diesem Audit wurde nichts gelöscht oder rotiert.** |

---

## P1 — Hoch (nächster Sprint)

| ID | Befund | Beleg | Aufwand | Nutzen |
|---|---|---|---|---|
| A-02 | **Kein lauffähiger Export.** `REQ-E01/E02 BLOCKED`, `REQ-E04 NOT_STARTED`; Windows-Templates für 4.7.2 fehlen, die Suite `export` liefert Exit 3. Der Prototyp ist damit nirgends als Produkt verifizierbar — nur aus dem Editor. | `DEV_STATE.json` Blocker EX-1; `BACKLOG.json` T-E01/T-E02; `run_suites.ps1` | S (Templates einmalig installieren) + Owner-Aktion | Hoch — schliesst die vom Projekt selbst definierte Release-Hürde |
| A-03 | **`battle.gd` ist ein God-Object** (~1.100 Zeilen, 59 Funktionen): Ökonomie, KI-Policy, Kampf, Projektile, Separation, Spawning, Ansichtserzeugung, Schadenszahlen, Snapshot in einer Klasse; innere Klasse `Fighter` inklusive. Jede Balance-/KI-Änderung berührt dieselbe Datei, die auch das Rendering baut. | `game/scripts/battle.gd` (Funktionen `_tick_ai` bis `_sync_views`); Zählung per `git grep` | L (3–5 d, inkrementell: `Fighter` → eigene Datei, dann Economy/AI/View trennen) | Hoch — Testbarkeit und Reviewbarkeit aller künftigen Gameplay-Arbeit |
| A-04 | **Zustands- und Doku-Drift.** `DEV_STATE.json`/`BACKLOG.json` behaupten `currentTask T-D02`, `T-D02 pending` — obwohl `bea50b0` Combat-Feedback umgesetzt hat. Danach folgten am 09./10.12. ~25 Commits (Audio-Pipeline, Playtesting-Lab, Research-READY `b19064a`), von denen keiner in State/Backlog auftaucht. Wer nur die Pflichtlektüre liest, arbeitet auf einem veralteten Bild. | `DEV_STATE.json` (12-09) vs. `git log` (12-10) | S (State-Abgleich) | Hoch — behebt Vertrauensverlust in die zentrale Steuerdatei |
| A-05 | **Keine CI, keine Lockfiles.** Es gibt weder `.github/` noch irgendeine `requirements.txt`/`pyproject.toml`/Lockdatei im Git-Baum. `tests/run_suites.ps1` kennt nur 5 Suites (balance/assets/smoke/sim/export). Nicht verdrahtet sind u. a.: `tests/phase03_qa.py`, `phase03_anatomy.py`, `phase03_stress.py`, `validate_assets.py`, der komplette Research-Baum (`simulator/tests` 27 Tests, Playtesting-Regressions, Audio-`selftest`/`verify`, GDScript-Acceptance). Ein frischer Checkout kann — wie dieser hier — ohne `tools/` gar nichts laufen lassen, und niemand merkt es. | `git ls-files` (0 Treffer für CI/Lockfiles); `run_suites.ps1:51-98` | M (CI-Job: balance+assets+research-Python-Tests, Godot-headless, sobald Templates da sind) | Hoch |
| A-06 | **Supply-Chain-Lücken im Bootstrap.** `scripts/bootstrap.ps1` lädt Godot- und uv-Zips per `Invoke-WebRequest` **ohne Hashprüfung**; `scipy`, `numpy`, `requests` und `torchaudio` sind unpinned (nur `pillow==13.0.0` ist gepinnt, Z. 48); ComfyUI wird an ein Tag geklont (ok), aber die venv-`requirements.txt` des Tags wird ungeprüft installiert. | `scripts/bootstrap.ps1:37-48, 87-149` | M (SHA256-Pins + Lockfile mit Hashes für Projekt-venv) | Hoch (Sicherheit) / Mittel (Reproduzierbarkeit) |
| A-07 | **Tote Prototyp-Szenen fahren im Export mit.** `game/scenes/main.tscn` („Phase 01 placeholder“), `preview.tscn` (lädt die alten `walk_right_*.png`) und `phase02_preview.tscn` samt `game/scripts/skeletal_rig.gd` + `game/data/rigs/*` + `game/assets/phase02/*` werden von keiner produktiven Szene referenziert — nur untereinander. Das Export-Preset schliesst nur `tests/*` aus (`exclude_filter`), `embed_pck=true`: alles Tote landet im `.pck`. D16/D26 sagen selbst: Rig ist experimentell/verworfen. | `git grep` auf die Szenen/Skripte; `game/export_presets.cfg` | S (`exclude_filter` um die Szenen/Assets erweitern oder löschen; je 1 Commit) | Mittel (Buildgrösse, Klarheit) |

## P2 — Mittel (nächste 2–3 Sprints)

| ID | Befund | Beleg | Aufwand | Nutzen |
|---|---|---|---|---|
| A-08 | **Zweite Spielsimulation in Python.** `research/opencode/simulator/age_sim/` (u. a. `match.py` 1.080 Z., `model.py`, `ai.py`) implementiert das Spiel ein zweites Mal, um Balance zu messen. Das ist legitimiert (README des Tracks), aber ohne Drift-Alarm: Ändert sich `battle.gd`, lügt der Simulator still weiter. Das Playtesting-Lab wurde bereits einmal komplett „re-baselined“ (`89f3aec`). | `research/opencode/README.md`, `REBASELINE_efffda7.md` | M (Vertrags-Test: gemeinsame Fixtures/Kalibrationslauf in CI) | Hoch bei anhaltender Research-Nutzung, sonst Niedrig |
| A-09 | **Audio existiert, ist aber nicht im Spiel — und die Doku sagt das Gegenteil.** 191 WAVs (~50 MB) liegen in `research/opencode/audio/`, `AudioDirector.gd` ist als Drop-in beschrieben, aber `game/` enthält **0** Audio-Assets und keinen Audio-Aufruf (`git grep` leer). `docs/LICENSES.md`, `ARCHITECTURE.md` und `RELEASE_PROCESS.md:69` behaupten weiterhin „audio absent“. Drei mögliche Wahrheiten (integrieren / research-only / verwerfen) sind nicht entschieden dokumentiert. | `git ls-files game/**/*.wav` = 0; Commits `ac211ea`–`0227a39` | S für eine Entscheidung + Doku-Zeile; M–L für die Integration selbst | Mittel (verhindert stille Doppelarbeit) |
| A-10 | **Kandidaten-Pakete ohne Integrationspfad.** `research/opencode/candidates/` (ai-personalities, plus ungetrackt era-pool-floor und ranged-kiting) und `READY/INTEGRATION_LEDGER.md` liegen bereit, sind aber weder ins Spiel übernommen noch als verworfen markiert. Der Baum war bei Auditstart genau deshalb schmutzig (4 modifizierte Research-Dateien). | `git status` zum Audit; `READY/`-Ledger | S je Paket (Annehmen/Ablehnen im Ledger vermerken) | Mittel |
| A-11 | **Testlücken, die das Projekt selbst schon kennt** — und die weiterhin offen sind: (a) T-D06: nur `battle.result` wird assertet, nicht die Sichtbarkeit des Victory/Defeat-Panels im HUD (`_on_match_ended` ungetestet). (b) T-D07: keine Perf-Baseline bei voller Population. (c) T-D08: keine Prüfung, ob jede Ära ihr Roster aus eigenem Trickle bezahlen kann. Alle drei stehen als `pending` in `BACKLOG.json` und sind per `git grep` in den Tests weiterhin abwesend. | `game/tests/match_sim.gd:281-305`; `docs/BACKLOG.json` T-D06/07/08 | je S–M | Mittel (T-D08 schützt vor totem Content) |
| A-12 | **Fehlerpfad der Datenladung ist stumm.** `GameData.shared()` ignoriert den Rückgabewert von `load_all()`; `.errors` wird im gesamten Spielcode nie gelesen. Kaputte `game/data/*.json` äussern sich als leere Roster statt als klarer Fehler — die Balance-Suite fängt das in CI, das Spiel selbst nicht. | `game/scripts/game_data.gd:27-31, 34-60`; `git grep` auf `.errors` = nur Definition | S (`push_error`/Abbruch mit Meldung beim Boot, wenn `errors` nicht leer) | Mittel |
| A-13 | **Versionswiderspruch in der Lizenzdoku.** `docs/LICENSES.md:12` nennt „PyTorch 2.14.1“, gepinnt und begründet ist 2.9.1+cu128 (`DEPENDENCIES.md`, `bootstrap.ps1:47`, D11). Bei einer GPL/BSD-nachweisbaren Abhängigkeit ist das ein vermeidbarer Formfehler. | Doku-Abgleich | S (eine Zeile) | Mittel (Rechtsklarheit) |
| A-14 | **Godot ist (knapp) veraltet, der Rest nicht.** Am 10.12.2026 erschien Godot 4.8; gepinnt ist 4.7.2 (bewusste Pin-Entscheidung D1 — kein Notfall, aber ein Upgrade-Fenster mit Migrationsguide). Pillow 13.0.0 ist aktuell und behebt zugleich eine CVE, die <13.0 betrifft; ComfyUI v0.47.5 liegt auf Höhe der Zeit (v0.47.4 war am 07.12. aktuell). **Die Dependencies sind also nicht „alt“, sie sind nur unvollständig gepinnt (A-06).** | Externe Versionsrecherche 2026-12-12 | M (4.8-Migrationslauf durch alle Suites) | Niedrig–Mittel |

## Repo-Hygiene / tote Dateien (zahlenbasiert)

- **168,9 MB getrackt, davon 2.469 Dateien (84 %) `.png`/`.gif`/`.wav`.** Grösste Posten:
  `assets/phase03/` 1.476 Dateien (Kandidaten), gespiegelt in `game/assets/units/` (577);
  `game/assets/phase02/` (42) dupliziert `assets/phase02/` (129); `research/opencode/audio/`
  191 WAVs inkl. einer 11,7-MB-Preview-`wav`, die im Repo nichts verloren hat.
- **`reports/autonomous/` (76 Dateien, ~13 MB Logs/Journale)** ist kein Review-Evidence,
  sondern Session-Müll — und trägt A-01. Die nachträgliche Ignore-Regel (`.gitignore`
  verweist darauf) greift nur für neue Dateien.
- **Duplikate mit Drift-Potenzial:** Dieselben Frames existieren als Kandidat
  (`assets/phase03`) und als Spiel-Asset (`game/assets/units`) — der Sync per
  `scripts/sync_game_assets.py` ist der einzige legitime Weg (gut), aber jeder Handgriff
  am falschen Ort erzeugt zwei Wahrheiten. `assets/approved/` (8 Dateien) wird von
  `game/` nicht gelesen — die Ablage suggeriert einen Freigabepfad, den es nicht gibt.
- **`game/scenes/main.gd`** ist ein 4-Zeilen-Phase-01-Platzhalter; die echte Einstiegsszene
  ist `main_menu.tscn`. Wer die falsche Szene startet, sieht Erfolg („Phase 01 environment
  ready“) statt des Spiels.

| ID | Massnahme | Aufwand | Nutzen |
|---|---|---|---|
| A-15 | `reports/autonomous/**` enttracken, `*.jsonl`/`session.log` per Gitignore-Regel (geankert, wie bei `/tools/` gelernt) ausschliessen; 11,7-MB-Audio-Preview aus Git entfernen (Regenerierbar) | S | Mittel–Hoch (mit A-01) |
| A-16 | Tote Szenen/Assets (A-07) aus `game/` entfernen oder per `exclude_filter` aus dem Export halten; `assets/phase02`-Gerippe als Research-Doku (`ASSET_PIPELINE.md`) belassen, nicht als Spielressource | S–M | Mittel |
| A-17 | Einmalige Grösseninventur: Kandidaten-PNGs pro Zyklus auf das Bewertungsnötige reduzieren (Sheets/GIFs für Review genügen) — **nur mit Owner-Freigabe**, da Review-Artefakte betroffen sind | M | Mittel (Clone-Grösse, ~50 MB+) |

## README- und Doku-Lücken

`README.md` ist stellenweise gut (Layout, Quickstart, Ground Rules), aber an den
entscheidenden Stellen veraltet oder falsch:

1. **Widersprüchliche Statusabsätze.** Z. 22–25: „No individual asset is approved and
   `game/` loads none of it“ — Z. 48–56: „The game is playable now … Art is synced … 20 of
   60 cycles human-accepted“. Beides kann nicht gleichzeitig stimmen; der zweite Absatz
   ist der neuere.
2. **Fehlender ganzer Baum.** `research/opencode/` (388 Dateien: Simulator, Audio,
   Playtesting, Kandidaten, READY-Ledger) kommt im README-Layout nicht vor. Ebenso fehlt
   `REPOSITORY_SETUP_REPORT.md`, `spriteforge.json`/`spriteforge_styles/` und jede
   Erklärung, was `develop.ps1` mit `scripts/develop.py` tut.
3. **Kein Spieler-Einstieg.** Keine Steuerung, keine Voraussetzungen (GPU-Spalte steht nur
   in `REPRODUCIBILITY.md`), kein Hinweis, dass der Export aktuell **nicht** gebaut werden
   kann (A-02) und dass Linux/macOS trotz AGENTS.md-Ziel („Windows/Linux/macOS/browser“)
   nirgends gebaut oder getestet werden.
4. **Tote Verlinkung.** Z. 111 verlinkt `docs/GAME_DESIGN.md` — die Datei heisst
   `docs/GAME_DESIGN_DOCUMENT.md` (eine `GAME_DESIGN.md` existiert nur in `research/`).
5. **ARCHITECTURE.md beschreibt einen überholten Asset-Fluss** (ASCII-Flow
   `assets/source → assets/generated → assets/approved → game/`); der reale Fluss ist
   `units/` → ComfyUI → `assets/phase03` → Sync-Skript → `game/assets/units` (im selben
   Dokument weiter unten korrekt, aber der obere Flow widerspricht ihm).

| ID | Massnahme | Aufwand | Nutzen |
|---|---|---|---|
| A-18 | README: Statusabsätze zusammenführen, `research/`-Baum + Audio-/Playtesting-Stand ergänzen, Steuerung + Voraussetzungen + „Export derzeit blockiert“ aufnehmen, GAME_DESIGN-Link korrigieren | S (halber Tag) | Hoch für jeden neuen Mitleser/Agenten |
| A-19 | `ARCHITECTURE.md`: überholten Asset-Flow durch den realen ersetzen; Audio-Absatz an die Entscheidung aus A-09 angleichen | S | Mittel |

## Was gut ist (nicht anfassen)

- **Datengetrieben ohne Ausnahmen:** Jede Balancing-Zahl in `game/data/*.json`;
  `balance_check.py` (230 Checks, hier selbst gelaufen: PASS) erzwingt ID-Referenzen und
  verbietet hartcodierte Tuning-Werte.
- **Deterministische Simulation:** `step(delta)` statt `_process`-Logik (D48) macht
  headless Tests zum selben Codepfad wie das Spiel.
- **Art-Governance:** Sync-Skript als einziger Weg nach `game/`, Manifest mit
  ACCEPTED/PROVISIONAL pro Zyklus, kein Script „approved“ je (D50/D51) — vorbildlich.
- **Netzwerksicherheit der Pipeline:** ComfyUI bindet explizit an `127.0.0.1`
  (`start_comfyui.sh:8`); in allen Skripten kein `shell=True`, kein `eval`/`exec` auf
  Eingaben, `subprocess` nur mit Argumentlisten. PowerShell-`-ExecutionPolicy Bypass`
  ist dokumentiert und auf lokale Skripte begrenzt (Restrisiko: niedrig).
- **Gitignore-Lektion gelernt:** Der verankerte `/tools/`-Pattern (Kommentar Z. 11–16)
  zeigt, dass derselbe Fehler (ungeankerte Patterns schlucken neue Bäume) bei
  `reports/autonomous/` (A-15) noch zu wiederholen droht.

## Empfohlene Reihenfolge

| Schritt | Inhalt | IDs | Aufwand | Nutzen |
|---|---|---|---|---|
| 0 | Zugangsdaten rotieren, Journal-Baum enttracken (Owner) | A-01, A-15 | S–M | Kritisch |
| 1 | Export-Templates installieren → `export`-Suite grün; State/Backlog auf HEAD abgleichen | A-02, A-04 | S | Hoch |
| 2 | README-Korrekturen, ARCHITECTURE-Flow, LICENSES-Zeile; Audio-Entscheidung dokumentieren | A-18, A-19, A-13, A-09 | S | Hoch/Mittel |
| 3 | CI (balance, assets, Research-Python-Tests, Godot-headless) + Dependency-Pins mit Hashes | A-05, A-06 | M | Hoch |
| 4 | Tote Szenen aus Export entfernen; Audio- + Kandidaten-Integration entscheiden | A-07, A-09, A-10 | S–M | Mittel |
| 5 | `battle.gd` schrittweise zerlegen (Fighter, Economy, AI, View); Simulator-Drift-Test | A-03, A-08 | L | Hoch (langfristig) |
| 6 | Tests T-D06/T-D07/T-D08 nachziehen; Godot-4.8-Evaluierung | A-11, A-14 | M | Mittel |

*Dieser Bericht ändert ausser seiner eigenen Ablage unter `AUDIT.md` nichts. Alle
Sicherheits-, Lösch- und Historienmassnahmen erfordern eine Owner-Entscheidung.*
