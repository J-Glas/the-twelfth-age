"""Match harness with telemetry.

Thin wrapper around the simulator's ``Match`` that adds what a playtest needs:
a sampled timeline, derived exploit metrics, and an honest opponent.

One modelling note matters.  The simulator's ``_tick_ai`` applies
``config.ai_hesitation_chance`` *and* ``LegacyPolicy.decide`` rolls the same
chance again, so its baseline AI hesitates twice per decision (~26 % instead of
14 %).  The shipped ``battle.gd::_ai_decide`` rolls once.  ``honest_legacy()``
therefore zeroes the policy's ``hesitation_multiplier``, leaving exactly one
roll, which is what the game does.  ``double_hesitation()`` reproduces the
simulator's baseline so the difference can be measured instead of argued about.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .strategies import GenomePolicy, Genome, build_archetypes


def _import_sim():
    import sys
    from pathlib import Path
    sim = Path(__file__).resolve().parents[2] / "simulator"
    if str(sim) not in sys.path:
        sys.path.insert(0, str(sim))
    from age_sim.ai import LegacyPolicy
    from age_sim.configs import config_by_name
    from age_sim.match import Match
    return LegacyPolicy, config_by_name, Match


def honest_legacy():
    """The shipped AI as the game actually runs it: one hesitation roll."""
    LegacyPolicy, _, _ = _import_sim()
    policy = LegacyPolicy()
    policy.hesitation_multiplier = 0.0
    return policy


def double_hesitation():
    """The simulator's baseline as shipped: two hesitation rolls."""
    LegacyPolicy, _, _ = _import_sim()
    policy = LegacyPolicy()
    policy.hesitation_multiplier = 1.0
    return policy


def passive():
    LegacyPolicy, _, _ = _import_sim()
    class _Passive:
        name = "passive"
        hesitation_multiplier = 0.0
        def decide(self, match, side, rng):
            return
    return _Passive()


def config(name: str, data):
    _, config_by_name, _ = _import_sim()
    return config_by_name(name, data)


@dataclass
class Telemetry:
    seed: int
    strategy: str
    opponent: str
    config: str
    winner: str
    ended_by: str
    duration: float
    player: dict = field(default_factory=dict)
    enemy: dict = field(default_factory=dict)
    timeline: list = field(default_factory=list)
    events: list = field(default_factory=list)

    # ------------------------------------------------------------- derived
    @property
    def player_base_frac(self) -> float:
        return self.player["base_health"] / max(1.0, self.player["base_max"])

    @property
    def enemy_base_frac(self) -> float:
        return self.enemy["base_health"] / max(1.0, self.enemy["base_max"])

    def damage_to_enemy_base(self) -> float:
        return 1.0 - self.enemy_base_frac

    def damage_to_own_base(self) -> float:
        return 1.0 - self.player_base_frac

    def first_base_damage(self) -> float | None:
        for ev in self.events:
            if ev.get("event") == "base_damage":
                return float(ev["time"])
        for sample in self.timeline:
            if sample["hp_e"] < 0.999 or sample["hp_p"] < 0.999:
                return float(sample["t"])
        return None

    @property
    def undecided(self) -> bool:
        """A time-limit result where neither base was meaningfully touched."""
        return (self.ended_by == "time"
                and min(self.player_base_frac, self.enemy_base_frac) > 0.90)

    def serialise(self) -> dict:
        return {
            "seed": self.seed, "strategy": self.strategy,
            "opponent": self.opponent, "config": self.config,
            "winner": self.winner, "ended_by": self.ended_by,
            "duration": round(self.duration, 2),
            "player": self.player, "enemy": self.enemy,
            "damage_to_enemy_base": round(self.damage_to_enemy_base(), 4),
            "damage_to_own_base": round(self.damage_to_own_base(), 4),
            "first_base_damage": self.first_base_damage(),
            "undecided": self.undecided,
            "timeline": self.timeline,
        }


