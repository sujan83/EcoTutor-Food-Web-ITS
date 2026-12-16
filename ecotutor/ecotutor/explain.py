"""Explainable feedback generated from the reasoned ontology.

Each explanation is a derivation: it names the asserted facts (who eats whom,
which group an organism belongs to) and the OWL definition that the reasoner
applied. Two layers are produced: a learner sentence (KS3 language) and a
teacher layer that shows the axiom.
"""
from __future__ import annotations

from .kb import ROLE_LABELS, TROPHIC_ORDER, KnowledgeBase

AXIOMS = {
    "Producer": "Producer ≡ Organism ⊓ (isPhotosynthetic value true)",
    "PrimaryConsumer": "PrimaryConsumer ≡ Organism ⊓ ∃eats.Producer",
    "SecondaryConsumer": "SecondaryConsumer ≡ Organism ⊓ ∃eats.PrimaryConsumer",
    "TertiaryConsumer": "TertiaryConsumer ≡ Organism ⊓ ∃eats.SecondaryConsumer",
    "QuaternaryConsumer": "QuaternaryConsumer ≡ Organism ⊓ ∃eats.TertiaryConsumer",
    "Herbivore": "Herbivore ≡ Organism ⊓ ∃eats.Organism ⊓ ∀eats.Producer  (+ local closure)",
    "Carnivore": "Carnivore ≡ Organism ⊓ ∃eats.Organism ⊓ ∀eats.Animal  (+ local closure)",
    "Omnivore": "Omnivore ≡ Organism ⊓ ∃eats.Producer ⊓ ∃eats.Animal",
    "Decomposer": "Decomposer ≡ Organism ⊓ ∃decomposes.Organism",
    "ApexPredator": "ApexPredator ≡ Animal ⊓ ∃eats.Animal ⊓ ¬∃isEatenBy.Organism  (+ local closure)",
}


def derivation_chain(kb: KnowledgeBase, name: str, role: str) -> list[str]:
    """Return [name, prey, prey-of-prey, ..., producer] that justifies a trophic role."""
    level = TROPHIC_ORDER.index(role)
    path = [name]
    current = name
    for lvl in range(level - 1, -1, -1):
        need = TROPHIC_ORDER[lvl]
        prey = [p for p in kb.organisms[current].eats if need in kb.organisms[p].roles]
        if not prey:
            break
        current = sorted(prey)[0]
        path.append(current)
    return path


def explain_role(kb: KnowledgeBase, name: str, role: str) -> dict:
    o = kb.organisms[name]
    lab = o.label
    if role == "Producer":
        text = (f"The {lab.lower()} is a producer because it is a {o.group.lower()}, and "
                f"{o.group.lower()}s make their own food by photosynthesis.")
    elif role in TROPHIC_ORDER:
        chain = derivation_chain(kb, name, role)
        labs = [kb.label(c).lower() for c in chain]
        steps = [f"the {labs[i]} eats the {labs[i + 1]}" for i in range(len(labs) - 1)]
        text = (f"The {lab.lower()} is a {ROLE_LABELS[role]} because " + ", and ".join(steps)
                + f". Counting up from the producer ({labs[-1]}) puts the {lab.lower()} at "
                  f"step {len(labs)} of the chain: " + " → ".join(reversed(labs)) + ".")
    elif role in ("Herbivore", "Carnivore", "Omnivore"):
        foods = ", ".join(kb.label(x).lower() for x in o.eats)
        kinds = {x: ("producer" if "Producer" in kb.organisms[x].roles else "animal") for x in o.eats}
        detail = "; ".join(f"{kb.label(x).lower()} = {k}" for x, k in kinds.items())
        text = f"The {lab.lower()} eats {foods} ({detail}), so it is {'an' if role == 'Omnivore' else 'a'} {ROLE_LABELS[role]}."
    elif role == "Decomposer":
        text = (f"The {lab.lower()} breaks down dead material from "
                + ", ".join(kb.label(x).lower() for x in o.decomposes) + ", so it is a decomposer.")
    elif role == "ApexPredator":
        text = f"Nothing in this food web eats the {lab.lower()}, so it is at the top of the web."
    else:
        text = f"The {lab.lower()} is classified as {ROLE_LABELS.get(role, role)}."
    return {"learner": text, "axiom": AXIOMS.get(role, "")}


def explain_organism(kb: KnowledgeBase, name: str) -> list[dict]:
    o = kb.organisms[name]
    order = TROPHIC_ORDER + ["Herbivore", "Carnivore", "Omnivore", "Decomposer", "ApexPredator"]
    return [dict(role=r, **explain_role(kb, name, r)) for r in order if r in o.roles]
