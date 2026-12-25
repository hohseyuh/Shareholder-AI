import unittest
from random import Random
from tempfile import TemporaryDirectory

from banter import COMEBACKS, SCRIPTS
from brain import Brain
from character import GESTURE_TICKS, SITUATIONS, START_STATS, WALKS
from danger import LIKELIHOODS, dangerProbability, observe
from experience import Experience
from personalities import COMMON_LINES, PERSONALITIES
from planner import planMining
from rules import forwardChain
from utility import rankGoals


def entity(entityId, kind, pos, health=20, visible=True):
    return {"entity": entityId, "type": kind, "pos": pos, "distance": sum(c * c for c in pos) ** 0.5,
            "health": health, "visible": visible, "dps": 2.5, "deadliness": 0}


def item(entityId, name, pos):
    return {"entity": entityId, "item": name, "count": 1, "pos": pos, "distance": sum(c * c for c in pos) ** 0.5}


class World:
    """A fake body standing at the origin."""

    def __init__(self, **senses):
        self.brain = Brain(seed=1)
        self.tick = 0
        self.npc = {"id": "a", "name": "Test", "menuOpen": False, "mobs": [],
                    "weather": "clear", "underground": False, "playerSneaking": False, "hitByPlayer": False,
                    "resync": True, "health": 20, "maxHealth": 20, "pos": [0, 0, 0], "recentlyHurt": False, "hurtBy": None,
                    "job": "NONE", "guarding": False, "following": False, "guardPost": None, "rank": "JOURNEYMAN", "hand": None, "headroom": 12,
                    "inventory": [], "armor": [], "enemies": [], "ores": [], "items": [], "heard": [],
                    "player": {"pos": [2, 0, 0], "distance": 2}, "action": {"id": 0, "status": "done"}} | senses

    def step(self, *heard, status="running", ticks=5, **senses):
        self.tick += ticks
        self.npc |= senses
        self.npc["heard"] = list(heard)
        if self.npc["resync"]:
            self.npc["guarding"] = self.npc["guarding"] or self.npc["job"] == "GUARD"
        reply = self.brain.think({"tick": self.tick, "night": False, "deaths": [], "npcs": [self.npc]})["a"]
        self.npc["resync"] = False
        self.npc["action"] = {"id": reply["action"]["id"], "status": status}
        return reply


class DangerTest(unittest.TestCase):
    def testLikelihoodsAreDistributions(self):
        for name, values in LIKELIHOODS.items():
            for column in (0, 1):
                self.assertAlmostEqual(sum(pair[column] for pair in values.values()), 1, msg=name)

    def testMoreEvidenceMeansMoreDanger(self):
        zombie = entity(1, "zombie", [3, 0, 0])
        calm = dangerProbability(observe(20, 20, [], False, False))
        near = dangerProbability(observe(20, 20, [zombie], False, False))
        hurt = dangerProbability(observe(5, 20, [zombie], True, False))
        self.assertLess(calm, 0.01)
        self.assertLess(calm, near)
        self.assertLess(near, hurt)
        self.assertGreater(hurt, 0.9)


    def testDangerRisesSmoothlyAsAMobApproaches(self):
        def dangerAt(distance, health=20):
            return dangerProbability(observe(health, 20, [entity(1, "zombie", [distance, 0, 0])], False, False))
        for values in ([dangerAt(14 - i / 10) for i in range(130)], [dangerAt(3, 20 - i / 10) for i in range(190)]):
            jumps = [after - before for before, after in zip(values, values[1:])]
            self.assertGreaterEqual(min(jumps), -1e-9)
            self.assertLess(max(jumps), 0.05)
            self.assertGreater(values[-1], 2 * values[0])

    def testDegreesSumToOne(self):
        for distance in range(1, 16):
            for health in range(1, 21):
                threats = [entity(1, "creeper", [distance, 0, 0]) | {"dps": 5}]
                for name, degrees in observe(health, 20, threats, True, True).items():
                    self.assertAlmostEqual(sum(degrees.values()), 1, msg=name)
                    self.assertGreaterEqual(min(degrees.values()), 0)


