# Windows itch.io packaging

- [ ] From the repository root on Windows, with the [Godot console and export templates](docs/release/PACKAGING.md) installed, run `python scripts/build_itch_bundle.py`.
- [ ] Find `game/export/itch/AgeEvolution-OpenBeta-v<version>-win64.zip`. The filename and `VERSION.txt` use `config/version` from `game/project.godot`. The public itch title stays unchanged.
- [ ] Check the ZIP root against the manifest. Include only `AgeEvolution.exe` with embedded game data, `README.txt`, third-party licenses and credits in `THIRD_PARTY_NOTICES.txt`, `VERSION.txt` and the `.itch.toml` play action.
- [ ] Keep tests, dev tools, source snapshots, editor caches, debug symbols, reports and upload metadata out of the ZIP.
- [ ] To check reproducibility, run `python scripts/build_itch_bundle.py --executable game/export/windows/AgeEvolution.exe` twice at the same commit with unchanged inputs. Compare the printed SHA-256 values.
- [ ] Upload the player ZIP manually as Windows. The channel in the generated notes is informational. No Butler upload runs.

## Manual Windows notes

These checks are separate from packaging.

- [ ] If signing is available, sign the exported executable, verify its signature and repackage with `--executable` before recording the final hash.
- [ ] Check SmartScreen on a downloaded and freshly extracted copy. Record any publisher warning.
- [ ] Scan the ZIP and extracted executable with updated Windows Defender. Record any detection and investigate potential false positives.
