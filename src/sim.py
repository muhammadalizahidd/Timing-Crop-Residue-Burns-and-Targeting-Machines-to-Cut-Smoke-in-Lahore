"""Season simulation: farmer agents + burn policies + rolling optimiser.
Every farmer agent stands for one VIIRS fire detection (one burn unit)."""
import json, numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
ND = 74
D = pd.read_csv("data/districts.csv"); PK = (D.country == "PAK").values
_f = pd.read_csv("data/fires.csv"); _f = _f[_f.type == 0]
_ix = {(r.country, r.district): i for i, r in D.iterrows()}
_f["d"] = [_ix.get(k, -1) for k in zip(_f.country, _f.district)]; _f = _f[_f.d >= 0]
_f["y"] = _f.acq_date.str[:4].astype(int)
_f["t"] = (pd.to_datetime(_f.acq_date) - pd.to_datetime(_f.y.astype(str)+"-10-01")).dt.days; _f = _f[_f.t < ND]
W_FREE = np.array([.10, .30, .40, .20])     # assumed burn-time split with no control
W_EVADE = np.array([.05, .20, .40, .35])    # assumed split for unauthorised burning (later in the day)
STATES = ["none", "ban", "permit_today", "window_soon", "no_window"]
ACTIONS = ["burn_as_told", "burn_unauthorised", "wait", "machinery"]
DAYBIN = lambda left: np.where(left <= 2, 0, np.where(left <= 6, 1, 2))   # urgent / soon / plenty

def rule_table():
    """Rule-based farmers. P[state, daybin, size(0 small,1 medium,2 large), machine access, debt, action]"""
    P = np.zeros((5, 3, 3, 2, 2, 4))
    base = {"none": [(0,.9,.1),(0,.35,.65),(0,.15,.85)], "ban": [(0,.8,.2),(0,.25,.75),(0,.10,.90)],
            "permit_today": [(.85,.05,.10),(.75,.05,.20),(.65,.03,.32)],
            "window_soon": [(0,.5,.5),(0,.10,.90),(0,.04,.96)], "no_window": [(0,.75,.25),(0,.20,.80),(0,.08,.92)]}
    for s, n in enumerate(STATES):
        for b in range(3):
            for z in range(3):
                for m in range(2):
                    for q in range(2):
                        a = np.array([*base[n][b], 0.]); mp = m*(.02+.03*z)*(1-.5*q)*(2 if n == "ban" else 1)
                        P[s, b, z, m, q] = np.append(a[:3]*(1-mp), mp)
    return P

def farmers(year, rng, ready_from=None):
    f = _f[_f.y == (ready_from or year)]; n = len(f)
    ready = np.clip(f.t.values - rng.integers(0, 8, n), 0, ND-9)
    size = rng.choice(3, n, p=[.60, .30, .10]); mach = (rng.random(n) < np.array([.10, .25, .55])[size]).astype(int)
    debt = (rng.random(n) < np.array([.55, .40, .25])[size]).astype(int)
    return dict(d=f.d.values, ready=ready, dead=np.minimum(ready+rng.integers(8, 19, n), ND-1), size=size, mach=mach, debt=debt, obs=f.t.values)

_cen = _f[_f.y < 2025].groupby("d")[["latitude", "longitude"]].mean().values
_km = np.hypot((_cen[:, None, 0]-_cen[None, :, 0])*111, (_cen[:, None, 1]-_cen[None, :, 1])*95)
def smoother(L): w = np.exp(-(_km/L)**2); return w/w.sum(1, keepdims=True)