class ExperienceTest(unittest.TestCase):
    def fight(self, world, kind="creeper", healthLost=0, seconds=3, end="survives"):
        """One mob next to the NPC for some seconds."""
        for i in range(seconds * 4):
            hurt = healthLost and i == seconds * 4 - 1
            world.step(enemies=[entity(9, kind, [2, 0, 0])], health=world.npc["health"] - (healthLost if hurt else 0),
                       recentlyHurt=bool(hurt), hurtBy=kind if hurt else None)
        if end == "dies":
            world.brain.think({"tick": world.tick, "night": False, "npcs": [],
                               "deaths": [{"id": "a", "name": world.npc["name"], "by": kind}]})
            world.npc |= {"health": 20, "resync": True}
        return [world.step(ticks=20, enemies=[], recentlyHurt=False, hurtBy=None) for _ in range(5)]

    def testStartsNaiveAndLearnsFromAHardHit(self):
        world = World(name="Tural")
        experience = world.brain.experience
        self.assertEqual(experience.rate("Tural", "creeper"), experience.rate("Tural", "zombie"))
        replies = self.fight(world, healthLost=15)
        self.assertGreater(experience.rate("Tural", "creeper"), experience.rate("Tural", "zombie"))
        self.assertIn("reeper", " ".join(line for reply in replies for line in reply["say"]))

    def testHarmlessFightsMakeItBraver(self):
        world = World(name="Omar")
        self.fight(world, "zombie", seconds=10)
        self.assertLess(world.brain.experience.rate("Omar", "zombie"), 1.0)
        self.assertLess(world.brain.experience.rate("Omar", "husk"), 1.0)  # the same kind

    def testFallsAreNotBlamedOnMobs(self):
        world = World(name="Omar")
        world.step(enemies=[entity(9, "zombie", [2, 0, 0])])
        world.step(health=5, recentlyHurt=True)
        self.assertEqual(world.brain.experience.look("Omar", "zombie")["lost"], 0)

    def testDyingChangesTheNextDecision(self):
        world = World(name="Tural")
        creeper = entity(5, "creeper", [3, 0, 0])
        self.assertEqual(world.step(enemies=[creeper])["action"]["type"], "attack")
        self.fight(world, seconds=2, end="dies")
        self.assertEqual(world.brain.experience.look("Tural", "creeper")["deaths"], 1)
        self.assertEqual(world.step(enemies=[creeper])["action"]["type"], "moveAway")
        # Everyone learns for themselves
        world.npc["resync"] = True
        self.assertEqual(world.step(name="Omar", enemies=[creeper])["action"]["type"], "attack")

    def testDyingWhileWeakIsStillALesson(self):
        world = World(name="Tural", health=6)
        self.fight(world, seconds=2, end="dies")
        self.assertEqual(world.step(enemies=[entity(5, "creeper", [4, 0, 0])])["action"]["type"], "moveAway")

    def testSaysWhyItRunsFromAnOldEnemy(self):
        world = World(name="Tural")
        self.fight(world, seconds=2, end="dies")
        creeper = entity(5, "creeper", [3, 0, 0]) | {"friendly": False}
        said = " ".join(world.step(enemies=[creeper], mobs=[creeper])["say"])
        self.assertTrue("kept the data" in said or "promised" in said, said)

    def testComesBackAsTheSameCharacter(self):
        world = World(name="Omar")
        world.step("mine")
        self.fight(world, seconds=1)
        world.brain.think({"tick": world.tick, "night": False, "npcs": [], "deaths": [{"id": "a", "name": "Omar", "by": None}]})
        world.npc |= {"id": "b", "resync": True, "job": "NONE"}
        reply = world.brain.think({"tick": world.tick + 100, "night": False, "deaths": [], "npcs": [world.npc]})["b"]
        self.assertIn(reply["say"][0], PERSONALITIES["omar"].lines["respawned"])
        self.assertEqual(reply["orders"]["job"], "NONE")
        self.assertEqual(world.brain.memories["b"].mood.stats["orders"], 1)

    def testCountsAKillTheBodyDidNotReport(self):
        for kind, hurtBy, wins in (("zombie", None, 1), ("creeper", "creeper", 0)):
            world = World(name="Omar", hand="iron_sword")
            world.step(enemies=[entity(9, kind, [2, 0, 0])])
            world.step(enemies=[], hurtBy=hurtBy)
            world.step(status="done")
            self.assertEqual(world.brain.experience.look("Omar", kind)["wins"], wins, kind)

    def testRemembersAfterARestart(self):
        with TemporaryDirectory() as folder:
            path = f"{folder}/experience.json"
            world = World(name="Omar")
            world.brain = Brain(1, path)
            self.fight(world, healthLost=12)
            self.assertEqual(Experience(path).records, world.brain.experience.records)
            with open(path, "w") as file:
                file.write("{broken")
            self.assertEqual(Experience(path).records, {})


