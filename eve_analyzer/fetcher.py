"""Загрузка данных боёв: zKillboard API, ESI, JSON-файлы."""
from __future__ import annotations
import json
import urllib.request
import urllib.error
from pathlib import Path
from .models import Battle, Killmail


class ZKillboardFetcher:
    """Клиент zKillboard API (без ключа, rate-limit ~ 1 req/sec)."""

    BASE = "https://zkillboard.com/api"

    def __init__(self, user_agent: str = "EVE_SomRa/1.0 (battle analyzer)"):
        self.user_agent = user_agent

    def _get(self, url: str) -> dict | list:
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())

    def fetch_killmail(self, killmail_id: int, killmail_hash: str) -> Killmail | None:
        """Получить киллмейл по ID+hash с zKillboard."""
        try:
            data = self._get(f"{self.BASE}/killmail/{killmail_id}/{killmail_hash}/")
            if not data:
                return None
            km = data[0] if isinstance(data, list) else data
            return self._parse_zkill(km)
        except Exception as e:
            print(f"[zKillboard] Ошибка: {e}")
            return None

    def fetch_battle(self, battle_id: str) -> Battle | None:
        """Получить бой по ID (zKillboard battle)."""
        try:
            data = self._get(f"{self.BASE}/battles/{battle_id}/")
            if not data:
                return None
            # zKillboard возвращает список киллмейлов боя
            kms = []
            items = data if isinstance(data, list) else data.get("killmails", [])
            for item in items:
                km = self._parse_zkill(item)
                if km:
                    kms.append(km)
            return Battle(
                battle_id=battle_id,
                name=f"Battle {battle_id}",
                system=kms[0].system if kms else "",
                date=kms[0].timestamp if kms else "",
                killmails=kms,
            )
        except Exception as e:
            print(f"[zKillboard] Ошибка боя: {e}")
            return None

    def search_character(self, name: str) -> dict | None:
        """Поиск персонажа по имени."""
        try:
            return self._get(f"{self.BASE}/search/{urllib.request.quote(name)}/")
        except Exception:
            return None

    def _parse_zkill(self, item: dict) -> Killmail | None:
        try:
            victim = item.get("victim", {})
            attacker = item.get("attacker", {})
            return Killmail(
                killmail_id=item.get("killmail_id", 0),
                killmail_hash=item.get("killmail_hash", ""),
                victim_id=victim.get("character_id", 0),
                victim_name=victim.get("character_name", victim.get("corporation_name", "Unknown")),
                victim_ship=victim.get("ship_type_name", "Unknown"),
                victim_ship_type_id=victim.get("ship_type_id", 0),
                victim_isk=item.get("zkb", {}).get("total_value", 0),
                attacker_id=attacker.get("character_id", 0),
                attacker_name=attacker.get("character_name", "Unknown"),
                attacker_ship=attacker.get("ship_type_name", "Unknown"),
                attacker_ship_type_id=attacker.get("ship_type_id", 0),
                damage_done=attacker.get("damage_done", 0),
                final_blow=attacker.get("final_blow", False),
                weapon_type=attacker.get("weapon_type_name", ""),
                timestamp=item.get("killmail_timestamp", ""),
                system=item.get("solar_system_name", ""),
            )
        except Exception:
            return None


class ESIFetcher:
    """Клиент ESI для киллмейлов (нужен hash)."""

    BASE = "https://esi.evetech.net"

    def __init__(self, user_agent: str = "EVE_SomRa/1.0"):
        self.user_agent = user_agent

    def fetch_killmail(self, killmail_id: int, killmail_hash: str) -> dict | None:
        url = f"{self.BASE}/killmails/{killmail_id}/{killmail_hash}/?datasource=tranquility"
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except Exception as e:
            print(f"[ESI] Ошибка: {e}")
            return None


class FileLoader:
    """Загрузка боя из JSON/CSV файла."""

    @staticmethod
    def load_json(path: str | Path) -> Battle:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        kms = []
        for k in data.get("killmails", []):
            kms.append(Killmail(**k))
        return Battle(
            battle_id=data.get("battle_id", "file"),
            name=data.get("name", "Imported Battle"),
            system=data.get("system", ""),
            date=data.get("date", ""),
            killmails=kms,
            side_a_names=data.get("side_a_names", []),
            side_b_names=data.get("side_b_names", []),
        )

    @staticmethod
    def load_csv(path: str | Path) -> Battle:
        import csv
        kms = []
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                kms.append(Killmail(
                    killmail_id=int(row.get("killmail_id", 0)),
                    killmail_hash=row.get("killmail_hash", ""),
                    victim_id=int(row.get("victim_id", 0)),
                    victim_name=row.get("victim_name", ""),
                    victim_ship=row.get("victim_ship", ""),
                    victim_ship_type_id=int(row.get("victim_ship_type_id", 0)),
                    victim_isk=float(row.get("victim_isk", 0)),
                    attacker_id=int(row.get("attacker_id", 0)),
                    attacker_name=row.get("attacker_name", ""),
                    attacker_ship=row.get("attacker_ship", ""),
                    attacker_ship_type_id=int(row.get("attacker_ship_type_id", 0)),
                    damage_done=int(row.get("damage_done", 0)),
                    damage_type=row.get("damage_type", ""),
                    weapon_type=row.get("weapon_type", ""),
                    timestamp=row.get("timestamp", ""),
                    system=row.get("system", ""),
                ))
        return Battle(battle_id="csv", name="CSV Battle", system="", date="", killmails=kms)


