"""EcoTutor test suite: ontology validation, unit, integration and performance tests.

Run:  pytest -v
Each test docstring starts with its test-case ID, which the report's test
tables refer to.
"""
import os
import time
from pathlib import Path

import pytest
from owlready2 import OwlReadyInconsistentOntologyError, World, sync_reasoner_hermit

from ecotutor.kb import KnowledgeBase
from ecotutor.learner_model import MASTERY, BKTParams, LearnerModel, bkt_update
from ecotutor.pedagogy import recommend
from ecotutor.questions import QuestionGenerator
from ecotutor.storage import Store, valid_nickname
from ecotutor.whatif import remove_species

ROOT = Path(__file__).resolve().parents[1]
OWL = ROOT / "ontology" / "ecotutor.owl"


@pytest.fixture(scope="session")
def kb():
    return KnowledgeBase(OWL)


# ---------------------------------------------------------------- ontology
def test_ov01_consistent(kb):
    """OV-01 Ontology loads and HermiT finds it consistent."""
    assert kb.consistent


def test_ov02_inferred_taxonomy(kb):
    """OV-02 Reasoner infers Plant ⊑ Producer and Alga ⊑ Producer (not asserted)."""
    assert "Plant ⊑ Producer" in kb.inferred_subclasses
    assert "Alga ⊑ Producer" in kb.inferred_subclasses


@pytest.mark.parametrize("name,role", [
    ("Grass", "Producer"), ("Rabbit", "PrimaryConsumer"), ("BlueTit", "SecondaryConsumer"),
    ("Sparrowhawk", "TertiaryConsumer"), ("GreyHeron", "QuaternaryConsumer"),
    ("Earthworm", "Decomposer"), ("PondBacteria", "Decomposer")])
def test_ov03_trophic_classification(kb, name, role):
    """OV-03 Individuals are classified into the correct trophic class by the reasoner."""
    assert role in kb.organisms[name].roles


def test_ov04_multi_level_fox(kb):
    """OV-04 The fox is inferred to be a primary, secondary AND tertiary consumer."""
    assert kb.organisms["Fox"].trophic_levels == ["PrimaryConsumer", "SecondaryConsumer", "TertiaryConsumer"]


@pytest.mark.parametrize("name,diet", [("Rabbit", "Herbivore"), ("BlueTit", "Carnivore"),
                                       ("Fox", "Omnivore"), ("WoodMouse", "Omnivore")])
def test_ov05_diet_after_closure(kb, name, diet):
    """OV-05 Universal-restriction classes classify individuals after local closure."""
    assert diet in kb.organisms[name].roles


def test_ov06_open_world_does_not_infer_herbivore():
    """OV-06 Without closure axioms, OWA prevents the Herbivore inference (documents the design choice)."""
    w = World()
    o = w.get_ontology(str(OWL)).load()
    with o:
        sync_reasoner_hermit(w, debug=0)
    assert o.Herbivore not in o.Rabbit.INDIRECT_is_a


def test_ov07_apex_predators(kb):
    """OV-07 Apex predators are exactly those animals nothing eats."""
    apex = {n for n, o in kb.organisms.items() if "ApexPredator" in o.roles}
    assert apex == {"Fox", "TawnyOwl", "Sparrowhawk", "GreyHeron"}


def test_ov08_transitive_energy(kb):
    """OV-08 Transitive energyFlowsTo links algae to the heron through intermediaries."""
    assert "GreyHeron" in kb.organisms["Algae"].energy_to
    assert "GreyHeron" not in kb.organisms["Algae"].eaten_by


def test_ov09_inconsistency_detected():
    """OV-09 Asserting that an animal photosynthesises makes the ontology inconsistent."""
    w = World()
    o = w.get_ontology(str(OWL)).load()
    with o:
        o.Rabbit.isPhotosynthetic = True
        with pytest.raises(OwlReadyInconsistentOntologyError):
            sync_reasoner_hermit(w, debug=0)


def test_ov10_sparql_uses_inferred_types(kb):
    """OV-10 SPARQL over the reasoned graph returns consumers of inferred producers."""
    assert ("Rabbit", "Grass") in kb.sparql_primary
    assert ("WaterFlea", "Algae") in kb.sparql_primary