class ChoiceTest(unittest.TestCase):
    def picks(self, scores, current=None):
        random = Random(1)
        return [rankGoals(scores, current, random)[0] for _ in range(500)]

    def testNearTiesVaryButClearWinnersDoNot(self):
        near = self.picks({"collect": 0.82, "mine": 0.80, "idle": 0.2})
        self.assertEqual(set(near), {"collect", "mine"})
        self.assertGreater(near.count("collect"), near.count("mine"))
        self.assertEqual(set(self.picks({"collect": 0.82, "mine": 0.70})), {"collect"})

    def testNeverGamblesWhenItShouldFlee(self):
        self.assertEqual(set(self.picks({"flee": 0.60, "fight": 0.59})), {"flee"})


class RulesTest(unittest.TestCase):
    def testChainsThroughIntermediateFacts(self):
        known = forwardChain({"orderedToMine", "usablePickaxe", "seesOre", "playerInRange", "nothingToFight"})
        self.assertIn("canMine", known)
        self.assertNotIn("canMine", forwardChain({"orderedToMine", "seesOre", "playerInRange", "nothingToFight"}))


class PlannerTest(unittest.TestCase):
    coal = {"pos": [3, 0, 0], "type": "coal_ore"}
    diamond = {"pos": [6, 0, 0], "type": "deepslate_diamond_ore"}
    ironPickaxe = {"id": 7, "pos": [0, 0, 4], "tier": 2, "item": "iron_pickaxe"}

    def types(self, *args):
        steps, _ = planMining(*args)
        return steps and [step["type"] for step in steps]

    def testDetoursForAToolWhenTheOreIsWorthIt(self):
        self.assertEqual(self.types([0, 0, 0], 0, {}, [self.ironPickaxe], [self.coal, self.diamond]),
                         ["pickUp", "equip", "mineBlock"])

    def testDoesNotDetourForCoal(self):
        self.assertEqual(self.types([0, 0, 0], 0, {}, [self.ironPickaxe], [self.coal]), ["mineBlock"])

    def testNoPlanWithoutATool(self):
        self.assertIsNone(self.types([0, 0, 0], -1, {}, [], [self.coal]))


