"""Search: A* over the NPC's possible actions finds the cheapest way to mine an ore.

A state is (position, held pickaxe tier, pickaxes in the bag, pickaxes picked up, finished).
Cost is walking distance plus a penalty for low-value ore, so a detour for a better pickaxe
happens only when the ore is worth it.
"""

import heapq
from itertools import count
from math import dist

from knowledge import oreInfo

EQUIP_COST = 1.0
VALUE_WEIGHT = 0.4  # blocks of walking that one point of ore value is worth


def orePenalty(ore):
    return (100 - oreInfo(ore["type"])[0]) * VALUE_WEIGHT


def planMining(position, heldTier, bagPickaxes, groundPickaxes, ores):
    """heldTier: -1 if no pickaxe is held. bagPickaxes: {slot: tier}. groundPickaxes: [{id, pos, tier}].

    Returns (steps, cost), or (None, None) when nothing can be mined.
    """
    if not ores:
        return None, None

    def heuristic(state):
        # Straight line to the best ore. Never more than the real cost, so A* stays optimal.
        return 0 if state[4] else min(dist(state[0], ore["pos"]) + orePenalty(ore) for ore in ores)

    start = (tuple(position), heldTier, frozenset(bagPickaxes.items()), frozenset(), False)
    order = count()
    frontier = [(heuristic(start), next(order), 0.0, start, [])]
    bestCost = {start: 0.0}
    while frontier:
        _, _, cost, state, steps = heapq.heappop(frontier)
        if state[4]:
            return steps, cost
        if cost > bestCost[state]:
            continue
        for step, stepCost, nextState in successors(state, groundPickaxes, ores):
            newCost = cost + stepCost
            if newCost < bestCost.get(nextState, float("inf")):
                bestCost[nextState] = newCost
                heapq.heappush(frontier, (newCost + heuristic(nextState), next(order), newCost, nextState, steps + [step]))
    return None, None


def successors(state, groundPickaxes, ores):
    position, held, bag, taken, _ = state
    for pickaxe in groundPickaxes:
        if pickaxe["id"] not in taken:
            slot = f"item{pickaxe['id']}"  # the real slot is known only after picking it up
            yield ({"type": "pickUp", "entity": pickaxe["id"], "what": pickaxe["item"]},
                   dist(position, pickaxe["pos"]),
                   (tuple(pickaxe["pos"]), held, bag | {(slot, pickaxe["tier"])}, taken | {pickaxe["id"]}, False))
    for slot, tier in bag:
        if tier > held:
            yield ({"type": "equip", "slot": slot, "what": "pickaxe"}, EQUIP_COST,
                   (position, tier, bag - {(slot, tier)}, taken, False))
    for ore in ores:
        if held >= oreInfo(ore["type"])[1]:
            yield ({"type": "mineBlock", "pos": ore["pos"], "what": ore["type"]},
                   dist(position, ore["pos"]) + orePenalty(ore),
                   (tuple(ore["pos"]), held, bag, taken, True))
