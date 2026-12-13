# RELEASE_CHECKLIST — Age Evolution (Open Beta v0.1)

Release-Runbook für den Windows-Open-Beta-Upload auf itch.io (`Age Evolution - Open Beta v0.1`, 0 EUR, offline single-player, keine neuen Services).
Ergänzende Detaildokumente: `docs/release/ITCH_IO_RELEASE_CHECKLIST.md`, `docs/release/RELEASE_BLOCKERS.md`, `docs/qa/HUMAN_PLAYTEST_SCRIPT.md`, `docs/RELEASE_PROCESS.md`.

---

## 0. Verifizierter Ausgangsstand (`master` @ `6a4a7a7`)

### Test-Status in `tests/` (geprüft am 2026-12-13 auf Linux-VM ohne `tools/godot/` und ohne PowerShell)

| Check / Script | Status | Befund / Hinweis |
| --- | --- | --- |
| `python3 tests/balance_check.py` | `PASS` | 284 Checks, 0 Fehler |
| `python3 tests/validate_assets.py` | `PASS` | `ok: true` |
| `python3 scripts/generate_third_party_notices.py --check` | `PASS` | `THIRD_PARTY_NOTICES` aktuell |
| `python3 tests/asset_integrity.py` | `FAIL` | 597 Checks, 19 Fehler auf Linux/Python 3.10 (`dataclasses`-Fehler beim dynamischen Laden von `validate_asset_packs.py` + 18 PNG-Byte-Abweichungen) — auf Windows-Host mit `tools/venv` gegenprüfen |
| `python3 tests/structure_import_check.py --shipped` | `FAIL` | 2 PASS (`base_arcane_empire`, `base_mythic_dawn`), 4 FAIL (`base_orbital`: 2 getrennte Komponenten; `turret_arcane_empire` & `turret_mythic_dawn`: Zentrierung 2,1 % > 2 %; `turret_orbital`: Ecken nicht transparent) |
| `python3 tests/controller_check.py` | `BLOCKED` | Python-3.10-`dataclasses`-Fehler bei dynamischem Modul-Import — auf Windows-Host (Python 3.11+ / `tools/venv`) ausführen |
| `python3 tests/fresh_import_check.py` | `BLOCKED` | Erwartet `tools/godot/Godot_v4.7.2-stable_win64_console.exe` (nicht in Git, Windows-Build-Host) |
| `python3 tests/sync_pipeline_check.py` | `BLOCKED` | Ruft `powershell` auf (Windows-Build-Host) |
| `python3 tests/phase03_qa.py` | `BLOCKED` | Benötigt lokales `reports/_p03_state.json` |
| `tests/run_suites.ps1 -Suite all` (Godot-Suiten `smoke`, `sim`, `guide`, `guide_playtest`, `duel`, `perf`, `probe`, `acceptance`, `difficulty`, `export`) | `BLOCKED` | Benötigt Windows-Build-Host mit Godot `4.7.2-stable` und Export-Templates |
| `tests/pe_icon_check.py` | `NOT VERIFIED` | Wird automatisch von `scripts/verify_export.ps1` gegen die gebaute `AgeEvolution.exe` geprüft |
| `tests/smoke_gpu.py` | `NOT VERIFIED` | Nur für lokalen GPU/ComfyUI-Check, kein Release-Gate |

### Windows-Export-Konfiguration (`master` @ `6a4a7a7`)

**Status: Konfiguriert.** Alle Konfigurations- und Packaging-Bausteine sind im Repository vorhanden:

- **Export-Preset:** `game/export_presets.cfg` (`Windows Desktop`, `x86_64`, `binary_format/embed_pck=true`, `include_filter="THIRD_PARTY_NOTICES.txt"`, `exclude_filter="tests/*,export/*"`, `application/icon="res://assets/ui/icon.png"`).
- **Eingangsdateien vorhanden:** `game/assets/ui/icon.png`, `game/THIRD_PARTY_NOTICES.txt`, `docs/release/PLAYER_README.txt`.
- **Automatisierungsskripte vorhanden:** `scripts/fetch_export_templates.ps1`, `scripts/export_windows.ps1`, `scripts/verify_export.ps1`, `scripts/package_windows_zip.ps1`.
- **Offener Abgleich vor Build:** `game/project.godot` und `game/export_presets.cfg` tragen derzeit Version `0.3.0`, während das Release-Label `Open Beta v0.1` lautet. Beide Dateien müssen identisch bleiben (`verify_export.ps1` vergleicht PE-Version und gepackte Projektversion).

