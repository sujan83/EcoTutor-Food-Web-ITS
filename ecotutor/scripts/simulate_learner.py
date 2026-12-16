"""Drive the real app (Streamlit AppTest) as a scripted test learner.

Answers are chosen by a fixed-seed policy (75% correct; otherwise a distractor
that is tagged with a misconception where one exists). This produces a
reproducible learner history for screenshots and integration testing. It is
NOT evidence of learning by real users.
"""
import os, random, sys
from streamlit.testing.v1 import AppTest

nick = sys.argv[1] if len(sys.argv) > 1 else "test_learner"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
p_correct = float(sys.argv[3]) if len(sys.argv) > 3 else 0.75
rng = random.Random(42)
at = AppTest.from_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app.py"), default_timeout=180).run()
at.sidebar.text_input[0].input(nick).run()
at.sidebar.button[0].click().run()
log = []
for i in range(n):
    q = at.session_state["q"]
    if q is None:
        break
    if rng.random() < p_correct:
        ans = q.correct
    else:
        tagged = list(q.misconception_for) or [o for o in q.options if o != q.correct]
        ans = rng.choice(tagged)
    at.radio[0].set_value(ans)
    at.button[0].click().run()
    r = at.session_state["result"]
    log.append((q.concept, r["ok"], r["misc"], round(r["before"], 3), round(r["after"], 3)))
    nxt = [b for b in at.button if b.label.startswith("Next question")]
    nxt[0].click().run()
for row in log:
    print(row)
lm = at.session_state["lm"]
print({k: round(v, 2) for k, v in lm.mastery.items()})
