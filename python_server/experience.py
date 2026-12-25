"""Learning: how dangerous each kind of mob really is, kept per name, so a new Tural remembers the old one's fights.

A mob's damage per second is a rate, so the belief is a Gamma distribution. It starts at the same
guess for every mob, weighted as if that had been watched for PRIOR_SECONDS. Each fight adds real health lost and
real seconds:
    expected damage = (guess * PRIOR_SECONDS + health lost) / (PRIOR_SECONDS + seconds fought)
One fight moves it a little, many fights drown out the guess.

The chance to win is a probability, so that belief is a Beta distribution. It starts at what the damage numbers
predict (utility.py), weighted as PRIOR_FIGHTS results. Each kill and each death adds one real result:
    expected win = (prediction * PRIOR_FIGHTS + wins) / (PRIOR_FIGHTS + wins + deaths)
"""

import json
import os
from dataclasses import dataclass

from knowledge import DEFAULT_REACH, ENEMY_REACH, GUESS_DPS, armorFactor, kindOfMob

PRIOR_SECONDS = 4
PRIOR_FIGHTS = 2
NOTHING = {"fights": 0, "seconds": 0, "lost": 0, "damage": 0, "wins": 0, "deaths": 0}  # damage: lost as if without armor
FIGHT_OVER = 3  # seconds without the mob in reach
NOTICEABLE = 1.15  # an estimate that moved by this factor is worth a remark


@dataclass
class Fight:
    startRate: float
    lastTime: float


class Experience:
    def __init__(self, path=None):
        self.path = path
        self.records = {}  # name -> kind of mob -> the numbers in NOTHING
        if path and os.path.exists(path):
            try:
                with open(path) as file:
                    self.records = json.load(file)
            except (OSError, ValueError) as error:
                os.replace(path, path + ".broken")
                print(f"Could not read past fights, starting fresh: {error}")

    def record(self, name, kind):
        return self.records.setdefault(name.strip().lower(), {}).setdefault(kind, dict(NOTHING))

    def look(self, name, kind):
        """The record, without starting one."""
        return self.records.get(name.strip().lower(), {}).get(kind, NOTHING)

    def rate(self, name, mobType):
        """Expected damage per second from one mob of this type."""
        kind = kindOfMob(mobType)
        known = self.look(name, kind)
        return (GUESS_DPS * PRIOR_SECONDS + known["damage"]) / (PRIOR_SECONDS + known["seconds"])

    def deadliness(self, name, mobType):
        """Share of its finished duels with this kind of mob that killed it."""
        known = self.look(name, kindOfMob(mobType))
        return known["deaths"] / max(1, known["deaths"] + known["wins"])

    def isFeared(self, name, kind):
        """Has it learned, from its own fights, that this mob is worse than it thought?"""
        known = self.look(name, kind)
        return known["fights"] > 0 and (known["deaths"] > 0 or self.rate(name, kind) > NOTICEABLE * GUESS_DPS)

    def winChance(self, name, threats, predicted):
        """Correct the predicted chance by past results against these mobs. The worst record counts."""
        chances = []
        for kind in {kindOfMob(threat["type"]) for threat in threats}:
            known = self.look(name, kind)
            chance = (predicted * PRIOR_FIGHTS + known["wins"]) / (PRIOR_FIGHTS + known["wins"] + known["deaths"])
            # Duels won in the past do not promise a win against a group
            chances.append(chance if len(threats) == 1 else min(chance, predicted))
        return min(chances, default=predicted)

    def watch(self, fights, npc, threats, fighting, lost, seconds, now):
        """Learn from the last moment. fights: kind -> Fight, still going on. Returns the finished ones as (kind, old rate)."""
        name = npc["name"]
        if fighting:
            for threat in threats:
                kind = kindOfMob(threat["type"])
                if threat["visible"] and threat["distance"] <= ENEMY_REACH.get(kind, DEFAULT_REACH):
                    self.join(fights, name, kind, now)
                    self.record(name, kind)["seconds"] += seconds
        if lost > 0 and npc["hurtBy"]:
            self.hurt(fights, name, kindOfMob(npc["hurtBy"]), lost, len(npc["armor"]), now)
        over = [kind for kind, fight in fights.items() if now - fight.lastTime > FIGHT_OVER]
        return [self.finish(fights, name, kind) for kind in over]

    def join(self, fights, name, kind, now):
        fights.setdefault(kind, Fight(self.rate(name, kind), now)).lastTime = now

    def hurt(self, fights, name, kind, lost, armorPieces, now):
        self.join(fights, name, kind, now)
        record = self.record(name, kind)
        record["lost"] += lost
        record["damage"] += lost * armorFactor(armorPieces)

    def finish(self, fights, name, kind):
        self.record(name, kind)["fights"] += 1
        self.save()
        return kind, fights.pop(kind).startRate

    def save(self):
        if not self.path:
            return
        try:
            with open(self.path + ".new", "w") as file:
                json.dump(self.records, file, indent=2)
            os.replace(self.path + ".new", self.path)
        except OSError as error:
            print(f"Could not save past fights: {error}")
