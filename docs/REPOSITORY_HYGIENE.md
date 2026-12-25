# Repository hygiene and storage decision

Measured on the private `master` checkout at `d8bd998` on 2026-12-25, before
this hygiene change:

| Measure | Result |
|---|---:|
| Tracked working-tree files | 3,618 |
| Tracked file content | 167,303,618 bytes (about 159.6 MiB) |
| Local `.git` directory | 394 MiB |
| Largest unique blob | 30,868,712 bytes (`assets/audio_review/sfx_sheet.wav`) |

The next largest blobs are the same audio-review sheet in history, a 9.8 MB
Mythic Dawn listening master, two historical autonomous-session JSONL journals
of about 9.5 MB and 3.9 MB, and 8.8/8.5 MB listening masters. Audio review
masters and historical evidence account for the largest objects; game source
does not.

## Git LFS decision

**Do not migrate to Git LFS in this change.** The checkout is well below the
roughly 1 GB size where LFS becomes worth its quota, bandwidth, and additional
clone failure mode. The 394 MiB object database includes history and is not a
reason to rewrite it. `.gitattributes` continues to mark binary formats and
enforce stable line endings.

Revisit LFS only as a deliberate, owner-approved migration if the repository
grows past its storage budget or large binary updates dominate clone time.
Deleting files from a new commit would not shrink existing history.

## Remaining owner decisions

- Historical `reports/` evidence is retained because tests and review documents
  cite it. Decide separately whether a future public export should omit it.
- Internal audit/run reports are archived rather than presented as current
  contributor guidance.
- A full-history secret scan and review of all issues, comments, and commit
  author addresses remain required before any visibility change.