class BrainTest(unittest.TestCase):
    ore = {"pos": [4, 0, 0], "type": "iron_ore"}

    def testMinesOnOrderOnly(self):
        world = World(hand="stone_pickaxe", ores=[self.ore])
        self.assertEqual(world.step()["action"]["type"], "wander")
        self.assertEqual(world.step("mine that")["action"]["type"], "mineBlock")

    def testExplainsWhyItCannotMine(self):
        world = World(ores=[self.ore])
        self.assertIn("I can't mine: I have no pickaxe I'm allowed to use.", world.step("mine")["say"])
        self.assertEqual(world.step()["say"], [])

    def testFleesThenResumesTheOrder(self):
        world = World(hand="stone_pickaxe", ores=[self.ore])
        world.step("mine")
        zombie = entity(9, "zombie", [2, 0, 0])
        reply = world.step(enemies=[zombie], health=5, recentlyHurt=True)
        self.assertEqual(reply["action"]["type"], "moveAway")
        self.assertIn("FLEE", reply["reason"])
        # Out of sight is not out of mind
        self.assertEqual(world.step(enemies=[zombie | {"visible": False}])["action"]["type"], "moveAway")
        self.assertEqual(world.step(enemies=[], recentlyHurt=False)["action"]["type"], "mineBlock")

    def testKeepsFleeingFromEnemiesJustOutOfRange(self):
        world = World()
        world.step("guard here")
        husks = [entity(i, "husk", [15, 0, i]) for i in range(3)]
        self.assertEqual(world.step(enemies=husks, health=6)["action"]["type"], "moveAway")
        reply = world.step(enemies=[], pos=[-3, 0, 0])
        self.assertEqual(reply["action"]["type"], "moveAway")
        self.assertEqual(world.step(ticks=120)["action"]["type"], "wait")

    def testGuardFightsWhatItCanBeat(self):
        world = World(hand="iron_sword")
        world.step("guard here")
        self.assertEqual(world.step(enemies=[entity(9, "zombie", [6, 0, 0])])["action"]["type"], "attack")

    def testArmedGuardFightsWhileHealthy(self):
        world = World(hand="iron_sword")
        world.step("guard here")
        reply = world.step(enemies=[entity(9, "zombie", [2, 0, 0])], health=17, recentlyHurt=True)
        self.assertEqual(reply["action"]["type"], "attack")

    def testGuardPrefersTheMaceToAnIronSword(self):
        world = World(hand="iron_sword", items=[item(5, "mace", [3, 0, 0])])
        self.assertEqual(world.step("guard here")["action"]["what"], "mace")
        reply = world.step(items=[], inventory=[{"slot": 0, "item": "mace"}])
        self.assertEqual((reply["action"]["type"], reply["action"]["what"]), ("equip", "mace"))
        swapped = world.step(hand="mace", inventory=[{"slot": 0, "item": "iron_sword"}])
        self.assertEqual(swapped["action"]["type"], "wait")

    def testSmashesOnlyWithAMaceAndRoomToLeap(self):
        husk = entity(9, "husk", [6, 0, 0])
        for hand, room, smash in (("mace", 4, True), ("mace", 3, False), ("iron_sword", 12, False)):
            with self.subTest(hand=hand, room=room):
                world = World(hand=hand, headroom=room)
                world.step("guard here")
                self.assertEqual(world.step(enemies=[husk])["action"]["smash"], smash)

    def testSavesWindChargesForHardFights(self):
        zombie = entity(9, "zombie", [6, 0, 0])
        strong = entity(8, "vindicator", [6, 0, 0], health=24)
        cases = (([zombie], 12, False), ([zombie, entity(7, "zombie", [7, 0, 0])], 12, True), ([strong], 12, True),
                 ([strong], 6, False))
        for enemies, room, used in cases:
            with self.subTest(enemies=len(enemies), room=room):
                world = World(hand="mace", headroom=room, inventory=[{"slot": 3, "item": "wind_charge"}])
                world.step("guard here")
                self.assertEqual("windSlot" in world.step(enemies=enemies)["action"], used)

    def testMinerDrawsAWeaponToDefendItself(self):
        world = World(job="MINER", hand="iron_pickaxe", inventory=[{"slot": 0, "item": "mace"}])
        reply = world.step(enemies=[entity(9, "zombie", [3, 0, 0])], recentlyHurt=True, health=18)
        self.assertEqual((reply["action"]["type"], reply["action"]["what"]), ("equip", "mace"))

    def testGivesUpOnUnreachableOre(self):
        other = {"pos": [6, 0, 0], "type": "coal_ore"}
        world = World(hand="stone_pickaxe", ores=[self.ore, other])
        self.assertEqual(world.step("mine", status="failed")["action"]["pos"], [4, 0, 0])
        self.assertEqual(world.step()["action"]["pos"], [6, 0, 0])

    def testKeepsActionIdWhileFollowing(self):
        world = World()
        first = world.step("follow me", player={"pos": [9, 0, 0], "distance": 9})["action"]
        second = world.step(player={"pos": [12, 0, 0], "distance": 12})["action"]
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(second["pos"], [12, 0, 0])

    def testDeliversLootOnceAndLeavesItThere(self):
        loot = [{"slot": 0, "item": "raw_iron", "count": 3}, {"slot": 1, "item": "iron_pickaxe", "count": 1}]
        world = World(job="MINER", hand="stone_pickaxe", inventory=loot)
        action = world.step("give me your loot", status="done")["action"]
        self.assertEqual((action["type"], action["slots"]), ("drop", [0]))
        reply = world.step(inventory=loot[1:], items=[item(5, "raw_iron", [1, 0, 0])])
        self.assertEqual(reply["action"]["type"], "wait")

    def testStayReturnsToItsPlace(self):
        world = World()
        self.assertEqual(world.step("stay")["action"]["type"], "wait")
        action = world.step(pos=[8, 0, 0])["action"]
        self.assertEqual((action["type"], action["pos"]), ("moveTo", [0, 0, 0]))

    def testVoiceOnlyReachesNearbyNpcs(self):
        world = World(player={"pos": [40, 0, 0], "distance": 40})
        self.assertEqual(world.brain.hearVoice("guard this"), ["job guard"])
        self.assertEqual(world.step()["orders"]["job"], "NONE")

    def testTakesOrdersBackFromTheBodyAfterAnOutage(self):
        world = World()
        world.step("follow me")
        reply = world.step(resync=True, job="GUARD", guardPost=[1, 0, 0])
        self.assertEqual(reply["orders"], {"job": "GUARD", "guarding": True, "following": False, "guardPost": [1, 0, 0]})