def test_ov11_every_concept_has_prereq_dag(kb):
    """OV-11 Prerequisite graph is acyclic and every concept has a question type."""
    seen, order = set(), [c["name"] for c in kb.ordered_concepts()]
    for c in order:
        assert set(kb.concepts[c]["prereqs"]) <= seen
        assert kb.concepts[c]["qtype"]
        seen.add(c)


# ---------------------------------------------------------------- learner model
def test_lm01_bkt_correct_increases():
    """LM-01 A correct answer increases P(L); a wrong answer decreases it (from 0.5)."""
    assert bkt_update(0.5, True) > 0.5
    assert bkt_update(0.5, False) < 0.5


def test_lm02_bkt_known_value():
    """LM-02 BKT update matches the hand-calculated value 0.5526 from P(L0)=0.2."""
    assert bkt_update(0.2, True) == pytest.approx(0.5526, abs=1e-4)


def test_lm03_three_correct_reach_mastery():
    """LM-03 Three consecutive correct answers reach the 0.95 mastery threshold."""
    lm = LearnerModel(["C"])
    for _ in range(3):
        lm.observe("C", True)
    assert lm.is_mastered("C")


def test_lm04_invalid_params():
    """LM-04 Degenerate BKT parameters are rejected."""
    with pytest.raises(ValueError):
        BKTParams(p_slip=0.6, p_guess=0.5)


# ---------------------------------------------------------------- pedagogy
def test_pd01_starts_with_producers(kb):
    """PD-01 A new learner is directed to the only prerequisite-free concept."""
    lm = LearnerModel(list(kb.concepts))
    assert recommend(kb.concepts, lm).concept == "C_Producers"


def test_pd02_locked_until_prereqs(kb):
    """PD-02 Food webs stays locked until its prerequisites are mastered."""
    lm = LearnerModel(list(kb.concepts))
    for c in ["C_Producers", "C_Consumers", "C_Arrows"]:
        lm.mastery[c] = 0.99
    assert recommend(kb.concepts, lm).concept != "C_FoodWebs"


def test_pd03_remediation(kb):
    """PD-03 Two consecutive errors trigger a step back to the weakest prerequisite."""
    lm = LearnerModel(list(kb.concepts))
    lm.mastery.update({"C_Producers": 0.96, "C_Consumers": 0.96, "C_Arrows": 0.96, "C_TrophicLevels": 0.5})
    lm.mastery["C_Arrows"] = 0.40  # weakened by later errors
    lm.streak_wrong["C_TrophicLevels"] = 2
    rec = recommend(kb.concepts, lm, current="C_TrophicLevels")
    assert rec.kind == "remediate" and rec.concept == "C_Arrows"


def test_pd04_completion(kb):
    """PD-04 When all concepts are mastered the tutor reports completion."""
    lm = LearnerModel(list(kb.concepts))
    for c in lm.mastery:
        lm.mastery[c] = 0.99
    assert recommend(kb.concepts, lm).kind == "complete"


# ---------------------------------------------------------------- questions & feedback
def test_qg01_all_generators_valid(kb):
    """QG-01 594 generated questions: correct option present, options unique, tags only on distractors."""
    g = QuestionGenerator(kb, seed=7)
    for c in kb.concepts:
        for eco in kb.ecosystems:
            for _ in range(33):
                q = g.generate(c, eco)
                assert q.correct in q.options
                assert len(set(q.options)) == len(q.options)
                assert q.correct not in q.misconception_for
                assert q.explanation


def test_qg02_arrow_misconception_diagnosed(kb):
    """QG-02 Choosing the reversed arrow is diagnosed as M_ArrowMeansEats."""
    q = QuestionGenerator(kb, seed=3).generate("C_Arrows", "UKWoodland")
    wrong = next(o for o in q.options if o != q.correct and "→" in o)
    ok, misc = q.check(wrong)
    assert not ok and misc == "M_ArrowMeansEats"


def test_qg03_answers_agree_with_reasoner(kb):
    """QG-03 Diet-type answers always equal the reasoner's classification."""
    g = QuestionGenerator(kb, seed=11)
    for _ in range(50):
        q = g.generate("C_DietTypes")
        org = next(o for o in kb.organisms.values() if f"the {o.label.lower()} eats" in q.prompt)
        assert q.correct in org.roles


