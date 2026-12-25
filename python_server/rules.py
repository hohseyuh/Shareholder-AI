"""Logic: forward chaining over Horn clauses decides which goals are possible right now."""

# (premises, conclusion): when every premise is known, the conclusion becomes known
RULES = [
    ({"threatKnown"}, "canFlee"),
    ({"threatKnown", "guarding", "threatNearPost"}, "canFight"),
    ({"threatKnown", "threatAtMe"}, "canFight"),
    ({"usablePickaxe", "seesOre"}, "canReachForOre"),
    ({"orderedToMine", "canReachForOre", "playerInRange", "nothingToFight"}, "canMine"),
    ({"wantedItem", "working", "nothingToFight"}, "canCollect"),
    ({"unwornGear"}, "canCollect"),
    ({"orderedToMine"}, "working"),
    ({"guarding"}, "working"),
    ({"errand", "playerKnown"}, "canDeliver"),
    ({"following", "playerKnown", "playerFar"}, "canFollow"),
    ({"awayFromPlace"}, "canReturn"),
    # Why an order to mine is not possible
    ({"orderedToMine", "noUsablePickaxe"}, "blockedNoPickaxe"),
    ({"orderedToMine", "usablePickaxe", "noOre", "nothingToFight"}, "blockedNoOre"),
]


def forwardChain(facts, rules=RULES):
    known = set(facts)
    changed = True
    while changed:
        changed = False
        for premises, conclusion in rules:
            if conclusion not in known and premises <= known:
                known.add(conclusion)
                changed = True
    return known
