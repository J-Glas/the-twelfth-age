extends SceneTree

## The shared body of a GDScript verification suite.
##
## Every suite in `game/tests/` is a `SceneTree` script that prints `ok`/`FAIL` lines, keeps a
## count, and ends with one machine-readable JSON line that `tests/run_suites.ps1` parses.
## Nine suites each carried their own byte-identical copy of that machinery, so a change to the
## report shape meant nine edits and the risk of eight of them being right. The body lives
## here now; a suite starts with
##
##     extends "res://tests/test_harness.gd"
##
## and owns only what is specific to it: its scenario, its assertions and the extra keys it
## adds to the summary (`matrix`, `limits`, `measurements`).
##
## Nothing here weakens a check: `check()` counts, prints and records exactly as every copy
## did, and a failed check still lands in `failures`, which every caller turns into a non-zero
## exit code. The prefix is a variable because the probe suite reports a reproduced defect
## rather than a failed build, and that distinction is worth keeping.

## How many assertions this run has made. A suite that asserts nothing is a broken suite, and
## several of them guard against it (`if checks < 25: ...`).
var checks: int = 0

## The labels of the assertions that failed, with their detail when they carried one.
var failures: Array = []

## What a failure prints as. A gate says `FAIL`; the probe suite says `DEFECT` because there
## the interesting outcome is that the described bug is still present.
var failure_prefix: String = "FAIL"


func check(condition: bool, label: String, detail: String = "") -> void:
	## Record one assertion. `label` names the requirement it measures, so a red line in a run
	## log says which promise broke rather than which helper returned false.
	checks += 1
	if condition:
		print("ok    ", label)
	else:
		failures.append(label if detail == "" else "%s (%s)" % [label, detail])
		print(failure_prefix, " ", label, "  ", detail)


func summary(suite: String, status_when_failed: String = "FAIL") -> Dictionary:
	## The one line every runner parses. Callers add their own keys to the returned dictionary
	## before printing it; the status is derived here so no suite can report PASS with a
	## failure recorded.
	return {
		"suite": suite,
		"checks": checks,
		"failures": failures.size(),
		"failed": failures,
		"status": "PASS" if failures.is_empty() else status_when_failed,
	}
