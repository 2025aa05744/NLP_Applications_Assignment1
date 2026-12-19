import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
fig, ax = plt.subplots(figsize=(11, 4.2)); ax.axis("off"); ax.set_xlim(0, 11); ax.set_ylim(0, 4.2)
def box(x, y, w, t, c="#dff1e8"):
    ax.add_patch(FancyBboxPatch((x, y), w, .8, boxstyle="round,pad=0.05", fc=c, ec="#1f7a5a")); ax.text(x + w/2, y + .4, t, ha="center", va="center", fontsize=9)
def arr(x1, y1, x2, y2, t="", c="#17332a"):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", color=c)); 
    if t: ax.text((x1+x2)/2, (y1+y2)/2 + .12, t, fontsize=8, color=c, ha="center")
box(.1, 2.6, 1.5, "User query\n(UI, retries=1..3)", "#fff")
box(2.1, 2.6, 1.6, "RETRIEVE\nChromaDB top-k")
box(4.2, 2.6, 1.8, "NODE 1\nRetrieval Grader", "#fff3d6")
box(6.6, 2.6, 1.7, "GENERATE\n(graded chunks)")
box(8.8, 2.6, 2.0, "NODE 3\nHallucination Check", "#fff3d6")
box(4.2, .9, 1.8, "NODE 2\nQuery Rewriter", "#fde0dc")
box(8.8, .9, 2.0, "Revise: drop\nunsupported claims", "#fde0dc")
box(6.6, 0, 1.7, "Fallback:\n'Insufficient data'", "#fde0dc")
arr(1.65, 3, 2.05, 3); arr(3.75, 3, 4.15, 3); arr(6.05, 3, 6.55, 3, "≥2 relevant"); arr(8.35, 3, 8.75, 3)
arr(5.1, 2.55, 5.1, 1.75, "<2 relevant"); arr(4.2, 1.3, 3.0, 2.55, "re-query"); 
arr(9.8, 2.55, 9.8, 1.75, "unsupported"); arr(8.8, 1.3, 8.3, 3.0, "re-verify", "#1f7a5a")
arr(5.1, .9, 6.55, .4, "retries exhausted"); arr(9.8, 3.45, 9.8, 3.9, ""); ax.text(9.8, 4.0, "Verified answer + confidence", ha="center", fontsize=9)
plt.savefig("reports/architecture.png", dpi=170, bbox_inches="tight")
