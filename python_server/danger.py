"""Uncertainty: a naive Bayes estimate of P(danger) from what the NPC senses.

"Danger" means the NPC is likely to be badly hurt soon. It cannot be observed directly, so each piece
of evidence shifts the belief by P(evidence | danger) / P(evidence | safe). The numbers are hand-set, but
"fierce" depends on how hard the NPC has learned that a mob hits, and on whether it was killed by one.

The evidence is fuzzy: 35% health is not simply "low" or "medium" but 0.5 low and 0.5 medium. Each value
counts by its degree, so the danger moves smoothly instead of jumping at a cutoff.
"""

from knowledge import DEFAULT_REACH, ENEMY_REACH, GUESS_DPS, kindOfMob

PRIOR = 0.10

# evidence -> value -> (P(value | danger), P(value | safe)). Each column sums to 1.
LIKELIHOODS = {
    "nearestEnemy": {"none": (0.04, 0.70), "far": (0.20, 0.16), "near": (0.33, 0.09), "close": (0.43, 0.05)},
    "enemyCount": {"few": (0.45, 0.90), "two": (0.25, 0.07), "many": (0.30, 0.03)},
    "fierce": {True: (0.60, 0.02), False: (0.40, 0.98)},
    "recentlyHurt": {True: (0.60, 0.06), False: (0.40, 0.94)},
    "health": {"low": (0.45, 0.05), "medium": (0.30, 0.15), "high": (0.25, 0.80)},
    "night": {True: (0.65, 0.45), False: (0.35, 0.55)},
}


def rise(value, start, end):
    """Degree from 0 at start to 1 at end."""
    return min(1, max(0, (value - start) / (end - start)))


def between(value, low, middle, high, firstEdge, secondEdge):
    """Degrees of three neighbouring values that blend into each other around two edges."""
    second, third = rise(value, *firstEdge), rise(value, *secondEdge)
    return {low: 1 - second, middle: second - third, high: third}


def yesOrNo(degree):
    return {True: float(degree), False: 1 - degree}


def fierceness(threat):
    """How much a threat counts as a hard hitter, or a past killer, that can reach the NPC."""
    reach = ENEMY_REACH.get(kindOfMob(threat["type"]), DEFAULT_REACH)
    return max(rise(threat["dps"], GUESS_DPS, 5), threat["deadliness"]) * (1 - rise(threat["distance"], reach + 2, reach + 5))


def observe(health, maxHealth, threats, recentlyHurt, night):
    """Turn raw senses into evidence: name -> value -> degree, where the degrees of one name sum to 1."""
    distances = [threat["distance"] for threat in threats]
    return {
        "nearestEnemy": between(min(distances), "close", "near", "far", (2.5, 5.5), (6, 10)) if threats else {"none": 1},
        "enemyCount": {"many" if len(threats) > 2 else "two" if len(threats) == 2 else "few": 1},
        "fierce": yesOrNo(max(map(fierceness, threats), default=0)),
        "recentlyHurt": yesOrNo(bool(recentlyHurt)),
        "health": between(health / maxHealth, "low", "medium", "high", (0.25, 0.45), (0.55, 0.75)),
        "night": yesOrNo(bool(night)),
    }


def dangerProbability(evidence):
    danger, safe = PRIOR, 1 - PRIOR
    for name, degrees in evidence.items():
        danger *= sum(degree * LIKELIHOODS[name][value][0] for value, degree in degrees.items())
        safe *= sum(degree * LIKELIHOODS[name][value][1] for value, degree in degrees.items())
    return danger / (danger + safe)
