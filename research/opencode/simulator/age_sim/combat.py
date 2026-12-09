"""Deterministic one-versus-one duels.

A duel is the smallest honest combat experiment: two units start at a known gap, close
until their own attack range is satisfied, and fight. It isolates the stat line and the
counter multiplier from economy, AI and base layout, which is what a first balance pass
needs. Full matches live in ``match.py``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .model import DuelResult, SimulationConfig, Unit

UNIT_RADIUS = 40.0


@dataclass
class _Duelist:
    unit: Unit
    x: float
    health: float
    cooldown: float
    damage_dealt: float = 0.0
    pending: list[tuple[float, float]] = field(default_factory=list)


def _damage(config: SimulationConfig, attacker: Unit, defender: Unit) -> float:
    multiplier = config.multiplier(attacker.attack_type, defender.armor_class)
    return attacker.damage * multiplier


def simulate_duel(
    unit_a: Unit,
    unit_b: Unit,
    config: SimulationConfig,
    seed: int,
    start_gap: float = 320.0,
    max_time: float = 180.0,
) -> DuelResult:
    """Run one duel and return its measured outcome.

    The seed varies only the initial attack phase and a small starting-distance jitter.
    It does not vary the rules. That is deliberate: a 55 % win rate over 400 seeds then
    means "the stat line is close", not "the simulator was noisy".
    """
    rng = random.Random(seed)
    jitter = rng.uniform(-20.0, 20.0)
    gap = max(40.0, start_gap + jitter)
    a = _Duelist(unit_a, 0.0, unit_a.health, rng.uniform(0.0, unit_a.attack_interval * 0.25))
    b = _Duelist(unit_b, gap + 2 * UNIT_RADIUS, unit_b.health,
                 rng.uniform(0.0, unit_b.attack_interval * 0.25))

    dt = 0.02
    time = 0.0
    while time < max_time:
        time += dt
        gap = abs(a.x - b.x) - 2 * UNIT_RADIUS

        # Resolve both attacks after both decisions, so the left-hand duelist does not get
        # a free first strike merely because it is iterated first.
        shots: list[tuple[_Duelist, _Duelist, float]] = []
        for self_ref, other in ((a, b), (b, a)):
            if self_ref.health <= 0.0 or other.health <= 0.0:
                continue
            self_ref.cooldown = max(0.0, self_ref.cooldown - dt)
            if gap <= self_ref.unit.attack_range:
                if self_ref.cooldown <= 0.0:
                    amount = _damage(config, self_ref.unit, other.unit)
                    self_ref.cooldown = self_ref.unit.attack_interval
                    shots.append((self_ref, other, amount))
            else:
                direction = 1.0 if other.x > self_ref.x else -1.0
                self_ref.x += direction * self_ref.unit.move_speed * dt
        for self_ref, other, amount in shots:
            if self_ref.unit.projectile and self_ref.unit.projectile_speed > 0:
                travel = gap / self_ref.unit.projectile_speed
                self_ref.pending.append((time + max(0.02, travel), amount))
            else:
                dealt = min(amount, other.health)
                other.health -= amount
                self_ref.damage_dealt += dealt

        for self_ref, other in ((a, b), (b, a)):
            for arrival, amount in list(self_ref.pending):
                if arrival <= time:
                    if other.health > 0.0:
                        dealt = min(amount, other.health)
                        other.health -= amount
                        self_ref.damage_dealt += dealt
                    self_ref.pending.remove((arrival, amount))

        if a.health <= 0.0 or b.health <= 0.0:
            break

    if a.health <= 0.0 and b.health <= 0.0:
        winner = "draw"
    elif b.health <= 0.0:
        winner = "a"
    elif a.health <= 0.0:
        winner = "b"
    else:
        frac_a = max(0.0, a.health) / unit_a.health
        frac_b = max(0.0, b.health) / unit_b.health
        if abs(frac_a - frac_b) < 0.01:
            winner = "draw"
        else:
            winner = "a" if frac_a > frac_b else "b"

    elapsed = max(time, 1e-6)
    return DuelResult(
        unit_a=unit_a.id,
        unit_b=unit_b.id,
        winner=winner,
        duration=time,
        hp_a=max(0.0, a.health),
        hp_b=max(0.0, b.health),
        damage_a=a.damage_dealt,
        damage_b=b.damage_dealt,
        effective_dps_a=a.damage_dealt / elapsed,
        effective_dps_b=b.damage_dealt / elapsed,
        seed=seed,
        start_gap=start_gap,
    )


def duel_win_rate(
    unit_a: Unit,
    unit_b: Unit,
    config: SimulationConfig,
    trials: int = 200,
    start_gap: float = 320.0,
    seed_base: int = 0,
) -> dict[str, object]:
    """Monte-Carlo a duel and return win rates with a 95 % Wilson interval."""
    from .model import wilson_interval

    wins_a = 0
    wins_b = 0
    draws = 0
    durations: list[float] = []
    hp_fractions: list[float] = []
    for i in range(trials):
        result = simulate_duel(unit_a, unit_b, config, seed=seed_base + i, start_gap=start_gap)
        durations.append(result.duration)
        hp_fractions.append(
            (result.hp_a / unit_a.health) - (result.hp_b / unit_b.health)
        )
        if result.winner == "a":
            wins_a += 1
        elif result.winner == "b":
            wins_b += 1
        else:
            draws += 1
    decided = max(1, wins_a + wins_b)
    low, high = wilson_interval(wins_a, decided)
    return {
        "unit_a": unit_a.id,
        "unit_b": unit_b.id,
        "trials": trials,
        "wins_a": wins_a,
        "wins_b": wins_b,
        "draws": draws,
        "win_rate_a": wins_a / trials,
        "win_rate_decided": wins_a / decided,
        "ci_low": low,
        "ci_high": high,
        "mean_duration": sum(durations) / len(durations),
        "mean_hp_advantage_a": sum(hp_fractions) / len(hp_fractions),
    }