def load_demo_battle() -> Battle:
    """Демо-бой: 12 киллмейлов, две стороны."""
    from .models import Killmail as KM
    kms = [
        KM(1, "a", 101, "Pilot_A1", "Vexor", 626, 28_000_000, 201, "Pilot_B1", "Ishtar", 353, 45000, 0, True, "Drone", "Thermal", False, "2026-12-01T10:00:00Z", "Jita"),
        KM(2, "b", 102, "Pilot_A2", "Drake", 358, 65_000_000, 202, "Pilot_B2", "Vagabond", 357, 62000, 0, True, "Autocannon", "Explosive", False, "2026-12-01T10:01:00Z", "Jita"),
        KM(3, "c", 103, "Pilot_A3", "Crow", 328, 18_000_000, 203, "Pilot_B3", "Malice", 13242, 25000, 0, True, "Rocket", "Kinetic", False, "2026-12-01T10:02:00Z", "Jita"),
        KM(4, "d", 201, "Pilot_B1", "Ishtar", 353, 85_000_000, 101, "Pilot_A1", "Vexor", 626, 78000, 0, True, "Drone", "Thermal", False, "2026-12-01T10:03:00Z", "Jita"),
        KM(5, "e", 202, "Pilot_B2", "Vagabond", 357, 120_000_000, 102, "Pilot_A2", "Drake", 358, 95000, 0, True, "Heavy Missile", "Kinetic", False, "2026-12-01T10:04:00Z", "Jita"),
        KM(6, "f", 104, "Pilot_A4", "Hurricane", 624, 70_000_000, 204, "Pilot_B4", "Machariel", 369, 110000, 0, True, "Autocannon", "Explosive", False, "2026-12-01T10:05:00Z", "Jita"),
        KM(7, "g", 204, "Pilot_B4", "Machariel", 369, 450_000_000, 104, "Pilot_A4", "Hurricane", 624, 180000, 0, True, "Autocannon", "Explosive", False, "2026-12-01T10:06:00Z", "Jita"),
        KM(8, "h", 105, "Pilot_A5", "Osprey", 610, 22_000_000, 205, "Pilot_B5", "Vexor", 626, 38000, 0, True, "Drone", "EM", False, "2026-12-01T10:07:00Z", "Jita"),
        KM(9, "i", 205, "Pilot_B5", "Vexor", 626, 28_000_000, 105, "Pilot_A5", "Osprey", 610, 22000, 0, True, "Drone", "EM", False, "2026-12-01T10:08:00Z", "Jita"),
        KM(10, "j", 106, "Pilot_A6", "Raven", 638, 180_000_000, 206, "Pilot_B6", "Dominix", 645, 140000, 0, True, "Drone", "Thermal", False, "2026-12-01T10:09:00Z", "Jita"),
        KM(11, "k", 206, "Pilot_B6", "Dominix", 645, 220_000_000, 106, "Pilot_A6", "Raven", 638, 165000, 0, True, "Cruise Missile", "Kinetic", False, "2026-12-01T10:10:00Z", "Jita"),
        KM(12, "l", 107, "Pilot_A7", "Ishtar", 353, 85_000_000, 207, "Pilot_B7", "Ishtar", 353, 72000, 0, True, "Drone", "Thermal", False, "2026-12-01T10:11:00Z", "Jita"),
    ]
    return Battle(
        battle_id="demo-001",
        name="Демо-бой: Jita Gate Camp",
        system="Jita",
        date="2026-12-01",
        killmails=kms,
        side_a_names=["Pilot_A1", "Pilot_A2", "Pilot_A3", "Pilot_A4", "Pilot_A5", "Pilot_A6", "Pilot_A7"],
        side_b_names=["Pilot_B1", "Pilot_B2", "Pilot_B3", "Pilot_B4", "Pilot_B5", "Pilot_B6", "Pilot_B7"],
    )
