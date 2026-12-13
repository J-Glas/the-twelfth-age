# AUDIT — Age Evolution (Open Beta v0.1)

Read-only-Audit vom 2026-12-12. Einzige Änderung dieser Prüfung ist diese Datei.
Es wurden **keine Test-Suites ausgeführt** (sie schreiben Artefakte wie
`reports/_suites.json`), daher ist jeder Laufzeit-/Renderstatus hier
`NOT VERIFIED`; Aussagen der Repo-Dokumentation (z. B. `docs/STATE.md`)
werden als solche zitiert, nicht als eigenes Ergebnis.

| Feld | Wert |
|---|---|
| Geprüfter Stand | `HEAD` = `9cc7195` (`feat(hud): rebuild battle HUD with pixel 9-slice frames and AoW1 cards`, 2026-12-11) |
| Arbeitsbaum zum Audit-Zeitpunkt | **Nicht sauber** — vorbestehende, nicht von diesem Audit stammende Änderungen (T-006-WIP): `battle.gd`, `balance.json`, `visuals.json`, `capture.gd`, `match_sim.gd`, `shoot.ps1`, `docs/GOLDEN_MATCH.json` modifiziert; ungetrackte Screenshots `reports/screenshots/beta_t006_turret_*.png`, `_inspect_*.png`, `_probe_*.png` sowie `.elc.json`. Alle Zahlen unten beziehen sich, falls nicht anders markiert, auf `HEAD`. |
| Methode | Statische Inventur (`git ls-files`, Hash-Dublettenanalyse über PNG/WAV/GIF), Code-Lektüre der Kernpfade, Referenz-/Verdrahtungsprüfung aller Skripte und Tests, Abgleich gegen `AGENTS.md`, `docs/factory/BETA_DECISIONS.md`, `docs/STATE.md`, `docs/TASKS.md` |
| Vertrauenswürdige Größenordnung | 2.837 getrackte Dateien, 255,1 MiB: `assets/` 1.626 Dateien / 97,7 MiB, `reports/` 246 / 90,0 MiB, `game/` 801 / 66,0 MiB. Nach Endung: 2.047 PNG (139,6 MiB), 398 WAV (109,0 MiB), nur 48 GD-Dateien (0,9 MiB) und 62 PY-Dateien (0,7 MiB). Das Repo ist ein Asset-Archiv mit einem kleinen Spiel darin — nicht umgekehrt. |

**Aufwandsskala:** `XS` < 2 h · `S` ½–1 Tag · `M` 2–4 Tage · `L` 1–2+ Wochen.
**Nutzen:** Hoch = Beta-Release/Freeze oder Entwickler-Maschine direkt gefährdet · Mittel = Größe, Wartbarkeit, Spielerfahrung spürbar besser · Niedrig = Kosmetik.

## Priorisierte Maßnahmenliste

