"""Question generation driven by the ontology.

Nothing here is a fixed question bank: every stem, correct answer and
distractor is computed from the reasoned knowledge base. The concept's
``hasQuestionType`` value in the ontology selects the generator, and each
distractor is tagged with the Misconception individual it is designed to
detect, so a wrong answer can be diagnosed rather than merely marked.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .explain import explain_role
from .kb import ROLE_LABELS, TROPHIC_ORDER, KnowledgeBase


@dataclass
class Question:
    concept: str
    qtype: str
    ecosystem: str
    prompt: str
    options: list[str]
    correct: str
    misconception_for: dict[str, str] = field(default_factory=dict)
    explanation: str = ""
    axiom: str = ""

    def check(self, answer: str) -> tuple[bool, str | None]:
        ok = answer == self.correct
        return ok, (None if ok else self.misconception_for.get(answer))


def _arrow(a: str, b: str) -> str:
    return f"{a} → {b}"


class QuestionGenerator:
    def __init__(self, kb: KnowledgeBase, seed: int | None = None):
        self.kb = kb
        self.rng = random.Random(seed)
        self.dispatch = {
            "identify_producer": self.identify_producer,
            "identify_consumer": self.identify_consumer,
            "arrow_direction": self.arrow_direction,
            "diet_type": self.diet_type,
            "trophic_level": self.trophic_level,
            "identify_decomposer": self.identify_decomposer,
            "multi_level": self.multi_level,
            "energy_transfer": self.energy_transfer,
            "what_if": self.what_if,
        }

    # ------------------------------------------------------------------
    def generate(self, concept: str, ecosystem: str | None = None) -> Question:
        qtype = self.kb.concepts[concept]["qtype"]
        eco = ecosystem or self.rng.choice(sorted(self.kb.ecosystems))
        q = self.dispatch[qtype](concept, eco)
        self.rng.shuffle(q.options)
        return q

    def _eco(self, eco):
        return self.kb.ecosystems[eco]

    def _animals(self, eco):
        return [o for o in self.kb.in_ecosystem(eco)
                if "Producer" not in o.roles and "Decomposer" not in o.roles]

    # ------------------------------------------------------------------
    def identify_producer(self, c, eco):
        kb = self.kb
        prod = self.rng.choice(kb.with_role("Producer", eco))
        wrong = self.rng.sample(self._animals(eco), 3)
        ex = explain_role(kb, prod.name, "Producer")
        return Question(c, "identify_producer", eco,
                        f"Which of these organisms in the {self._eco(eco)} is a producer?",
                        [prod.label] + [w.label for w in wrong], prod.label,
                        {w.label: "M_AnimalsProduce" for w in wrong}, ex["learner"], ex["axiom"])

    def identify_consumer(self, c, eco):
        kb = self.kb
        cons = self.rng.choice(self._animals(eco))
        prods = kb.with_role("Producer", eco)
        wrong = self.rng.sample(prods, min(3, len(prods)))
        lvl = cons.trophic_levels[0]
        ex = explain_role(kb, cons.name, lvl)
        return Question(c, "identify_consumer", eco,
                        f"Which of these organisms in the {self._eco(eco)} is a consumer?",
                        [cons.label] + [w.label for w in wrong], cons.label,
                        {w.label: "M_ProducersAreConsumers" for w in wrong},
                        f"The {cons.label.lower()} cannot photosynthesise, so it must eat other organisms. "
                        + ex["learner"], "Consumer ≡ Organism ⊓ ∃eats.Organism")

    def arrow_direction(self, c, eco):
        kb = self.kb
        pairs = [(p, o.name) for o in self._animals(eco) for p in o.eats]
        prey, pred = self.rng.choice(pairs)
        a, b = kb.label(prey), kb.label(pred)
        correct = _arrow(a, b)
        reverse = _arrow(b, a)
        both = f"{a} ↔ {b}"
        return Question(c, "arrow_direction", eco,
                        f"The {b.lower()} eats the {a.lower()}. Which arrow correctly shows this link in a food chain?",
                        [correct, reverse, both], correct,
                        {reverse: "M_ArrowMeansEats", both: "M_ArrowMeansEats"},
                        f"Energy passes from the {a.lower()} to the {b.lower()} when it is eaten, so the arrow "
                        f"points from the {a.lower()} to the {b.lower()}.",
                        "isEatenBy ⊑ energyFlowsTo;  isEatenBy ≡ eats⁻")

    def diet_type(self, c, eco):
        kb = self.kb
        cands = [o for o in self._animals(eco) if o.roles & {"Herbivore", "Carnivore", "Omnivore"}]
        o = self.rng.choice(cands)
        role = next(r for r in ("Herbivore", "Carnivore", "Omnivore") if r in o.roles)
        foods = ", ".join(kb.label(x).lower() for x in o.eats)
        opts = ["Herbivore", "Carnivore", "Omnivore"]
        ex = explain_role(kb, o.name, role)
        return Question(c, "diet_type", eco,
                        f"In the {self._eco(eco)}, the {o.label.lower()} eats: {foods}. "
                        f"Which word best describes its diet?",
                        opts, role, {x: "M_DietConfusion" for x in opts if x != role},
                        ex["learner"], ex["axiom"])

    def trophic_level(self, c, eco):
        kb = self.kb
        chain = self.rng.choice(kb.food_chains(eco))
        i = self.rng.randrange(1, len(chain))
        role = TROPHIC_ORDER[i]
        rev_role = TROPHIC_ORDER[len(chain) - 1 - i]
        opts = [ROLE_LABELS[r].capitalize() for r in TROPHIC_ORDER[:max(4, len(chain))]]
        correct = ROLE_LABELS[role].capitalize()
        tags = {}
        for opt, r in zip(opts, TROPHIC_ORDER):
            if opt == correct:
                continue
            if r == "Producer":
                tags[opt] = "M_AnimalsProduce"
            elif r == rev_role:
                tags[opt] = "M_ArrowMeansEats"
            elif TROPHIC_ORDER.index(r) > i:
                tags[opt] = "M_SizeMeansLevel"
        labs = [kb.label(x) for x in chain]
        target = labs[i]
        return Question(c, "trophic_level", eco,
                        f"In the food chain {' → '.join(labs)}, what is the role of the {target.lower()}?",
                        opts, correct, tags,
                        f"Count the steps from the producer ({labs[0].lower()}): the {target.lower()} is step "
                        f"{i + 1}, so in this chain it is the {ROLE_LABELS[role]}.", explain_role(kb, chain[i], role)["axiom"])

    def identify_decomposer(self, c, eco):
        kb = self.kb
        dec = self.rng.choice(kb.with_role("Decomposer", eco))
        others = [o for o in kb.in_ecosystem(eco) if "Decomposer" not in o.roles]
        wrong = self.rng.sample(others, 3)
        ex = explain_role(kb, dec.name, "Decomposer")
        return Question(c, "identify_decomposer", eco,
                        f"Which of these organisms in the {self._eco(eco)} is a decomposer?",
                        [dec.label] + [w.label for w in wrong], dec.label,
                        {w.label: "M_DecomposersOutside" for w in wrong}, ex["learner"], ex["axiom"])

    def multi_level(self, c, eco):
        kb = self.kb
        multi = [o for o in self._animals(eco) if len(o.trophic_levels) >= 2]
        single = [o for o in self._animals(eco) if len(o.trophic_levels) == 1]
        o = self.rng.choice(multi)
        wrong = self.rng.sample(single, 3)
        levels = [ROLE_LABELS[r] for r in o.trophic_levels]
        parts = [explain_role(kb, o.name, r)["learner"] for r in o.trophic_levels]
        return Question(c, "multi_level", eco,
                        f"In the {self._eco(eco)} food web, which organism feeds at MORE THAN ONE trophic level?",
                        [o.label] + [w.label for w in wrong], o.label,
                        {w.label: "M_OneLevelOnly" for w in wrong},
                        f"The {o.label.lower()} is a " + " and a ".join(levels) + ". " + " ".join(parts),
                        "Individual inferred as a member of several *Consumer classes simultaneously")

    def energy_transfer(self, c, eco):
        kb = self.kb
        chain = self.rng.choice([ch for ch in kb.food_chains(eco) if len(ch) in (3, 4)])
        labs = [kb.label(x) for x in chain]
        e0 = self.rng.choice([10000, 20000, 50000])
        steps = len(chain) - 1
        answer = int(e0 * 0.1 ** steps)
        opts = {f"{answer:,} kJ": None,
                f"{e0:,} kJ": "M_EnergyAccumulates",
                f"{e0 * len(chain):,} kJ": "M_EnergyAccumulates",
                f"{int(e0 * 0.1):,} kJ": None}
        correct = f"{answer:,} kJ"
        return Question(c, "energy_transfer", eco,
                        f"In the chain {' → '.join(labs)}, the {labs[0].lower()} stores {e0:,} kJ of energy. "
                        f"If about 10% passes on at each step, roughly how much reaches the {labs[-1].lower()}?",
                        list(opts), correct, {k: v for k, v in opts.items() if v and k != correct},
                        f"There are {steps} arrows, so the energy is multiplied by 0.1 at each of the {steps} steps: "
                        f"{e0:,}" + " × 0.1" * steps + f" = {answer:,} kJ. The rest is used "
                        f"for life processes or lost as heat.", "Chain length derived from eats/isEatenBy paths")

    def what_if(self, c, eco):
        kb = self.kb
        cands = [o for o in kb.in_ecosystem(eco)
                 if (o.energy_to - set(o.eaten_by)) and o.eaten_by]
        s = self.rng.choice(cands)
        indirect = sorted(s.energy_to - set(s.eaten_by))
        tgt = self.rng.choice(indirect)
        direct = self.rng.choice(s.eaten_by)
        unrelated = [o.name for o in kb.in_ecosystem(eco)
                     if o.name not in s.energy_to and o.name != s.name and o.name not in s.eats
                     and "Producer" not in o.roles]
        opts = [kb.label(tgt), kb.label(direct)] + [kb.label(x) for x in self.rng.sample(unrelated, min(2, len(unrelated)))]
        path = self._path(s.name, tgt)
        return Question(c, "what_if", eco,
                        f"If every {s.label.lower()} disappeared from the {self._eco(eco)}, which organism "
                        f"would lose energy even though it never eats the {s.label.lower()} itself?",
                        opts, kb.label(tgt), {kb.label(direct): "M_OnlyDirectEffects"},
                        f"Energy reaches the {kb.label(tgt).lower()} indirectly: "
                        + " → ".join(kb.label(x) for x in path)
                        + f". The {kb.label(direct).lower()} eats the {s.label.lower()} directly, so it does not fit 'never eats'.",
                        "energyFlowsTo is transitive; isEatenBy ⊑ energyFlowsTo")

    def _path(self, src: str, dst: str) -> list[str]:
        frontier = [[src]]
        while frontier:
            p = frontier.pop(0)
            if p[-1] == dst:
                return p
            for n in self.kb.organisms[p[-1]].eaten_by:
                if n not in p:
                    frontier.append(p + [n])
        return [src, dst]