def lp(inv_due, cost, defer, cap):
    """inv_due[d,h]: units that must be finished by horizon day h (last column: can wait). Returns x[d,h,slot]."""
    n, H, S = cost.shape; nx = n*H*S; tot = inv_due.sum(1)
    c = np.concatenate([cost.ravel(), defer, np.full(n, 1e3*max(cost.max(), 1e-12))])   # burn, defer, deadline violation
    r = []; q = []; v = []; b = []; k = 0
    vid = np.arange(nx).reshape(n, H, S)
    for d in range(n):
        for h in range(H):                                    # -(burned by h) - violation <= -(due by h)
            due = inv_due[d, :h+1].sum()
            if due > 0:
                i = vid[d, :h+1].ravel(); r += [k]*(len(i)+1); q += [*i, nx+n+d]; v += [-1]*(len(i)+1); b.append(-due); k += 1
            r += [k]*S; q += [*vid[d, h]]; v += [1]*S; b.append(cap[d]); k += 1
    er = np.concatenate([np.repeat(np.arange(n), H*S), np.arange(n)]); ec = np.concatenate([np.arange(nx), nx+np.arange(n)])
    R = linprog(c, coo_matrix((v, (r, q)), (k, len(c))), b, coo_matrix((np.ones(len(er)), (er, ec)), (n, len(c))), tot, method="highs")
    return R.x[:nx].reshape(n, H, S)

def run(policy, year, Kplan, Kclim, seed, table, ctrl=None, away=None, H=3, cover_f=None, reach=1.0, W_ev=W_EVADE, log=None, aware=False, blend=0.0, Kmean=None, smooth_km=0, hold=True, mfrac=0.0, mmode='target', maccept=0.7):
    """policy: none | ban | wind | midday | sched.  ctrl: mask of districts under the policy (others behave as under a ban)."""
    rng = np.random.default_rng(seed); F = cover_f or farmers(year, rng); n = len(F["d"]); ctrl = np.ones(len(D), bool) if ctrl is None else ctrl
    E = np.zeros((len(D), ND, 4)); done = np.zeros(n, bool); mach = 0; late = 0; unauth = 0
    cap = np.maximum(5, 1.5*np.array([max((np.bincount(F["obs"][F["d"] == d], minlength=1)).max(initial=0), 1) for d in range(len(D))]))
    hears = rng.random(n) < reach
    for t in range(ND):
        act = np.where(~done & (F["ready"] <= t))[0]
        if mfrac and len(act):       # publicly supplied residue machines: fixed daily number of fields, offered to a ranked or random list
            o = act[ctrl[F["d"][act]]]; o = o[rng.permutation(len(o))]
            if mmode == "target": o = o[np.argsort(-Kmean[F["d"][o]].min(1), kind="stable")]
            o = o[:int(round(mfrac*ctrl[F["d"]].sum()/60/maccept))]; o = o[rng.random(len(o)) < maccept]; done[o] = True; mach += len(o)
            act = np.where(~done & (F["ready"] <= t))[0]
        if not len(act): continue
        d = F["d"][act]; left = F["dead"][act]-t; st = np.full(len(act), 1); slot = np.full(len(act), 1)
        c = ctrl[d]
        if policy == "none": st[c] = 0
        elif policy == "midday": st[c] = 2
        elif policy == "wind":
            ok = away[d, t] | (left <= 2); st[c] = np.where(ok, 2, 4)[c]; slot = rng.choice(3, len(act), p=[.15, .4, .45])
        elif policy == "sched":
            h = min(H, ND-t); inv = np.zeros((len(D), h+1)); np.add.at(inv, (d[c], np.clip(left[c], 0, h)), 1)
            G = Kplan(t, h); dfr = Kclim
            if smooth_km: G = np.einsum('ij,jhs->ihs', smoother(smooth_km), G)   # allow for plume position error
            if blend: G = (1-blend)*G + blend*Kmean[:, None, :]          # shrink the forecast toward the other season's slot means
            if aware:                                                     # waiting is risky: some farmers told to wait burn anyway
                bad = Kmean @ W_ev; ps, pn = (table[j, 1:, ..., 1].mean() for j in (3, 4))
                G = G.copy(); G[:, 1:] = (1-ps)*G[:, 1:] + ps*bad[:, None, None]; dfr = (1-pn)*Kclim + pn*bad
            if not hold: G = G.copy(); G[:, 1:] = 1.0; dfr = np.full(len(D), 1.0)   # never ask farmers to wait, only pick the slot
            x = lp(inv[ctrl], G[ctrl], dfr[ctrl], cap[ctrl]); st[c] = 4
            for k, dd in enumerate(np.where(ctrl)[0]):
                w = np.where(d == dd)[0]
                if not len(w): continue
                w = w[np.argsort(left[w], kind="stable")]; q = np.floor(x[k, 0]+rng.random(4)).astype(int); p = 0
                for s in np.argsort(-q):
                    st[w[p:p+q[s]]] = 2; slot[w[p:p+q[s]]] = s; p += q[s]
                fut = int(round(x[k, 1:].sum())); st[w[p:p+fut]] = 3
            if log is not None: log.append((t, x))
        st = np.where(c & ~hears[act] & (policy != "none"), 1, st)
        P = table[st, DAYBIN(left), F["size"][act], F["mach"][act], F["debt"][act]]
        a = (rng.random(len(act))[:, None] > P.cumsum(1)).sum(1).clip(0, 3)
        last = left <= 0; forced = last & (a == 2); a[forced] = np.where(st[forced] == 2, 0, 1); late += 0
        b0 = a == 0; b1 = a == 1
        np.add.at(E, (d[b0], t, slot[b0]), 1)
        w = W_FREE if policy == "none" else W_ev
        s1 = rng.choice(4, len(act), p=W_ev); 
        if policy == "none": s1[c] = rng.choice(4, c.sum(), p=W_FREE)
        np.add.at(E, (d[b1], t, s1[b1]), 1); unauth += (b1 & c).sum(); mach += (a == 3).sum(); done[act[a != 2]] = True
    return dict(E=E, burned=E.sum(), mach=mach, unauth=unauth/max(1, ctrl[F["d"]].sum()), left=(~done).sum(), F=F)

