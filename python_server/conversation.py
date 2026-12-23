"""Lets two characters answer each other: comebacks to a remark, and short talks when both are idle."""

from math import dist
from random import Random

from banter import COMEBACKS, SCRIPTS

EARSHOT = 10
ANSWER_CHANCE = 0.6
SURE_ANSWERS = ("refused",)
TURN_TIME = 2.5  # seconds between lines
REST_TIME = 8  # seconds without comebacks after an exchange
SCRIPT_WAIT = (25, 45)


class Conversation:
    def __init__(self, seed=None):
        self.random = Random(seed)
        self.queue = []  # [(speaker, line)] still to be said
        self.nextLine = 0
        self.restUntil = 0
        self.nextScript = None
        self.unusedScripts = []

    def step(self, npcs, memories, replies, now):
        """Adds lines to the replies. npcs are this cycle's senses."""
        if self.nextScript is None:
            self.nextScript = now + self.random.uniform(*SCRIPT_WAIT) / 2
        pair = self.findPair(npcs, memories)
        if not pair:
            self.queue = []
            return

        if self.queue:
            if any(replies[npc["id"]]["say"] for npc in pair.values()):
                self.queue = []  # Something more important came up. It may deserve a comeback itself.
            elif now >= self.nextLine:
                self.speak(pair, memories, replies, now)
                return
            else:
                return
        speaking = [name for name, npc in pair.items() if replies[npc["id"]]["say"]]
        topics = {name: memories[pair[name]["id"]].mood.topic for name in speaking}
        if len(speaking) == 2:  # Small talk waits when both open their mouth at once
            quiet = next((name for name in speaking if topics[name] in ("idle", "working")), None)
            if quiet:
                replies[pair[quiet]["id"]]["say"].clear()
                speaking.remove(quiet)
        for name in sorted(speaking, key=lambda one: topics[one] not in SURE_ANSWERS):
            topic = topics[name]
            other = next(one for one in pair if one != name)
            if topic and (topic in SURE_ANSWERS or now >= self.restUntil):
                answers = self.answersTo(other, name, topic)
                if answers and (topic in SURE_ANSWERS or self.random.random() < ANSWER_CHANCE):
                    self.start([(other, self.random.choice(answers))], pair, memories, now + TURN_TIME)
                    return
        if now >= self.nextScript and all(memories[npc["id"]].goal == "idle" for npc in pair.values()):
            scripts = [script for script in SCRIPTS if {name for name, _ in script} == set(pair)]
            if scripts:
                self.unusedScripts = self.unusedScripts or self.random.sample(scripts, len(scripts))
                self.start(self.unusedScripts.pop(), pair, memories, now)

    def findPair(self, npcs, memories):
        """The first two differently named characters who can hear each other and are not in trouble."""
        calm = [npc for npc in npcs if memories[npc["id"]].goal not in ("flee", "fight")]
        for i, first in enumerate(calm):
            for second in calm[i + 1:]:
                names = first["name"].strip().lower(), second["name"].strip().lower()
                if (names in COMEBACKS or names[::-1] in COMEBACKS) and dist(first["pos"], second["pos"]) <= EARSHOT:
                    return dict(zip(names, (first, second)))
        return None

    def answersTo(self, who, speaker, topic):
        answers = COMEBACKS.get((who, speaker), {})
        if topic.startswith("meets ") and topic not in answers:
            topic = "meets animal" if topic not in ("meets monster", "meets zombie", "meets skeleton", "meets spider",
                                                    "meets enderman", "meets vindicator") else topic
        return answers.get(topic)

    def start(self, lines, pair, memories, when):
        self.queue = list(lines)
        self.nextLine = when
        end = when + TURN_TIME * len(lines)
        self.restUntil = end + REST_TIME
        self.nextScript = end + self.random.uniform(*SCRIPT_WAIT)
        for npc in pair.values():  # No unrelated remarks in between
            mood = memories[npc["id"]].mood
            mood.nextRemark = max(mood.nextRemark, end + 4)

    def speak(self, pair, memories, replies, now):
        name, line = self.queue.pop(0)
        npc = pair[name]
        replies[npc["id"]]["say"].append(line.format(**memories[npc["id"]].mood.stats))
        self.nextLine = now + TURN_TIME
