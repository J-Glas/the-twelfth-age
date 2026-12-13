# Sun Archer — protected fire support (issue #24)

Train a Temple Guard first, then add a Sun Archer when a Minotaur
pushes into the line. The archer outranges both frontliners and fires
single-target projectiles from safety. Its low health and cloth armour
leave it vulnerable to the Guard's piercing attack if the line breaks.

Keep the `ranged` role and use the Arcane ranged unit's `fire` attack
type. Fire gains damage against hide and exposed cloth, loses damage
against bronze and stays neutral against neutral targets. The archer
still shoots the front target. It cannot pick out a protected back line.

[Unit data](../../game/data/units.json) sets the tags and stats.
[Combat multipliers](../../game/data/balance.json) drive both damage
and AI choices. Evaluate the mixed lane against a Minotaur push and
recheck Grandmaster spam resistance after the [earlier stat trial](2026-12-13-default-tier-and-fun-check.md).
