"""What-if lab: simulate removing a species from a food web.

Uses the transitive energyFlowsTo relation (asserted as a super-property of
isEatenBy and closed by Owlready2/HermiT) to find every organism that receives
energy from the removed species, then applies a closed-world cascade rule: a
consumer whose every food source has been lost is at risk of starvation.
"""
from __future__ import annotations

from dataclasses import dataclass

from .kb import KnowledgeBase


@dataclass
class WhatIfResult:
    removed: str
    direct: list[str]          # eat the removed species
    indirect: list[str]        # receive its energy through intermediaries
    at_risk: list[str]         # lose ALL food sources (cascade)
    released_prey: list[str]   # species the removed one used to eat


def remove_species(kb: KnowledgeBase, species: str) -> WhatIfResult:
    o = kb.organisms[species]
    direct = sorted(o.eaten_by)
    indirect = sorted(o.energy_to - set(direct))

    gone = {species}
    changed = True
    while changed:
        changed = False
        for name, info in kb.organisms.items():
            if name in gone or not info.eats:
                continue
            if set(info.eats) <= gone:
                gone.add(name)
                changed = True
    at_risk = sorted(gone - {species})
    return WhatIfResult(species, direct, indirect, at_risk, sorted(o.eats))