| # | Befund | Prio | Aufwand | Nutzen |
|---|---|---|---|---|
| A-01 | Steuerung widerspricht dem gesperrten Schema (Space = Pause statt Era Special, R = Restart statt Era Advance, Esc = Menü, `1/2/3`/`Q` fehlen, kein Edge-Pan) — `game/scripts/hud.gd:986-1007`, deckt sich mit offenem `T-009` | P0 | M | Hoch |
| A-02 | Keine Regressionstests für `QA-01` (Queue-Cancel per Order-ID), `QA-02` (Era-Doppelpresse), `QA-05` (`step()`-Rückkehr am Matchende), `QA-08` (HUD-Anker) — der unabhängige Probe deckt nur PAUSE/TURRET/XP/TIME (12 Checks, `game/tests/opencode_probe.gd`) — offener `T-007` | P0 | M | Hoch |
| A-03 | Spielmechanik-Daten weichen von `BETA_DECISIONS.md` ab: Era Advance kostet noch Gold (`advance_cost` 220/620 in `ages.json`) statt XP-only, Default-Difficulty ist `soldier` statt Tier 3 `Veteran`, kein Doppelgold ab 900 s (in `balance.json` nicht vorhanden), Match-Limit 600 s statt 10–15 Min. — offener `T-008`. **Korrektur 2026-12-13** (Commit `2f4741e`, Issue #25): Drei der vier Abweichungen sind geschlossen. Era Advance ist XP-only (`advance_experience` in `ages.json`), `match.double_gold` ab 900 s ×2 und `match.time_limit_seconds` 1200 s / `match.attrition` 600 s sind in `balance.json` vorhanden; der Default ist `veteran` (nicht `soldier`). Messung: der Default-Tier erreicht jetzt Era 2/2, Matches enden auf zerstörter Basis mit `decided_by_the_time_limit 0`, Default-Tier-Pace 275.57–309.65 s (Details: `docs/decisions/2026-12-14-xp-only-era-advance-and-pacing.md`, Abschnitt „Re-measured after the rebase onto master“). Die vierte Abweichung, die 10–15-Minuten-Pace, bleibt `NOT VERIFIED` (gemessen 4.6–5.2 Min). | P0 | M | Hoch |
| A-04 | Alle 9 Einheiten sind skalierte/umgefärbte Cryptkin-Knight/Slime-Sprites (`assets/packs/LICENSES.json`: „derived from the Cryptkin Free 16x16 character pack“) und verletzen damit Gate 1 in Stage 01 („No 16x16 slimes, no cloned knights“) — offener `T-002`, durch Owner-Assets blockiert | P0 | L | Hoch |
| A-05 | Türme stehen laut `docs/ARCHITECTURE.md:46` „in front of the base“ statt auf Stack-Slots; eine `*_damaged`-Variante existiert für die Ära-eigenen Namen (`mythic_dawn`/`arcane_empire`/`orbital`) nicht, der Damage-State-Lookup in `art_library.gd:96-101` fällt deshalb immer auf das intakte Sprite zurück — offener `T-006` (WIP im Arbeitsbaum liegt bereits vor) | P0 | M | Hoch |
| A-06 | Download-Kette ist fail-open: `scripts/bootstrap.ps1:91,145` lädt Godot- und uv-ZIP **ohne jede Hashprüfung** und führt sie danach aus; `scripts/fetch_export_templates.ps1:103-115` extrahiert ein 1,3-GB-Archiv auch bei fehlschlagender/fehlender SHA512-Prüfung (in `docs/DEPENDENCIES.md:62-67` selbst dokumentiert) | P0 | XS–S | Hoch |
| A-07 | `base_defence` existiert als Suite, ist aber nicht in `-Suite all` (`tests/run_suites.ps1:119-124`); mehrere Python-Prüfungen (`fresh_import_check`, `structure_import_check`, `sync_pipeline_check`) laufen in keinem dokumentierten Gate. Es gibt **keine CI** (`.github/` fehlt komplett) — „12/12 Suites PASS“ ist eine lokale Momentaufnahme ohne Fremdprüfung | P0 | S (Verdrahtung) / M (CI) | Hoch |
| A-08 | Repo-Bloat: 544 Byte-identische Dubletten-Gruppen über PNG/WAV/GIF = **~66,3 MiB verschwendetes Volumen** (~26 % des Repos), größter Block `assets/phase07/audio/` (53,8 MiB) als byte-identische Kopie von `game/assets/audio/`. Hinzu kommen 9,3 MiB im Export schattierte/unerreichbare Artefakte in `game/assets` (s. u. §2) | P1 | S–M | Hoch (Zip-/Klon-Größe) |
| A-09 | Schulden in der Spielszene: Guide-Lane (Onboarding, Field Guide, Practice, Post-Battle, Credits) ist vom Hauptmenü erreichbar (`main_menu.gd:178-197`) und wird mit exportiert, steht aber nicht im geschlossenen Beta-Scope — vor dem Freeze explizit entscheiden: behalten (QA-Fläche einfrieren) oder aus dem Export ausschließen | P1 | S (Entscheidung) + XS (Filter) | Hoch |
| A-10 | Keine Dependency-Sperrdatei: `pyproject.toml` deklariert **keine** Abhängigkeiten (nur Ruff); `scipy`, `numpy`, `requests`, `torchaudio` und `transformers>=4.50.3` sind unpinned/floating (`bootstrap.ps1:48`, `:125`), Ruff/gdlint/jscpd/gitleaks haben weder Version noch Config im Repo (jscpd/gitleaks nur als Kommandozeile in `docs/archive/OVERNIGHT_PLAN.md`) | P1 | M | Hoch |
| A-11 | Python-Versionsangaben widersprechen sich an drei Stellen: `docs/DEPENDENCIES.md:13` „Python 3.15.2 (system)“, `pyproject.toml:22` `target-version = "py312"`, und `bootstrap.ps1:107` nimmt ungefragt das System-`python` auf dem PATH. Frische Maschine = Zufallsversion | P1 | XS | Mittel–Hoch |
| A-12 | Dokumentationsdrift: `README.md:54` behauptet „Five eras, twelve units“ (Ist: 3 Ären, 9 Einheiten), `docs/ARCHITECTURE.md:10-13` behauptet 10 Ären/40+ Einheiten/30+ Strukturen/`techs.json` (nichts davon existiert), `docs/STATE.md:17` nennt `7ef7948` als letzten verifizierten Commit (HEAD ist zwei Commits weiter), Link `docs/GAME_DESIGN.md` in `README.md:111` ist tot | P1 | S | Hoch (Vertrauen/Spieler) |
| A-13 | Gottes-Objekt `battle.gd`: 2.798 Zeilen (HEAD), 154 Funktionen — ein einzelnes `Fighter`-Inner-Class-Modell ist sauber, aber Wirtschaft, KI, Kampf, Projektile, Animation, Rendering aller Körper und Matchende leben in einer Datei; `hud.gd` (1.250 Zeilen) greift direkt auf `battle.*` zu statt nur über die deklarierten Signale (`battle.gd:22-29`). `gdlintrc` erlaubt bis `max-file-lines: 3500`/`max-public-methods: 60` und zementiert den Zustand | P1 (post-freeze) | L | Mittel–Hoch |
| A-14 | Drei parallele Aufgaben-Ledger konkurrieren: `docs/TASKS.md` (Beta, T-001…T-012), `docs/BACKLOG.json` (99 Tasks, 79,7 kB, `updated 2026-12-10`, Phase `alpha01`/`M4c`), `docs/DEV_STATE.json` (78 Requirements, 48,2 kB) — `STATE.md` erklärt den Beta-Ledger zum Arbeits-Ledger, die beiden JSON-Ledger bleiben für `elc`-Hooks kanonisch. Ergebnis ist vorprogrammiert: Zahlen und Stati driften bereits (s. A-12) | P1 | S (Entscheidung + Archiv) | Mittel |
| A-15 | Tote/ungenutzte Dateien im Spielpfad: 4 verwaiste `*.gd.uid` ohne `.gd` (`main`, `phase02_preview`, `preview`, `skeletal_rig`), 23 unerreichbare Stone/Industrial-Bild-/Strukturdateien (3,66 MiB), 21 durch Ära-eigene Plates schattierte Dateien (5,68 MiB) — Details §2 | P1/P2 | XS–S | Mittel |
| A-16 | Einmal-Migrationsskripte ohne jede Referenz: `pipelines/register_cryptkin_licence.py` und `pipelines/switch_roster_to_cryptkin.py` (0 Referenzen im Repo); `phase03_gallery.py`/`phase06_evidence.py` referenzieren nur sich selbst. `tests/sync_pipeline_check.py` ist ein verwaister Test (0 Referenzen). Kurz: ausführbares Altmetall, das bei versehentlichem Lauf Schaden anrichten kann (Roster-Switch!) | P1 | XS | Mittel |
| A-17 | `.elc.json` (lokale Maschinenkonfig, ungetrackt) steht **nicht** in `.gitignore` — versehentlicher Commit mit absoluten Pfaden ist nur einen `git add` entfernt; `_*.png`-Inspektionsartefakte unter `reports/screenshots/` sind vom `reports/_*`-Ignore nicht erfasst | P1 | XS | Mittel |
| A-18 | Versions-/Namenswirrwarr: `project.godot`/Export-Preset sagen `0.3.0`, Ziel heißt „Open Beta v0.1“, STATE/TASKS sagen „Windows `.zip`“. Der Spieler bekommt eine `0.3.0` mit Beta-v0.1-Aufmachung (oder umgekehrt) | P2 | XS | Mittel |
| A-19 | Export-Hygiene: `export_filter="all_resources"`, `exclude_filter="tests/*"` (`export_presets.cfg:9-11`) — `scripts/selftest.gd` (200 Zeilen Dev-Selbsttest, vom Menü geprelodet), Guide-Szenen, schattierte Alt-Plates und die 9 Legacy-WAVs (1,03 MiB, Fallback in `audio_director.gd:25-34`) landen alle im `.pck`; `encrypt_pck=false` plus einpackte Console-Wrapper ist für einen Offline-Singleplayer vertretbar, sollte aber eine bewusste Entscheidung sein | P2 | XS | Mittel |
| A-20 | Fehlende Features mit Prio aus Beta-Scope: kein Fullscreen-Umschalter in GDScript auffindbar (T-011), Master-Volume nur als Zyklus-Button statt Slider (`hud.gd:695`), `music_volume`-Default `0.0` (`audio_director.gd:79`) lässt 20 MiB Musik-Loops wirkungslos ausliefern, Rollenname im Datenmodell ist `siege` statt gesperrtem `Heavy` (0× `heavy` in `units.json`) | P2 | S | Mittel–Niedrig |

> Hinweis zu A-04/A-05/A-01–A-03: Die Hälfte der P0-Funde sind bereits als
> `T-002`, `T-006`–`T-009` im Beta-Ledger geführt. Dieser Audit bestätigt sie
> mit Code-Evidenz und priorisiert sie; er erfindet sie nicht neu. Was der
> Ledger **nicht** führt, sind A-06 bis A-20.

## §1 Architektur

**Stärken (verifiziert):**

- Datengetriebenes Kernmodell hält, was `ARCHITECTURE.md` verspricht: `units/ages/structures/specials/balance.json` sind klein (1,3–15,8 kB), der Roster ist exakt 3×3, jede Datendatei trägt ein `_about` mit Provenienz. Neun Einheiten, drei Türme, drei Specials — die Daten sind ehrlicher als die Doku, die sie beschreibt.
- Determinismus als tragende Idee: `golden_match_scenario.json` + Fingerprint (`docs/GOLDEN_MATCH.json`) + feste Zeitschritte machen Sim-Läufe reproduzierbar; `step(delta)`-Trennung (`battle.gd:13-16`) ist ein sauberer Headless-Haken.
- Szenen sind echte Stubs (177–320 Byte), der Baum entsteht in GDScript (`battle.tscn`, `main_menu.gd`). Keine verstreute Editor-Verdrahtung, die niemand reviewen kann.
- Kein Autoload, keine globale Spieluhr, nur zwei `preload`-Kopplungen von `battle.gd` aus (FatalData, BattleFx) — die Kopplung läuft über Signale `match_ended/refused/era_advanced/special_fired` und über direkte Feldzugriffe des HUD (letztere sind das Problem, s. A-13).
- `ArtLibrary` (`art_library.gd`) ist die einzige Stelle, die entscheidet, welches Bild ein Frame bekommt, inklusive Miss-Caching und Fehlerbericht — ein vorbildlicher Degradationspfad.

**Schwächen:**

1. **`battle.gd` ist ein Monolith mit 154 Funktionen auf 2.798 Zeilen (HEAD; WIP-Arbeitsbaum 2.925).** Die innere `Fighter`-Klasse vereint Unit, Turm und Basis sinnvoll, aber Wirtschaft, KI-Entscheidungen, Zielwahl, Schaden, Projektile, Trennung, Animation, HP-Balken und Endbedingungen teilen sich eine Datei und einen Namensraum. Jeder Balance-Eingriff (T-006/T-008) muss durch alles. `gdlintrc` (`max-file-lines: 3500`, `max-public-methods: 60`) legitimiert das Wachstum, statt es zu begrenzen.
2. **Zwei Aliasing-Systeme für dieselbe Sache.** `ArtLibrary.ERA_ART` mappt `mythic_dawn→classical`, `arcane→medieval`, `orbital→futuristic` (`art_library.gd:22-26`), und `structures.json` führt parallel ein `art_era`-Feld pro Turm — das **niemals gelesen wird** (kein Treffer in `game/scripts`). Zwei Wahrheiten, eine davon tot. Dazu kommt `game_data.gd` als zentraler Lader mit eigenem Fallback-Verhalten. Neue Entwickler müssen raten, welches System gewinnt.
3. **Die Guide-Lane ist ein zweites Produkt im Produkt.** `game/scenes/guide/*` + `game/scripts/guide/*` umfassen ~6.000 Zeilen (Onboarding 691, Field Guide, Practice, Post-Battle-Analysis, fünf Page-Klassen) plus eigene Suiten (`guide` 519 + `guide_playtest` 316 Checks laut Archiv). Sie ist vom Hauptmenü aus erreichbar, hat aber weder im Beta-Scope (`BETA_DECISIONS.md`) noch in `T-xxx` eine Aufgabe. Vor dem Freeze-Fenster (Sonntag 18:00 CET) ist das die größte Scope-Fläche ohne Owner-Entscheidung (A-09).
4. **Begriffsdrift im Datenmodell.** Gesperrt ist `Melee/Ranged/Heavy`; geliefert: `melee/ranged/siege` in `units.json`, dazu `attack_type`/`armor_class` als Counter-Achse. Der Counter-Kommentar in `battle.gd:93-96` behauptet, die Matrix sei Identität — `balance.json` führt inzwischen Multiplikatoren 0,6–1,35. Kommentar und Daten widersprechen sich; wer dem Kommentar glaubt, tuned falsch.
5. **Lizenz-/Notice-Kette ist gut, aber der Spieler sieht sie nicht.** `assets/packs/LICENSES.json` → `scripts/generate_third_party_notices.py` → `THIRD_PARTY_NOTICES.md` + `game/THIRD_PARTY_NOTICES.txt` im Export-Include ist der sauberste Teil des Repos. Ebenso vorbildlich ist „kein Tracking, keine Telemetrie“: `presentation_settings.gd` schreibt nur per Whitelist (Felder, Typen, Wertebereich 0.0–1.0, 4.096-Byte-Cap beim Lesen, `presentation_settings.gd:14-42`) — dieses Muster sollte als Vorlage für alle `user://`-Schreibpfade stehen.

## §2 Tote Dateien und Ballast (mit Zahlen)

Gesamtbild: **255,1 MiB getrackt**, davon nur ~2,9 MiB Code+Daten. Die größten
Einzeldateien sind Musik-Loops (je 2–4,7 MiB), Key-/Screenshot-PNGs in
`reports/player_experience/` (2,06–2,47 MiB bei 2560×1440). Keine LFS
(`.gitattributes` markiert nur `binary`), jede Löschung in HEAD schrumpft die
Klon-Größe nur für Neu-Klone ohne Historie — daher ist die Reihenfolge:
erst Export-Ballast entfernen (sofortiger Spieler-Nutzen), dann Repo-Quellen
konsolidieren (Nutzen für alle künftigen Klone nur mit History-Rewrite, der
hier **nicht** empfohlen wird).

| Kategorie | Umfang | Urteil |
|---|---|---|
| Byte-identische Dubletten (Hash-verglichen) | 544 Gruppen, 2.023 Dateien, **~66,3 MiB** Überschussvolumen. Spitzenreiter: alle 5 Musik- und 5 Ambience-Loops doppelt (`assets/phase07/audio/...` ↔ `game/assets/audio/...`, 33,3 MiB allein für die 10 Loops), danach `assets/phase06/battlefield/*` ↔ `game/assets/battlefield/*` (~5,5 MiB) und der gesamte `phase05/07`-SFX-Baum | **Designfehler, kein Unfall:** Die Sync-Policy committet Quelle *und* Ziel. Empfehlung: die `assets/phase0*`-Bäume aus Git nehmen (Quelle = Pipeline-Re-Run aus `units/`+`pipelines/`) oder umgekehrt. Nicht beides. |
| `reports/`-Artefakte | 246 Dateien, **90,0 MiB** (35 % des Repos): `player_experience/` 108 Dateien/48,4 MiB in drei Auflösungen, `screenshots/` 36/15,4 MiB, `phase06/` 9/11,1 MiB | Evidenz mit Hash-Zitat ist im Repo-Hygiene-Sinn gerechtfertigt, aber 2560×1440-Vollbilder pro Szene×Sprache×Auflösung sind Zehnerpotenzen zu viel. Empfehlung: Evidenz klein (1280×720, indiziert) + Hash bleibt, oder Auslagerung nach `assets/approved/`. |
| Unerreichbar per Namens-Mapping (Stone/Industrial, nicht-Audio) | 23 Dateien, **3,66 MiB**: `field/mid/ground/scenery_*_stone|industrial`, `base/turret_*_stone|industrial(_damaged)`, `prop_stone_*`, `prop_industrial_*`, `era_stone/era_industrial.png`, `proj_stone.png` | `ERA_ART` mappt keine Ära auf `stone`/`industrial`; `props.json` nutzt nur classical/medieval/futuristic-Props. **Achtung Gegenprobe:** Die *Audio*-Varianten mit Stone-/Industrial-Namen sind **nicht** tot — `audio_cues.json` rekeyt 65 Varianten explizit um (`sword_impact_industrial_* → arcane_empire`, `*_stone_* → mythic_dawn`). Wer nur nach Dateiname löscht, löscht spielbares Audio. |
| Durch Ära-eigene Plates schattiert | 21 Dateien, **5,68 MiB**: 9 `field/mid/ground_{classical,medieval,futuristic}.png` (4,58 MiB) + 12 `base/turret_{classical,medieval,futuristic}(_damaged).png` (1,10 MiB) | `art_names()` bevorzugt die Ära-ID; sobald Pack-Plates existieren (`field_mythic_dawn.png` etc. existieren), werden die Leihgaben nie geladen. Doppelt schädlich: Die schattierten `*_damaged`-Dateien sind zugleich die einzigen Damage-States — sie sind jetzt unerreichbar, weil der exakte Pfad `*_mythic_dawn_damaged.png` nicht existiert (s. A-05). Entweder Ära-eigene Damaged-Varianten liefern oder die Leihnamen wieder zum primären Pfad machen. |
| Legacy-Fallbacks, aber verdrahtet | 9 WAVs, 1,03 MiB (`ambience/victory/defeat/…`, angerufen aus `audio_director.gd:25-34`) | **Nicht tot.** Nur vermerken, nicht löschen. Testfall für jeden Aufräumenden: String-Referenz ≠ Lade-Pfad, und umgekehrt. |
| Verwaiste Godot-Metadaten | 4 × `*.gd.uid` ohne zugehörige `.gd`: `game/scenes/main.gd.uid`, `phase02_preview.gd.uid`, `preview.gd.uid`, `game/scripts/skeletal_rig.gd.uid` | Reine Altlast, gefahrloses Löschen (XS). |
| Einmal-Skripte (0 Referenzen) | `pipelines/register_cryptkin_licence.py` (121 Z.), `pipelines/switch_roster_to_cryptkin.py` (123 Z.); nur Selbstreferenz: `phase03_gallery.py` (146 Z.), `phase06_evidence.py` (169 Z.) | Archivieren unter `pipelines/archive/` oder löschen. Das Roster-Wechselskript gehört **nicht** in ausführbarer Form ins Repo einer eingefrorenen Beta. |
| Alt-Roster-Quellen | `units/specs*` (12 Specs der 5 Alt-Ären), `assets/approved/stone_warrior*` (5 Dateien), `assets/source/phase06/*` (11 Dateien, 11,7 MiB), `spriteforge_styles/*` | Historisch wertvoll, beta-irrelevant. Als Archiv markieren statt löschen — aber aus dem `units/`-Hauptpfad entfernen, damit kein Tool sie versehentlich als aktuelle Specs liest. |
| Unverdrahteter Test | `tests/sync_pipeline_check.py` (133 Z., 0 Referenzen) | Entweder ins Gate nehmen oder löschen — siehe §3. |

## §3 Fehlende Tests

Vorhandensein ist nicht das Problem — es gibt ausgreifende Suiten
(Godot: `smoke`, `sim`, `balance`, `assets`, `guide`, `guide_playtest`,
`duel`, `perf`, `probe`, `acceptance`, `difficulty`, `export` plus Python-
Prüfungen für Balance, Asset-Integrität, Notices). Die Lücken sind präzise:

1. **A-07 ist der strukturelle Kernbefund.** `run_suites.ps1 -Suite all` fährt
   12 Suiten. Nicht enthalten: `base_defence` (existiert, 272 Zeilen, nur per
   Einzelsuite erreichbar), `controller` (separates Pflichtgate laut
   `AGENTS.md` — ok, aber dann ist „all“ sprachlich falsch), `artq`
   (bewusst ausgeschlossen, `run_suites.ps1:267-271`). Die Python-Prüfungen
   `tests/fresh_import_check.py`, `tests/structure_import_check.py`,
   `tests/sync_pipeline_check.py` werden von **keinem** Runner, keiner
   `develop.ps1`-Stufe und keinem Pre-Commit-Pfad aufgerufen — sie sind
   Dokumentation mit Testkörper. `pe_icon_check.py` läuft nur indirekt über
   `verify_export.ps1`. Ergebnis: Ein Commit kann grün durch `all` laufen,
   während `base_defence`/Strukturimport gebrochen sind.
2. **Regressionstests für die bekannten QA-Defekte fehlen** (A-02). Der
   unabhängige Probe (`opencode_probe.gd`, ausdrücklich „COPIED DELIVERABLE —
   do not edit“) deckt PAUSE-01…04, TURRET-01…05, XP-01, TIME-01/02 ab — gute
   Abdeckung für *seine* fünf Themen, aber `QA-01/02/05/08` aus
   `docs/qa/EDGE_CASE_AUDIT.md` haben keinen automatisierten Anker. Der
   klassische Fehler (index-basiertes Cancel statt Order-ID) wird ohne Test
   immer wieder „gefixt“ werden.
3. **Input und Settings sind testfrei in genau den Achsen, die T-009/T-011
   ändern werden.** Keine Tests für: `1/2/3`-Kürzel pro Karte, `Q/E`-Türme,
   `Space`=Era Special, `R`=Era Advance, `Esc`=Pause, Maus-Edge-Pan/Drag,
   A/D+Pfeile zusammen, Settings-Persistenz über Neustart, Fullscreen.
   Der Rauchtest (`scene_smoke.gd`, 3.397 Zeilen — selbst ein Monolith) prüft
   Kartenlesbarkeit und demonstriert Keyboard-Handling nur implizit.
4. **Visuelle Gates sind ehrlich, aber nicht wiederholbar.** Stage 01 verlangt
   inspizierte Screenshots — korrekt für Kunst, aber es gibt keinen
   automatischen Unterschieds-Anker (z. B. Perzeptual-Hash der drei
   Ära-Screenshots), sodass „sieht noch aus wie vorher“ von menschlicher
   Disziplin abhängt. Die im WIP-Arbeitsbaum liegenden `beta_t006_turret_*.png`
   sind genau der richtige Evidenz-Typ — nur eben ungetrackt und ohne dass
   `capture.gd` als Suite verdrahtet wäre.
5. **Keine Coverage-Metrik, kein Mutations-/Transplantationsschutz.** Bei
   handgeschriebenen GDScript-Suiten ist das normal; die Kompensation wäre
   ein einziger, rigoros verdrahteter Gate-Lauf (lokal via `elc`/Hook oder
   CI). Aktuell hängt selbst dieser von der Disziplin des Bedieners ab.

## §4 Veraltete / ungepinnete Dependencies

Zu „veraltet“ im Sinne von „es gibt eine neuere Version upstream“ kann dieser
Audit keine belastbare Aussage treffen (kein Upstream-Abgleich durchgeführt,
`NOT VERIFIED`). Was sich statisch beweisen lässt, ist schlimmer: **die
meisten Pins sind gar keine.**

| Komponente | Ist-Zustand | Befund |
|---|---|---|
| Godot 4.7.2-stable | Überall konsistent gepinnt, Version wird aus dem Binary gelesen (`fetch_export_templates.ps1:39-46`), Hash `ed1daf0bf` dokumentiert | **Positiv.** Einzige Lücke: die Download-Integrität (A-06). Ob 4.7.2 noch die richtige Wahl ist, ist eine Owner-Entscheidung (Rollback-Grund fehlt im Doku-Ausschnitt). |
| Projekt-Python (`tools/venv`) | `pillow==13.0.0` gepinnt; `scipy`, `numpy`, `requests` ohne Version (`bootstrap.ps1:48`) | Floating installiert heute etwas anderes als morgen. Keine `requirements.txt`-Sperrdatei, kein Hash. Dazu Versionswirrwarr A-11. |
| ComfyUI | Tag `v0.47.5` via `git clone --branch` (Tiefe 1), kein Commit-Pin verifiziert danach; `requirements.txt` des Tags enthält u. a. `transformers>=4.50.3` | Mutable Tag + floating Transitive = nicht reproduzierbar. Forge dagegen pinnt per Commit-Checkout (`bootstrap.ps1:135-137`) — als Vorbild direkt kopieren. |
| Torch `2.9.1+cu128` | Gepinnt, mit dokumentierter Absturz-Ursache für neuere Versionen (`DEPENDENCIES.md:19-21`, RTX 4060 Ti / WinAV) | Bewusst alt, nicht „vergessen“. Post-Beta-Reevaluation vermerken, jetzt in Ruhe lassen. |
| Dev-Tools (ruff, gdlint, jscpd, gitleaks) | `pyproject.toml` konfiguriert Ruff-Regeln (gut begründet), `gdlintrc` existiert; **keine Versionen, keine Binaries im Repo** (`tools/` ist gitignored), jscpd/gitleaks ohne Konfigurationsdatei — nur Kommandozeilen in Archiv-Doku | „Grüne Gates“ sind von der Maschine des Ausführenden abhängig. Die Gate-Definition sollte Versionen + vollständige Kommandozeilen + Konfigs im Repo führen (XS für gitleaks/jscpd-Config, S für Tool-Pinning). |
| uv `0.13.13`, CPython 3.12.16 (ComfyUI) | Gepinnt | Positiv — bis auf den fehlenden Hash beim Download (A-06). |

## §5 Sicherheit

**Bedrohungsmodell dieses Repos:** Offline-Singleplayer, keine Nutzerdaten,
kein Netzwerk im Spiel. Das Angriffsziel ist die **Entwickler-Maschine**
(26-GB-Toolchain unter `tools/`, ausgeführt via Bootstrap), nicht der Spieler.
Die Prioritäten unten folgen diesem Modell.

| # | Befund | Schwere | Evidenz |
|---|---|---|---|
| S-01 | **Fail-open Downloads mit späterer Code-Ausführung.** Godot-ZIP und uv-ZIP werden per HTTPS geladen, entpackt und die Binaries ausgeführt — ohne eine einzige Hash-/Signaturprüfung. Kompromittiertes GitHub-Release (oder MITM mit gebrochenem TLS in einer Firmenumgebung) = sofortige Code-Ausführung mit Nutzerrechten auf dem Dev-Rechner. Analog die Export-Template-Kette: SHA512-Vergleich ist „best effort“; bei Exception oder fehlender Summenzeile geht es mit „size check only“ weiter (`fetch_export_templates.ps1:109-115`), das 1,3-GB-Archiv wird trotzdem extrahiert. | **Hoch** (Dev-Maschine) | `bootstrap.ps1:91,145`; `fetch_export_templates.ps1:103-115`; von `DEPENDENCIES.md:62-67` selbst als offene Lücke geführt |
| S-02 | **Mutable Tags + floating Pakete in der Toolchain** (ComfyUI-Tag, `scipy/numpy/requests/torchaudio/transformers>=`). Selbst ohne Angriff driftet die Umgebung; mit Angriff (Typo-Squat, Tag-Force-Push) ist kein Abgleich möglich. | Mittel–Hoch | §4 |
| S-03 | `powershell -ExecutionPolicy Bypass` ist der dokumentierte Normalweg (README, `run_suites.ps1`, `develop.py:343`, Export-Skripte). Für lokale Dev-Skripte vertretbar, aber es trainiert das Muster „Repo-Skript ohne Prüfung ausführen“ — und es gibt keinen Signatur- oder Hash-Anker für die Skripte selbst. | Niedrig–Mittel | verstreut, z. B. `scripts/develop.py:343` |
| S-04 | **Positivbefund:** Im Runtime-Code (`game/scripts`, `game/scenes`) kein `HTTPRequest`, kein `OS.execute`, keine `load()`-Ausführung von Daten; `subprocess`-Aufrufe in `scripts/`/`tests/` sind argv-Listen ohne `shell=True`; ComfyUI bindet explizit nur `127.0.0.1:8188` (`scripts/start_comfyui.sh:8`). `presentation_settings.gd` implementiert Whitelist, Typprüfung und Größenkappe vorbildlich. | — | Grep über `game/` und `scripts/` |
| S-05 | **Positivbefund mit Grenze:** Keine Secret-Muster (API-Keys, private Schlüssel, Tokens, `password=`) in den gelesenen Codepfaden gefunden. Aber: `gitleaks` wurde in diesem Audit **nicht ausgeführt** (Tool nicht gepinnt/vorhanden) — die Aussage ist `NOT VERIFIED` für das Gesamt-Repo inkl. 255 MiB Binärhistorie. | Niedrig (Restrisiko) | Grep; Laufzeitprüfung ausstehend |
| S-06 | `.elc.json` nicht gitignored (A-17) — lokale Konfig mit mutmaßlich absoluten Pfaden/Identitäten könnte versehentlich committed werden. Zusätzlich: `reports/_*`-Ignore greift nicht für `reports/screenshots/_*.png`. | Niedrig | `.gitignore`, Arbeitsbaumstatus |
| S-07 | Export: `encrypt_pck=false`, Console-Wrapper mit an Bord, unsignierte `.exe`. Für ein kostenloses Offline-Browser-Spiel-Erbe ist PCK-Verschlüsselung kein Schutz, und Cheating ist kein Fremdschaden-Risiko; die reale Konsequenz ist nur Spieler-Friktion (SmartScreen-Warnung) — gehört in die itch.io-Seite (`T-012`), nicht in Crypto. | Niedrig | `export_presets.cfg:17-25` |

## §6 README- und Dokumentationslücken

Das `README.md` ist im Kern ein Entwickler-/Pipeline-Dokument aus der
Alpha-Phase (Phasen 01–03, ComfyUI, Sprite Forge, 26 GB Toolchain), dem ein
Spieler- und Beta-Abschnitt nie gewachsen ist.

1. **Falsche Produktbehauptungen.** „Five eras, twelve units“ (`README.md:54`),
   „20 of 60 unit cycles are human-accepted“ (Z. 55) und die Phasen-Tabelle
   (Z. 14-20, endet bei `03-rev` mit `REVISED_PENDING_REVIEW`) beschreiben ein
   Spiel, das es so nicht mehr gibt. Ist-Zustand: 3 Ären, 9 Einheiten,
   Cryptkin-Recolors, Beta-Ledger `T-001…T-012` mit `T-005 DONE`.
2. **Der Quickstart funktioniert auf einer frischen Maschine nicht.** Z. 48-52
   zeigt einen Pfad unter `tools/godot/…`, das per `.gitignore` nicht im Repo
   ist (26 GB). Der Bootstrap steht erst unter „Quick start“ weiter unten.
   Korrekte Reihenfolge: Voraussetzung (Godot 4.7.2 lokal oder Bootstrap) →
   Spielstart. Windows-only wird nirgends klar gesagt; macOS/Linux-Spieler
   scheitern am ersten Kommando.
3. **Keine Steuerungs- oder Spielanleitung.** Für einen Spieler ist nicht
   dokumentiert: Ziel (Basis zerstören), Gold/XP-Loop, Era Advance, Türme,
   Special — und die Tasten. Vorsicht: Die *gesperrte* Tastenbelegung
   (`BETA_DECISIONS`) darf nicht ins README, bevor `T-009` sie umgesetzt hat;
   die *tatsächliche* Belegung (Space=Pause, E=Advance, R=Restart, T=Turm,
   B=Basis, A/D+Richtungspfeile=Kamera, Esc=Menü) gehört als „aktuell“ hinein
   oder — besser — der Freeze-Commit bringt beides zusammen (A-01).
4. **Kein System-, Versions- oder Fehlerkontext.** Keine Mindestanforderungen,
   keine Angabe, dass es sich um „Open Beta v0.1“ handelt (Binary sagt
   `0.3.0`), kein Troubleshooting (Import muss einmal laufen, Audio-Aussetzer,
   Fensterposition, Defender/SmartScreen bei unsignierter exe).
5. **Tote und veraltete Verweise.** `docs/GAME_DESIGN.md` existiert nicht
   (gemeint sind `docs/GAME_DESIGN_SPEC.md` bzw. `docs/archive/GAME_DESIGN_DOCUMENT.md`);
   `docs/ARCHITECTURE.md:10-13` beschreibt 10 Ären/40+ Einheiten/30+
   Strukturen/`techs.json`/CSV — davon existieren nur JSON-Dateien mit
   3/9/3 Datensätzen. Wer der Doku glaubt, sucht nach Systemen, die es nie gab.
6. **Was fehlt und billig wäre (XS–S):** Titelbild/GIF (Evidence liegt in
   `reports/` vor, nur nicht verlinkt), ehrlicher Status-Satz („Open Beta,
   3 Ären, 9 Einheiten, Windows“), eine Steuerungs-Tabelle (s. o.), ein
   „Bekannte Einschränkungen“-Absatz (Soundtrack-Default stumm, kein
   Fullscreen-Button, Cloned-Sprites bis `T-002`), und ein Lizenz-Hinweis
   für Spieler auf `THIRD_PARTY_NOTICES.md` statt nur ins Entwickler-Sheet.
7. **Drei Ledgers, drei Wahrheiten** (A-14): `TASKS.md` sagt „Next: T-006“,
   `DEV_STATE.json` sagt `phase: alpha01, currentMilestone: M4c`,
   `STATE.md` sagt „Last verified commit `7ef7948`“. Mindestens ein
   Pointer-Satz in jeder Datei („aktiv ist X; Y/Z sind eingefroren seit …“)
   würde die Drift stoppen.

## Was dieser Audit NICHT geprüft hat

- Keine Suite ausgeführt, keine Screenshots gerendert, kein Spiel gestartet
  (Read-only-Auftrag) → Runtime-Status, Framezeiten, Determinismus-Fingerprint
  und Gate-Ergebnisse sind `NOT VERIFIED` und nur aus Repo-Dokumentation zitiert
  (`docs/STATE.md` behauptet `controller_check` PASS mit 44 Checks zum Stand
  `7ef7948`/`9cc7195`).
- Keine Upstream-Versionsprüfung (Godot/Python/Pakete) → „veraltet“ ist hier
  als „ungepinnt/widersprüchlich“ belegt, nicht als „es gibt Neues“.
- Keine Zeichenprüfung der PNG/WAV-Inhalte über Hashgleichheit hinaus →
  Aussagen wie „Klon-Sprites“ stützen sich auf `LICENSES.json`-Provenienz
  plus Stage-01-Gate, nicht auf eine pixelgenaue Ähnlichkeitsmessung.
- Der dirty T-006-WIP-Arbeitsbaum wurde nicht bewertet oder verändert;
  alle Zahlen mit `HEAD`-Vermerk beziehen sich auf `9cc7195`.

## Empfohlene Reihenfolge (vor dem Freeze am Sonntag 18:00 CET)

1. **XS:** A-17 (`.gitignore`), A-06 fail-closed für Export-Templates
   (Exit statt „size check only“), orphan `.uid` löschen (A-15), `reports/screenshots/_*` ignorieren.
2. **S:** A-07-Verdrahtung (`base_defence` in `all`, Python-Prüfungen ins
   dokumentierte Gate oder löschen), A-12/A-18 README-Wahrheits-Pass,
   A-09 Guide-Entscheidung, A-14 Ledger-Pointer.
3. **M:** A-01 Steuerung (T-009), A-02 QA-Regressionstests (T-007),
   A-03 Mechanik-Daten (T-008), A-05 Türme fertigstellen (T-006, WIP läuft),
   A-10 Lockfile + Tool-Pins.
4. **Nach dem Freeze:** A-08 Repo-Diät (Phase*-Dubletten, Report-Evidenz
   verkleinern), A-13 `battle.gd`-Dekomposition, A-04 neue Unit-Art (T-002),
   A-19/A-20 Export- und Settings-Feinschliff (T-011).