---

## 1. Pre-Flight & Gates (Windows-Build-Host)

- [ ] Sauberen `master`-Stand auschecken (`git status` ohne uncommittete Änderungen) und Ziel-Commit-Hash notieren.
- [ ] Offene P0-Blocker in `docs/release/RELEASE_BLOCKERS.md` prüfen und bewerten (inkl. Befunde aus `tests/structure_import_check.py --shipped` und Versions-Entscheidung `0.1.0` vs. `0.3.0`).
- [ ] Gepinntes Godot `4.7.2-stable` (`tools/godot/Godot_v4.7.2-stable_win64_console.exe`) und Windows-Export-Templates prüfen; falls Templates fehlen:
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/fetch_export_templates.ps1
  ```
- [ ] Vollständige Verifikations-Gates auf Windows ausführen und Ausgaben lesen (kein Gate überspringen):
  ```powershell
  powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite all
  python tests/controller_check.py
  python scripts/generate_third_party_notices.py --check
  ruff check
  gdlint game
  tools\godot\Godot_v4.7.2-stable_win64_console.exe --headless --path game --check-only --quit
  gitleaks detect --no-banner
  ```
- [ ] Falls `base_defence` separat geprüft werden soll:
  ```powershell
  powershell -ExecutionPolicy Bypass -File tests/run_suites.ps1 -Suite base_defence
  ```

---

## 2. Windows-Build & Reproduzierbares Release-ZIP

- [ ] Release-Build und deterministisches ZIP mit einem Kommando erzeugen (ruft intern `scripts/export_windows.ps1` auf, stagt exakt die 3 Spieler-Dateien und startet direkt den Fresh-Folder-Check):
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/package_windows_zip.ps1 -ReleaseLabel OpenBeta-v0.1
  ```
  *(Falls Godot nicht unter `tools/godot/` liegt, zusätzlich `-GodotPath <Pfad-zu-Godot_v4.7.2-stable_win64_console.exe>` und ggf. `-TemplatesDir <Pfad>` angeben.)*
- [ ] Erzeugte Artefakte in `game/export/release/` prüfen:
  - `AgeEvolution-OpenBeta-v0.1-win64.zip`
  - `AgeEvolution-OpenBeta-v0.1-win64.zip.sha256`
  - `AgeEvolution-OpenBeta-v0.1-win64.manifest.json`
- [ ] Archiv-Inhalt prüfen: exakt 3 Dateien unter `AgeEvolution-OpenBeta-v0.1/`:
  1. `AgeEvolution.exe` (PCK eingebettet, >= 20 MB)
  2. `README.txt` (aus `docs/release/PLAYER_README.txt`)
  3. `THIRD_PARTY_NOTICES.txt` (aus `game/THIRD_PARTY_NOTICES.txt`)
- [ ] Sicherstellen, dass **keine** Entwicklungsartefakte im ZIP liegen (`tools/`, `tests/`, `docs/`, `reports/`, `.git/`, `*.gd`, `*.py`, `*.pdb`, `.env`, Modellgewichte).
- [ ] Commit-Hash, Godot-Version und ZIP-SHA256 aus `.sha256` / `.manifest.json` für die Release-Notizen sichern.

---

## 3. ZIP aus frischem Ordner testen

- [ ] Automatischen Fresh-Folder-Selbsttest (`freshFolderVerification.status == "PASS"`, 20 Checks) im Manifest bestätigen:
  - Extrahierte Dateien stimmen Byte-für-Byte mit dem Manifest-SHA256 überein
  - `AgeEvolution.exe --headless -- --selftest` läuft ohne Editor/Quellcode durch
  - PE-Anwendungsicon vorhanden (`tests/pe_icon_check.py --min-size 1024`)
  - `THIRD_PARTY_NOTICES.txt` im eingebetteten PCK lesbar
  - PE-Metadaten (Produktname, Version, Copyright, Autor) stimmen mit den gepackten Projekteinstellungen überein
