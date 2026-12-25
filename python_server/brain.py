"""The NPC's brain. Every cycle: sense -> learn -> believe -> reason -> choose a goal -> plan -> one action.

The Java body only reports senses and carries out the action it is given.
"""

from dataclasses import dataclass, field
from math import dist
from random import Random

from character import Character, Mood
from conversation import Conversation
from danger import dangerProbability, observe
from experience import NOTICEABLE, Experience
from intent_resolver import IntentResolver
from knowledge import GUESS_DPS, LEAP_HEIGHT, RANKS, SMASH_DAMAGE, WIND_LEAP_HEIGHT, armorSlot, isWeapon, killTime, kindOf, kindOfMob, oreInfo, tierOf, weaponStats
from personalities import personalityOf
from planner import planMining
from rules import forwardChain
from utility import expectedUtilities, rankGoals, winChance

HEARING_RANGE = 15
GUARD_RADIUS = 15
LEASH = 16  # a miner that follows the player does not mine farther away than this
THREAT_MEMORY = 5  # seconds an enemy is remembered after it goes out of sight
OUT_OF_RANGE = 12  # an enemy last seen beyond this may still be there; a nearer one that vanished is dead
GIVE_UP_TIME = 20  # seconds before an action is abandoned
RETRY_AFTER = 30  # seconds before an abandoned target is tried again
HAND = -1


@dataclass
class Memory:
    # Orders. Any of these can be true at the same time.
    mining: bool = False
    guarding: bool = False
    following: bool = False
    post: list | None = None  # where a guard stands
    place: list | None = None  # where the NPC was told to stay
    errand: str | None = None  # "loot" or "tool"
    goal: str = "idle"
    actionId: int = 0
    actionKey: tuple | None = None
    actionStart: float = 0
    actionWhat: str = ""
    abandoned: dict = field(default_factory=dict)  # target -> time it may be tried again
    lastSeen: dict = field(default_factory=dict)  # enemy id -> (time, enemy)
    knownItems: set = field(default_factory=set)
    ownDrops: set = field(default_factory=set)  # items it handed over and must not take back
    droppedUntil: float = 0
    complaint: str | None = None
    fights: dict = field(default_factory=dict)  # kind of mob -> the Fight going on
    health: float | None = None  # last cycle, to notice what a hit cost
    time: float = 0
    armor: int = 0
    mood: Mood = field(default_factory=Mood)


