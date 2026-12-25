# Public-readiness checklist

Status: preparation only. This repository stays private until the owner
explicitly decides otherwise. Merging the MIT-licence cleanup does not
publish anything.

Before any public release:

- [ ] Full-history secret scan on a local clone (gitleaks/trufflehog),
      including deleted files and other branches. Rotate anything found;
      deleting it from HEAD is not enough.
- [ ] Review all issues, pull requests, comments, wiki and projects:
      flipping visibility exposes them all. Prefer a fresh public export
      without history/issues over flipping this repository.
- [ ] Remove or redact internal process files from the export:
      `.scratch_*.ts`, `.probe_write_test.txt`, `AUDIT.md`,
      `AUTONOMOUS_RUN_REPORT.md`, `REPOSITORY_SETUP_REPORT.md`,
      `reports/`, `AGENTS.md`, `.elc.json`.
- [ ] Update the repository description to the current game title if it is still stale.
- [ ] Check commit author e-mail addresses that would become public.
- [ ] Re-verify `THIRD_PARTY_NOTICES.md` against shipped fonts, audio,
      addons and assets; keep Godot's MIT notice in builds.
- [ ] Enable GitHub secret scanning and push protection after publishing.
