"""Knowledge-base layer: loads the OWL ontology, runs the HermiT reasoner and
exposes the inferred knowledge to the rest of the application.

Two reasoning passes are used deliberately:

1. Open-world pass (standard OWL semantics). HermiT classifies the taxonomy
   (e.g. Plant subClassOf Producer), assigns trophic levels through the
   existential definitions, checks consistency and materialises the transitive
   ``energyFlowsTo`` relation.
2. Local closed-world pass. Owlready2's ``close_world`` adds closure axioms
   ("the rabbit eats ONLY grass"), so that classes defined with universal or
   negated restrictions (Herbivore, Carnivore, ApexPredator) can classify
   individuals. Without this step an OWL reasoner cannot conclude that the
   rabbit eats nothing else, because absence of a fact is not proof that it is
   false.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from owlready2 import (
    World, Not, OneOf, Thing, sync_reasoner_hermit, OwlReadyInconsistentOntologyError,
)

DEFAULT_OWL = Path(__file__).resolve().parents[1] / "ontology" / "ecotutor.owl"

TROPHIC_ORDER = ["Producer", "PrimaryConsumer", "SecondaryConsumer",
                 "TertiaryConsumer", "QuaternaryConsumer"]
ROLE_LABELS = {
    "Producer": "producer",
    "PrimaryConsumer": "primary consumer",
    "SecondaryConsumer": "secondary consumer",
    "TertiaryConsumer": "tertiary consumer",
    "QuaternaryConsumer": "quaternary consumer",
    "Herbivore": "herbivore",
    "Carnivore": "carnivore",
    "Omnivore": "omnivore",
    "Decomposer": "decomposer",
    "ApexPredator": "apex predator",
}


@dataclass
class OrganismInfo:
    name: str
    label: str
    group: str
    ecosystem: str
    description: str
    eats: list[str]
    eaten_by: list[str]
    decomposes: list[str]
    roles: set[str] = field(default_factory=set)
    energy_to: set[str] = field(default_factory=set)

    @property
    def trophic_levels(self) -> list[str]:
        return [r for r in TROPHIC_ORDER if r in self.roles]


def apply_local_closure(onto) -> None:
    """Add explicit closure axioms to each organism individual.

    For an organism that eats {a, b}, assert  eats only {a, b}; for one with no
    known predator, assert  not (isEatenBy some Thing). This encodes the
    designer's statement that the modelled food web is complete for teaching
    purposes (a local closed-world assumption, cf. Lamy, 2017).
    """
    with onto:
        for ind in onto.Organism.instances():
            prey = list(ind.eats)
            if prey:
                ind.is_a.append(onto.eats.only(OneOf(prey)))
            preds = list(ind.isEatenBy)
            if preds:
                ind.is_a.append(onto.isEatenBy.only(OneOf(preds)))
            else:
                ind.is_a.append(Not(onto.isEatenBy.some(Thing)))


class KnowledgeBase:
    """Read-only facade over the reasoned ontology."""

    def __init__(self, owl_path: str | Path = DEFAULT_OWL):
        self.owl_path = Path(owl_path)
        self.world = World()
        self.onto = self.world.get_ontology(str(self.owl_path.resolve())).load()
        self.timings: dict[str, float] = {}
        self.consistent = True
        self._reason()
        self._extract()

    # ------------------------------------------------------------------
    def _reason(self) -> None:
        o = self.onto
        t0 = time.perf_counter()
        try:
            with o:
                sync_reasoner_hermit(self.world, infer_property_values=True, debug=0)
        except OwlReadyInconsistentOntologyError:
            self.consistent = False
            raise
        self.timings["open_world_reasoning_s"] = time.perf_counter() - t0

        # local closed world for the feeding relations of every organism
        t1 = time.perf_counter()
        apply_local_closure(o)
        with o:
            sync_reasoner_hermit(self.world, infer_property_values=False, debug=0)
        self.timings["closed_world_reasoning_s"] = time.perf_counter() - t1

    def _extract(self) -> None:
        o = self.onto
        groups = ["Plant", "Alga", "Invertebrate", "Fish", "Amphibian", "Bird", "Mammal",
                  "Fungus", "Bacterium"]
        self.organisms: dict[str, OrganismInfo] = {}
        for ind in o.Organism.instances():
            types = {c.name for c in ind.INDIRECT_is_a if hasattr(c, "name")}
            group = next((g for g in groups if g in types), "Organism")
            info = OrganismInfo(
                name=ind.name,
                label=ind.label.first() or ind.name,
                group=group,
                ecosystem=ind.livesIn[0].name if ind.livesIn else "",
                description=ind.hasDescription or "",
                eats=sorted(x.name for x in ind.eats),
                eaten_by=sorted(x.name for x in ind.isEatenBy),
                decomposes=sorted(x.name for x in ind.decomposes),
                roles={r for r in ROLE_LABELS if r in types},
                energy_to={x.name for x in ind.INDIRECT_energyFlowsTo},
            )
            self.organisms[info.name] = info

        self.concepts = {}
        for c in o.LearningConcept.instances():
            self.concepts[c.name] = {
                "name": c.name,
                "label": c.label.first(),
                "index": c.hasSequenceIndex,
                "qtype": c.hasQuestionType,
                "lesson": c.hasLessonText,
                "prereqs": sorted(p.name for p in c.hasPrerequisite),
            }
        self.misconceptions = {}
        for m in o.Misconception.instances():
            self.misconceptions[m.name] = {
                "name": m.name,
                "label": m.label.first(),
                "concept": m.addressesConcept.name if m.addressesConcept else None,
                "feedback": m.hasFeedback,
            }
        self.ecosystems = {e.name: (e.label.first() or e.name) for e in o.Ecosystem.instances()}
        # A SPARQL query over the reasoned graph (uses the INFERRED type Producer)
        t2 = time.perf_counter()
        rows = self.world.sparql(
            "PREFIX eco: <http://www.semanticweb.org/ecotutor/ontology#> "
            "SELECT ?x ?y WHERE { ?x eco:eats ?y . ?y rdf:type/rdfs:subClassOf* eco:Producer . }")
        self.sparql_primary = sorted((r[0].name, r[1].name) for r in rows)
        self.timings["sparql_s"] = time.perf_counter() - t2
        # class-level inferences worth showing (e.g. Plant ⊑ Producer)
        defined = {"Producer", "Consumer", "PrimaryConsumer", "Decomposer"}
        self.inferred_subclasses = sorted(
            f"{c.name} ⊑ {sup.name}"
            for c in o.classes() if not c.equivalent_to
            for sup in c.ancestors(include_self=False)
            if getattr(sup, "name", None) in defined
        )

    # ------------------------------------------------------------------
    # Query helpers used by the tutor
    # ------------------------------------------------------------------
    def label(self, name: str) -> str:
        return self.organisms[name].label

    def in_ecosystem(self, eco: str) -> list[OrganismInfo]:
        return sorted((x for x in self.organisms.values() if x.ecosystem == eco), key=lambda x: x.label)

    def with_role(self, role: str, eco: str | None = None) -> list[OrganismInfo]:
        return [x for x in self.organisms.values()
                if role in x.roles and (eco is None or x.ecosystem == eco)]

    def ordered_concepts(self) -> list[dict]:
        return sorted(self.concepts.values(), key=lambda c: c["index"])

    def food_chains(self, eco: str, min_len: int = 3) -> list[list[str]]:
        """Enumerate producer→…→top chains by depth-first search over eats."""
        chains: list[list[str]] = []

        def extend(path):
            last = self.organisms[path[-1]]
            nxt = [p for p in last.eaten_by if self.organisms[p].ecosystem == eco]
            if not nxt:
                if len(path) >= min_len:
                    chains.append(path)
                return
            for p in nxt:
                if p not in path:
                    extend(path + [p])

        for prod in self.with_role("Producer", eco):
            extend([prod.name])
        return chains

    def sparql(self, query: str):
        return list(self.world.sparql(query))
