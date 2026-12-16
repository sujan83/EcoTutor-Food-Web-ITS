"""Pedagogical model: adaptive pathway over the ontology's prerequisite graph.

Decision rules (in priority order):
1. Remediation - if the learner has failed the current concept twice in a row,
   step back to its weakest unmastered prerequisite.
2. Frontier - otherwise choose the earliest (curriculum order) concept that is
   not yet mastered but whose prerequisites are all mastered.
3. Completion - when every concept is mastered, recommend the What-if lab.
Every decision returns a plain-language reason (explainable recommendation).
"""
from __future__ import annotations

from dataclasses import dataclass

from .learner_model import MASTERY, LearnerModel

REMEDIATE_AFTER = 2  # consecutive wrong answers


@dataclass
class Recommendation:
    concept: str | None
    kind: str  # "remediate" | "frontier" | "complete"
    reason: str


def unlocked(concepts: dict, lm: LearnerModel) -> list[str]:
    return [c for c, meta in concepts.items()
            if all(lm.mastery[p] >= MASTERY for p in meta["prereqs"])]


def recommend(concepts: dict, lm: LearnerModel, current: str | None = None) -> Recommendation:
    label = lambda c: concepts[c]["label"]  # noqa: E731

    if current and lm.streak_wrong.get(current, 0) >= REMEDIATE_AFTER:
        weak = [p for p in concepts[current]["prereqs"] if lm.mastery[p] < MASTERY]
        if weak:
            target = min(weak, key=lambda p: lm.mastery[p])
            return Recommendation(target, "remediate",
                                  f"You have found '{label(current)}' tricky twice in a row, and it builds on "
                                  f"'{label(target)}' (your estimated mastery: {lm.mastery[target]:.0%}). "
                                  f"Let's strengthen that first.")
        # no weak prerequisite: stay, but say why
        return Recommendation(current, "frontier",
                              f"Its prerequisites are secure, so we will keep practising '{label(current)}' "
                              f"with a fresh example.")

    frontier = [c for c in unlocked(concepts, lm) if not lm.is_mastered(c)]
    if not frontier:
        return Recommendation(None, "complete",
                              "Every concept is above the 95% mastery threshold. Try the What-if lab to "
                              "test your understanding of interdependence.")
    target = min(frontier, key=lambda c: (concepts[c]["index"], lm.mastery[c]))
    pre = concepts[target]["prereqs"]
    if pre:
        why = ", ".join(f"'{label(p)}' ({lm.mastery[p]:.0%})" for p in pre)
        reason = (f"Recommended because you have mastered its prerequisite(s) {why}, and your estimated "
                  f"mastery of '{label(target)}' is {lm.mastery[target]:.0%}.")
    else:
        reason = (f"'{label(target)}' has no prerequisites and is where every food chain starts. "
                  f"Current estimate: {lm.mastery[target]:.0%}.")
    return Recommendation(target, "frontier", reason)
