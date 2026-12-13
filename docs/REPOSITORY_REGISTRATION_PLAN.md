# Repository registration and ownership plan — the Age Evolution family

Prepared 2026-12-10. **This is a plan, not an applied change.** The shared lifecycle
registry (`~/.agents/lifecycle/repositories.json`) was read only, and nothing in it was
written: an affected agent is active in one of these repositories right now (see F-2), and
the standing rule is that live shared configuration is not modified while an affected agent
is working. The entries below are written so that applying them is mechanical, and the
verification after applying them is a command list, not a promise.

## 1. Method

Read-only inspection of all four checkouts and every worktree, their branches, remotes, HEAD
commits, uncommitted state, and the lifecycle's own view of them:

    git -C <repo> worktree list | branch -a | log -1 | remote -v | status --porcelain
    elc policies --json          # the registry as the lifecycle reads it
    elc status                   # per-repository authorization, from where it is run
    elc hooks status             # whether the deterministic hooks are installed

Nothing was staged, committed, registered, unregistered or pushed to produce this document.

## 2. Inventory (as measured)

| Checkout | Branch / HEAD | Remote | Worktrees | Uncommitted |
|---|---|---|---|---|
| `age-evolution` | `master` @ `293bc2c` | `github.com/J-Glas/age-evolution` | 1 | clean |
| `age-evolution-art` | `main` @ `128261d` | none | 1 | clean |
| `age-evolution-codex` | `codex/ui-overhaul` @ `5b01364`; also `master`, `codex/release-quality` @ `fe6eb91` | none | 2, the second outside this workspace (`C:/Users/jensg/.codex/worktrees/d129/age-evolution-codex`) | **the second worktree has staged and unstaged work** (`research/codex/release_quality/*`) |
| `age-evolution-opencode` | `master` @ `4275e8f` | **`C:/Users/jensg/agentic-coding/age-evolution`** (a local path, not a hosting service) | 1 | clean |

## 3. Registry state today

Registered: `runensteg`, `agents-configuration`, `runensteg-infrastructure`,
`runensteg-relay`, **`age-evolution-art`** (`LOCAL_ONLY`, registered 2026-12-09 by owner
authorization, note records HEAD `9a6ee5b`).

Not registered: **`age-evolution`**, **`age-evolution-codex`**, **`age-evolution-opencode`**.

The lifecycle's own verdict for the main game repository, from inside it:

    Repository | C:/Users/jensg/agentic-coding/age-evolution
    Profile    | UNREGISTERED (unregistered)
    Commit     | not allowed
    Push       | not authorized
    Why        | commit: no profile rule · push: no profile rule · unregistered repository

So the brief's premise is partly inverted: `age-evolution-art` **is** already registered; the
game itself and the two research checkouts are the ones missing a profile.

## 4. Findings

**F-1 — the production repository has no profile while receiving commits.** `age-evolution`
carries a hosting remote and is the destination of everything else in the family, yet the
lifecycle reports `Commit: not allowed`. Commits there have been made by direct `git commit`.
The deterministic hooks *are* installed (`core.hooksPath = C:/Users/jensg/.agents/git-hooks`;
`pre-commit`, `pre-push`, `post-commit` all PASS and are identical to the canonical ones),
and they enforce identity and secret scanning — but a repository with no profile has no
commit or push rule for them to apply, so the enforcement and the registry disagree. This is
the single most important gap: the repository everything lands in is the one without a
policy.

**F-2 — a research checkout is active while this plan is written.** `age-evolution-codex`
has a second worktree outside this workspace, on `codex/release-quality` at `fe6eb91`, with
staged and unstaged work under `research/codex/release_quality/` (a CRLF canonicalisation
patch, a reference implementation and its test). It was created by the Codex agent and is
its live working area. Nothing here touches it.

**F-3 — a research checkout has the production tree as its `origin`, by path.**
`age-evolution-opencode`'s `origin` is `C:/Users/jensg/agentic-coding/age-evolution`, a local
path, and that checkout holds **commits that production does not have** (`4275e8f`,
`7879ce5`, `dff0a21` — playtesting suites, claim checks and regression tripwires; verified
absent from production by `git cat-file -t`). Two consequences, both of which the plan has to
close: a `git push` from there would write refs into the production working tree, and its
deliverables are invisible to the backlog because they were never integrated.

**F-4 — a registration note has already drifted.** `age-evolution-art`'s entry records HEAD
`9a6ee5b`; the checkout is at `128261d`. The profile and the `LOCAL_ONLY` decision are still
right; the recorded fact is stale, which is how a registry starts lying.

