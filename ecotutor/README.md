# EcoTutor – ontology-based ITS for food chains and food webs (KS3)

EcoTutor teaches food chains and food webs to learners aged 11–14. Its domain
and pedagogical knowledge live in an OWL 2 ontology (`ontology/ecotutor.owl`).
The HermiT reasoner classifies organisms into trophic roles. A Streamlit
interface then generates questions, explanations and adaptive pathways from
those inferences.

## Folder structure
```
ecotutor/
├── app.py                    Streamlit UI (5 pages)
├── ecotutor/
│   ├── kb.py                 ontology loading, HermiT reasoning, local closure, SPARQL
│   ├── questions.py          9 ontology-driven question generators + misconception tags
│   ├── explain.py            derivation-chain explanations (learner + axiom layers)
│   ├── learner_model.py      Bayesian Knowledge Tracing
│   ├── pedagogy.py           prerequisite-based adaptive pathway + remediation
│   ├── whatif.py             species-removal simulation
│   └── storage.py            pseudonymous SQLite event log
├── ontology/
│   ├── ecotutor.owl          open-world ontology (open in Protégé)
│   └── ecotutor_closed.owl   same + closure axioms (Protégé infers Herbivore etc.)
├── scripts/                  build_ontology.py, simulate_learner.py, screenshots.py, make_charts.py
├── tests/test_ecotutor.py    44 automated tests
├── requirements.txt, packages.txt (Java for HermiT on Streamlit Cloud)
└── .streamlit/config.toml    theme
```

## Install and run
Requirements: Python 3.10+ and **Java 8+** (HermiT runs on the JVM; check with `java -version`).
```
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/build_ontology.py   # optional: regenerates the .owl files
streamlit run app.py               # opens http://localhost:8501
pytest -v                          # runs the 44 tests
```

## Open the ontology in Protégé
1. Protégé 5.x → File → Open → `ontology/ecotutor.owl`.
2. Reasoner → HermiT → Start reasoner.
3. Check *Entities → Classes (inferred)*: Plant and Alga move under Producer. Check
   *Individuals*: Fox shows Primary/Secondary/TertiaryConsumer.
4. Open `ecotutor_closed.owl` and run HermiT again. Rabbit is then inferred as a
   Herbivore, and the Grey heron as an ApexPredator.

## Deploy (Streamlit Community Cloud)
Push the repository to GitHub, then create a new app with `app.py` as the entry point.
`packages.txt` installs Java and `requirements.txt` pins the Python packages.
No secrets are required.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `java: not found` / reasoner error | Install a JRE (e.g. `sudo apt install default-jre`, or Temurin on Windows/macOS) and restart the terminal |
| `OwlReadyInconsistentOntologyError` | An edit made the ontology contradictory (e.g. an Animal with `isPhotosynthetic true`). Run HermiT in Protégé and use *Explain inconsistency* |
| Slow first load (~2 s) | Expected: reasoning runs once per server process and is then cached |
| Port in use | `streamlit run app.py --server.port 8502` |
| Want to reset progress | Delete `data/ecotutor.db` or use *My progress → Delete my data* |
