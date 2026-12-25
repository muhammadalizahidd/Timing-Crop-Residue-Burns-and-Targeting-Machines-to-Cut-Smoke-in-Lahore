"""SQ2: do simulated farmers under the ban reproduce satellite fire timing? The harvest calendar comes from the OTHER season."""
import sys, json, numpy as np
sys.path.insert(0, "src"); import sim
from scipy.stats import spearmanr, pearsonr
tab = sys.argv[1]; T = sim.rule_table() if tab == "rule" else np.load(tab); out = {}
for y in (2023, 2024):
    o = 4047-y; f = sim._f[(sim._f.y == y) & sim.PK[sim._f.d]]; g = sim._f[(sim._f.y == o) & sim.PK[sim._f.d]]
    H = lambda t: np.bincount(t, minlength=sim.ND)/len(t); obs, prev = H(f.t.values), H(g.t.values); sm = []
    for s in range(10):
        F = sim.farmers(y, np.random.default_rng(s), ready_from=o); m = sim.PK[F["d"]]; F = {k: v[m] for k, v in F.items()}
        E = sim.run("ban", y, None, None, s, T, cover_f=F)["E"].sum((0, 2)); sm.append(E/E.sum())
    sm = np.mean(sm, 0); wk = lambda v: np.convolve(v, np.ones(7)/7, "valid")
    q = lambda v: dict(daily_spearman=round(float(spearmanr(v, obs)[0]), 3), weekly_pearson=round(float(pearsonr(wk(v), wk(obs))[0]), 3), KS=round(float(abs(v.cumsum()-obs.cumsum()).max()), 3), median_day_error=int(np.searchsorted(v.cumsum(), .5)-np.searchsorted(obs.cumsum(), .5)))
    out[y] = dict(agents=q(sm), last_year_calendar=q(prev), uniform=q(np.full(sim.ND, 1/sim.ND)))
json.dump(out, open(f"results/farmer_timing_{'rule' if tab=='rule' else 'llm'}.json", "w"), indent=1); print(json.dumps(out))
