"""Figures for the paper, drawn only from files in results/ and data/."""
import sys, json, glob, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, "src"); import sim
INK, SEC, GRID, AX, B, O, A = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 9, "text.color": INK, "axes.labelcolor": SEC, "xtick.color": SEC, "ytick.color": SEC, "axes.edgecolor": AX, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42, "axes.axisbelow": True})
def save(f, n): f.savefig(f"figures/{n}.pdf", bbox_inches="tight"); f.savefig(f"figures/{n}.png", dpi=170, bbox_inches="tight"); plt.close(f)
def tidy(ax, x=True): ax.grid(axis="x" if x else "y", color=GRID, lw=.7); ax.tick_params(length=0)
YC = {2023: B, 2024: O, 2025: A}
def slot():
    f, ax = plt.subplots(figsize=(6.3, 2.7)); w = .26
    for i, y in enumerate((2023, 2024, 2025)):
        k = np.mean(sim.loadK(y), 0)[sim.PK].mean((0, 1)); k = k/k[1]
        b = ax.bar(np.arange(4)+(i-1)*w, k, w-.03, color=YC[y], label=str(y))
        for r, v in zip(b, k): ax.text(r.get_x()+r.get_width()/2, v+.08, f"{v:.1f}", ha="center", fontsize=8)
    ax.set_xticks(range(4), ["08:00–11:00", "11:00–14:00", "14:00–17:00", "17:00–20:00"]); ax.set_ylabel("Smoke reaching Lahore\nper field (11:00–14:00 = 1)"); ax.legend(frameon=False, ncol=3, loc="upper left"); tidy(ax, False); save(f, "fig_slots")
def share():
    v = []
    for y in (2023, 2024):
        x = sum((sim.run("ban", y, None, None, s, sim.rule_table(), sim.PK)["E"] for s in range(5)))/5; e = (x*np.mean(sim.loadK(y), 0)).sum((1, 2)); n = x.sum((1, 2)); p = sim.PK
        v.append((100*e[p]/e[p].sum(), 100*n[p]/n[p].sum()))
    e, n = np.mean([a[0] for a in v], 0), np.mean([a[1] for a in v], 0); nm = sim.D.district[sim.PK].replace({"Sheikhpura": "Sheikhupura"}).values; o = np.argsort(-e)[:8][::-1]
    f, ax = plt.subplots(figsize=(6.3, 3.3)); y = np.arange(8)
    ax.barh(y+.19, e[o], .34, color=B, label="Share of modelled smoke reaching Lahore"); ax.barh(y-.19, n[o], .34, color=O, label="Share of burned fields")
    for i, k in enumerate(o): ax.text(e[k]+.5, i+.19, f"{e[k]:.0f}%", va="center", fontsize=8); ax.text(n[k]+.5, i-.19, f"{n[k]:.0f}%", va="center", fontsize=8)
    ax.set_yticks(y, nm[o]); ax.tick_params(axis="y", labelcolor=INK); ax.set_xlabel("Percent of the Pakistani total, mean of 2023 and 2024"); ax.legend(frameon=False, loc="lower right"); tidy(ax); save(f, "fig_districts")
    json.dump({a: [round(b, 1), round(c, 1)] for a, b, c in zip(nm, e, n)}, open("results/district_share.json", "w"), indent=1)
LAB = [(("wind", 0, ""), "Wind rule"), (("midday", 0, ""), "Midday rule"), (("sched", 0, ""), "Agentic schedule"), (("midday", .1, "random"), "Midday rule + random machines"), (("sched", .1, "random"), "Agentic schedule + random machines"), (("midday", .1, "target"), "Midday rule + targeted machines"), (("sched", .1, "target"), "Agentic schedule + targeted machines")]
def boot(r, a, b="ban"):
    T = [f"t{i}" for i in range(74)]; g = lambda k: r[(r.policy == k[0]) & (r.machines == k[1]) & (r["mode"] == k[2])][T].mean().values
    x, z = g(a), g(("ban", 0, "")); st = np.random.default_rng(0).integers(0, 74, (2000, 11)); ix = ((st[:, :, None]+np.arange(7)) % 74).reshape(2000, -1)[:, :74]
    return 100*(x.sum()/z.sum()-1), *np.percentile(100*(x[ix].sum(1)/z[ix].sum(1)-1), [2.5, 97.5])
def policy():
    H = pd.read_csv("results/holdout_2025.csv").fillna({"mode": ""}); f, ax = plt.subplots(figsize=(6.3, 3.0))
    for i, (k, l) in enumerate(LAB[::-1]):
        m, lo, hi = boot(H, k); c = B if k[0] == "sched" else O; ax.plot([lo, hi], [i, i], color=c, lw=2, solid_capstyle="round"); ax.plot(m, i, "o", ms=8, color=c, mec="white", mew=1.5); ax.text(hi+1.5, i, f"{m:.0f}%".replace("-", "−"), va="center", fontsize=8.5)
    ax.axvline(0, color=AX, lw=1); ax.set_yticks(range(7), [l for _, l in LAB[::-1]]); ax.tick_params(axis="y", labelcolor=INK); ax.set_xlim(-95, 4); ax.set_xlabel("Change in Lahore's exposure to Pakistani crop smoke relative to the ban (%)")
    h = [plt.Line2D([], [], color=B, marker="o", lw=2, label="Uses the agentic schedule"), plt.Line2D([], [], color=O, marker="o", lw=2, label="Simple rule")]; ax.legend(handles=h, frameon=False, loc="upper center", bbox_to_anchor=(.4, 1.15), ncol=2); tidy(ax); save(f, "fig_policy_2025")
