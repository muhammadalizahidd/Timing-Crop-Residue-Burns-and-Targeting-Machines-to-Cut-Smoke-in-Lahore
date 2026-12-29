"""Daily and three-week burn planning with a smoke budget and residue machines. Built on the frozen design of sim.py, which is not changed.

Units: one field is one burn unit of the model. Smoke is the smoke index (K * 1e6) times fields. The budget is a share of the smoke of an
average day under the ban in the development seasons 2023-24. It is a planning limit, not a health limit.
Without a budget and without machines the plan is exactly the one of sim.lp (checked in src/26_system_checks.py)."""
import json, functools, numpy as np, pandas as pd, sim, tools
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

NAMES, IDX, SLOTS, N = tools.NAMES, tools.IDX, tools.SLOTS, len(tools.NAMES)
nice = lambda s: s.replace("Sheikhpura", "Sheikhupura")
SHOW = [nice(n) for n in NAMES]
HORIZON = 22                                   # today and the next 21 days
CLIM = sim.slot_means(2026)[IDX]               # average transfer factor by district and slot, 2023-24
MIDDAY = 1                                     # index of the 11:00-14:00 slot
BAD = CLIM @ sim.W_EVADE                       # smoke of a field burned without permission, at the usual late hours
RISK, RISK_NO_DATE = (float(tools.T[j, 1:, ..., 1].mean()) for j in (3, 4))   # daily chance that a farmer told to wait burns anyway


@functools.lru_cache(None)
def ban_day():
    """Smoke index of an average day under the ban, 2023-24 (Pakistani districts)."""
    r = pd.read_csv("results/machines_dev.csv"); r = r[(r.policy == "ban") & (r.machines == 0) & r.year.isin([2023, 2024])]
    return float(r.groupby("year").pak.mean().mean() / sim.ND * 1e6)


@functools.lru_cache(None)
def _caps():
    f = sim._f
    return tuple(max(5, 1.5 * max(np.bincount(f.t[(f.d == j) & (f.y == y)], minlength=1).max(initial=0) for y in (2023, 2024))) for j in IDX)


def caps(): return np.array(_caps())           # daily limit per district: 1.5 times its busiest fire day


def blend(raw): return .3 * raw + .7 * CLIM[:, None]     # frozen weights: 30% forecast, 70% averages


WAIT = 5.                                      # cost of one field waiting one day, in smoke index. Used only with a budget or machines. Without it a tight
                                               # budget holds back hundreds of far southern fields whose smoke hardly reaches Lahore (tested on 2023-25: same smoke, fewer unauthorized fires)


def day_costs(K):
    """The behaviour-aware costs of the frozen design. K[district, day, slot]"""
    G = K.copy(); G[:, 1:] = (1 - RISK) * G[:, 1:] + RISK * BAD[:, None, None]
    return G, (1 - RISK_NO_DATE) * CLIM.min(1) + RISK_NO_DATE * BAD


def season_costs(K):
    """The same risk, compounded over every day a farmer has to wait."""
    keep = (1 - RISK) ** np.arange(K.shape[1])[None, :, None]
    return keep * K + (1 - keep) * BAD[:, None, None]


def needed_today(due, k0, machines):
    """Least smoke that the fields due today can cause after machines take the smokiest of them."""
    best = k0.min(1); left = due.astype(float).copy(); m = machines
    for i in np.argsort(-best):
        t = min(left[i], m); left[i] -= t; m -= t
    return float((left * best).sum())


def solve(inv, cost, K, defer, cap, budget=None, machines=0, machine_cost=None, whole=True, gap=1e-4, limit=6.0):
    """inv[d, h]: fields due by day h; the last column can wait past the horizon. Returns burn[d, h, slot], machine[d, h], unplaced[d].
    The budget holds on every day, except that fields due today may always burn. With defer=None every field must be placed or is reported as unplaced."""
    n, H, S = cost.shape; nx = n * H * S; nm = n * H; tot = inv.sum(1); scale = 1e6
    c, k = cost * scale, K * scale
    if defer is not None: c = c + WAIT * np.arange(H)[None, :, None]; defer = defer + WAIT * H / scale
    top = max(c.max(), 1e-6); bigM = 1e3 * top
    mc = np.full((n, H), 1e-3 * top) if machine_cost is None else np.broadcast_to(machine_cost * scale, (n, H))
    if machine_cost is None: mc = mc + 1e-4 * top * np.arange(H)[None]
    last = defer * scale if defer is not None else np.full(n, bigM)
    obj = np.concatenate([c.ravel(), mc.ravel(), last, np.full(n, bigM)])                 # burn, machine, left over, missed deadline
    vx, vm, vy, vv = np.arange(nx).reshape(n, H, S), nx + np.arange(nm).reshape(n, H), nx + nm + np.arange(n), nx + nm + n + np.arange(n)
    r, q, v, lo, hi = [], [], [], [], []
    def row(cols, vals, a, b): r.extend([len(lo)] * len(cols)); q.extend(cols); v.extend(vals); lo.append(a); hi.append(b)
    for d in range(n):
        for h in range(H):
            due = inv[d, :h + 1].sum()
            if due > 0:
                w = [*vx[d, :h + 1].ravel(), *vm[d, :h + 1], vv[d] if defer is not None else vy[d]]; row(w, [1] * len(w), due, np.inf)
            row(vx[d, h], [1] * S, -np.inf, cap[d])
        w = [*vx[d].ravel(), *vm[d], vy[d]]; row(w, [1] * len(w), tot[d], tot[d])
    for h in range(H):
        row(vm[:, h], [1] * n, -np.inf, machines)
        if budget is not None:
            b = max(budget, needed_today(inv[:, 0], k[:, 0], machines) * (1 + 1e-9)) if h == 0 else budget
            row(vx[:, h].ravel(), k[:, h].ravel(), -np.inf, b)
    A = coo_matrix((v, (r, q)), (len(lo), len(obj)))
    R = milp(obj, constraints=LinearConstraint(A, lo, hi), bounds=Bounds(0, np.inf), integrality=np.ones(len(obj)) if whole else None, options=dict(mip_rel_gap=gap, time_limit=limit))
    if R.x is None and whole: return solve(inv, cost, K, defer, cap, budget, machines, machine_cost, False)
    if R.x is None: raise RuntimeError("the optimizer found no plan")
    x = R.x
    return x[:nx].reshape(n, H, S), x[nx:nx + nm].reshape(n, H), x[vy]