**F-5 — ownership is nowhere written down.** Nothing in the registry says which agent owns
which repository, and two agents are producing into checkouts that the integration owner then
has to read. Two of this pass's own decisions (D74, D75) exist because an independent agent's
deliverable was described as READY against a baseline that had already moved.

## 5. Proposed registry entries

Apply by editing `~/.agents/lifecycle/repositories.json` with a timestamped backup beside it
(`cp -a repositories.json repositories.json.bak-$(date +%Y%m%d%H%M%S)`), then validating with
`node ~/.agents/lifecycle/scripts/elc.mjs policies --json`. This is the mechanism the
registry already uses — `age-evolution-art` was added the same way. **No second registry, no
parallel file, no new profile.**

### 5.1 `age-evolution` — the production repository

    {
      "name": "age-evolution",
      "enabled": true,
      "paths": ["C:\\Users\\jensg\\agentic-coding\\age-evolution"],
      "remote": {
        "identity": "github.com/J-Glas/age-evolution",
        "url": "https://github.com/J-Glas/age-evolution.git",
        "visibility": null,
        "verifiedBy": null,
        "verifiedAt": null,
        "note": "Remote exists and is recorded, visibility NOT verified by provider evidence. Set visibility/verifiedBy/verifiedAt only from a provider API answer (elc policy verify-visibility) or an explicit owner confirmation recorded here."
      },
      "profile": "LOCAL_ONLY",
      "branches": {"development": ["master"], "protected": [], "allowPushTo": []},
      "noPush": {"active": true, "reason": "Remote visibility not yet verified by provider evidence; local commits and local integration only until it is.", "expiresAt": null},
      "gates": {"required": ["smoke", "sim", "balance", "assets"], "commands": {
        "smoke": "powershell -NoProfile -File tests/run_suites.ps1 -Suite smoke",
        "sim": "powershell -NoProfile -File tests/run_suites.ps1 -Suite sim",
        "balance": "powershell -NoProfile -File tests/run_suites.ps1 -Suite balance",
        "assets": "powershell -NoProfile -File tests/run_suites.ps1 -Suite assets"
      }},
      "deployment": {"triggers": "none", "allow": false, "note": "Pushing starts no workflow; the Windows build is produced locally and is not a deployment."},
      "notes": ["Registered 2026-12-10: the destination repository for the whole family, previously unregistered while receiving commits (F-1). The profile stays LOCAL_ONLY, and not PRIVATE_REMOTE_AUTO, because the remote's visibility has never been verified by provider evidence; the ordinary push gate is therefore closed by policy rather than by wish."]
    }

**Why `LOCAL_ONLY` and not `PRIVATE_REMOTE_AUTO`:** the repository is very probably private,
and "very probably" is not the standard the registry sets for itself ("Visibility is only
accepted from a trusted source with a timestamp; a remote URL is never evidence"). `LOCAL_ONLY`
allows commits and integration immediately, which is what is blocked today, and prohibits
pushes, which is already the current behaviour in practice. Raising it is one edit after
`elc policy verify-visibility` returns a provider-verified answer.

**Gates:** the four suites named are the ones this project actually runs before a milestone
commit and they resolve through a single file (`tests/run_suites.ps1`), which is the pattern
the registry expects for `gates.commands`.

### 5.2 `age-evolution-codex` — UI, animation and release-quality research

    {
      "name": "age-evolution-codex",
      "enabled": true,
      "paths": [
        "C:\\Users\\jensg\\agentic-coding\\age-evolution-codex",
        "C:\\Users\\jensg\\.codex\\worktrees\\d129\\age-evolution-codex"
      ],
      "remote": null,
      "profile": "LOCAL_ONLY",
      "branches": {"development": ["master"], "protected": [], "allowPushTo": []},
      "noPush": {"active": true, "reason": "Local-only research checkout with no remote.", "expiresAt": null},
      "gates": {"required": ["research"], "commands": {}},
      "deployment": {"triggers": "none", "allow": false, "note": "Research checkout; nothing here is built, published or deployed."},
      "notes": ["Registered 2026-12-10 (F-2). Owner: Codex. Both worktrees are listed because the second one sits outside this workspace and an owner who registers only one path cannot answer 'was this in the repository' from the registry.", "Its production tree is an old snapshot of age-evolution (base 25ce44e): deliverables are read as proposals and ported by the integration owner, never merged."]
    }

### 5.3 `age-evolution-opencode` — independent verification and playtesting research

    {
      "name": "age-evolution-opencode",
      "enabled": true,
      "paths": ["C:\\Users\\jensg\\agentic-coding\\age-evolution-opencode"],
      "remote": null,
      "profile": "LOCAL_ONLY",
      "branches": {"development": ["master"], "protected": [], "allowPushTo": []},
      "noPush": {"active": true, "reason": "Its git remote is a local path into the production working tree; pushing is prohibited by policy so that a stray push cannot write refs into production.", "expiresAt": null},
      "gates": {"required": [], "commands": {}},
      "deployment": {"triggers": "none", "allow": false, "note": "Local research checkout."},
      "notes": ["Registered 2026-12-10 (F-3). Owner: OpenCode. Remote recorded as null on purpose: its origin is a filesystem path into age-evolution, which is a working-tree hazard and not a publication target.", "Holds commits that production does not have (4275e8f, 7879ce5, dff0a21: playtesting suites, claim checks, regression tripwires). They are integrated by the integration owner, not pushed."]
    }

### 5.4 `age-evolution-art` — artwork production (already registered)

Keep `profile: LOCAL_ONLY`, keep `noPush`. Only the note needs its fact corrected (F-4):

    "Registered on 2026-12-09 by explicit owner authorization as LOCAL_ONLY (branch main,
    HEAD 9a6ee5b, remote none). Owner: Antigravity: artwork production, including the
    batch02b structure refinement. Head re-observed 2026-12-10 at 128261d."