class SeveralGoalsTest(unittest.TestCase):
    ore = {"pos": [4, 0, 0], "type": "iron_ore"}
    sword = {"slot": 1, "item": "iron_sword"}

    def testMinesGuardsAndMinesAgain(self):
        world = World(hand="stone_pickaxe", inventory=[self.sword], ores=[self.ore])
        reply = world.step("mine and guard this place")
        self.assertEqual(reply["action"]["type"], "mineBlock")  # and the pickaxe stays out while it is quiet
        self.assertEqual(reply["orders"], {"job": "MINER", "guarding": True, "following": False, "guardPost": [0, 0, 0]})
        self.assertIn("[mine + guard]", reply["reason"])

        zombie = entity(9, "zombie", [10, 0, 0])
        reply = world.step(enemies=[zombie])
        self.assertEqual((reply["action"]["type"], reply["action"]["what"]), ("equip", "iron_sword"))
        armed = {"hand": "iron_sword", "inventory": [{"slot": 0, "item": "stone_pickaxe"}]}
        self.assertEqual(world.step(**armed)["action"]["type"], "attack")
        # One down, one still there: no mining yet
        self.assertEqual(world.step(enemies=[entity(8, "zombie", [6, 0, 0])])["action"]["type"], "attack")

        reply = world.step(enemies=[])
        self.assertEqual((reply["action"]["type"], reply["action"]["slot"]), ("equip", 0))
        reply = world.step(hand="stone_pickaxe", inventory=[self.sword])
        self.assertEqual(reply["action"]["type"], "mineBlock")

    def testOrdersAddUpAndAreDroppedOneByOne(self):
        world = World(hand="stone_pickaxe", ores=[self.ore])
        world.step("guard here")
        world.step("mine")
        self.assertTrue(world.step()["orders"]["guarding"])
        self.assertEqual(world.step("stop mining")["orders"]["job"], "GUARD")
        world.step("mine")
        self.assertEqual(world.step("stop guarding")["orders"],
                         {"job": "MINER", "guarding": False, "following": False, "guardPost": None})
        self.assertEqual(world.step("guard", "relax")["orders"]["job"], "NONE")

    def testAPlainMinerIgnoresFarEnemiesButNotCloseOnes(self):
        world = World(hand="stone_pickaxe", inventory=[self.sword], ores=[self.ore])
        world.step("mine")
        self.assertEqual(world.step(enemies=[entity(9, "zombie", [10, 0, 0])])["action"]["type"], "mineBlock")
        self.assertEqual(world.step(enemies=[entity(9, "zombie", [3, 0, 0])])["action"]["what"], "iron_sword")

    def testStaysNearItsPostWhileMining(self):
        world = World(hand="stone_pickaxe", ores=[self.ore | {"pos": [18, 0, 0]}])
        self.assertNotEqual(world.step("mine and guard")["action"]["type"], "mineBlock")

    def testKeepsBothJobsAfterAnOutage(self):
        world = World(hand="stone_pickaxe", ores=[self.ore], job="MINER", guarding=True, guardPost=[1, 0, 0])
        self.assertEqual(world.step()["orders"], {"job": "MINER", "guarding": True, "following": False, "guardPost": [1, 0, 0]})

    def testCollectsOnlyABetterSwordThanItOwns(self):
        world = World(hand="stone_pickaxe", inventory=[self.sword], items=[item(5, "stone_sword", [2, 0, 0])])
        world.step("mine and guard")
        self.assertNotEqual(world.step()["action"]["type"], "pickUp")
        self.assertEqual(world.step(items=[item(6, "netherite_sword", [2, 0, 0])])["action"]["type"], "pickUp")


CONDITIONS = ("enemies", "lowHealth", "noPickaxe", "noWeapon", "night", "rain")


