"""Age Evolution automated playtesting laboratory.

A CPU-only harness that drives the committed simulator against the *committed*
game data, with scripted strategy genomes, exploit probes, invariant fuzzing and
a regression suite built from what it finds.

The simulator in ``../simulator`` already models the rules and measures balance
between candidate policies. This package does not repeat that work; it asks the
questions that a balance sweep does not: can a player break the rules, can a
strategy dominate the shipped AI, where does the match stop being a game, and
which regression would catch it if it came back.
"""

__version__ = "1.0.0"
LAB_ID = "age-evolution-playtesting"