def loadK(year):
    a = np.load(f"data/K_{year}.npz")["K"].astype(float); b = np.load(f"data/K_{year}_s2.npz")["K"].astype(float); return a, b
def planner(kind, year):
    """perfect: ERA5 run with a different particle seed than the one used for scoring; forecast: archived GFS (2024) or
    2-day persistence (2023, no archive); clim: slot means of the other season."""
    a, _ = loadK(year); o = slot_means(year)
    if kind == "perfect": G = a
    elif kind == "clim": G = np.repeat(o[:, None], ND, 1)
    elif year >= 2024: G = np.load(f"data/K_{year}_gfs.npz")["K"].astype(float)
    else: G = np.concatenate([np.repeat(o[:, None], 2, 1), a[:, :-2]], 1)
    if kind == "forecast" and year == 2023: return (lambda t, h: np.repeat(G[:, t:t+1], h, 1)), o.min(1)
    return (lambda t, h: G[:, t:t+h]), o.min(1)
def slot_means(year):
    """Climatological K by slot from seasons other than the one being tested."""
    return np.mean([np.mean(loadK(y), 0).mean(1) for y in (2023, 2024) if y != year], 0)
def wind_away(year):
    """True where the 11-17 h mean wind (forecast for 2024, two-day-old analysis for 2023) carries smoke away from Lahore."""
    src = "gfs" if year >= 2024 else "era5"; p = []
    for k in range(0, 88, 22): p += json.load(open(f"data/{src}/{year}_{k}.json"))
    s = "_previous_day2" if src == "gfs" else ""; L = "80m" if src == "gfs" else "100m"
    sp = np.array([q["hourly"][f"wind_speed_{L}{s}"] for q in p], float); di = np.radians(np.array([q["hourly"][f"wind_direction_{L}{s}"] for q in p], float))
    u, v = [w.reshape(88, -1, 24)[:, :, 6:12].mean(2) for w in (-sp*np.sin(di), -sp*np.cos(di))]
    c = _f[_f.y < 2025].groupby("d")[["latitude", "longitude"]].mean(); out = np.zeros((len(D), ND), bool)
    for d, r in c.iterrows():
        i = int(np.clip(round((r.latitude-29.5)/.5), 0, 7))*11+int(np.clip(round((r.longitude-72)/.5), 0, 10))
        dot = u[i, :ND]*(74.34-r.longitude)*.85+v[i, :ND]*(31.55-r.latitude); out[d] = dot < 0
        if year == 2023: out[d] = np.concatenate([out[d][:1], out[d][:1], out[d][:-2]])
    return out