- [ ] `AgeEvolution-OpenBeta-v0.1-win64.zip` manuell in einen komplett frischen Ordner außerhalb des Repos entpacken (z. B. `%USERPROFILE%\Desktop\AgeEvolution-Test\`). **Nicht** direkt aus der Windows-ZIP-Vorschau starten.
- [ ] Fenstermodus-Rendercheck (Compatibility-Renderer, da `--headless` keinen Renderer testet):
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/verify_export.ps1 -Interactive -ExePath "$env:USERPROFILE\Desktop\AgeEvolution-Test\AgeEvolution-OpenBeta-v0.1\AgeEvolution.exe"
  ```
- [ ] 15-Minuten-Playtest direkt mit der entpackten `AgeEvolution.exe` nach `docs/qa/HUMAN_PLAYTEST_SCRIPT.md` vollständig durchführen:
  - Menüstart, Audio, Schwierigkeitsauswahl, Kampfstart
  - Rekrutierung (Klick & Tastatur), Queue-Abbruch, Turm-Kauf (kein unbeabsichtigter Doppelkauf)
  - Pause/Resume (Zeit, Animation, Projektile, Audio), Era Special, Era Advance
  - Fenstergröße ändern (HUD bleibt lesbar und klickbar)
  - Match-Ende, Neustart, Zurück ins Menü, Einstellungen nach Neustart der `.exe`
- [ ] Nach dem Test den temporären Testordner wieder löschen (nicht committen).

---

## 4. itch.io-Upload (manuell durch Owner)

- [ ] Im itch.io-Dashboard neues Projekt anlegen oder bestehendes Beta-Projekt öffnen:
  - **Title:** `Age Evolution - Open Beta v0.1`
  - **Classification:** `Game`
  - **Kind of project:** `Downloadable`
  - **Pricing:** `No payments (Free)` (`0 EUR`)
- [ ] `AgeEvolution-OpenBeta-v0.1-win64.zip` hochladen und Plattform **Windows** aktivieren.
- [ ] Sichtbarkeit zunächst auf **Draft** oder **Restricted** belassen.
- [ ] Kontroll-Download direkt von itch.io in einen neuen leeren Ordner durchführen, entpacken, SHA256 gegen `.sha256` prüfen und `AgeEvolution.exe` einmal starten (SmartScreen-Dialog prüfen: **Weitere Informationen** -> **Trotzdem ausführen**).

---

## 5. itch.io-Seite & Go-Live

- [ ] Store-Text (Short Tagline, Full Description, Beta Scope / Hard Cuts, Install- & SmartScreen-Hinweis) aus `docs/release/ITCH_IO_RELEASE_CHECKLIST.md` übernehmen.
- [ ] **Controls-Tabelle** vor Veröffentlichung gegen den tatsächlich gebauten `master`-Stand abgleichen (`docs/release/PLAYER_README.txt` und Store-Seite müssen übereinstimmen).
- [ ] Finale Screenshots (ohne Platzhalter) und Cover-Bild (`630x500` px) hochladen — Erfassung über `scripts/shoot.ps1` (siehe Kommandos in `docs/release/ITCH_IO_RELEASE_CHECKLIST.md` §3).
- [ ] Externen Feedback-Formular-Link (Google Form) einsetzen und den Platzhalter `[INSERT GOOGLE FORM URL]` entfernen.
- [ ] Aktuelle itch.io-Richtlinie zur Offenlegung lokal generierter/KI-gestützter Assets prüfen und Prüfdatum festhalten (`docs/RELEASE_PROCESS.md` §4).
- [ ] `THIRD_PARTY_NOTICES.txt` bzw. In-Game **Credits & Licences** gegen `docs/LICENSES.md` abgleichen (Godot MIT-Lizenzhinweis enthalten).
- [ ] Sichtbarkeit von **Draft/Restricted** auf **Public** umstellen.
- [ ] Optional (nur nach ausdrücklicher Freigabe durch den Owner): annotierten Git-Tag auf `master` setzen und gezielt nur diesen Tag pushen (`git push origin <tag>`).
