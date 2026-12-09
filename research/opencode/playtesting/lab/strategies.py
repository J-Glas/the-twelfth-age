"""Strategy genomes: the decisions a player actually makes in this game.

The shipped game gives a player five verbs: train a unit, advance an era, buy a
turret, upgrade the base, repair the base.  There is no tactical control, so a
"strategy" is nothing more than a spending policy, and that is small enough to
search exhaustively-ish and to mutate.

A ``Genome`` is that policy in a form that can be sampled, mutated, serialised
and replayed.  ``GenomePolicy`` executes it against the shipped ``Match`` API,
which is the same API the game's own AI drives, so a genome is a legitimate
player, not a special case inside the simulator.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

#: Unit ids in roster order, used as the genome's coordinate system.
UNIT_IDS = (
    "prehistoric_melee", "prehistoric_hunter", "prehistoric_ranged",
    "classical_spearman", "medieval_knight", "medieval_armored",
    "medieval_archer", "medieval_crossbow", "industrial_rifle",
    "industrial_grenadier", "futuristic_scout", "futuristic_heavy",
)

MAX_WEIGHT = 3


@dataclass(frozen=True)
class Genome:
    """A spending policy with 17 numbers and one flag."""

    weights: tuple = field(default_factory=lambda: (1,) * len(UNIT_IDS))
    era_rush: float = 0.5          # 0 = never advance early, 1 = always advance
    turret_target: int = 0         # how many turrets to own
    upgrade_target: int = 0        # how many base upgrades to buy
    reserve: float = 0.0           # fraction of the next purchase kept in hand
    cheap_first: bool = False

    def __post_init__(self):
        if len(self.weights) != len(UNIT_IDS):
            raise ValueError("weights must have one entry per unit")
        for w in self.weights:
            if not 0 <= int(w) <= MAX_WEIGHT:
                raise ValueError("weight out of range: %r" % (w,))

    # ---------------------------------------------------------------- views
    def weight_of(self, unit_id: str) -> int:
        return int(self.weights[UNIT_IDS.index(unit_id)])

    def to_dict(self) -> dict:
        return {
            "weights": {u: int(w) for u, w in zip(UNIT_IDS, self.weights)},
            "era_rush": round(float(self.era_rush), 3),
            "turret_target": int(self.turret_target),
            "upgrade_target": int(self.upgrade_target),
            "reserve": round(float(self.reserve), 3),
            "cheap_first": bool(self.cheap_first),
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "Genome":
        weights = payload.get("weights", {})
        return cls(
            weights=tuple(int(weights.get(u, 1)) for u in UNIT_IDS),
            era_rush=float(payload.get("era_rush", 0.5)),
            turret_target=int(payload.get("turret_target", 0)),
            upgrade_target=int(payload.get("upgrade_target", 0)),
            reserve=float(payload.get("reserve", 0.0)),
            cheap_first=bool(payload.get("cheap_first", False)),
        )

    def describe(self) -> str:
        best = sorted(zip(UNIT_IDS, self.weights), key=lambda kv: -kv[1])
        top = [u for u, w in best if w > 0][:2]
        bits = ["era=%.2f" % self.era_rush]
        if self.turret_target:
            bits.append("turret=%d" % self.turret_target)
        if self.upgrade_target:
            bits.append("upgrade=%d" % self.upgrade_target)
        if self.reserve:
            bits.append("reserve=%.2f" % self.reserve)
        bits.append("units=" + ("+".join(top) if top else "none"))
        return " ".join(bits)

    # ------------------------------------------------------------- sampling
    @classmethod
    def random(cls, rng: random.Random) -> "Genome":
        weights = tuple(rng.choices((0, 1, 2, 3), weights=(1, 4, 3, 1))[0]
                        for _ in UNIT_IDS)
        if not any(weights):
            weights = (1,) * len(UNIT_IDS)
        return cls(
            weights=weights,
            era_rush=round(rng.random(), 3),
            turret_target=rng.choice((0, 0, 1, 2, 3)),
            upgrade_target=rng.choice((0, 0, 0, 1, 2)),
            reserve=round(rng.choice((0.0, 0.0, 0.05, 0.15, 0.3)), 3),
            cheap_first=bool(rng.getrandbits(1)),
        )

    def mutate(self, rng: random.Random) -> "Genome":
        w = list(self.weights)
        for _ in range(rng.choice((1, 1, 2))):
            i = rng.randrange(len(w))
            w[i] = max(0, min(MAX_WEIGHT, w[i] + rng.choice((-1, 1, 1))))
        if not any(w):
            w[rng.randrange(len(w))] = 1
        return replace(
            self,
            weights=tuple(w),
            era_rush=max(0.0, min(1.0, self.era_rush + rng.choice(
                (-0.2, -0.1, 0.1, 0.2)))),
            turret_target=max(0, min(3, self.turret_target + rng.choice(
                (-1, 0, 1)))),
            upgrade_target=max(0, min(3, self.upgrade_target + rng.choice(
                (-1, 0, 1)))),
            reserve=max(0.0, min(0.4, self.reserve + rng.choice(
                (-0.05, 0.0, 0.05)))),
            cheap_first=(not self.cheap_first if rng.random() < 0.15
                         else self.cheap_first),
        )

    def crossover(self, other: "Genome", rng: random.Random) -> "Genome":
        cut = rng.randrange(len(UNIT_IDS) + 1)
        w = self.weights[:cut] + other.weights[cut:]
        return replace(self, weights=w,
                       turret_target=rng.choice((self.turret_target,
                                                 other.turret_target)),
                       era_rush=round((self.era_rush + other.era_rush) / 2, 3))


# --------------------------------------------------------------------------
# Named archetypes (for probes and for human-readable baselines)
# --------------------------------------------------------------------------

def _w(**kw) -> tuple:
    return tuple(kw.get(u, 0) for u in UNIT_IDS)


ARCHETYPES = {
    "rush_melee": Genome(weights=_w(prehistoric_melee=3, prehistoric_hunter=1),
                         era_rush=0.1),
    "rush_ranged": Genome(weights=_w(prehistoric_hunter=3,
                                     prehistoric_ranged=2),
                          era_rush=0.1),
    "turtle": Genome(weights=_w(prehistoric_melee=2, classical_spearman=2,
                                medieval_knight=2, futuristic_heavy=2),
                     era_rush=0.9, turret_target=3, upgrade_target=2,
                     reserve=0.1),
    "turret_spam": Genome(weights=_w(prehistoric_melee=2), era_rush=0.95,
                          turret_target=3, upgrade_target=2),
    "technologist": Genome(weights=_w(prehistoric_melee=1), era_rush=1.0,
                           reserve=0.2),
    "balanced": Genome(weights=_w(prehistoric_melee=2, prehistoric_hunter=1,
                                  classical_spearman=2, medieval_knight=2,
                                  medieval_archer=2, industrial_rifle=2,
                                  futuristic_heavy=2),
                       era_rush=0.6, turret_target=1, upgrade_target=1),
    "economist": Genome(weights=_w(medieval_knight=3, futuristic_heavy=3),
                        era_rush=0.7, turret_target=2, upgrade_target=3,
                        reserve=0.25),
    "passive": Genome(weights=(0,) * len(UNIT_IDS), era_rush=0.0,
                      turret_target=0, upgrade_target=0),
}

MIRRORS = {
    "rush_melee": "rush_melee",
}


def build_archetypes() -> dict:
    """Add mono-unit strategies so every unit has a representative."""
    out = dict(ARCHETYPES)
    for uid in UNIT_IDS:
        out["mono:" + uid] = Genome(weights=_w(**{uid: 3}), era_rush=0.8)
    return out


# --------------------------------------------------------------------------
# Execution
# --------------------------------------------------------------------------


class GenomePolicy:
    """Drives a ``Match`` with one genome. Deterministic given the match rng."""

    def __init__(self, genome: Genome, name: str = "") -> None:
        self.genome = genome
        self.name = name or "genome"
        self.think_interval_multiplier = 1.0
        self.hesitation_multiplier = 0.0   # a player does not hesitate randomly

    def decide(self, match, side: int, rng: random.Random) -> None:
        g = self.genome
        if match.ended or not any(g.weights):
            return

        reserve = match.era_advance_cost(side) * g.reserve

        # 1. era: eagerness is the probability of taking the upgrade the moment
        #    it is legal; otherwise the player also waits for a small bank.
        if g.era_rush > 0.0 and match.can_advance_era(side)[0]:
            if rng.random() < g.era_rush or match.supplies(side) > (
                    match.era_advance_cost(side) * 1.25 + reserve):
                if match.advance_era(side):
                    return

        # 2. turrets
        if len(match.turrets_of(side)) < g.turret_target:
            ok, _ = match.can_buy_turret(side)
            if ok:
                cost = match.turret_row(side).cost
                if match.supplies(side) >= cost * 1.15 + reserve:
                    if match.buy_turret(side):
                        return

        # 3. base upgrades
        if match.economy[side].base_upgrades < g.upgrade_target:
            ok, _ = match.can_upgrade_base(side)
            if ok:
                cost = match.base_upgrade_cost(side)
                if match.supplies(side) >= cost * 1.2 + reserve:
                    if match.upgrade_base(side):
                        return

        # 4. army: highest weight affordable in the current era; cheap_first
        #    inverts that to "spend every coin now".
        options = []
        for unit in match.data.roster(match.era_index(side)):
            weight = g.weight_of(unit.id)
            if weight <= 0:
                continue
            if match.can_train(side, unit.id)[0]:
                options.append((weight, -unit.cost if g.cheap_first else unit.cost,
                                unit.cost, unit.id))
        if not options:
            return
        if g.cheap_first:
            options.sort(key=lambda o: (o[2], -o[0]))
        else:
            options.sort(key=lambda o: (-o[0], o[1]))
        weight, _, cost, uid = options[0]
        if match.supplies(side) >= cost + reserve:
            match.train_unit(side, uid)


def policy_for(strategy) -> GenomePolicy:
    if isinstance(strategy, Genome):
        return GenomePolicy(strategy)
    if isinstance(strategy, str):
        table = build_archetypes()
        if strategy not in table:
            raise KeyError("unknown strategy %r" % strategy)
        return GenomePolicy(table[strategy], name=strategy)
    raise TypeError("strategy must be a Genome or a name")
