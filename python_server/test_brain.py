import unittest

from brain import Brain
from character import GESTURE_TICKS, SITUATIONS, WALKS
from danger import LIKELIHOODS, dangerProbability, observe
from personalities import COMMON_LINES, PERSONALITIES
from planner import planMining
from rules import forwardChain


def entity(entityId, kind, pos, health=20, visible=True):
    return {"entity": entityId, "type": kind, "pos": pos, "distance": sum(c * c for c in pos) ** 0.5,
            "health": health, "visible": visible}


def item(entityId, name, pos):
    return {"entity": entityId, "item": name, "count": 1, "pos": pos, "distance": sum(c * c for c in pos) ** 0.5}


class World:
    """A fake body standing at the origin."""

    def __init__(self, **senses):
        self.brain = Brain(seed=1)
        self.tick = 0
        self.npc = {"id": "a", "name": "Test", "menuOpen": False, "resync": True, "health": 20, "maxHealth": 20, "pos": [0, 0, 0], "recentlyHurt": False,
                    "job": "NONE", "following": False, "guardPost": None, "rank": "JOURNEYMAN", "hand": None, "headroom": 12,
                    "inventory": [], "armor": [], "enemies": [], "ores": [], "items": [], "heard": [],
                    "player": {"pos": [2, 0, 0], "distance": 2}, "action": {"id": 0, "status": "done"}} | senses

    def step(self, *heard, status="running", ticks=5, **senses):
        self.tick += ticks
        self.npc |= senses
        self.npc["heard"] = list(heard)
        reply = self.brain.think({"tick": self.tick, "night": False, "npcs": [self.npc]})["a"]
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


class RulesTest(unittest.TestCase):
    def testChainsThroughIntermediateFacts(self):
        known = forwardChain({"orderedToMine", "usablePickaxe", "seesOre", "playerInRange"})
        self.assertIn("canMine", known)
        self.assertNotIn("canMine", forwardChain({"orderedToMine", "seesOre", "playerInRange"}))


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
        self.assertEqual(world.brain.hearVoice("guard this"), "job guard")
        self.assertEqual(world.step()["orders"]["job"], "NONE")

    def testTakesOrdersBackFromTheBodyAfterAnOutage(self):
        world = World()
        world.step("follow me")
        reply = world.step(resync=True, job="GUARD", guardPost=[1, 0, 0])
        self.assertEqual(reply["orders"], {"job": "GUARD", "following": False, "guardPost": [1, 0, 0]})


class PersonalityTest(unittest.TestCase):
    def testEveryPersonalityIsValid(self):
        for name, personality in PERSONALITIES.items():
            for goal, habits in personality.habits.items():
                self.assertTrue(set(habits) <= set(GESTURE_TICKS) | set(WALKS), (name, goal))
                self.assertTrue(goal == "idle" or not set(habits) & set(WALKS), (name, goal))
            self.assertTrue(set(personality.reacts.values()) <= set(GESTURE_TICKS), name)
            known = {*SITUATIONS, *COMMON_LINES, "idle", "working"}
            self.assertTrue(set(personality.lines) | set(personality.reacts) <= known, name)
            for options in personality.lines.values():
                for line in options:
                    line.format(what="x", danger=1)

    def testSameSituationDifferentChoice(self):
        chosen = {}
        for name in ("Tural", "Omar"):
            world = World(name=name, hand="iron_sword")
            world.step("guard here")
            husks = [entity(i, "husk", [3, 0, i]) for i in range(2)]
            chosen[name] = world.step(enemies=husks, health=13, recentlyHurt=True)["action"]["type"]
        self.assertEqual(chosen, {"Tural": "attack", "Omar": "moveAway"})

    def testRenamingChangesThePersonality(self):
        world = World(name="Omar")
        world.step()
        self.assertEqual(world.step(name="Tural")["say"], ["Tural. Correct. Finally."])
        self.assertEqual(world.step("follow me")["say"], ["Fine, but I walk like I'm leading."])

    def testReactsOnceToACreeper(self):
        world = World(name="Omar")
        world.step()
        creeper = entity(9, "creeper", [12, 0, 0])
        reply = world.step(enemies=[creeper])
        self.assertIn(reply["say"][0], PERSONALITIES["omar"].lines["seesCreeper"])
        self.assertEqual(reply["emote"]["kind"], "shakeHead")
        self.assertEqual(world.step()["say"], [])

    def testActsOddlyWhenIdleButNotInDanger(self):
        world = World(name="Tural")
        replies = [world.step() for _ in range(400)]  # 100 seconds
        kinds = {reply["emote"]["kind"] for reply in replies if "emote" in reply}
        self.assertGreater(len(kinds), 2)
        self.assertTrue(any(reply["action"].get("what") == "circles" for reply in replies))
        self.assertGreater(sum(bool(reply["say"]) for reply in replies), 2)
        world.npc["enemies"] = [entity(9, "husk", [14, 0, 0])]
        world.step()
        self.assertFalse(any("emote" in world.step() for _ in range(80)))

    def testUnknownNameHasNoQuirks(self):
        world = World(name="Steve")
        self.assertFalse(any("emote" in reply or reply["say"] for reply in (world.step() for _ in range(400))))

    def testStandsStillWhileItsInventoryIsOpen(self):
        world = World(hand="stone_pickaxe", ores=[{"pos": [4, 0, 0], "type": "iron_ore"}])
        world.step("mine")
        self.assertEqual(world.step(menuOpen=True)["action"]["type"], "wait")
        self.assertEqual(world.step(menuOpen=False)["action"]["type"], "mineBlock")


if __name__ == "__main__":
    unittest.main()
