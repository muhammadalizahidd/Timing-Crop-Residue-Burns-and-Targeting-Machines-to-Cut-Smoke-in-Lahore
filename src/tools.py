"""Deterministic tools the agents call. All read the 2024 season: archived GFS forecast and simulated stubble inventory."""
import json, difflib, numpy as np, sys
sys.path.insert(0, "src"); import sim
from datetime import date
SLOTS = ["08-11", "11-14", "14-17", "17-20"]; Y = 2024
_kp, KC = sim.planner("forecast", Y); KM = sim.slot_means(Y); T = sim.rule_table()
def KF(t, h): return .3*_kp(t, h) + .7*KM[:, None, :]           # frozen design: forecast shrunk toward slot means
def plan_costs(t, h):                                            # same behaviour-aware costs as sim.run(aware=True)
    G = KF(t, h).copy(); bad = KM @ sim.W_EVADE; ps, pn = (T[j, 1:, ..., 1].mean() for j in (3, 4))
    G[:, 1:] = (1-ps)*G[:, 1:] + ps*bad[:, None, None]; return G, (1-pn)*KC + pn*bad
F = sim.farmers(Y, np.random.default_rng(0)); NAMES = sim.D.district[sim.PK].tolist()
def _day(s):
    try: t = (date.fromisoformat(s.strip())-date(Y, 10, 1)).days
    except ValueError: return None
    return t if 0 <= t < sim.ND else None
def _dist(s):
    m = [n for n in NAMES if n.lower() == s.strip().lower()]; m = m or difflib.get_close_matches(s.strip().title(), NAMES, 1, .85); return NAMES.index(m[0]) if m else None
IDX = np.where(sim.PK)[0]; ERR_D = "ERROR: district is outside the system. Covered: "+", ".join(NAMES); ERR_T = "ERROR: date is outside the covered season (2024-10-01 to 2024-12-13)."
def inventory(day, district):
    t, d = _day(day), _dist(district)
    if t is None: return ERR_T
    if d is None: return ERR_D
    m = (F["d"] == IDX[d]) & (F["ready"] <= t) & (F["obs"] >= t); left = F["dead"][m]-t
    return json.dumps(dict(district=NAMES[d], date=day, fields_waiting=int(m.sum()), fields_due_within_2_days=int((left <= 2).sum())))
def forecast(day, district):
    t, d = _day(day), _dist(district)
    if t is None: return ERR_T
    if d is None: return ERR_D
    k = KF(t, 1)[IDX[d], 0]*1e6; return json.dumps(dict(district=NAMES[d], date=day, smoke_index_by_slot={s: round(float(v), 1) for s, v in zip(SLOTS, k)}, unit="relative index of smoke reaching Lahore; lower is better"))
def optimise(day):
    t = _day(day)
    if t is None: return ERR_T
    h = min(3, sim.ND-t); inv = np.zeros((len(sim.D), h+1)); m = (F["ready"] <= t) & (F["obs"] >= t) & sim.PK[F["d"]]
    np.add.at(inv, (F["d"][m], np.clip(F["dead"][m]-t, 0, h)), 1)
    cap = np.maximum(5, 1.5*np.array([np.bincount(F["obs"][F["d"] == i], minlength=1).max(initial=0) for i in range(len(sim.D))]))
    G, dfr = plan_costs(t, h); x = sim.lp(inv[sim.PK], G[sim.PK], dfr[sim.PK], cap[sim.PK])[:, 0]
    return json.dumps(dict(date=day, quotas={NAMES[i]: {SLOTS[s]: int(round(x[i, s])) for s in range(4) if x[i, s] > .5} for i in range(len(NAMES)) if x[i].sum() > .5}, note="districts not listed get no burning today"))
