"""Architecture figure of the implemented system."""
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "pdf.fonttype": 42}); INK, SEC = "#191919", "#555555"
f, ax = plt.subplots(figsize=(7.2, 7.9)); ax.set_xlim(0, 100); ax.set_ylim(-18, 100); ax.axis("off")
def box(x, y, w, h, t, s="", ec="#257de0", fc="#ffffff", ls="-", fs=8.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.1", ec=ec, fc=fc, lw=1.2, ls=ls))
    n = s.count("\n")+1 if s else 0; ax.text(x+w/2, y+h/2+(1.25*n if s else 0), t, ha="center", va="center", fontsize=fs, fontweight="bold", color=INK)
    if s: ax.text(x+w/2, y+h/2-1.5, s, ha="center", va="center", fontsize=6.9, color=SEC, linespacing=1.25)
def arr(a, b, ls="-", c="#444444", cs=None): ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", lw=1.15, color=c, ls=ls, shrinkA=0, shrinkB=0, connectionstyle=cs, mutation_scale=10))
def band(y, h, t, fc): ax.add_patch(FancyBboxPatch((1, y), 98, h, boxstyle="round,pad=0,rounding_size=1.2", ec="none", fc=fc)); ax.text(2.5, y+h-2.1, t, fontsize=7.6, color=SEC, fontweight="bold", va="center", zorder=6, bbox=dict(fc=fc, ec="none", pad=1.5))
band(83, 16, "1  FREE DATA", "#f3f3f3"); band(61, 20, "2  DETERMINISTIC TOOLS (all numbers come from here)", "#fdf3ec"); band(15, 44, "3  VERIFIED AGENT TEAM", "#eaf2fc"); band(-17, 30, "4  SIMULATED SEASON AND EVALUATION", "#e9f8f4")
for x, t, s in ((3, "Fire detections", "VIIRS 375 m,\nNASA FIRMS"), (27.3, "Weather", "ERA5 analysis and\narchived GFS forecasts"), (51.6, "Population", "WorldPop, Lahore district"), (75.9, "Air quality", "OpenAQ PM2.5 monitor")): box(x, 85, 21, 9.5, t, s, ec="#8a8a8a")
box(3, 63.5, 28, 12, "Stubble inventory", "fields waiting and fields due,\nby district and day", ec="#f47230"); box(36, 63.5, 28, 12, "Smoke forecast", "particle model: smoke reaching\nLahore by district and slot", ec="#f47230"); box(69, 63.5, 28, 12, "Quota optimiser", "linear programme with\nfarmer defiance risk", ec="#f47230")
arr((13.5, 85), (15, 75.7)); arr((37.8, 85), (46, 75.7)); arr((62, 85), (54, 75.7)); arr((64.2, 69.5), (68.8, 69.5)); arr((31.2, 65.5), (68.8, 65.5), cs="arc3,rad=.21")
X = [(3, "Coordinator", "turns the request\ninto a typed task"), (22.3, "Forecast", "fetches smoke\nby slot"), (41.6, "Scheduler", "fetches fields\nand quotas"), (60.9, "Communication", "writes the\nanswer"), (80.2, "Audit", "objects, with a\nquote and a rule")]
for x, t, s in X: box(x, 43.5, 16.8, 11, t, s, fs=7.6)
for i in range(4): arr((X[i][0]+16.8, 49), (X[i+1][0], 49))
arr((47, 63.4), (32, 54.7), ls="--"); arr((17, 63.4), (45, 54.7), ls="--"); arr((83, 63.4), (55, 54.7), ls="--")
CK = [(3, 16.8, "Rule check", "code decides:\nanswer or refuse"), (22.3, 36.1, "Evidence ledger", "every tool result is stored;\nmissing evidence is fetched by code"), (60.9, 36.1, "Answer check", "each number, slot and claim is compared\nwith the ledger; failed drafts are rewritten")]
for x, w, t, s in CK: box(x, 28.5, w, 10.5, t, s, ec="#6a4ce2", fc="#f6f3ff", fs=7.6)
for x in (11.4, 30.7, 50, 69.3, 88.6): arr((x, 43.5), (x, 39.1)); arr((x, 39.1), (x, 43.5))
arr((19.8, 33.7), (22.3, 33.7)); arr((58.4, 33.7), (60.9, 33.7))
box(60.9, 17.5, 36.1, 6, "Human EPA officer approves or rejects", ec="#008a17", fc="#f1faf2", fs=7.6); arr((79, 28.5), (79, 23.6))
box(3, -4, 28, 12.5, "Farmer agents", "one per detected fire;\nrules or 180 LLM personas", ec="#00b894"); box(36, -4, 28, 12.5, "Burning and smoke", "slot, district and day of every fire;\nexposure in Lahore", ec="#00b894"); box(69, -4, 28, 12.5, "Straw-clearing machines", "10% of fields, sent to the\ndistricts that matter most", ec="#00b894")
arr((61, 20.5), (17, 8.6), cs="arc3,rad=.06"); arr((31.2, 2), (35.8, 2)); arr((68.8, 2), (64.2, 2))
box(3, -15, 94, 8, "Evaluation", "policies: no control, ban, wind rule, midday rule, schedule  |  2023–24 development, 2025 holdout  |  45 agent test cases", ec="#8a8a8a"); arr((50, -4), (50, -6.9))
f.savefig("figures/fig_architecture.pdf", bbox_inches="tight"); f.savefig("figures/fig_architecture.png", dpi=170, bbox_inches="tight")