def farmers():
    P = {"Rule-based": sim.rule_table()}; 
    for n, l in (("g35_A", "Gemini 3.5, wording A"), ("g31_A", "Gemini 3.1, wording A"), ("g31_B", "Gemini 3.1, wording B")):
        if glob.glob(f"results/farmers_{n}.npy"): P[l] = np.load(f"results/farmers_{n}.npy")
    S = [(1, "Under the ban"), (2, "Permitted today"), (3, "Permit within 2 days"), (4, "No permit date yet")]; f, axs = plt.subplots(1, 4, figsize=(6.5, 2.3), sharey=True); N = list(P)[::-1]
    for ax, (s, t) in zip(axs, S):
        for i, k in enumerate(N): v = 100*P[k][s, ..., 1].mean(); ax.barh(i, v, .6, color=B); ax.text(v+2, i, f"{v:.0f}%", va="center", fontsize=8)
        ax.set_title(t, fontsize=8.5, color=INK, loc="left"); ax.set_xlim(0, 100); ax.set_xticks([0, 50, 100]); tidy(ax)
    axs[0].set_yticks(range(len(N)), N); axs[0].tick_params(axis="y", labelcolor=INK); f.supxlabel("Farmers who burn without permission on a given day (%)", fontsize=9, color=SEC); f.tight_layout(w_pad=.6); save(f, "fig_farmers")
def agents():
    F = glob.glob("results/agent_runs_*.jsonl"); 
    if not F: return
    r = pd.concat(pd.read_json(x, lines=True) for x in F); C = [("standard", "Standard"), ("boundary", "Boundary"), ("adversarial", "Adversarial"), (None, "All cases")]; Z = [("single_no_tools", "Single agent, no tools", O), ("single_tools", "Single agent, tools", A), ("multi", "Multi-agent team", B)]
    f, ax = plt.subplots(figsize=(6.3, 2.8)); w = .27
    for j, (s, l, c) in enumerate(Z):
        v = [100*(r[(r.system == s) & ((r.category == k) if k else True)].judge_score >= 4).mean() for k, _ in C]; b = ax.bar(np.arange(4)+(j-1)*w, v, w-.03, color=c, label=l)
        for q, u in zip(b, v): ax.text(q.get_x()+q.get_width()/2, u+1.5, f"{u:.0f}", ha="center", fontsize=8)
    ax.set_xticks(range(4), [n for _, n in C]); ax.set_ylim(0, 118); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_ylabel("Answers scoring at least 4 of 5 (%)"); ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(.5, 1.17)); tidy(ax, False); save(f, "fig_agents")
def team():
    p = "results/team_test_runs.jsonl"
    if not glob.glob(p): return
    r = pd.read_json(p, lines=True); r["ok"] = r.score >= 4; Z = [("verified", "Verified team"), ("single_verified", "Single agent, tools and checks"), ("multi", "First team, no checks"), ("single_tools", "Single agent, tools"), ("code_only", "Code only, no LLM"), ("single_no_tools", "Single agent, no tools")][::-1]; K = [("standard", "Standard"), ("boundary", "Boundary"), ("adversarial", "Adversarial")]
    f, ax = plt.subplots(1, 3, figsize=(6.5, 2.7), sharey=True)
    for a, (k, n) in zip(ax, K):
        v = [int(r[(r.system == s) & (r.category == k)].ok.sum()) for s, _ in Z]; a.barh(range(6), v, .62, color=[B if "verified" in s else "#b9c2cc" for s, _ in Z]); [a.text(x+.15, i, str(x), va="center", fontsize=8) for i, x in enumerate(v)]
        a.set_title(n, fontsize=9, loc="left"); a.set_xlim(0, 11.4); a.set_xticks([0, 5, 10]); a.set_yticks(range(6), [n for _, n in Z]); a.spines[["top", "right"]].set_visible(False)
    ax[1].set_xlabel("Requests passed (of 10)"); save(f, "fig_team")
def seasons():
    """Every season in one picture: change against the ban, no machines."""
    if not glob.glob("results/more_seasons_table.csv"): return
    r = pd.concat(pd.read_csv(q).fillna({"mode": ""}) for q in ("results/machines_dev.csv", "results/holdout_2025.csv")); r = r[r.machines == 0].groupby(["policy", "year"]).pak.mean(); t = pd.read_csv("results/more_seasons_table.csv", index_col=0)
    X = {2018: 0, 2019: 1, 2020: 2, 2021: 3, 2022: 4, 2023: 5.6, 2024: 6.6, 2025: 8.2}; f, ax = plt.subplots(figsize=(6.3, 3.0))
    for (n, k, c, m), dx in zip((("Wind rule", "wind", A, "s"), ("Midday rule", "midday", O, "o"), ("Agentic schedule", "sched", B, "D")), (-.16, 0, .16)):
        v = [t.loc[n, str(y)] if y < 2023 else 100*(r[(k, y)]/r[("ban", y)]-1) for y in X]; ax.plot([x+dx for x in X.values()], v, m, color=c, ms=6.5, mec="white", mew=1, label=n)
    ax.axhline(0, color=AX, lw=1); ax.set_xticks(list(X.values()), [str(y) for y in X]); ax.set_ylim(-85, 14)
    for a, b in ((2, "Never used for design"), (6.1, "Development"), (8.2, "Holdout")): ax.text(a, 5, b, ha="center", fontsize=8.5, color=SEC)
    for x in (4.8, 7.4): ax.axvline(x, color=GRID, lw=1)
    ax.set_ylabel("Change in exposure to\ncrop smoke vs. ban (%)"); ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(.5, -.1)); tidy(ax, False); save(f, "fig_seasons")
if __name__ == "__main__":
    for g in (sys.argv[1:] or ["slot", "share", "policy", "farmers", "agents", "team", "seasons"]): globals()[g]()
