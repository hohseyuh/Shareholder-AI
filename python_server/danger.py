"""Uncertainty: a naive Bayes estimate of P(danger) from what the NPC senses.

"Danger" means the NPC is likely to be badly hurt soon. It cannot be observed directly, so each piece
of evidence shifts the belief by P(evidence | danger) / P(evidence | safe). The numbers are hand-set.
"""

PRIOR = 0.10

# evidence -> value -> (P(value | danger), P(value | safe)). Each column sums to 1.
LIKELIHOODS = {
    "nearestEnemy": {"none": (0.04, 0.70), "far": (0.20, 0.16), "near": (0.33, 0.09), "close": (0.43, 0.05)},
    "enemyCount": {"few": (0.45, 0.90), "two": (0.25, 0.07), "many": (0.30, 0.03)},
    "creeperNear": {True: (0.25, 0.03), False: (0.75, 0.97)},
    "recentlyHurt": {True: (0.60, 0.06), False: (0.40, 0.94)},
    "health": {"low": (0.45, 0.05), "medium": (0.30, 0.15), "high": (0.25, 0.80)},
    "night": {True: (0.65, 0.45), False: (0.35, 0.55)},
}


def observe(health, maxHealth, threats, recentlyHurt, night):
    """Turn raw senses into the discrete evidence values used above."""
    distances = [threat["distance"] for threat in threats]
    nearest = min(distances, default=None)
    share = health / maxHealth
    return {
        "nearestEnemy": "none" if nearest is None else "close" if nearest < 4 else "near" if nearest < 8 else "far",
        "enemyCount": "many" if len(threats) > 2 else "two" if len(threats) == 2 else "few",
        "creeperNear": any(threat["type"] == "creeper" and threat["distance"] < 7 for threat in threats),
        "recentlyHurt": bool(recentlyHurt),
        "health": "low" if share <= 0.3 else "medium" if share <= 0.6 else "high",
        "night": bool(night),
    }


def dangerProbability(evidence):
    danger, safe = PRIOR, 1 - PRIOR
    for name, value in evidence.items():
        givenDanger, givenSafe = LIKELIHOODS[name][value]
        danger *= givenDanger
        safe *= givenSafe
    return danger / (danger + safe)
