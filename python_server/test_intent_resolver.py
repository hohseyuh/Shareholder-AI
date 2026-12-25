import unittest

from intent_resolver import IntentResolver


class IntentResolverTest(unittest.TestCase):
    def setUp(self):
        self.resolver = IntentResolver()

    def assertCommand(self, command, *phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.resolver.resolve(phrase), command)

    def testKeywordInsideAnotherWordIsNotACommand(self):
        for phrase in ("tell me more", "i was here before", "the store is closed",
                       "i am determined", "digital", "a waiter", "raindrops"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(self.resolver.resolve(phrase))

    def testMiner(self):
        self.assertCommand("job miner", "Mine that!", "become a miner", "go mining", "start digging",
                           "find some ore.", "get those ores", "look for diamonds")

    def testGuard(self):
        self.assertCommand("job guard", "guard this place", "start guarding", "protect me",
                           "keep fighting", "attack!", "watch the door")

    def testOtherCommands(self):
        self.assertCommand("job none", "stop working", "relax")
        self.assertCommand("drop miner", "stop mining", "don't mine that")
        self.assertCommand("drop guard", "stop guarding", "stop fighting")
        self.assertCommand("follow", "follow me", "keep following me", "come here", "come with me")
        self.assertCommand("stay", "stay", "stop", "stop following me", "wait here", "keep waiting")
        self.assertCommand("give loot", "drop your items", "give me the loot", "open your inventory")
        self.assertCommand("unequip", "unequip", "give tool", "give pickaxe", "give me your sword")
        self.assertCommand("promote", "promote")
        self.assertCommand("demote", "demote")

    def testSeveralCommandsInOneSentence(self):
        for phrase, commands in {
            "mine and guard this place": ["job miner", "job guard"],
            "mine while guarding": ["job miner", "job guard"],
            "stop mining and guard here": ["drop miner", "job guard"],
            "stop mining and guarding": ["drop miner", "drop guard"],
            "don't mine or guard": ["drop miner", "drop guard"],
            "stop mining, then follow me": ["drop miner", "follow"],
            "follow me and guard": ["job guard", "follow"],
            "guard and stay here": ["stay", "job guard"],
            "Dig. Dig! Mine!": ["job miner"],
            "tell me more and more": [],
            "": [],
        }.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(self.resolver.resolveAll(phrase), commands)

    def testEmpty(self):
        self.assertIsNone(self.resolver.resolve(""))
        self.assertIsNone(self.resolver.resolve(None))


if __name__ == "__main__":
    unittest.main()