class PersonalityTest(unittest.TestCase):
    def testEveryPersonalityIsValid(self):
        for name, personality in PERSONALITIES.items():
            for goal, habits in personality.habits.items():
                self.assertTrue(set(habits) <= set(GESTURE_TICKS) | set(WALKS), (name, goal))
                self.assertTrue(goal == "idle" or not set(habits) & set(WALKS), (name, goal))
            self.assertTrue(set(personality.reacts.values()) <= set(GESTURE_TICKS), name)
            known = {*SITUATIONS, *COMMON_LINES, "idle", "working"}
            used = {*personality.lines, *personality.reacts}
            self.assertEqual({one for one in used - known if not one.startswith("meets ")}, set(), name)
            for options in personality.lines.values():
                for option in options:
                    line, gesture = option if isinstance(option, tuple) else (option, "hop")
                    line.format(what="x", **START_STATS)
                    self.assertIn(gesture, GESTURE_TICKS)
            for order, reasons in personality.excuses.items():
                [reason.format(**START_STATS) for reason in reasons]
                self.assertIn(order.partition("/")[2] or "night", CONDITIONS)

    def testSameSituationDifferentChoice(self):
        chosen = {}
        for name in ("Tural", "Omar"):
            world = World(name=name, hand="iron_sword", job="GUARD", guardPost=[0, 0, 0])
            world.step()
            husks = [entity(i, "husk", [3, 0, i]) for i in range(2)]
            chosen[name] = world.step(enemies=husks, health=15, recentlyHurt=True)["action"]["type"]
        self.assertEqual(chosen, {"Omar": "attack", "Tural": "moveAway"})

    def testRenamingChangesThePersonality(self):
        world = World(name="Tural")
        world.step()
        self.assertEqual(world.step(name="Omar")["say"], ["Omar has entered the chat."])
        self.assertIn(world.step("follow me")["say"][0], PERSONALITIES["omar"].lines["follow"])

    def testReactsOnceToACreeper(self):
        world = World(name="Tural")
        world.step()
        creeper = entity(9, "creeper", [12, 0, 0])
        reply = world.step(enemies=[creeper], mobs=[creeper | {"friendly": False}])
        self.assertIn(reply["say"][0], PERSONALITIES["tural"].lines["meets creeper"])
        self.assertEqual(reply["emote"]["kind"], "shakeHead")
        self.assertEqual(world.step()["say"], [])

    def testActsOddlyWhenIdleButNotInDanger(self):
        world = World(name="Omar")
        replies = [world.step() for _ in range(400)]  # 100 seconds
        kinds = {reply["emote"]["kind"] for reply in replies if "emote" in reply}
        self.assertEqual(kinds, {"shiftSpam", "lookUp"})
        self.assertTrue(any(reply["action"].get("what") == "circles" for reply in replies))
        self.assertGreater(sum(bool(reply["say"]) for reply in replies), 2)
        world.npc["enemies"] = [entity(9, "husk", [14, 0, 0])]
        world.step()
        self.assertFalse(any("emote" in world.step() for _ in range(80)))

    def testOmarOnlyPerformsWhenIdle(self):
        world = World(name="Omar", hand="stone_pickaxe", ores=[{"pos": [4, 0, 0], "type": "iron_ore"}])
        world.step("mine")
        working = [world.step(playerSneaking=i % 200 > 100) for i in range(800)]
        working = [reply for reply in working if reply["reason"].startswith("MINE")]
        self.assertGreater(len(working), 100)
        self.assertFalse(any("emote" in reply for reply in working))
        self.assertTrue(any(reply["say"] for reply in working))

    def testHearsTheBlocksOnlyWhileLookingUp(self):
        world = World(name="Omar")
        replies = [world.step() for _ in range(4000)]
        heard = [reply["emote"]["kind"] for reply in replies if "I can hear the blocks." in reply["say"]]
        self.assertGreater(len(heard), 0)
        self.assertEqual(set(heard), {"lookUp"})

    def testTuralRefusesFortyPercentOfOrders(self):
        refused = 0
        for seed in range(2000):
            world = World(name="Tural")
            world.brain = Brain(seed)
            refused += world.step("mine")["orders"]["job"] == "NONE"
        self.assertAlmostEqual(refused / 2000, 0.40, delta=0.04)

    def testTuralArguesFromTheSituation(self):
        excuses = PERSONALITIES["tural"].excuses
        said = set()
        for seed in range(40):
            world = World(name="Tural")
            world.brain = Brain(seed)
            reply = world.step("mine")
            if reply["orders"]["job"] == "NONE":
                said.update(reply["say"])
        self.assertEqual(said, set(excuses["job miner/noPickaxe"]))

    def testNoDeliveryLineForAnEmptyBag(self):
        world = World(name="Omar")
        self.assertEqual(world.step("give me your loot", status="done")["action"]["slots"], [])
        self.assertEqual(world.step()["say"], [])

    def testQuotesRealNumbers(self):
        world = World(name="Tural")
        for order in ["mine", "stay"] * 10:
            world.step(order)
        world.step(recentlyHurt=True, health=14)
        stats = world.brain.memories["a"].mood.stats
        self.assertEqual((stats["orders"], stats["hits"], stats["health"]), (20, 1, 14))
        self.assertEqual(stats["refusedShare"], round(100 * stats["refused"] / 20))
        said = {line for _ in range(6000) for line in world.step(recentlyHurt=False)["say"]}
        self.assertIn("Season stats. Kills: 0. Hits taken: 1. The eye test lies. The data doesn't.", said)

    def testHasAnOpinionOnAnimals(self):
        world = World(name="Omar")
        world.step()
        cow = entity(4, "cow", [5, 0, 0]) | {"friendly": True}
        self.assertIn(world.step(mobs=[cow])["say"][0], PERSONALITIES["omar"].lines["meets cow"])
        fox = entity(5, "fox", [5, 0, 0]) | {"friendly": True}
        self.assertEqual(world.step(ticks=100, mobs=[cow, fox])["say"], ["Fox is lowkey the best player here."])

    def testUnknownNameHasNoQuirks(self):
        world = World(name="Steve")
        self.assertFalse(any("emote" in reply or reply["say"] for reply in (world.step() for _ in range(400))))

    def testStandsStillWhileItsInventoryIsOpen(self):
        world = World(hand="stone_pickaxe", ores=[{"pos": [4, 0, 0], "type": "iron_ore"}])
        world.step("mine")
        self.assertEqual(world.step(menuOpen=True)["action"]["type"], "wait")
        self.assertEqual(world.step(menuOpen=False)["action"]["type"], "mineBlock")


