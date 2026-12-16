# EcoTutor 🌱
### An Ontology-Based Intelligent Tutoring System for Food Chains and Food Webs

EcoTutor is an ontology-based Intelligent Tutoring System (ITS) developed to help Key Stage 3 (KS3) learners aged 11–14 understand food chains, food webs, trophic levels and ecological relationships.

The system integrates Semantic Web technologies and artificial intelligence techniques to deliver adaptive learning, personalised feedback and explainable reasoning.

## 🎯 Project Objectives

- Represent ecological knowledge using an OWL 2 ontology.
- Apply automated reasoning to identify ecological relationships.
- Generate ontology-driven questions and explanations.
- Estimate learner knowledge using Bayesian Knowledge Tracing.
- Identify possible misconceptions through incorrect responses.
- Recommend personalised learning pathways.
- Simulate the effects of removing organisms from food webs.

## 🚀 Key Features

| Feature | Description |
|---|---|
| Ontology reasoning | OWL 2 ontology with HermiT reasoner |
| Question generation | Questions derived from the knowledge base |
| Explainable feedback | Reasoning-based explanations |
| Learner modelling | Bayesian Knowledge Tracing |
| Adaptive learning | Prerequisite-based recommendations |
| Misconception diagnosis | Identification of predefined misconceptions |
| Food Web Explorer | Woodland and pond ecosystem exploration |
| What-if simulation | Investigating species removal |
| Progress dashboard | Monitoring learner mastery |

## 🧠 Technologies Used

- Python
- Streamlit
- OWL 2 / RDF/XML
- Owlready2
- HermiT Reasoner
- Protégé
- Bayesian Knowledge Tracing
- SQLite
- pytest

## 📂 Project Structure

The repository contains the Streamlit application, tutoring engine, ontology files, scripts, automated tests and project documentation.

## 🧬 Ontology Versions

Two ontology versions are included:

- `ecotutor.owl` – ontology using the Open World Assumption.
- `ecotutor_closed.owl` – ontology extended with closure axioms.

Both versions support investigation of the effects of closure assumptions on ontology classification and reasoning.

## ⚙️ Installation and Execution

### Requirements

- Python version compatible with the project dependencies.
- Java runtime compatible with HermiT.
- Git.

### Clone the repository

```bash
git clone https://github.com/sujan83/EcoTutor-Food-Web-ITS.git
```

### Enter the application directory

```bash
cd EcoTutor-Food-Web-ITS/ecotutor
```

### Create a virtual environment

```bash
python -m venv .venv
```

### Activate on Windows

```bash
.venv\Scripts\activate
```

### Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Run EcoTutor

```bash
python -m streamlit run app.py
```

Open the local URL displayed in your terminal.

## 🧪 Testing

EcoTutor includes automated tests covering ontology validation, learner modelling, reasoning-related functionality and application behaviour.

Run the tests using:

```bash
python -m pytest -v
```

The accompanying academic report records 44 passing tests in its final recorded test run. Re-run the tests to verify the current repository version.


## ⚠️ Limitations

EcoTutor is an academic prototype. Automated testing provides evidence of software functionality but does not establish improved learning outcomes. Further usability evaluation and testing with representative KS3 learners are required.

## 🔮 Future Improvements

- Conduct usability studies with KS3 learners.
- Evaluate educational effectiveness.
- Improve adaptive feedback and misconception diagnosis.
- Extend ecological knowledge and ecosystem coverage.
- Investigate secure online deployment.

## 👨‍💻 Repository

**GitHub:** https://github.com/sujan83/EcoTutor-Food-Web-ITS

