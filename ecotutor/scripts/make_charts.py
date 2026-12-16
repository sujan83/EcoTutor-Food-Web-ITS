import ast, datetime as dt
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as md
OUT = "docs/figures/"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})

# ---------- Gantt
tasks = [
 ("S0", "Brief analysis, topic switch & scoping", "2026-11-16", "2026-11-20", "Plan"),
 ("S1", "Literature search & ITS comparison", "2026-11-18", "2026-11-29", "Research"),
 ("S1", "Knowledge acquisition (KS3 PoS, misconceptions)", "2026-11-21", "2026-11-27", "Ontology"),
 ("S2", "Ontology design & Protégé validation", "2026-11-24", "2026-12-03", "Ontology"),
 ("S2", "KB layer + reasoning (Owlready2/HermiT)", "2026-11-30", "2026-12-04", "Build"),
 ("S3", "Question & explanation generators", "2026-12-02", "2026-12-07", "Build"),
 ("S3", "Learner model (BKT) + adaptive pathway", "2026-12-04", "2026-12-08", "Build"),
 ("S4", "Streamlit UI, What-if lab, dashboard", "2026-12-06", "2026-12-10", "Build"),
 ("S4", "Automated tests, defects, screenshots", "2026-12-08", "2026-12-11", "Test"),
 ("S5", "Peer usability study (SUS) + deployment", "2026-12-11", "2026-12-14", "Test"),
 ("S5", "Report writing & figure production", "2026-11-25", "2026-12-15", "Report"),
 ("S5", "Rubric audit, references, submission", "2026-12-15", "2026-12-17", "Report"),
]
cols = {"Plan": "#90A4AE", "Research": "#7E57C2", "Ontology": "#26A69A", "Build": "#2E7D4F", "Test": "#F9A825", "Report": "#5C6BC0"}
fig, ax = plt.subplots(figsize=(10, 4.6))
for i, (s, name, a, b, k) in enumerate(tasks):
    a, b = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    ax.barh(i, (b - a).days + 1, left=md.date2num(a), color=cols[k], height=0.6)
    ax.text(md.date2num(b) + 1.3, i, s, va="center", fontsize=7.5, color="#555")
ms = [("M1 Scope agreed", "2026-11-20"), ("M2 Ontology validated", "2026-12-03"), ("M3 Feature-complete", "2026-12-10"),
      ("M4 Evaluation done", "2026-12-14"), ("M5 Submit 12:00", "2026-12-17")]
for n, d in ms:
    x = md.date2num(dt.date.fromisoformat(d)) + 1
    ax.axvline(x, color="#C62828", ls=":", lw=1)
    ax.text(x, -1.1, n.split(" ")[0], rotation=0, fontsize=8, color="#C62828", ha="center", fontweight="bold")
ax.set_yticks(range(len(tasks))); ax.set_yticklabels([t[1] for t in tasks]); ax.invert_yaxis()
ax.xaxis.set_major_locator(md.WeekdayLocator(byweekday=0)); ax.xaxis.set_major_formatter(md.DateFormatter("%d %b"))
ax.set_ylim(len(tasks) - 0.4, -1.6)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=c, label=k) for k, c in cols.items()], ncol=6, fontsize=7.5, loc="lower center", bbox_to_anchor=(0.45, -0.22), frameon=False)
ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="x", color="#eee")
plt.tight_layout(); plt.savefig(OUT + "gantt.png", dpi=200); plt.close()

# ---------- methodology (iterative sprints)
fig, ax = plt.subplots(figsize=(9, 2.6)); ax.axis("off")
stages = ["Sprint 0\nScope &\nrequirements", "Sprint 1\nKnowledge\nacquisition", "Sprint 2\nOntology\n(Protégé + HermiT)", "Sprint 3\nTutoring\nengine", "Sprint 4\nUI &\nintegration", "Sprint 5\nEvaluation &\nreport"]
for i, s in enumerate(stages):
    ax.add_patch(plt.Rectangle((i * 1.55, 0.3), 1.3, 1.1, fc=["#ECEFF1", "#EDE7F6", "#E0F2F1", "#E8F5E9", "#E8F5E9", "#FFF8E1"][i], ec="#4E6B57", lw=1))
    ax.text(i * 1.55 + 0.65, 0.85, s, ha="center", va="center", fontsize=8.5)
    if i < len(stages) - 1:
        ax.annotate("", xy=((i + 1) * 1.55, 0.85), xytext=(i * 1.55 + 1.3, 0.85), arrowprops=dict(arrowstyle="->", color="#4E6B57"))
ax.annotate("", xy=(2.5, 0.28), xytext=(8.3, 0.28), arrowprops=dict(arrowstyle="->", color="#C62828", connectionstyle="arc3,rad=-0.25", ls="--"))
ax.text(5.4, -0.25, "Sprint review: test results and defects feed back into ontology and engine", ha="center", fontsize=8, color="#C62828")
ax.set_xlim(-0.1, 9.2); ax.set_ylim(-0.4, 1.5)
plt.tight_layout(); plt.savefig(OUT + "methodology.png", dpi=200); plt.close()

# ---------- BKT trace from the scripted 'struggling' learner
rows = [ast.literal_eval(l) for l in open("docs/trace_struggling.txt") if l.startswith("(")]
fig, ax = plt.subplots(figsize=(9, 3.2))
xs = range(1, len(rows) + 1)
ax.plot(xs, [r[4] for r in rows], marker="o", color="#2E7D4F", lw=1.5)
for x, r in zip(xs, rows):
    if not r[1]:
        ax.plot(x, r[4], "x", color="#C62828", ms=8, mew=2)
ax.axhline(0.95, color="#555", ls="--", lw=1); ax.text(len(rows) + 0.3, 0.95, "mastery 0.95", va="center", fontsize=8)
prev = None
for x, r in zip(xs, rows):
    if r[0] != prev:
        ax.axvline(x - 0.5, color="#ccc", lw=0.8); ax.text(x - 0.4, 1.03, r[0].replace("C_", ""), fontsize=8, color="#333")
        prev = r[0]
ax.set_ylim(0, 1.1); ax.set_xlabel("Question number"); ax.set_ylabel("P(L) after answer")
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(OUT + "bkt_trace.png", dpi=200); plt.close()
print("ok")