def _side_stats(match, result, side: int) -> dict:
    stats = result.player if side == 0 else result.enemy
    base = match.bases[side]
    state = match.economy[side]
    return {
        "era": stats.era_end,
        "base_health": round(base.health, 1),
        "base_max": round(base.max_health, 1),
        "base_upgrades": stats.base_upgrades,
        "kills": stats.kills,
        "lost": stats.units_lost,
        "trained": stats.units_trained,
        "spent": round(stats.supplies_spent, 1),
        "earned": round(stats.supplies_earned, 1),
        "supplies_end": round(stats.supplies_end, 1),
        "turrets": stats.turrets_bought,
        "max_army": stats.max_army,
        "army_end": len(match.units_of(side)),
        "composition": dict(stats.composition),
        "first_era_time": stats.first_era_time,
        "damage_dealt": round(stats.damage_dealt, 1),
        "experience_end": round(state.experience, 1),
    }


def run_match(data, cfg, player_policy, enemy_policy, seed: int,
              sample_every: float = 15.0, strategy_name: str = "",
              opponent_name: str = "") -> Telemetry:
    _, _, Match = _import_sim()
    match = Match(data, cfg, seed=seed,
                  policies={0: player_policy, 1: enemy_policy})
    limit = cfg.time_limit_seconds + (cfg.overtime_seconds if cfg.overtime_enabled
                                      else 0.0)
    timeline = []
    next_sample = 0.0
    guard = int(limit / max(0.01, cfg.dt)) + 8
    while not match.ended and match.match_time < limit and guard > 0:
        match.step()
        guard -= 1
        if match.match_time >= next_sample:
            timeline.append({
                "t": round(match.match_time, 1),
                "hp_p": round(match.bases[0].health / max(1.0, match.bases[0].max_health), 4),
                "hp_e": round(match.bases[1].health / max(1.0, match.bases[1].max_health), 4),
                "era_p": match.era_index(0), "era_e": match.era_index(1),
                "army_p": len(match.units_of(0)), "army_e": len(match.units_of(1)),
                "sup_p": round(match.supplies(0), 1),
                "sup_e": round(match.supplies(1), 1),
                "kills_p": match.economy[0].kills,
                "kills_e": match.economy[1].kills,
            })
            next_sample += sample_every

    result = match.result_record(getattr(player_policy, "name", "player"),
                                 getattr(enemy_policy, "name", "enemy"))
    tel = Telemetry(
        seed=seed, strategy=strategy_name or getattr(player_policy, "name", "?"),
        opponent=opponent_name or getattr(enemy_policy, "name", "?"),
        config=cfg.name, winner=result.winner, ended_by=result.ended_by,
        duration=result.duration,
        player=_side_stats(match, result, 0),
        enemy=_side_stats(match, result, 1),
        timeline=timeline, events=list(match.events),
    )
    return tel


def run_batch(data, cfg, strategy, opponent_factory, seeds,
              sample_every: float = 15.0, strategy_name: str = "") -> list:
    """Run one strategy over a seed set against a fresh opponent each match."""
    from .strategies import policy_for
    policies = policy_for(strategy) if not hasattr(strategy, "decide") else strategy
    out = []
    for seed in seeds:
        opp = opponent_factory()
        out.append(run_match(data, cfg, policies, opp, seed,
                             sample_every=sample_every,
                             strategy_name=strategy_name or policies.name))
    return out


def summarise(runs: list) -> dict:
    """Win rate with a Wilson interval, duration spread and stall metrics."""
    from . import metrics
    wins = sum(1 for r in runs if r.winner == "player")
    losses = sum(1 for r in runs if r.winner == "enemy")
    draws = len(runs) - wins - losses
    durations = [r.duration for r in runs]
    return {
        "n": len(runs),
        "wins": wins, "losses": losses, "draws": draws,
        "win_rate": round(wins / len(runs), 4) if runs else 0.0,
        "wilson": metrics.wilson(wins, len(runs)),
        "ended_by_time": sum(1 for r in runs if r.ended_by == "time"),
        "undecided": sum(1 for r in runs if r.undecided),
        "median_duration": round(statistics.median(durations), 1) if durations else 0.0,
        "min_duration": round(min(durations), 1) if durations else 0.0,
        "max_duration": round(max(durations), 1) if durations else 0.0,
        "player_base_loss_median": round(statistics.median(
            r.damage_to_own_base() for r in runs), 4) if runs else 0.0,
        "enemy_base_loss_median": round(statistics.median(
            r.damage_to_enemy_base() for r in runs), 4) if runs else 0.0,
    }
