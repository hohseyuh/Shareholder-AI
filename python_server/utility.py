"""Agent choice: a utility-based agent picks the possible goal with the highest expected utility."""

from knowledge import DEFAULT_DPS, ENEMY_DPS, killTime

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
FIGHT_SAFE, FIGHT_SAFE_GUARD = 0.50, 0.95
STICKINESS = 0.10  # small bonus for the current goal, so it does not flicker


def winChance(health, armorPieces, weapon, threats):
    """Compare how long the NPC survives with how long it needs to kill every threat."""
    if not threats:
        return 1.0
    # Each new enemy costs one more hit's wait
    timeToKill = sum(killTime(weapon, threat["health"]) + weapon[1] for threat in threats)
    timeToDie = health * (1 + 0.15 * armorPieces) / sum(ENEMY_DPS.get(threat["type"], DEFAULT_DPS) for threat in threats)
    return timeToDie / (timeToDie + timeToKill)


def expectedUtilities(goals, danger, win, guarding, currentGoal=None, choices=None):
    """choices: goal -> (added utility if safe, added utility if in danger), from the personality."""
    scores = {}
    for goal in goals:
        if goal == "fight":
            safe, dangerous = (FIGHT_SAFE_GUARD if guarding else FIGHT_SAFE), 0.95 * win
        else:
            safe, dangerous = UTILITIES[goal]
        moreSafe, moreDangerous = (choices or {}).get(goal, (0, 0))
        safe, dangerous = safe + moreSafe, dangerous + moreDangerous
        scores[goal] = (1 - danger) * safe + danger * dangerous + (STICKINESS if goal == currentGoal else 0)
    return scores
