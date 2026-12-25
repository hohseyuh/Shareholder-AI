"""What the brain knows about Minecraft: ores, tools, weapons and enemies."""

from math import ceil

# ore -> (value, pickaxe tier needed). Tiers: 0 wood/gold, 1 stone, 2 iron, 3 diamond, 4 netherite
ORES = {
    "ancient_debris": (100, 3), "diamond_ore": (80, 2), "emerald_ore": (70, 2), "gold_ore": (50, 2),
    "iron_ore": (40, 1), "redstone_ore": (30, 2), "lapis_ore": (30, 1), "coal_ore": (10, 0),
    "copper_ore": (10, 1), "nether_quartz_ore": (5, 0), "nether_gold_ore": (5, 0),
}
TIERS = {"wooden": 0, "golden": 0, "stone": 1, "iron": 2, "diamond": 3, "netherite": 4}
RANKS = {"NOVICE": 0, "APPRENTICE": 1, "JOURNEYMAN": 2, "EXPERT": 3, "MASTER": 4}
SWORD_DAMAGE = {0: 6, 1: 7, 2: 8, 3: 9, 4: 10}  # including the NPC's own strength
SWORD_SECONDS, MACE_SECONDS = 0.75, 1.65  # between hits
FIST = (3, SWORD_SECONDS)
LEAP_SECONDS = 1.0
SMASH_DAMAGE = 20  # mace damage after a 3 block fall
LEAP_HEIGHT, WIND_LEAP_HEIGHT = 4, 10  # free blocks needed overhead
TYPICAL_HEALTH = 20  # what a weapon is judged against
ARMOR_SLOTS = {"helmet": "head", "chestplate": "chest", "leggings": "legs", "boots": "feet"}
LOOT_WORDS = ("raw_", "_ore", "diamond", "emerald", "ancient", "scrap", "ingot", "coal", "redstone",
              "lapis", "quartz", "nugget")

# Damage per second it expects from a mob it never fought. experience.py learns the real numbers.
GUESS_DPS = 2.5
ENEMY_REACH = {"skeleton": 15}  # blocks
DEFAULT_REACH = 4
SAME_KIND = {"husk": "zombie", "drowned": "zombie", "zombie_villager": "zombie", "stray": "skeleton", "bogged": "skeleton",
             "cave_spider": "spider", "mooshroom": "cow", "donkey": "horse", "mule": "horse"}


def kindOfMob(mobType):
    return SAME_KIND.get(mobType, mobType)


def armorFactor(pieces):
    """How many times longer the NPC lasts with this much armor on."""
    return 1 + 0.15 * pieces


def oreInfo(name):
    return ORES.get(name.removeprefix("deepslate_"), (5, 0))


def tierOf(item):
    return TIERS.get(item.split("_")[0], 0)


def kindOf(item):
    if item.endswith("_pickaxe"):
        return "pickaxe"
    if item.endswith("_sword"):
        return "sword"
    if item == "mace":
        return "mace"
    if item == "wind_charge":
        return "windCharge"
    if item.split("_")[-1] in ARMOR_SLOTS:
        return "armor"
    if any(word in item for word in LOOT_WORDS):
        return "loot"
    return "other"


def isWeapon(item):
    return kindOf(item) in ("sword", "mace")


def weaponStats(item, canSmash=True):
    """(damage per hit, seconds per hit)"""
    if item and kindOf(item) == "sword":
        return SWORD_DAMAGE[tierOf(item)], SWORD_SECONDS
    if item and kindOf(item) == "mace":
        return (SMASH_DAMAGE, MACE_SECONDS + LEAP_SECONDS) if canSmash else (SWORD_DAMAGE[2], MACE_SECONDS)
    return FIST


def killTime(stats, health=TYPICAL_HEALTH):
    """Seconds to kill something. The first hit needs no waiting."""
    damage, seconds = stats
    leap = LEAP_SECONDS if seconds > MACE_SECONDS else 0
    return leap + (ceil(health / damage) - 1) * seconds


def armorSlot(item):
    return ARMOR_SLOTS.get(item.split("_")[-1])