class ConversationTest(unittest.TestCase):
    def setUp(self):
        self.brain = Brain(seed=3)
        self.tick = 0
        self.omar = World(name="Omar").npc | {"id": "o"}
        self.tural = World(name="Tural").npc | {"id": "t", "pos": [4, 0, 0]}

    def step(self, ticks=5, heard=(), **turalSenses):
        self.tick += ticks
        self.tural |= turalSenses
        npcs = [self.omar, self.tural | {"heard": list(heard)}]
        replies = self.brain.think({"tick": self.tick, "night": False, "deaths": [], "npcs": npcs})
        self.omar["resync"] = self.tural["resync"] = False
        return [(name, line) for key, name in (("o", "omar"), ("t", "tural")) for line in replies[key]["say"]]

    def testLinesAreValid(self):
        for comebacks in COMEBACKS.values():
            for topic, lines in comebacks.items():
                self.assertTrue(topic in SITUATIONS or topic in ("idle", "working", "refused", "flee", "meets animal"), topic)
                [line.format(**START_STATS) for line in lines]
        [line.format(**START_STATS) for script in SCRIPTS for _, line in script]

    def testTalksThroughAWholeScriptInOrder(self):
        said = [line for _ in range(1500) for line in self.step()]
        for script in SCRIPTS:
            if script[0] in said:
                start = said.index(script[0])
                self.assertEqual(said[start:start + len(script)], script)
                return
        self.fail("They never talked")

    def testOmarCommentsWhenTuralRefuses(self):
        self.step()
        for _ in range(60):
            said = self.step(ticks=600, heard=["mine"])
            if any(name == "tural" and line.startswith(("No.", "With what")) for name, line in said):
                break
        else:
            self.fail("Tural never refused")
        after = [line for _ in range(14) for line in self.step()]
        self.assertTrue(any(line in COMEBACKS["omar", "tural"]["refused"] for name, line in after if name == "omar"), after)

    def testSilentWhenFarApart(self):
        self.tural["pos"] = [40, 0, 0]
        banter = {line for script in SCRIPTS for _, line in script}
        self.assertFalse(any(line in banter for _ in range(1500) for _, line in self.step()))


if __name__ == "__main__":
    unittest.main()
