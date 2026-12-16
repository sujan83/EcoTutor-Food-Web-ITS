"""Build the EcoTutor OWL 2 ontology (RDF/XML) with Owlready2.

The ontology is authored as code so that every axiom is version-controlled and
reproducible; the generated file is then opened, inspected and classified in
Protégé (HermiT) as the knowledge-engineering environment.

Run:  python scripts/build_ontology.py
Output: ontology/ecotutor.owl
"""
from pathlib import Path

from owlready2 import (
    DataProperty, FunctionalProperty, ObjectProperty, Thing,
    TransitiveProperty, AllDisjoint, get_ontology, Not, comment, label,
)

IRI = "http://www.semanticweb.org/ecotutor/ontology#"
OUT = Path(__file__).resolve().parents[1] / "ontology" / "ecotutor.owl"


def build():
    onto = get_ontology(IRI)
    with onto:
        # ------------------------------------------------------------------
        # 1. Upper-level classes
        # ------------------------------------------------------------------
        class Organism(Thing):
            comment = ["Any living thing that takes part in a food chain or food web."]

        class Ecosystem(Thing):
            comment = ["A community of organisms interacting with their environment."]

        class LearningConcept(Thing):
            comment = ["A curriculum concept (KS3 interdependence) that the tutor teaches and assesses."]

        class Misconception(Thing):
            comment = ["A documented alternative conception that learners commonly hold."]

        # ------------------------------------------------------------------
        # 2. Properties
        # ------------------------------------------------------------------
        class eats(ObjectProperty):
            domain = [Organism]
            range = [Organism]
            comment = ["Feeding relation: the subject feeds on the object."]

        class energyFlowsTo(ObjectProperty, TransitiveProperty):
            domain = [Organism]
            range = [Organism]
            comment = ["Energy (in biomass) passes from the subject to the object, directly or indirectly. "
                       "Transitive, so the reasoner infers indirect energy pathways."]

        class isEatenBy(ObjectProperty):
            domain = [Organism]
            range = [Organism]
            inverse_property = eats
            comment = ["Inverse of eats. Sub-property of energyFlowsTo: the direction of an arrow in a food chain."]
        isEatenBy.is_a.append(energyFlowsTo)

        class decomposes(ObjectProperty):
            domain = [Organism]
            range = [Organism]
            comment = ["The subject breaks down dead material of the object, recycling nutrients."]

        class livesIn(ObjectProperty):
            domain = [Organism]
            range = [Ecosystem]

        class hasPrerequisite(ObjectProperty):
            domain = [LearningConcept]
            range = [LearningConcept]
            comment = ["The object concept should be mastered before the subject concept."]

        class addressesConcept(ObjectProperty, FunctionalProperty):
            domain = [Misconception]
            range = [LearningConcept]

        class isPhotosynthetic(DataProperty, FunctionalProperty):
            domain = [Organism]
            range = [bool]

        class hasLessonText(DataProperty, FunctionalProperty):
            domain = [LearningConcept]
            range = [str]

        class hasQuestionType(DataProperty, FunctionalProperty):
            domain = [LearningConcept]
            range = [str]

        class hasSequenceIndex(DataProperty, FunctionalProperty):
            domain = [LearningConcept]
            range = [int]

        class hasFeedback(DataProperty, FunctionalProperty):
            domain = [Misconception]
            range = [str]

        class hasDescription(DataProperty, FunctionalProperty):
            range = [str]

        # ------------------------------------------------------------------
        # 3. Taxonomic hierarchy (asserted) with property constraints
        # ------------------------------------------------------------------
        class Plant(Organism):
            is_a = [isPhotosynthetic.value(True)]

        class Alga(Organism):
            is_a = [isPhotosynthetic.value(True)]

        class Animal(Organism):
            is_a = [isPhotosynthetic.value(False), eats.some(Organism)]

        class Fungus(Organism):
            is_a = [isPhotosynthetic.value(False)]

        class Bacterium(Organism):
            is_a = [isPhotosynthetic.value(False)]

        AllDisjoint([Plant, Alga, Animal, Fungus, Bacterium])

        class Invertebrate(Animal): pass
        class Fish(Animal): pass
        class Amphibian(Animal): pass
        class Bird(Animal): pass
        class Mammal(Animal): pass
        AllDisjoint([Invertebrate, Fish, Amphibian, Bird, Mammal])

        class Woodland(Ecosystem): pass
        class Freshwater(Ecosystem): pass

        # ------------------------------------------------------------------
        # 4. Defined (equivalent) classes: trophic roles are INFERRED
        # ------------------------------------------------------------------
        class Producer(Organism):
            equivalent_to = [Organism & isPhotosynthetic.value(True)]
            comment = ["Defined class: any photosynthetic organism."]

        class Consumer(Organism):
            equivalent_to = [Organism & eats.some(Organism)]

        class PrimaryConsumer(Consumer):
            equivalent_to = [Organism & eats.some(Producer)]

        class SecondaryConsumer(Consumer):
            equivalent_to = [Organism & eats.some(PrimaryConsumer)]

        class TertiaryConsumer(Consumer):
            equivalent_to = [Organism & eats.some(SecondaryConsumer)]

        class QuaternaryConsumer(Consumer):
            equivalent_to = [Organism & eats.some(TertiaryConsumer)]

        class Decomposer(Organism):
            equivalent_to = [Organism & decomposes.some(Organism)]

        # Diet classes use universal restrictions; under the open-world
        # assumption they only classify individuals after local closure.
        class Herbivore(Consumer):
            equivalent_to = [Organism & eats.some(Organism) & eats.only(Producer)]

        class Carnivore(Consumer):
            equivalent_to = [Organism & eats.some(Organism) & eats.only(Animal)]

        class Omnivore(Consumer):
            equivalent_to = [Organism & eats.some(Producer) & eats.some(Animal)]

        class ApexPredator(Consumer):
            equivalent_to = [Animal & eats.some(Animal) & Not(isEatenBy.some(Organism))]
            comment = ["Requires closed-world knowledge of predators; inferred only after local closure."]

        AllDisjoint([Producer, Decomposer])
        AllDisjoint([Herbivore, Carnivore, Omnivore])

        # ------------------------------------------------------------------
        # 5. Individuals: two KS3-appropriate ecosystems
        # ------------------------------------------------------------------
        woodland = Woodland("UKWoodland", label=["UK woodland"])
        pond = Freshwater("UKPond", label=["UK pond"])

        def org(cls, name, lbl, eco, desc):
            o = cls(name, label=[lbl], hasDescription=desc)
            o.livesIn = [eco]
            return o

        # Woodland
        oak = org(Plant, "OakTree", "Oak tree", woodland, "A large tree whose leaves photosynthesise.")
        grass = org(Plant, "Grass", "Grass", woodland, "Low-growing plants that photosynthesise.")
        bramble = org(Plant, "Bramble", "Bramble", woodland, "Thorny shrub producing blackberries.")
        caterpillar = org(Invertebrate, "Caterpillar", "Caterpillar", woodland, "Larva of a moth; feeds on oak leaves.")
        rabbit = org(Mammal, "Rabbit", "Rabbit", woodland, "Grazing mammal.")
        mouse = org(Mammal, "WoodMouse", "Wood mouse", woodland, "Small mammal eating berries, seeds and insects.")
        bluetit = org(Bird, "BlueTit", "Blue tit", woodland, "Small bird that feeds caterpillars to its chicks.")
        fox = org(Mammal, "Fox", "Red fox", woodland, "Opportunistic feeder on rabbits, mice and fruit.")
        owl = org(Bird, "TawnyOwl", "Tawny owl", woodland, "Nocturnal bird of prey.")
        hawk = org(Bird, "Sparrowhawk", "Sparrowhawk", woodland, "Bird of prey specialising in small birds.")
        worm = org(Invertebrate, "Earthworm", "Earthworm", woodland, "Breaks down dead leaves in the soil.")
        fungus = org(Fungus, "Mushroom", "Woodland fungus", woodland, "Fungus that decomposes dead wood and leaves.")

        caterpillar.eats = [oak]
        rabbit.eats = [grass]
        mouse.eats = [bramble, caterpillar]
        bluetit.eats = [caterpillar]
        fox.eats = [rabbit, mouse, bramble]
        owl.eats = [mouse, bluetit]
        hawk.eats = [bluetit]
        worm.decomposes = [oak, grass]
        fungus.decomposes = [oak, rabbit, fox]

        # Pond
        algae = org(Alga, "Algae", "Algae", pond, "Microscopic photosynthetic organisms.")
        pondweed = org(Plant, "Pondweed", "Pondweed", pond, "Submerged aquatic plant.")
        daphnia = org(Invertebrate, "WaterFlea", "Water flea", pond, "Tiny crustacean that filters algae.")
        tadpole = org(Amphibian, "Tadpole", "Tadpole", pond, "Larval frog grazing on algae.")
        mayfly = org(Invertebrate, "MayflyNymph", "Mayfly nymph", pond, "Aquatic insect larva feeding on algae and pondweed.")
        stickleback = org(Fish, "Stickleback", "Stickleback", pond, "Small fish eating water fleas and insect larvae.")
        dragonfly = org(Invertebrate, "DragonflyNymph", "Dragonfly nymph", pond, "Predatory insect larva.")
        perch = org(Fish, "Perch", "Perch", pond, "Predatory freshwater fish.")
        heron = org(Bird, "GreyHeron", "Grey heron", pond, "Wading bird at the top of the pond food web.")
        bacteria = org(Bacterium, "PondBacteria", "Pond bacteria", pond, "Bacteria that decompose dead material in the pond.")

        daphnia.eats = [algae]
        tadpole.eats = [algae]
        mayfly.eats = [algae, pondweed]
        stickleback.eats = [daphnia, mayfly]
        dragonfly.eats = [tadpole, mayfly]
        perch.eats = [stickleback, dragonfly]
        heron.eats = [perch, stickleback]
        bacteria.decomposes = [pondweed, algae, perch]

        # ------------------------------------------------------------------
        # 6. Pedagogical knowledge: concepts, prerequisites, misconceptions
        # ------------------------------------------------------------------
        def concept(name, lbl, idx, qtype, text, prereqs=()):
            c = LearningConcept(name, label=[lbl], hasSequenceIndex=idx,
                                hasQuestionType=qtype, hasLessonText=text)
            c.hasPrerequisite = list(prereqs)
            return c

        c_prod = concept("C_Producers", "Producers", 1, "identify_producer",
                         "Producers make their own food by photosynthesis, using light energy. "
                         "Plants and algae are producers, so every food chain starts with one.")
        c_cons = concept("C_Consumers", "Consumers", 2, "identify_consumer",
                         "Consumers cannot photosynthesise, so they get energy by eating other organisms.",
                         [c_prod])
        c_arrow = concept("C_Arrows", "Arrows and energy flow", 3, "arrow_direction",
                          "In a food chain each arrow points from the organism that is eaten to the organism "
                          "that eats it. The arrow shows the direction in which energy flows.",
                          [c_prod, c_cons])
        c_diet = concept("C_DietTypes", "Herbivores, carnivores and omnivores", 4, "diet_type",
                         "Herbivores eat only producers, carnivores eat only animals and omnivores eat both.",
                         [c_cons])
        c_levels = concept("C_TrophicLevels", "Trophic levels", 5, "trophic_level",
                           "Each step in a food chain is a trophic level: producer, primary consumer, "
                           "secondary consumer, tertiary consumer.", [c_arrow])
        c_decomp = concept("C_Decomposers", "Decomposers", 6, "identify_decomposer",
                           "Decomposers such as fungi, bacteria and earthworms break down dead organisms and "
                           "return nutrients to the soil or water.", [c_cons])
        c_webs = concept("C_FoodWebs", "Food webs", 7, "multi_level",
                         "A food web joins many food chains together. Because an animal can eat several things, "
                         "it can sit at more than one trophic level.", [c_levels, c_diet])
        c_energy = concept("C_EnergyTransfer", "Energy transfer", 8, "energy_transfer",
                           "Only a small fraction of energy (often taught as about 10%) passes to the next trophic "
                           "level; the rest is used for life processes or lost as heat. This limits chain length.",
                           [c_levels])
        c_inter = concept("C_Interdependence", "Interdependence", 9, "what_if",
                          "Organisms in a food web depend on each other. Removing one species can affect "
                          "organisms it is not directly linked to.", [c_webs])

        def misc(name, lbl, concept_, fb):
            m = Misconception(name, label=[lbl], hasFeedback=fb)
            m.addressesConcept = concept_
            return m

        misc("M_ArrowMeansEats", "Arrow means 'eats'", c_arrow,
             "A common mix-up is reading the arrow as 'eats'. The arrow shows where the energy goes, "
             "so it points towards the eater.")
        misc("M_AnimalsProduce", "Animals can be producers", c_prod,
             "Producers must photosynthesise. Animals cannot, so they are never producers.")
        misc("M_ProducersAreConsumers", "Plants feed on soil", c_cons,
             "Plants take in water and minerals from the soil, but their energy comes from light, "
             "so they are producers, not consumers.")
        misc("M_SizeMeansLevel", "Bigger animals are higher up", c_levels,
             "Trophic level depends on what an organism eats, not on its size.")
        misc("M_OneLevelOnly", "Each organism has one level", c_webs,
             "In a food web an organism that eats from different levels occupies more than one trophic level.")
        misc("M_DecomposersOutside", "Decomposers are not part of the web", c_decomp,
             "Decomposers feed on dead material from every level and recycle nutrients, so they are part "
             "of every food web.")
        misc("M_EnergyAccumulates", "Energy builds up along a chain", c_energy,
             "Energy is lost at every step, so less, not more, reaches the top of a chain.")
        misc("M_OnlyDirectEffects", "Only direct links matter", c_inter,
             "Effects spread through the web: an organism can be affected even if it never eats "
             "the species that was removed.")
        misc("M_DietConfusion", "Diet labels mixed up", c_diet,
             "Check every food the organism eats: plants only = herbivore, animals only = carnivore, both = omnivore.")
    return onto


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ecotutor.kb import apply_local_closure

    o = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    o.save(file=str(OUT), format="rdfxml")
    # Second artefact for Protégé: same ontology plus explicit closure axioms,
    # so that HermiT in Protégé can also infer Herbivore/Carnivore/ApexPredator.
    apply_local_closure(o)
    o.save(file=str(OUT.with_name("ecotutor_closed.owl")), format="rdfxml")
    print(f"Saved {OUT}  classes={len(list(o.classes()))} "
          f"object_props={len(list(o.object_properties()))} "
          f"data_props={len(list(o.data_properties()))} "
          f"individuals={len(list(o.individuals()))}")