class Brain:
    def __init__(self, seed=None, experiencePath=None):
        self.random = Random(seed)
        self.experience = Experience(experiencePath)
        self.character = Character(seed)
        self.conversation = Conversation(seed)
        self.resolver = IntentResolver()
        self.memories = {}
        self.fallen = {}  # name -> statistics of one that died, for when it respawns
        self.voiceOrders = []

    def hearVoice(self, text):
        """Queue spoken orders for every NPC near the player. Returns the commands understood."""
        commands = self.resolver.resolveAll(text)
        self.voiceOrders += commands
        return commands

    def think(self, world):
        voice, self.voiceOrders = self.voiceOrders, []
        for death in world["deaths"]:
            self.learnFromDeath(death, world["tick"] / 20)
        replies = {npc["id"]: self.thinkFor(npc, world, voice) for npc in world["npcs"]}
        self.conversation.step(world["npcs"], self.memories, replies, world["tick"] / 20)
        return replies

    def thinkFor(self, npc, world, voice):
        now = world["tick"] / 20
        respawned = False
        if npc["resync"] or npc["id"] not in self.memories:
            # A new body, or one that kept the orders while the brain was away
            place = npc["guardPost"] if npc["guarding"] else None
            known = self.memories.get(npc["id"])
            respawned = known is None and npc["name"] in self.fallen
            mood = known.mood if known else Mood(stats=self.fallen.pop(npc["name"])) if respawned else Mood()
            self.memories[npc["id"]] = Memory(mood=mood, mining=npc["job"] == "MINER", guarding=npc["guarding"],
                                              following=npc["following"], post=place, actionId=npc["action"]["id"])
        memory = self.memories[npc["id"]]
        says, commands = [], []
        refused = False

        events = self.handleOutcome(memory, npc, now)
        if respawned:
            events["respawned"] = npc["name"]
        player = npc["player"]
        orders = [order for text in npc["heard"] for order in self.resolver.resolveAll(text)]
        if player and player["distance"] <= HEARING_RANGE:
            orders += voice
        for order in orders:
            excuse = self.character.excuse(npc["name"], order, self.troubles(npc, world["night"]),
                                           memory.mood.stats)
            if excuse:
                refused = True
                says.append(excuse)
            else:
                self.obey(order, memory, npc, says, commands)

        view = self.perceive(memory, npc, now)
        events |= self.learn(memory, npc, view["threats"], now)
        evidence = observe(npc["health"], npc["maxHealth"], view["threats"], npc["recentlyHurt"], world["night"])
        danger = dangerProbability(evidence)
        known = forwardChain(view["facts"])
        self.complain(memory, known, says)

        goals = [goal for goal in ("flee", "fight", "deliver", "collect", "mine", "follow", "return")
                 if "can" + goal.capitalize() in known] + ["idle"]
        if npc["menuOpen"]:  # Stand still while the player looks through the inventory
            goals = [goal for goal in goals if goal in ("flee", "fight", "idle")]
        win = winChance(npc["health"], len(npc["armor"]), view["weapon"], view["threats"])
        win = self.experience.winChance(npc["name"], view["threats"], win)
        memory.mood.stats |= {"danger": round(danger * 100), "win": round(win * 100)}
        scores = expectedUtilities(goals, danger, win, memory.guarding, memory.goal,
                                   personalityOf(npc["name"]).choices)

        for goal in rankGoals(scores, memory.goal, self.random):
            steps = self.stepsFor(goal, memory, npc, view)
            if steps:
                break
        change = "flee" if goal == "flee" else "safe" if memory.goal == "flee" else None
        announcement = goal != memory.goal and change and self.character.line(npc["name"], change, **memory.mood.stats)
        memory.goal = goal

        remark, gesture = self.character.play(memory.mood, npc, now, world["night"], goal, bool(view["threats"]), events)
        if announcement and not (remark and "remembers" in events):  # Why it runs is worth more than that it runs
            says.append(announcement)
        if remark and not says:
            says.append(remark)
        elif says:
            memory.mood.topic = "refused" if refused else "flee" if goal == "flee" else None
        if steps[0]["type"] in ("wait", "wander") and not npc["menuOpen"] and not view["place"]:
            walk = self.character.idleWalk(memory.mood, npc, now)
            steps = [walk] if walk else steps

        reply = {
            "action": self.issue(memory, steps[0], now),
            "reason": self.duties(memory) + self.explain(goal, steps, danger, win, npc, scores, view["threats"]),
            "say": says,
            "commands": commands,
            "orders": {"job": "MINER" if memory.mining else "GUARD" if memory.guarding else "NONE",
                       "guarding": memory.guarding, "following": memory.following, "guardPost": memory.post},
        }
        if gesture:
            reply["emote"] = gesture
        return reply

    # --- Orders ---

    def troubles(self, npc, night):
        """What could make an order a bad idea right now, for a character who likes to argue."""
        items = [npc["hand"] or "", *(entry["item"] for entry in npc["inventory"])]
        return [name for name, true in {
            "lowHealth": npc["health"] <= 0.4 * npc["maxHealth"],
            "enemies": any(enemy["visible"] for enemy in npc["enemies"]),
            "noPickaxe": not any(kindOf(item) == "pickaxe" for item in items),
            "noWeapon": not any(isWeapon(item) for item in items),
            "night": night,
            "rain": npc["weather"] != "clear",
        }.items() if true]

    def obey(self, order, memory, npc, says, commands):
        here = npc["pos"]
        if order in ("follow", "stay", "job miner", "job guard", "job none", "drop miner", "drop guard"):
            says.append(self.character.line(npc["name"], order, **memory.mood.stats))
        if order == "follow":
            memory.following, memory.place, memory.post = True, None, None
        elif order == "stay":
            memory.mining = memory.guarding = memory.following = False
            memory.post = memory.errand = None
            memory.place = here
        elif order == "job miner":
            memory.mining, memory.place, memory.complaint = True, None, None  # a guard stays one
        elif order == "job guard":
            memory.guarding, memory.following, memory.place, memory.post = True, False, None, here  # a miner stays one
        elif order == "drop miner":
            memory.mining = False
        elif order == "drop guard":
            memory.guarding, memory.post = False, None
        elif order == "job none":
            memory.mining = memory.guarding = memory.following = False
            memory.place = memory.post = None
        elif order == "give loot":
            memory.errand = "loot"
        elif order == "unequip":
            memory.errand = "tool"
        elif order in ("promote", "demote"):
            commands.append(order)
            memory.complaint = None

    def complain(self, memory, known, says):
        complaint = next((name for name in ("blockedNoPickaxe", "blockedNoOre") if name in known), None)
        if complaint and complaint != memory.complaint:
            says.append({"blockedNoPickaxe": "I can't mine: I have no pickaxe I'm allowed to use.",
                         "blockedNoOre": "I don't see any ore I can mine here."}[complaint])
        memory.complaint = complaint

    # --- Learning ---

    def learn(self, memory, npc, threats, now):
        """Update what it knows about the mobs it is fighting. Returns events worth a remark."""
        lost = memory.health - npc["health"] if memory.health is not None else 0
        seconds = min(now - memory.time, 1)
        over = self.experience.watch(memory.fights, npc, threats, memory.goal in ("fight", "flee"), lost, seconds, now)
        memory.health, memory.time, memory.armor = npc["health"], now, len(npc["armor"])

        events = {}
        for mob in npc["mobs"]:
            kind = kindOfMob(mob["type"])
            if kind not in memory.mood.company and kind not in memory.fights and self.experience.isFeared(npc["name"], kind):
                events["remembers"] = kind
                self.quote(memory, npc["name"], kind, GUESS_DPS)
        for kind, oldRate in over:
            change = self.experience.rate(npc["name"], kind) / oldRate
            if change > NOTICEABLE or change < 1 / NOTICEABLE:
                events["learnedWorse" if change > 1 else "learnedBetter"] = kind
                self.quote(memory, npc["name"], kind, oldRate)
        return events

    def quote(self, memory, name, kind, oldRate):
        """Put what it knows about a mob in the numbers its lines can use."""
        record = self.experience.record(name, kind)
        memory.mood.stats |= {"fights": record["fights"], "lost": round(record["lost"]), "deaths": record["deaths"],
                              "oldRate": round(oldRate, 1),
                              "rate": round(self.experience.rate(name, kind), 1)}

    def learnFromDeath(self, death, now):
        """Whatever killed it took all the health it had left."""
        memory = self.memories.pop(death["id"], None)
        if memory is None:
            return
        self.fallen[death["name"]] = memory.mood.stats
        if not memory.health:
            return
        if death["by"]:
            kind = kindOfMob(death["by"])
            self.experience.hurt(memory.fights, death["name"], kind, memory.health, memory.armor, now)
            self.experience.record(death["name"], kind)["deaths"] += 1
        for kind in list(memory.fights):
            self.experience.finish(memory.fights, death["name"], kind)

    # --- Senses ---

    def handleOutcome(self, memory, npc, now):
        """Returns what the finished action achieved, as {situation: thing involved}."""
        events = {}
        outcome = npc["action"]
        if memory.actionKey is None or outcome["id"] != memory.actionId:
            return events
        kind, target = memory.actionKey
        status = outcome["status"]
        if kind == "attack" and status == "running" and target in memory.lastSeen:
            # A mob that vanished nearby is dead, even if the body has not said so yet
            gone = target not in {enemy["entity"] for enemy in npc["enemies"]}
            status = "done" if gone and memory.lastSeen[target][1]["distance"] <= OUT_OF_RANGE else status
        timedOut = kind in ("mineBlock", "pickUp", "attack") and now - memory.actionStart > GIVE_UP_TIME
        if status == "failed" or timedOut:
            memory.abandoned[memory.actionKey] = now + RETRY_AFTER
            memory.actionKey = None
        elif status == "done":
            if kind == "drop":
                memory.errand = None
                memory.droppedUntil = now + 3
                if memory.actionWhat != "nothing":
                    events["delivered"] = memory.actionWhat
            elif kind == "attack" and not (memory.actionWhat == "creeper" and npc["hurtBy"] == "creeper"):  # not if it blew up
                self.experience.record(npc["name"], kindOfMob(memory.actionWhat))["wins"] += 1
                events["killed"] = memory.actionWhat.replace("_", " ")
            elif kind == "mineBlock" and "diamond" in memory.actionWhat:
                events["minedDiamond"] = "diamond"
            memory.actionKey = None
        return events

    def perceive(self, memory, npc, now):
        memory.abandoned = {key: until for key, until in memory.abandoned.items() if until > now}

        def available(kind, target):
            return (kind, target) not in memory.abandoned

        sensed = {enemy["entity"]: enemy for enemy in npc["enemies"]}
        remembered = {}
        for entity, (seen, enemy) in memory.lastSeen.items():
            enemy = sensed.get(entity, enemy | {"distance": dist(npc["pos"], enemy["pos"])})
            if now - seen < THREAT_MEMORY and (entity in sensed or enemy["distance"] > OUT_OF_RANGE):
                remembered[entity] = (seen, enemy)
        remembered |= {entity: (now, enemy) for entity, enemy in sensed.items() if enemy["visible"]}
        memory.lastSeen = remembered
        threats = [enemy | {"dps": self.experience.rate(npc["name"], enemy["type"]),
                            "deadliness": self.experience.deadliness(npc["name"], enemy["type"])}
                   for _, enemy in remembered.values()]

        itemIds = {item["entity"] for item in npc["items"]}
        if now < memory.droppedUntil:
            memory.ownDrops |= itemIds - memory.knownItems
        memory.knownItems = itemIds
        memory.ownDrops &= itemIds

        player = npc["player"]
        rank = RANKS[npc["rank"]]
        held = npc["hand"]
        heldTier = tierOf(held) if held and kindOf(held) == "pickaxe" and tierOf(held) <= rank else -1
        bagPickaxes = {entry["slot"]: tierOf(entry["item"]) for entry in npc["inventory"]
                       if kindOf(entry["item"]) == "pickaxe" and tierOf(entry["item"]) <= rank}
        items = [item for item in npc["items"]
                 if item["entity"] not in memory.ownDrops and available("pickUp", item["entity"])]
        groundPickaxes = [{"id": item["entity"], "pos": item["pos"], "tier": tierOf(item["item"]), "item": item["item"]}
                          for item in items if kindOf(item["item"]) == "pickaxe" and tierOf(item["item"]) <= rank]
        ores = [ore for ore in npc["ores"] if available("mineBlock", tuple(ore["pos"]))
                and (not memory.post or dist(ore["pos"], memory.post) <= GUARD_RADIUS)]  # a guard keeps near its post

        guarding = memory.guarding
        anchor = memory.post or (player["pos"] if player else npc["pos"])  # a guard told to follow protects the player
        enemiesToFight = [threat for threat in threats if threat["entity"] in sensed and available("attack", threat["entity"]) and (
            threat["distance"] < 5 or guarding and dist(threat["pos"], anchor) <= GUARD_RADIUS)]
        betterWeapon = self.betterWeapon(npc)
        # Someone who also mines keeps the pickaxe out, and draws the weapon when there is something to fight
        gear = self.unwornGear(npc, betterWeapon if guarding and not memory.mining else None)
        wanted = [item for item in items if self.wants(item["item"], memory, npc)]

        bestTier = max([heldTier, *bagPickaxes.values(), *(pickaxe["tier"] for pickaxe in groundPickaxes)])
        place = memory.post or memory.place
        facts = {name for name, true in {
            "threatKnown": threats,
            "threatAtMe": any(threat["distance"] < 5 for threat in enemiesToFight),
            "threatNearPost": guarding and enemiesToFight,
            "guarding": guarding,
            "orderedToMine": memory.mining,
            "nothingToFight": not enemiesToFight,
            "usablePickaxe": bestTier >= 0,
            "noUsablePickaxe": bestTier < 0,
            "seesOre": any(bestTier >= oreInfo(ore["type"])[1] for ore in ores),
            "noOre": not any(bestTier >= oreInfo(ore["type"])[1] for ore in ores),
            "playerInRange": not memory.following or player and player["distance"] <= LEASH,
            "playerKnown": player,
            "playerFar": player and player["distance"] > (3 if memory.goal == "follow" else 6),
            "following": memory.following,
            "errand": memory.errand,
            "wantedItem": wanted,
            "unwornGear": gear,
            "awayFromPlace": place and dist(npc["pos"], place) > 3,
        }.items() if true}
        return {
            "facts": facts, "threats": threats, "enemiesToFight": enemiesToFight, "ores": ores, "heldTier": heldTier,
            "bagPickaxes": bagPickaxes, "groundPickaxes": groundPickaxes, "wanted": wanted, "gear": gear,
            "place": place, "betterWeapon": betterWeapon, "weapon": weaponStats(held, npc["headroom"] >= LEAP_HEIGHT),
        }

    def betterWeapon(self, npc):
        """The weapon in the bag that kills faster than what is in the hand, if any."""
        weapons = [entry for entry in npc["inventory"] if isWeapon(entry["item"])]
        best = min(weapons, key=lambda entry: killTime(weaponStats(entry["item"])), default=None)
        return best if best and self.isBetter(best["item"], npc["hand"]) else None

    def isBetter(self, weapon, held):
        return killTime(weaponStats(weapon)) < killTime(weaponStats(held))

    def unwornGear(self, npc, weapon):
        """Slots in the bag holding something worth putting on now."""
        worn = set(npc["armor"])
        gear = []
        for entry in npc["inventory"]:
            slot = armorSlot(entry["item"])
            if slot and slot not in worn:
                gear.append(entry)
                worn.add(slot)
        if weapon:
            gear.append(weapon)
        return gear

    def wants(self, item, memory, npc):
        kind = kindOf(item)
        if memory.mining and kind == "loot":  # pickaxes are the planner's business
            return True
        if memory.guarding:
            if kind == "windCharge":
                return True
            if isWeapon(item):
                owned = [npc["hand"], *(entry["item"] for entry in npc["inventory"])]
                return all(self.isBetter(item, weapon) for weapon in owned)
            return kind == "armor" and armorSlot(item) not in npc["armor"]
        return False

    # --- Goals to actions ---

    def stepsFor(self, goal, memory, npc, view):
        """The planned steps for a goal, or None if it turns out to be impossible."""
        player = npc["player"]
        if goal == "flee":
            nearest = min(view["threats"], key=lambda threat: threat["distance"])
            return [{"type": "moveAway", "pos": nearest["pos"], "what": nearest["type"]}]
        if goal == "fight":
            target = min(view["enemiesToFight"], key=lambda threat: threat["distance"])
            attack = {"type": "attack", "entity": target["entity"], "what": target["type"],
                      "smash": npc["hand"] == "mace" and npc["headroom"] >= LEAP_HEIGHT}
            charge = next((entry for entry in npc["inventory"] if kindOf(entry["item"]) == "windCharge"), None)
            # Wind charges are limited: save them for an enemy a plain smash can't kill, or for a group
            worthIt = target["health"] > SMASH_DAMAGE or len(view["threats"]) > 1
            if attack["smash"] and charge and worthIt and npc["headroom"] >= WIND_LEAP_HEIGHT:
                attack["windSlot"] = charge["slot"]
            if view["betterWeapon"]:
                return [{"type": "equip", "slot": view["betterWeapon"]["slot"], "what": view["betterWeapon"]["item"]}, attack]
            return [attack]
        if goal == "mine":
            steps, _ = planMining(npc["pos"], view["heldTier"], view["bagPickaxes"], view["groundPickaxes"], view["ores"])
            return steps
        if goal == "collect":
            if view["gear"]:
                return [{"type": "equip", "slot": view["gear"][0]["slot"], "what": view["gear"][0]["item"]}]
            item = min(view["wanted"], key=lambda entry: entry["distance"])
            return [{"type": "pickUp", "entity": item["entity"], "what": item["item"]}]
        if goal == "deliver":
            if memory.errand == "tool":
                slots = [HAND] if npc["hand"] else []
            else:
                slots = [entry["slot"] for entry in npc["inventory"] if kindOf(entry["item"]) in ("loot", "other")]
            drop = {"type": "drop", "slots": slots, "what": memory.errand if slots else "nothing"}
            if player["distance"] > 3:
                return [{"type": "moveTo", "pos": player["pos"], "speed": 1.3, "what": "player"}, drop]
            return [drop]
        if goal == "follow":
            return [{"type": "moveTo", "pos": player["pos"], "speed": 1.2, "what": "player"}]
        if goal == "return":
            return [{"type": "moveTo", "pos": view["place"], "speed": 1.0, "what": "post"}]
        free = not memory.mining and not memory.guarding and not view["place"] and not memory.following and not npc["menuOpen"]
        return [{"type": "wander" if free else "wait"}]

    def issue(self, memory, step, now):
        """Give the action a new id only when it really changes, so the body can keep going."""
        target = step.get("entity", step.get("slot"))
        if step["type"] == "mineBlock":
            target = tuple(step["pos"])
        elif step["type"] == "moveTo":
            target = step["what"]
        key = (step["type"], target)
        if key != memory.actionKey:
            memory.actionId += 1
            memory.actionKey = key
            memory.actionStart = now
        memory.actionWhat = step.get("what") or ""
        return {**step, "id": memory.actionId}

    def duties(self, memory):
        """All its orders, when it has more than one."""
        orders = [name for name, true in (("mine", memory.mining), ("guard", memory.guarding), ("follow", memory.following)) if true]
        return f"[{' + '.join(orders)}] " if len(orders) > 1 else ""

    def explain(self, goal, steps, danger, win, npc, scores, threats):
        step = steps[0]
        doing = " ".join(filter(None, ("wind smash" if "windSlot" in step else "smash" if step.get("smash") else step["type"], step.get("what"))))
        plan = f" (step 1 of {len(steps)})" if len(steps) > 1 else ""
        others = sorted((name for name in scores if name != goal), key=scores.get, reverse=True)[:1 if threats else 2]
        rest = "".join(f", {name} {scores[name]:.2f}" for name in others)
        odds = learned = ""
        if threats:
            nearest = min(threats, key=lambda threat: threat["distance"])
            odds = f"win {win:.2f}, "
            learned = f" | {nearest['type'].replace('_', ' ')} hits {nearest['dps']:.1f}/s"
            learned += f" (guessed {GUESS_DPS})" if abs(nearest["dps"] - GUESS_DPS) >= 0.3 else ""
        return (f"{goal.upper()} {scores[goal]:.2f}: {doing}{plan} | danger {danger:.2f}, {odds}"
                f"health {npc['health']:.0f}/{npc['maxHealth']:.0f}{rest}{learned}")