def buckets(queue, last):
    """queue[d, h] by days left -> inv with `last` due columns and one column for everything later."""
    inv = np.zeros((N, last + 1)); inv[:, :last] = queue[:, :last]; inv[:, last] = queue[:, last:].sum(1); return inv


def day_plan(queue, K, budget=None, machines=0, midday=False, cap=None):
    """Plan for one day. queue[d, days left]; K[d, 3 days, slot] already blended. Returns integer burn[d, slot] and machine[d]."""
    H = K.shape[1]; inv = buckets(queue, H); cap = np.maximum(caps() if cap is None else cap, inv[:, 0]); G, dfr = day_costs(K); s = [MIDDAY] if midday else list(range(4))
    if budget is None and not machines:
        x = sim.lp(inv, G[:, :, s], dfr, cap)[:, 0]; y = np.where(x > .5, np.round(x), 0).astype(int); m = np.zeros(N, int)
    else:
        a, b, _ = solve(inv, G[:, :, s], K[:, :, s], dfr, cap, budget, machines); y, m = np.round(a[:, 0]).astype(int), np.round(b[:, 0]).astype(int)
    X = np.zeros((N, 4), int); X[:, s] = y; return X, m


def take(queue, d, n):
    """Remove n fields of district d, the most urgent first. Changes queue."""
    for h in range(queue.shape[1]):
        t = min(queue[d, h], n); queue[d, h] -= t; n -= t
        if n <= 0: break


OPTIONS = dict(smoke="Least smoke", fast="Fastest clearing", machines="Fewest machines")


def season_plan(queue, K, budget=None, machines=0, kind="smoke", today=None, midday=False):
    """Every field gets a day and a slot before its deadline. K[d, HORIZON, slot]. today=(burn, machine) fixes the first day."""
    H = HORIZON; q = np.asarray(queue, float).copy(); X = np.zeros((N, H, 4), int); M = np.zeros((N, H), int); s = [MIDDAY] if midday else list(range(4)); C = season_costs(K); f = 0
    if today is not None:
        X[:, 0], M[:, 0] = today; f = 1
        for d in range(N): take(q, d, X[d, 0].sum() + M[d, 0])
        q[:, 1] += q[:, 0]; q = q[:, 1:]                                          # what was due and not planned moves to tomorrow
    inv = np.zeros((N, H - f + 1)); inv[:, :H - f] = q[:, :H - f]; C, k = C[:, f:, s], K[:, f:, s]; top = C.max(); late = np.arange(H - f)[None]
    mc = top * (1e-3 + 1e-3 * late)                                                # machines go out early, not on some late day that is equally clean
    if kind == "fast": C = .02 * C + top * late[:, :, None]; mc = top * (1e-3 + late)
    if kind == "machines": mc = 20 * top * (1 + 1e-3 * late)
    cap = np.maximum(caps(), inv[:, 0]) if f == 0 else caps()
    if inv.sum(): a, b, y = solve(inv, C, k, None, cap, budget, machines, mc, gap=.003)
    else: a, b, y = np.zeros((N, H - f, len(s))), np.zeros((N, H - f)), np.zeros(N)
    X[:, f:, s] = np.round(a).astype(int); M[:, f:] = np.round(b).astype(int)
    return dict(burn=X, machine=M, unplaced=np.round(y).astype(int))


def smoke(X, k0): return float((X * k0).sum() * 1e6)
def usual(X): return float((X.sum(1) * BAD).sum() * 1e6)
def retime(X, k0):
    """The same fields per district, each at the cleanest time of the day."""
    Y = np.zeros_like(X); Y[np.arange(N), k0.argmin(1)] = X.sum(1); return Y
def at_midday(X): Y = np.zeros_like(X); Y[:, MIDDAY] = X.sum(1); return Y


def limits(queue, X, M, k0, budget):
    """Smallest, recommended and largest number of fields per district, and what sets the largest."""
    o, spare, cap = [], None if budget is None else budget - smoke(X, k0), caps()
    for d in range(N):
        wait = int(queue[d].sum() - M[d]); due = int(max(0, queue[d, 0] - M[d])); rec = int(X[d].sum()); c = int(max(cap[d], queue[d, 0]))
        most, why = min((wait, "waiting"), (c, "district"), key=lambda z: z[0])
        if spare is not None:
            b = rec + int(max(0, spare) // max(k0[d].min() * 1e6, 1e-9))
            if b < most: most, why = b, "budget"
        o.append(dict(min=due, rec=rec, max=max(most, due, rec) if wait else 0, why=why if wait else "none"))
    return o
