"""Plays a personality: notices situations, and picks what to say and which odd thing to do."""

from dataclasses import dataclass, field
from math import cos, pi, sin
from random import Random

from personalities import COMMON_LINES, personalityOf

GESTURE_TICKS = {"hop": 40, "spin": 20, "crouch": 40, "swing": 28, "lookUp": 50, "shakeHead": 32, "dance": 60}
WALKS = ("approach", "circle")
# Most important first: only one remark is made at a time
SITUATIONS = ("renamed", "lowHealth", "seesCreeper", "minedDiamond", "killed", "hurt", "gotMace", "seesDiamond",
              "delivered", "hello", "menu", "night")
QUIET_TIME = 2  # seconds between unprompted remarks
REPEAT_TIME = 20  # seconds before it remarks on the same situation again
WALK_TIME = 6


@dataclass
class Mood:
    name: str | None = None
    before: dict = field(default_factory=dict)  # last cycle's senses, to notice changes
    lastSaid: dict = field(default_factory=dict)  # situation -> time
    lastLine: str | None = None
    quietUntil: float = 0
    nextHabit: float = 0
    nextRemark: float = 0
    walk: str | None = None
    walkUntil: float = 0


class Character:
    def __init__(self, seed=None):
        self.random = Random(seed)

    def line(self, name, situation, **details):
        """A line for a situation, or None when this character has nothing to say about it."""
        options = personalityOf(name).lines.get(situation) or COMMON_LINES.get(situation)
        return self.random.choice(options).format(**details) if options else None

    def play(self, mood, npc, now, night, goal, threatened, events):
        """events: {situation: thing involved} from the brain. Returns (line or None, gesture or None)."""
        personality = personalityOf(npc["name"])
        if mood.name is None:
            mood.nextHabit = now + self.wait(personality.restless)
            mood.nextRemark = now + self.wait(personality.talkative)
        happened = self.notice(mood, npc, night) | events
        situation = next((name for name in SITUATIONS if name in happened), None)
        calm = not threatened and goal not in ("flee", "fight")

        said = gesture = None
        if situation:
            gesture = personality.reacts.get(situation)
            if now >= mood.quietUntil and now - mood.lastSaid.get(situation, -REPEAT_TIME) >= REPEAT_TIME:
                said = self.line(npc["name"], situation, what=happened[situation])
                mood.lastSaid[situation] = now
        elif calm and now >= mood.nextRemark:
            mood.nextRemark = now + self.wait(personality.talkative)
            said = self.line(npc["name"], "idle" if goal == "idle" else "working")
            if said == mood.lastLine:
                said = None  # Not the same joke twice in a row

        if not gesture and calm and now >= mood.nextHabit and not npc["menuOpen"]:
            mood.nextHabit = now + self.wait(personality.restless)
            habit = self.random.choice(personality.habits.get(goal) or [None])
            if habit in WALKS:
                mood.walk, mood.walkUntil = habit, now + WALK_TIME
            else:
                gesture = habit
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
            "seesCreeper": any(enemy["type"] == "creeper" and enemy["visible"] for enemy in npc["enemies"]),
            "seesDiamond": any("diamond" in ore["type"] for ore in npc["ores"]),
            # Counts as back once it is near, and as away only once it is far
            "hello": distance < 5 or mood.before.get("hello", True) and distance < 16,
        }
        before = mood.before or senses
        happened = {name: name for name, true in senses.items() if true and not before[name]}
        if mood.name is not None and mood.name != npc["name"]:
            happened["renamed"] = npc["name"]
        mood.name = npc["name"]
        mood.before = senses
        return happened
