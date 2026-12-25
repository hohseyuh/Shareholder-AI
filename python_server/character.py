"""Plays a personality: notices situations, and picks what to say and which odd thing to do."""

from dataclasses import dataclass, field
from math import cos, pi, sin
from random import Random

from knowledge import kindOfMob
from personalities import COMMON_LINES, personalityOf

GESTURE_TICKS = {"hop": 40, "spin": 20, "crouch": 40, "swing": 28, "lookUp": 50, "shakeHead": 32, "dance": 60,
                 "shiftSpam": 50}
WALKS = ("approach", "circle", "visit")
# Most important first: only one remark is made at a time
SITUATIONS = ("renamed", "learnedWorse", "learnedBetter", "lowHealth", "remembers", "respawned", "meets creeper", "hitByPlayer", "minedDiamond", "killed", "hurt", "gotMace",
              "seesDiamond", "playerSneaks", "delivered", "hello", "menu", "thunder", "rain", "underground", "night", "day")
ALWAYS_TOLD = ("learnedWorse", "learnedBetter")  # even when it said something like it a moment ago
QUIET_TIME = 2  # seconds between unprompted remarks
REPEAT_TIME = 30  # seconds before it remarks on the same situation again
WALK_TIME = 6


START_STATS = {"danger": 0, "win": 100, "health": 20, "kills": 0, "hits": 0, "orders": 0, "refused": 0,
               "refusedShare": 0, "fights": 0, "lost": 0, "deaths": 0, "oldRate": 0, "rate": 0}


@dataclass
class Mood:
    name: str | None = None
    before: dict = field(default_factory=dict)  # last cycle's senses, to notice changes
    stats: dict = field(default_factory=lambda: dict(START_STATS))  # live numbers for the lines
    company: set = field(default_factory=set)  # kinds of mobs in sight
    lastSaid: dict = field(default_factory=dict)  # situation -> time
    lastLine: str | None = None
    topic: str | None = None  # what this cycle's remark is about
    quietUntil: float = 0
    nextHabit: float = 0
    nextRemark: float = 0
    walk: str | None = None
    walkUntil: float = 0