# ---------------------------------------------------------------- what-if
def test_wi01_remove_caterpillar(kb):
    """WI-01 Removing caterpillars: blue tit and sparrowhawk lose every food source."""
    r = remove_species(kb, "Caterpillar")
    assert set(r.direct) == {"BlueTit", "WoodMouse"}
    assert {"Sparrowhawk", "TawnyOwl", "Fox"} <= set(r.indirect)
    assert set(r.at_risk) == {"BlueTit", "Sparrowhawk"}


def test_wi02_remove_producer(kb):
    """WI-02 Removing algae affects every pond consumer directly or indirectly."""
    r = remove_species(kb, "Algae")
    assert {"GreyHeron", "Perch", "Stickleback"} <= set(r.indirect)


# ---------------------------------------------------------------- storage / security
@pytest.mark.parametrize("nick,ok", [("eco_kid1", True), ("ab", False), ("Robert'); DROP TABLE events;--", False),
                                     ("x" * 21, False), ("Year-8_B", True)])
def test_sc01_nickname_validation(nick, ok):
    """SC-01 Nickname whitelist rejects short, long and injection-style inputs."""
    assert valid_nickname(nick) is ok


def test_sc02_store_roundtrip_and_delete(tmp_path):
    """SC-02 Events persist, are isolated per learner, and can be deleted (right to erasure)."""
    s = Store(tmp_path / "t.db")
    s.log("learner_a", "C_Producers", True, None, 0.2, 0.55)
    s.log("learner_b", "C_Producers", False, "M_AnimalsProduce", 0.2, 0.18)
    assert len(s.history("learner_a")) == 1
    s.delete_learner("learner_a")
    assert s.history("learner_a") == [] and len(s.history("learner_b")) == 1


# ---------------------------------------------------------------- integration (UI ↔ ontology)
def test_it01_app_end_to_end(tmp_path):
    """IT-01 Streamlit app: sign in, answer correctly, mastery rises, every page renders."""
    from streamlit.testing.v1 import AppTest
    os.environ["ECOTUTOR_DB"] = str(tmp_path / "app.db")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180).run()
    at.sidebar.text_input[0].input("it_tester").run()
    at.sidebar.button[0].click().run()
    q = at.session_state["q"]
    at.radio[0].set_value(q.correct)
    at.button[0].click().run()
    res = at.session_state["result"]
    assert res["ok"] and res["after"] > res["before"]
    for page in ["Food web explorer", "What-if lab", "My progress", "Ontology inspector"]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, page


def test_it02_progress_replayed_on_sign_in(tmp_path):
    """IT-02 Mastery is rebuilt from stored history when a learner signs in again."""
    from streamlit.testing.v1 import AppTest
    os.environ["ECOTUTOR_DB"] = str(tmp_path / "replay.db")
    Store(tmp_path / "replay.db").log("returner", "C_Producers", True, None, 0.2, 0.55)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180).run()
    at.sidebar.text_input[0].input("returner").run()
    at.sidebar.button[0].click().run()
    assert at.session_state["lm"].mastery["C_Producers"] == pytest.approx(0.5526, abs=1e-3)


# ---------------------------------------------------------------- performance
def test_pf01_question_latency(kb):
    """PF-01 Mean question generation time is under 50 ms (reasoning is done once at start-up)."""
    g = QuestionGenerator(kb, seed=5)
    t0 = time.perf_counter()
    n = 0
    for c in kb.concepts:
        for _ in range(20):
            g.generate(c)
            n += 1
    assert (time.perf_counter() - t0) / n < 0.05


def test_pf02_startup_reasoning_time(kb):
    """PF-02 Both reasoning passes complete in under 10 s on a standard machine."""
    assert kb.timings["open_world_reasoning_s"] + kb.timings["closed_world_reasoning_s"] < 10


def test_it03_whatif_button(tmp_path):
    """IT-03 What-if lab: predicting and pressing 'Remove it' renders results without error."""
    from streamlit.testing.v1 import AppTest
    os.environ["ECOTUTOR_DB"] = str(tmp_path / "wi.db")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180).run()
    at.sidebar.text_input[0].input("wi_tester").run()
    at.sidebar.button[0].click().run()
    at.sidebar.radio[0].set_value("What-if lab").run()
    at.selectbox(key="wi_sp").set_value("Caterpillar").run()
    at.multiselect(key="wi_guess").set_value(["BlueTit"]).run()
    next(b for b in at.button if b.label == "Remove it").click().run()
    assert not at.exception
    assert at.session_state["wi"].at_risk == ["BlueTit", "Sparrowhawk"]
