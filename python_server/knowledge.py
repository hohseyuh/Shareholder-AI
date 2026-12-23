"""What the brain knows about Minecraft: ores, tools, enemies, and the commands' vocabulary of items."""

# ore -> (value, pickaxe tier needed). Tiers: 0 wood/gold, 1 stone, 2 iron, 3 diamond, 4 netherite
ORES = {
    "ancient_debris": (100, 3), "diamond_ore": (80, 2), "emerald_ore": (70, 2), "gold_ore": (50, 2),
    "iron_ore": (40, 1), "redstone_ore": (30, 2), "lapis_ore": (30, 1), "coal_ore": (10, 0),
    "copper_ore": (10, 1), "nether_quartz_ore": (5, 0), "nether_gold_ore": (5, 0),
}
TIERS = {"wooden": 0, "golden": 0, "stone": 1, "iron": 2, "diamond": 3, "netherite": 4}
RANKS = {"NOVICE": 0, "APPRENTICE": 1, "JOURNEYMAN": 2, "EXPERT": 3, "MASTER": 4}
SWORD_DAMAGE = {0: 4, 1: 5, 2: 6, 3: 7, 4: 8}
ARMOR_SLOTS = {"helmet": "head", "chestplate": "chest", "leggings": "legs", "boots": "feet"}
LOOT_WORDS = ("raw_", "_ore", "diamond", "emerald", "ancient", "scrap", "ingot", "coal", "redstone",
              "lapis", "quartz", "nugget")

# Rough damage per second when the enemy reaches the NPC
ENEMY_DPS = {"creeper": 15.0, "enderman": 5.0, "vindicator": 9.0, "skeleton": 2.0, "spider": 2.0}
DEFAULT_DPS = 2.5


def oreInfo(name):
    return ORES.get(name.removeprefix("deepslate_"), (5, 0))


def tierOf(item):
    return TIERS.get(item.split("_")[0], 0)


def kindOf(item):
    if item.endswith("_pickaxe"):
        return "pickaxe"
    if item.endswith("_sword"):
        return "sword"
    if item.split("_")[-1] in ARMOR_SLOTS:
        return "armor"
    if any(word in item for word in LOOT_WORDS):
        return "loot"
    return "other"


def armorSlot(item):
    return ARMOR_SLOTS.get(item.split("_")[-1])
