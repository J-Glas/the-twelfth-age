#!/bin/bash
# Verified Git bundle backup for The Twelfth Age.
#
# Creates a single-file, self-contained copy of the whole repository history on a
# destination that is not the working checkout (default: the second local volume
# D:), then proves the bundle restores by cloning it into a temporary directory and
# comparing the commit id, the tracked-file count and the tree hash against the
# source repository.
#
# A bundle is a backup of *Git content only*. Raw generation output and model
# weights are not in Git and need the separate strategy in docs/BACKUP_AND_RECOVERY.md.
#
# Usage:
#   bash scripts/backup_git_bundle.sh [destination-dir]
#
# Exit code 0 means: bundle created, verified, restored, and identical.

set -u
cd "$(dirname "$0")/.."
ROOT=$(pwd)
# Keep the existing backup directory so previously created bundles remain discoverable.
DEST=${1:-/d/AgeEvolution-Backups/bundles}
STAMP=$(date +%Y%m%d-%H%M)
SHA=$(git rev-parse --short HEAD)
NAME="the-twelfth-age-${STAMP}-${SHA}.bundle"

mkdir -p "$DEST" || { echo "cannot create $DEST - aborting, nothing was written"; exit 1; }
BUNDLE="$DEST/$NAME"

echo "== source =="
echo "  repo    $ROOT"
echo "  HEAD    $(git rev-parse HEAD)"
echo "  branch  $(git rev-parse --abbrev-ref HEAD)"
echo "  tracked $(git ls-tree -r HEAD --name-only | wc -l) files at HEAD"

if [ -n "$(git status --porcelain)" ]; then
  echo "  note    working tree is not clean; the bundle contains committed history only"
fi

echo "== bundle =="
git bundle create "$BUNDLE" --all || { echo "bundle creation failed"; exit 1; }
ls -lh "$BUNDLE" | awk '{print "  "$9" "$5}'

echo "== verify =="
git bundle verify "$BUNDLE" > /dev/null 2>&1 || { echo "git bundle verify FAILED"; exit 1; }
echo "  git bundle verify: ok"

echo "== restore test =="
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
git clone --quiet "$BUNDLE" "$TMP/restore" || { echo "restore clone FAILED"; exit 1; }
RESTORED_SHA=$(git -C "$TMP/restore" rev-parse HEAD)
SRC_TREE=$(git rev-parse HEAD^{tree})
DST_TREE=$(git -C "$TMP/restore" rev-parse HEAD^{tree})
SRC_FILES=$(git ls-tree -r HEAD --name-only | wc -l)
DST_FILES=$(git -C "$TMP/restore" ls-files | wc -l)
echo "  restored HEAD  $RESTORED_SHA"
echo "  tree           $DST_TREE"
echo "  tracked files  $DST_FILES"

STATUS=ok
[ "$RESTORED_SHA" = "$(git rev-parse HEAD)" ] || STATUS=mismatch_commit
[ "$SRC_TREE" = "$DST_TREE" ] || STATUS=mismatch_tree
[ "$SRC_FILES" = "$DST_FILES" ] || STATUS=mismatch_files
if [ "$STATUS" != "ok" ]; then
  echo "  RESULT: $STATUS - the bundle does not reproduce the repository"
  exit 1
fi
echo "  RESULT: identical ($STATUS)"

echo "== restore instructions =="
cat <<TXT
  git clone "$BUNDLE" the-twelfth-age
  cd the-twelfth-age && git remote set-url origin https://github.com/J-Glas/the-twelfth-age.git
  powershell -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -Step all
TXT
exit 0
