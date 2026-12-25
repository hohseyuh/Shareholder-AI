"""Agent choice: a utility-based agent picks the possible goal with the highest expected utility."""

from math import exp

from knowledge import armorFactor, killTime

# goal -> (utility if safe, utility if in danger). Only survival can beat an order from the player.
UTILITIES = {
    "flee": (0.10, 0.75),
    "deliver": (0.90, 0.10),
    "collect": (0.82, 0.08),
    "mine": (0.80, 0.05),
    "follow": (0.70, 0.20),
    "return": (0.60, 0.10),
    "idle": (0.20, 0.00),
}
WIN_VALUE, DEATH_COST = 0.95, 0.35
FIGHT_SAFE, FIGHT_SAFE_GUARD = 0.50, 0.95
STICKINESS = 0.10  # small bonus for the current goal, so it does not flicker
NEAR_TIE = 0.04  # goals this close are equally sensible, so it does not always pick the same one


def winChance(health, armorPieces, weapon, threats):
    """Compare how long the NPC survives with how long it needs to kill every threat. Uses the learned damage."""
    if not threats:
        return 1.0
    # Each new enemy costs one more hit's wait
    timeToKill = sum(killTime(weapon, threat["health"]) + weapon[1] for threat in threats)
    timeToDie = health * armorFactor(armorPieces) / sum(threat["dps"] for threat in threats)
    return timeToDie / (timeToDie + timeToKill)


def expectedUtilities(goals, danger, win, guarding, currentGoal=None, choices=None):
    """choices: goal -> (added utility if safe, added utility if in danger), from the personality."""
    scores = {}
    for goal in goals:
        if goal == "fight":
            safe, dangerous = (FIGHT_SAFE_GUARD if guarding else FIGHT_SAFE), WIN_VALUE * win - DEATH_COST * (1 - win)
        else:
            safe, dangerous = UTILITIES[goal]
        moreSafe, moreDangerous = (choices or {}).get(goal, (0, 0))
        safe, dangerous = safe + moreSafe, dangerous + moreDangerous
        scores[goal] = (1 - danger) * safe + danger * dangerous + (STICKINESS if goal == currentGoal else 0)
    return scores


def rankGoals(scores, currentGoal, random):
    """Goals from best to worst. A near tie is decided by weighted chance, but never when it is time to flee."""
    ranked = sorted(scores, key=scores.get, reverse=True)
    best = ranked[0]
    if best in ("flee", currentGoal):
        return ranked
    close = [goal for goal in ranked if goal != "flee" and scores[best] - scores[goal] < NEAR_TIE]
    picked = random.choices(close, [exp((scores[goal] - scores[best]) / NEAR_TIE) for goal in close])[0]
    return [picked] + [goal for goal in ranked if goal != picked]