## 6. Ownership and integration destinations

| Repository | Owner (writes) | Integration owner reads | Destination |
|---|---|---|---|
| `age-evolution` | Mistral Vibe (integration and game code) | — | — |
| `age-evolution-art` | **Antigravity** | manifests + PNGs | `assets/phaseNN/` → `scripts/sync_game_assets.py` → `game/assets/`; never copied by hand |
| `age-evolution-codex` | **Codex** | `research/codex/**` | `game/ui`, `game/scripts`, `game/tests` selectively, per its own manifest and the integration owner's decision |
| `age-evolution-opencode` | **OpenCode** | committed test harnesses | `game/tests/` (the pattern T-H01 already used) |

The rule that keeps this honest, and that both of this pass's integration reviews confirmed:
an independent agent produces **in its own repository**, states what it measured, and does not
write into `age-evolution`. The integration owner ports, and the port is what the suites test.

## 7. Activation procedure (ordered)

Prerequisites: no agent active in the repository being changed; a timestamped backup of
`repositories.json`; the owner's standing authorization for registration.

1. Confirm the Codex worktree is idle (F-2). If it is not, stop here and resume later —
   registration is not urgent enough to disturb live work.
2. `cp -a ~/.agents/lifecycle/repositories.json ~/.agents/lifecycle/repositories.json.bak-<ts>`
3. Apply the four entries (§5). No other entry is touched; `age-evolution-art` changes one note.
4. Validate: `node ~/.agents/lifecycle/scripts/elc.mjs policies --json` must parse and list
   nine repositories. A schema complaint is a stop, not a warning to work around.
5. Verify, per repository, from inside it: `elc status` reports the intended profile and the
   intended commit/push verdict; `elc reconcile` names outstanding work and exits without
   asking for anything the profile forbids.
6. Verify the hooks still agree: `elc hooks status` stays PASS in `age-evolution`.
7. Verify a legitimate commit path end to end in `age-evolution` (its own repository, its own
   suites): a milestone commit must be *allowed* by the profile and still pass the hook's
   identity and secret checks. A profile that allows a commit the hooks refuse is a
   mis-registration, and the hook wins.
8. Verify the push gate is closed, not merely unused: `elc status` must keep reporting
   `Push: not authorized` for `age-evolution` while visibility is unverified.
9. Roll back by restoring the backup if any of steps 4–8 disagrees.

Explicitly not part of this procedure: changing any repository's visibility, adding a remote
to a local-only checkout, tightening or loosening a security gate, publishing anything, or
touching the Vibe hook repair — that repair is its own step in the same owner-approved
activation sequence and is not a prerequisite of registration.

## 8. What still needs the owner

- **Visibility evidence for `github.com/J-Glas/age-evolution`** (provider API answer, or an
  explicit confirmation recorded in the entry). Until then the push gate stays closed.
- **Whether `age-evolution-codex` and `age-evolution-opencode` are working checkouts or
  archives.** The plan registers both as local-only either way; the difference decides
  whether their branches are integrated into `master` or retired.
- **Whether Antigravity's and Codex's research branches publish anywhere.** Nothing in this
  plan proposes a remote for either, and nothing should be created without an owner decision.
