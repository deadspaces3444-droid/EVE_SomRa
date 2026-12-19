"""Модели данных EVE Online Battle Analyzer."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime


@dataclass
class Ship:
    name: str
    type_id: int
    ship_class: str  # frigate, cruiser, battlecruiser, battleship, capital, etc.
    race: str
    role: str  # e.g. "DPS", "Tackle", "Logistics", "EWAR"
    base_hp: int = 0
    base_speed: int = 0  # m/s
    bonuses: list[str] = field(default_factory=list)
    description: str = ""


@dataclass
class Killmail:
    killmail_id: int
    killmail_hash: str
    victim_id: int
    victim_name: str
    victim_ship: str
    victim_ship_type_id: int
    victim_isk: float
    attacker_id: int
    attacker_name: str
    attacker_ship: str
    attacker_ship_type_id: int
    damage_done: int = 0
    damage_taken: int = 0
    final_blow: bool = False
    weapon_type: str = ""
    damage_type: str = ""  # EM, Thermal, Kinetic, Explosive
    is_npc: bool = False
    timestamp: str = ""
    system: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class Battle:
    battle_id: str
    name: str
    system: str
    date: str
    killmails: list[Killmail] = field(default_factory=list)
    # Стороны: "alliance_a" / "alliance_b" — упрощённо: свои vs чужие
    # Для демо: side_a_ids, side_b_ids
    side_a_names: list[str] = field(default_factory=list)
    side_b_names: list[str] = field(default_factory=list)

    def to_dict(self):
        return {
            "battle_id": self.battle_id,
            "name": self.name,
            "system": self.system,
            "date": self.date,
            "killmails": [k.to_dict() for k in self.killmails],
            "side_a_names": self.side_a_names,
            "side_b_names": self.side_b_names,
        }


@dataclass
class Fit:
    ship: str
    mode: str  # pvp / pve
    variant: str  # e.g. "Solo PvP", "L4 Mission"
    high: list[str] = field(default_factory=list)
    mid: list[str] = field(default_factory=list)
    low: list[str] = field(default_factory=list)
    rigs: list[str] = field(default_factory=list)
    drones: list[str] = field(default_factory=list)
    cargo: list[str] = field(default_factory=list)
    dps: float = 0.0
    ehp: float = 0.0
    cap_stable: bool = True
    price_isk: float = 0.0
    notes: list[str] = field(default_factory=list)
    dna_string: str = ""  # для импорта в игру

    def to_dict(self):
        return asdict(self)

    def to_text(self):
        lines = [f"[{self.ship}, {self.variant}]"]
        if self.high:
            lines.append("HIGH:")
            lines += [f"  {m}" for m in self.high]
        if self.mid:
            lines.append("MID:")
            lines += [f"  {m}" for m in self.mid]
        if self.low:
            lines.append("LOW:")
            lines += [f"  {m}" for m in self.low]
        if self.rigs:
            lines.append("RIGS:")
            lines += [f"  {r}" for r in self.rigs]
        if self.drones:
            lines.append("DRONES:")
            lines += [f"  {d}" for d in self.drones]
        if self.cargo:
            lines.append("CARGO:")
            lines += [f"  {c}" for c in self.cargo]
        lines.append(f"DPS: {self.dps:.0f} | EHP: {self.ehp:.0f} | ~{self.price_isk/1e6:.0f}M ISK")
        if self.notes:
            lines.append("NOTES:")
            lines += [f"  - {n}" for n in self.notes]
        return "\n".join(lines)


@dataclass
class AnalysisResult:
    battle_id: str
    battle_name: str
    total_killmails: int
    total_isk_killed: float
    total_isk_lost: float
    isk_efficiency: float  # 0..1
    winner: str  # "Side A" / "Side B" / "Draw"
    damage_by_type: dict[str, int] = field(default_factory=dict)
    damage_by_weapon: dict[str, int] = field(default_factory=dict)
    losses_by_ship: dict[str, int] = field(default_factory=dict)
    losses_by_class: dict[str, int] = field(default_factory=dict)
    kills_by_ship: dict[str, int] = field(default_factory=dict)
    top_attackers: list[dict] = field(default_factory=list)
    top_victims: list[dict] = field(default_factory=list)
    avg_ship_value: float = 0.0
    recommendations: list[str] = field(default_factory=list)
    suggested_fits: list[Fit] = field(default_factory=list)
    verdict: str = ""

    def to_dict(self):
        d = asdict(self)
        d["suggested_fits"] = [f.to_dict() for f in self.suggested_fits]
        return d