class Character:
    def __init__(self, seed=None):
        self.random = Random(seed)

    def pick(self, name, situation, **details):
        """(line, its own gesture) for a situation. Both are None when this character has nothing to say about it."""
        options = personalityOf(name).lines.get(situation) or COMMON_LINES.get(situation)
        if not options:
            return None, None
        choice = self.random.choice(options)
        text, gesture = choice if isinstance(choice, tuple) else (choice, None)
        text = text.format(**details)
        return text[0].upper() + text[1:], gesture

    def line(self, name, situation, **details):
        return self.pick(name, situation, **details)[0]

    def excuse(self, name, order, conditions, stats):
        """A reason to refuse the order, or None to obey. Reasons that fit the moment come first."""
        personality = personalityOf(name)
        stats["orders"] += 1
        refuses = self.random.random() < personality.disagree
        stats["refused"] += refuses
        stats["refusedShare"] = round(100 * stats["refused"] / stats["orders"])
        if not refuses:
            return None
        fitting = [line for condition in conditions for line in personality.excuses.get(f"{order}/{condition}", [])]
        options = fitting or personality.excuses.get(order)
        return self.random.choice(options).format(**stats) if options else None

    def play(self, mood, npc, now, night, goal, threatened, events):
        """events: {situation: thing involved} from the brain. Returns (line or None, gesture or None)."""
        personality = personalityOf(npc["name"])
        if mood.name is None:
            mood.nextHabit = now + self.wait(personality.restless)
            mood.nextRemark = now + self.wait(personality.talkative)
        happened = self.notice(mood, npc, night) | events
        mood.stats["health"] = round(npc["health"])
        mood.stats["kills"] += "killed" in happened
        mood.stats["hits"] += "hurt" in happened
        # Known situations by importance, then the mobs it just met
        situation = next((name for name in (*SITUATIONS, *happened) if name in happened), None)
        calm = not threatened and goal not in ("flee", "fight")

        said = gesture = mood.topic = None
        if situation:
            thing = happened[situation]
            if situation.startswith("meets ") and situation not in personality.lines:
                friendly = any(mob["friendly"] for mob in npc["mobs"] if kindOfMob(mob["type"]) == thing)
                situation = "meets animal" if friendly else "meets monster"
            gesture = personality.reacts.get(situation)
            fresh = situation in ALWAYS_TOLD or now - mood.lastSaid.get(situation, -REPEAT_TIME) >= REPEAT_TIME
            if now >= mood.quietUntil and fresh:
                said, own = self.pick(npc["name"], situation, what=thing.replace("_", " "), **mood.stats)
                gesture = own or gesture
                mood.topic = situation
                mood.lastSaid[situation] = now
        elif calm and now >= mood.nextRemark:
            mood.nextRemark = now + self.wait(personality.talkative)
            said, gesture = self.pick(npc["name"], "idle" if goal == "idle" else "working", **mood.stats)
            if said == mood.lastLine:
                said = gesture = None  # Not the same joke twice in a row
            mood.topic = said and ("idle" if goal == "idle" else "working")

        if not gesture and calm and now >= mood.nextHabit and not npc["menuOpen"]:
            mood.nextHabit = now + self.wait(personality.restless)
            habit = self.random.choice(personality.habits.get(goal) or [None])
            if habit in WALKS:
                mood.walk, mood.walkUntil = habit, now + WALK_TIME
            else:
                gesture = habit
        if personality.gesturesOnlyIdle and not (calm and goal == "idle"):
            gesture = None
        if said:
            mood.lastLine = said
            mood.quietUntil = now + QUIET_TIME
        return said, gesture and {"kind": gesture, "ticks": GESTURE_TICKS[gesture]}

    def idleWalk(self, mood, npc, now):
        """The step for an odd idle walk, or None."""
        player = npc["player"]
        if not mood.walk or now >= mood.walkUntil or not player or player["distance"] > 12:
            mood.walk = None
            return None
        if mood.walk == "visit":
            animals = [mob for mob in npc["mobs"] if mob["friendly"]]
            animal = min(animals, key=lambda mob: mob["distance"], default=None)
            if not animal or animal["distance"] < 2.2:
                return None
            return {"type": "moveTo", "pos": animal["pos"], "speed": 0.8, "what": "the " + animal["type"].replace("_", " ")}
        if mood.walk == "approach":
            if player["distance"] < 2.2:
                return None  # Close enough. Now stare.
            return {"type": "moveTo", "pos": player["pos"], "speed": 0.7, "what": "you, slowly"}
        x, y, z = player["pos"]
        angle = (now - mood.walkUntil) / WALK_TIME * 2 * pi
        return {"type": "moveTo", "pos": [x + 4 * cos(angle), y, z + 4 * sin(angle)], "speed": 1.3, "what": "circles"}

    def wait(self, average):
        return self.random.uniform(0.5, 1.5) * average

    def notice(self, mood, npc, night):
        """Compare with the last cycle to see what just changed."""
        player = npc["player"]
        distance = player["distance"] if player else 99
        senses = {
            "night": night, "menu": npc["menuOpen"], "hurt": npc["recentlyHurt"],
            "lowHealth": npc["health"] <= 0.3 * npc["maxHealth"], "gotMace": npc["hand"] == "mace",
            "day": not night, "rain": npc["weather"] == "rain", "thunder": npc["weather"] == "thunder",
            "underground": npc["underground"], "playerSneaks": npc["playerSneaking"], "hitByPlayer": npc["hitByPlayer"],
            "seesDiamond": any("diamond" in ore["type"] for ore in npc["ores"]),
            # Counts as back once it is near, and as away only once it is far
            "hello": distance < 5 or mood.before.get("hello", True) and distance < 16,
        }
        before = mood.before or senses
        happened = {name: name for name, true in senses.items() if true and not before[name]}
        kinds = {kindOfMob(mob["type"]) for mob in npc["mobs"]}
        happened |= {f"meets {kind}": kind for kind in sorted(kinds - mood.company)}
        mood.company = kinds
        if mood.name is not None and mood.name != npc["name"]:
            happened["renamed"] = npc["name"]
        mood.name = npc["name"]
        mood.before = senses
        return happened
