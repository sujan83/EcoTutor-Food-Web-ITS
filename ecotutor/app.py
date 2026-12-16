"""EcoTutor - an ontology-based intelligent tutoring system for food chains and
food webs (KS3). Run with:  streamlit run app.py
"""
from __future__ import annotations

import random
import time

import pandas as pd
import streamlit as st

from ecotutor.explain import explain_organism
from ecotutor.kb import ROLE_LABELS, TROPHIC_ORDER, KnowledgeBase
from ecotutor.learner_model import MASTERY, LearnerModel
from ecotutor.pedagogy import recommend, unlocked
from ecotutor.questions import QuestionGenerator
import os

from ecotutor.storage import DB_PATH, Store, valid_nickname
from ecotutor.whatif import remove_species

def DB_PATH_DEFAULT():
    return os.environ.get("ECOTUTOR_DB", str(DB_PATH))


st.set_page_config(page_title="EcoTutor", page_icon="🌿", layout="wide")

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.6rem; max-width: 1150px;}
      .eco-card {background:#FFFFFF; border:1px solid #D5E3CF; border-radius:12px;
                 padding:1rem 1.2rem; margin-bottom:0.8rem;}
      .eco-why {background:#EEF5EA; border-left:4px solid #2E7D4F; border-radius:8px;
                padding:0.7rem 1rem; font-size:0.95rem;}
      .eco-tag {display:inline-block; background:#E3EEDD; color:#1F5135; border-radius:999px;
                padding:2px 10px; margin:2px 4px 2px 0; font-size:0.82rem;}
      .eco-misc {background:#FFF6E5; border-left:4px solid #D98E04; border-radius:8px;
                 padding:0.7rem 1rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

LEVEL_COLOURS = {"Producer": "#8BC34A", "PrimaryConsumer": "#FFE082", "SecondaryConsumer": "#FFB74D",
                 "TertiaryConsumer": "#F06292", "QuaternaryConsumer": "#BA68C8", "Decomposer": "#A1887F"}


# ----------------------------------------------------------------------------
# Cached resources: the ontology is loaded and reasoned ONCE per server process
# ----------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading ontology and running the HermiT reasoner…")
def load_kb() -> KnowledgeBase:
    return KnowledgeBase()


@st.cache_resource
def load_store(db_path: str) -> Store:
    # keyed on the path so a changed ECOTUTOR_DB is honoured (defect found by IT-02)
    return Store(db_path)


kb = load_kb()
store = load_store(str(DB_PATH_DEFAULT()))
S = st.session_state


def new_learner_model() -> LearnerModel:
    return LearnerModel([c["name"] for c in kb.ordered_concepts()])


def sign_in(nick: str) -> None:
    lm = new_learner_model()
    for concept, correct, misc in store.history(nick):  # replay history through BKT
        if concept in lm.mastery:
            lm.observe(concept, bool(correct), misc)
    S.nick, S.lm = nick, lm
    S.gen = QuestionGenerator(kb, seed=random.randrange(10**6))
    S.q, S.result, S.override, S.current = None, None, None, None


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🌿 EcoTutor")
    st.caption("Food chains & food webs · KS3 science")
    if "nick" not in S:
        nick = st.text_input("Choose a nickname (3–20 letters, numbers, _ or -)", key="nick_input",
                             help="Do not use your real name. Only this nickname and your answers are stored.")
        if st.button("Start learning", type="primary"):
            if valid_nickname(nick):
                sign_in(nick)
                st.rerun()
            else:
                st.error("Please use 3–20 letters, numbers, _ or -.")
        st.stop()

    st.success(f"Signed in as **{S.nick}**")
    page = st.radio("Go to", ["Tutor", "Food web explorer", "What-if lab", "My progress",
                              "Ontology inspector"], key="page")
    eco_choice = st.selectbox("Ecosystem for questions", ["Mixed"] + list(kb.ecosystems.values()), key="eco")
    st.progress(S.lm.overall(), text=f"Overall mastery {S.lm.overall():.0%}")
    if st.button("Sign out"):
        for k in list(S.keys()):
            del S[k]
        st.rerun()

eco_key = None if eco_choice == "Mixed" else next(k for k, v in kb.ecosystems.items() if v == eco_choice)


def food_web_dot(eco: str, highlight: dict[str, str] | None = None, removed: str | None = None) -> str:
    highlight = highlight or {}
    lines = ["digraph G {", 'rankdir=BT; bgcolor="transparent"; node [shape=box, style="rounded,filled", '
             'fontname="Helvetica", fontsize=11, color="#4E6B57"]; edge [color="#4E6B57"];']
    for o in kb.in_ecosystem(eco):
        roles = o.trophic_levels or (["Decomposer"] if "Decomposer" in o.roles else [])
        fill = highlight.get(o.name) or LEVEL_COLOURS.get(roles[0] if roles else "", "#EEEEEE")
        style = 'style="rounded,filled,dashed"' if o.name == removed else 'style="rounded,filled"'
        lines.append(f'"{o.name}" [label="{o.label}", fillcolor="{fill}", {style}];')
    for o in kb.in_ecosystem(eco):
        for prey in o.eats:
            lines.append(f'"{prey}" -> "{o.name}";')
        for d in o.decomposes:
            lines.append(f'"{d}" -> "{o.name}" [style=dotted, color="#A1887F", arrowsize=0.6];')
    lines.append("}")
    return "\n".join(lines)


def legend():
    st.markdown(" ".join(
        f'<span class="eco-tag" style="background:{c}">{ROLE_LABELS[r].capitalize()}</span>'
        for r, c in LEVEL_COLOURS.items()) + " &nbsp;<small>Arrows show the direction of energy flow. "
        "Colour = lowest trophic level; dotted = decomposition.</small>", unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Tutor page
# ----------------------------------------------------------------------------
def page_tutor():
    st.title("Tutor")
    concepts = kb.concepts
    rec = recommend(concepts, S.lm, S.current)
    if S.q is None:
        target = S.override or rec.concept
        if target is None:
            st.balloons()
            st.success(rec.reason)
            return
        S.current = target
        t0 = time.perf_counter()
        S.q = S.gen.generate(target, eco_key)
        S.q_latency = time.perf_counter() - t0
        S.result = None

    concept = concepts[S.current]
    kind = "Step back to strengthen a prerequisite" if rec.kind == "remediate" and rec.concept == S.current else "Why this topic?"
    left, right = st.columns([3, 2], gap="large")
    with right:
        st.markdown(f'<div class="eco-why"><b>{kind}</b><br>{rec.reason if not S.override else "You chose this topic yourself."}</div>',
                    unsafe_allow_html=True)
        with st.expander(f"📘 Mini-lesson: {concept['label']}", expanded=S.lm.attempts[S.current] == 0):
            st.write(concept["lesson"])
        options = [c for c in unlocked(concepts, S.lm)]
        pick = st.selectbox("Or choose any unlocked topic", ["Let EcoTutor decide"] +
                            [concepts[c]["label"] for c in sorted(options, key=lambda c: concepts[c]["index"])],
                            key="topic_pick")
        chosen = None if pick == "Let EcoTutor decide" else next(c for c in options if concepts[c]["label"] == pick)
        if chosen != S.override:
            S.override, S.q = chosen, None
            st.rerun()
        m = S.lm.mastery[S.current]
        st.metric(f"Mastery: {concept['label']}", f"{m:.0%}", help="Bayesian Knowledge Tracing estimate; 95% = mastered")

    with left:
        q = S.q
        st.markdown(f'<span class="eco-tag">{concept["label"]}</span>'
                    f'<span class="eco-tag">{kb.ecosystems[q.ecosystem]}</span>', unsafe_allow_html=True)
        with st.form("answer_form", clear_on_submit=False):
            choice = st.radio(q.prompt, q.options, index=None, key=f"radio_{id(q)}")
            submitted = st.form_submit_button("Check answer", type="primary", disabled=S.result is not None)
        if submitted:
            if choice is None:
                st.warning("Choose an answer first.")
            else:
                ok, misc = q.check(choice)
                before, after = S.lm.observe(q.concept, ok, misc)
                store.log(S.nick, q.concept, ok, misc, before, after)
                S.result = dict(ok=ok, misc=misc, before=before, after=after, choice=choice)
                st.rerun()

        if S.result:
            r = S.result
            if r["ok"]:
                st.success(f"✅ Correct! {q.explanation}")
            else:
                st.error(f"❌ Not quite — the answer is **{q.correct}**. {q.explanation}")
                if r["misc"]:
                    mc = kb.misconceptions[r["misc"]]
                    st.markdown(f'<div class="eco-misc"><b>Possible misconception: {mc["label"]}</b><br>'
                                f'{mc["feedback"]}</div>', unsafe_allow_html=True)
            st.caption(f"Mastery of {concept['label']}: {r['before']:.0%} → {r['after']:.0%}")
            with st.expander("Show the reasoning (teacher view)"):
                st.code(q.axiom or "—", language=None)
                st.caption("The answer and explanation were generated from the reasoned OWL ontology, "
                           f"not a stored answer key. Question generated in {S.q_latency * 1000:.1f} ms.")
            if st.button("Next question ➜", type="primary"):
                S.q, S.result = None, None
                st.rerun()


# ----------------------------------------------------------------------------
def page_explorer():
    st.title("Food web explorer")
    eco = st.selectbox("Ecosystem", list(kb.ecosystems), format_func=kb.ecosystems.get, key="ex_eco")
    legend()
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.graphviz_chart(food_web_dot(eco), width="stretch")
    with c2:
        orgs = kb.in_ecosystem(eco)
        name = st.selectbox("Pick an organism", [o.name for o in orgs],
                            format_func=lambda n: kb.organisms[n].label, key="ex_org")
        o = kb.organisms[name]
        st.markdown(f"**{o.label}** · {o.group.lower()}  \n{o.description}")
        st.markdown(" ".join(f'<span class="eco-tag">{ROLE_LABELS[r]}</span>' for r in
                             (TROPHIC_ORDER + ["Herbivore", "Carnivore", "Omnivore", "Decomposer", "ApexPredator"])
                             if r in o.roles), unsafe_allow_html=True)
        st.caption("Roles above were inferred by the reasoner, not typed in by hand. Why?")
        for e in explain_organism(kb, name):
            with st.expander(ROLE_LABELS[e["role"]].capitalize()):
                st.write(e["learner"])
                st.code(e["axiom"], language=None)


def page_whatif():
    st.title("What-if lab")
    st.write("Remove a species and see how the effect spreads through the web.")
    eco = st.selectbox("Ecosystem", list(kb.ecosystems), format_func=kb.ecosystems.get, key="wi_eco")
    orgs = [o for o in kb.in_ecosystem(eco) if "Decomposer" not in o.roles]
    sp = st.selectbox("Species to remove", [o.name for o in orgs],
                      format_func=lambda n: kb.organisms[n].label, key="wi_sp")
    guess = st.multiselect("Predict first: which organisms will lose some energy?",
                           [o.name for o in orgs if o.name != sp], format_func=lambda n: kb.organisms[n].label,
                           key="wi_guess")
    if st.button("Remove it", type="primary"):
        S.wi = remove_species(kb, sp)
        S.wi_prediction = list(guess)  # distinct from widget key (defect found in UI testing)
    if "wi" in S and S.wi.removed == sp:
        r = S.wi
        hl = {sp: "#E57373"}
        hl.update({n: "#FFCC80" for n in r.direct + r.indirect})
        hl.update({n: "#EF9A9A" for n in r.at_risk})
        c1, c2 = st.columns([3, 2], gap="large")
        with c1:
            st.graphviz_chart(food_web_dot(eco, hl, removed=sp), width="stretch")
            st.caption("Red: removed / at risk of starving · orange: loses some energy")
        with c2:
            lab = lambda xs: ", ".join(kb.label(x) for x in xs) or "none"  # noqa: E731
            st.markdown(f"**Directly affected (ate it):** {lab(r.direct)}")
            st.markdown(f"**Indirectly affected (energy passed through others):** {lab(r.indirect)}")
            st.markdown(f"**At risk – lose every food source:** {lab(r.at_risk)}")
            st.markdown(f"**May increase (no longer eaten by it):** {lab(r.released_prey)}")
            truth = set(r.direct + r.indirect)
            got = set(S.wi_prediction)
            st.info(f"Your prediction found {len(got & truth)} of {len(truth)} affected organisms"
                    + (f"; {len(got - truth)} you picked are not connected." if got - truth else "."))
            if set(r.indirect) - got:
                st.markdown(f'<div class="eco-misc">{kb.misconceptions["M_OnlyDirectEffects"]["feedback"]}</div>',
                            unsafe_allow_html=True)


def page_progress():
    st.title("My progress")
    lm = S.lm
    total = sum(lm.attempts.values())
    hist = store.history(S.nick)
    acc = (sum(c for _, c, _ in hist) / len(hist)) if hist else 0
    m1, m2, m3 = st.columns(3)
    m1.metric("Overall mastery", f"{lm.overall():.0%}")
    m2.metric("Questions answered", total)
    m3.metric("Accuracy", f"{acc:.0%}")
    rows = [{"Concept": c["label"], "Mastery": lm.mastery[c["name"]], "Attempts": lm.attempts[c["name"]],
             "Status": "Mastered" if lm.is_mastered(c["name"]) else
             ("Unlocked" if c["name"] in unlocked(kb.concepts, lm) else "Locked")}
            for c in kb.ordered_concepts()]
    df = pd.DataFrame(rows)
    st.subheader("Mastery by concept")
    st.bar_chart(df.set_index("Concept")["Mastery"], horizontal=True, height=320, color="#2E7D4F")
    st.dataframe(df.style.format({"Mastery": "{:.0%}"}), hide_index=True, width="stretch")
    st.subheader("Learning pathway")
    lines = ['digraph P { rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", '
             'fontname="Helvetica", fontsize=10];']
    for c in kb.ordered_concepts():
        n = c["name"]
        fill = "#81C784" if lm.is_mastered(n) else ("#FFF59D" if n in unlocked(kb.concepts, lm) else "#E0E0E0")
        lines.append(f'"{n}" [label="{c["label"]}\\n{lm.mastery[n]:.0%}", fillcolor="{fill}"];')
        for p in c["prereqs"]:
            lines.append(f'"{p}" -> "{n}";')
    lines.append("}")
    st.graphviz_chart("\n".join(lines), width="stretch")
    st.caption("Green = mastered · yellow = unlocked · grey = locked until prerequisites are mastered")
    st.subheader("Misconceptions detected")
    if lm.misconceptions:
        st.dataframe(pd.DataFrame([{"Misconception": kb.misconceptions[m]["label"], "Times": n,
                                    "Advice": kb.misconceptions[m]["feedback"]}
                                   for m, n in sorted(lm.misconceptions.items(), key=lambda x: -x[1])]),
                     hide_index=True, width="stretch")
    else:
        st.write("None yet.")
    if st.button("Delete my data"):
        store.delete_learner(S.nick)
        S.lm = new_learner_model()
        st.success("Your answers have been deleted.")


def page_inspector():
    st.title("Ontology inspector")
    st.caption("Teacher / developer view of the knowledge base the tutor is reasoning over.")
    o = kb.onto
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Consistent", "Yes" if kb.consistent else "No")
    c2.metric("Classes", len(list(o.classes())))
    c3.metric("Properties", len(list(o.object_properties())) + len(list(o.data_properties())))
    c4.metric("Individuals", len(list(o.individuals())))
    st.write("Reasoning time (HermiT): " + ", ".join(f"{k.replace('_s', '')} {v:.2f} s" for k, v in kb.timings.items()))
    st.subheader("Inferred class axioms")
    st.code("\n".join(kb.inferred_subclasses), language=None)
    st.subheader("Inferred classification of individuals")
    st.dataframe(pd.DataFrame([{"Organism": x.label, "Group": x.group, "Ecosystem": kb.ecosystems[x.ecosystem],
                                "Inferred roles": ", ".join(ROLE_LABELS[r] for r in sorted(x.roles))}
                               for x in sorted(kb.organisms.values(), key=lambda x: (x.ecosystem, x.label))]),
                 hide_index=True, width="stretch")
    st.subheader("SPARQL over the reasoned graph")
    st.code("SELECT ?x ?y WHERE { ?x eco:eats ?y . ?y rdf:type/rdfs:subClassOf* eco:Producer . }",
            language="sparql")
    st.dataframe(pd.DataFrame(kb.sparql_primary, columns=["?x (consumer)", "?y (producer)"]),
                 hide_index=True)


{"Tutor": page_tutor, "Food web explorer": page_explorer, "What-if lab": page_whatif,
 "My progress": page_progress, "Ontology inspector": page_inspector}[page]()
