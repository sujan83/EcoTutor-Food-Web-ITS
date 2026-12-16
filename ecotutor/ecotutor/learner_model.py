"""Learner model: Bayesian Knowledge Tracing (Corbett and Anderson, 1994).

Each LearningConcept from the ontology is treated as one skill. After each
answer the probability that the learner knows the skill, P(L), is updated with
Bayes' rule and then allowed to move to the learned state with P(T).
"""
from __future__ import annotations

from dataclasses import dataclass, field

MASTERY = 0.95  # conventional BKT mastery threshold


@dataclass(frozen=True)
class BKTParams:
    p_init: float = 0.20   # P(L0): prior knowledge
    p_transit: float = 0.15  # P(T): learning on each opportunity
    p_slip: float = 0.10   # P(S): knows it but answers wrongly
    p_guess: float = 0.25  # P(G): guesses correctly (≈1/number of options)

    def __post_init__(self):
        for v in (self.p_init, self.p_transit, self.p_slip, self.p_guess):
            if not 0.0 <= v <= 1.0:
                raise ValueError("BKT parameters must be probabilities")
        if self.p_slip + self.p_guess >= 1.0:
            raise ValueError("Model is degenerate when slip + guess >= 1")


def bkt_update(p_known: float, correct: bool, params: BKTParams = BKTParams()) -> float:
    """Return P(L_{n+1}) after observing one response."""
    s, g, t = params.p_slip, params.p_guess, params.p_transit
    if correct:
        num = p_known * (1 - s)
        den = num + (1 - p_known) * g
    else:
        num = p_known * s
        den = num + (1 - p_known) * (1 - g)
    posterior = num / den if den else p_known
    return posterior + (1 - posterior) * t


@dataclass
class LearnerModel:
    concepts: list[str]
    params: BKTParams = field(default_factory=BKTParams)
    mastery: dict[str, float] = field(default_factory=dict)
    attempts: dict[str, int] = field(default_factory=dict)
    streak_wrong: dict[str, int] = field(default_factory=dict)
    misconceptions: dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        for c in self.concepts:
            self.mastery.setdefault(c, self.params.p_init)
            self.attempts.setdefault(c, 0)
            self.streak_wrong.setdefault(c, 0)

    def observe(self, concept: str, correct: bool, misconception: str | None = None) -> tuple[float, float]:
        before = self.mastery[concept]
        after = bkt_update(before, correct, self.params)
        self.mastery[concept] = after
        self.attempts[concept] += 1
        self.streak_wrong[concept] = 0 if correct else self.streak_wrong[concept] + 1
        if misconception:
            self.misconceptions[misconception] = self.misconceptions.get(misconception, 0) + 1
        return before, after

    def is_mastered(self, concept: str) -> bool:
        return self.mastery[concept] >= MASTERY

    def overall(self) -> float:
        return sum(self.mastery.values()) / len(self.mastery)
