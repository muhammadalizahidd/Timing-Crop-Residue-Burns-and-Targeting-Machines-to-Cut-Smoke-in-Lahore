"""Live planning for the next days. Downloads the current GFS forecast (Open-Meteo), runs the same particle model as 02_dispersion.py
and plans the fields that district officers report. Same frozen weights: 30% forecast, 70% slot averages of 2023-24."""
import json, time, pathlib, requests, numpy as np, pandas as pd, tools, sim
from datetime import datetime, timedelta, timezone, date
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import gaussian_filter
from tools import NAMES as names, SLOTS
nice = lambda s: s.replace("Sheikhpura", "Sheikhupura"); CACHE = pathlib.Path("data/live"); LA0, LO0, DG, NY, NX = 29.5, 72.0, .5, 8, 11
V = ["wind_speed_10m", "wind_direction_10m", "wind_speed_80m", "wind_direction_80m", "boundary_layer_height", "precipitation"]
def fetch():
    """Current forecast for the 88 grid points, cached for three hours."""
    CACHE.mkdir(exist_ok=True); now = datetime.now(timezone.utc); p = CACHE/f"{now:%Y%m%d}_{now.hour//3}.json"
    if p.exists(): return json.loads(p.read_text())
    pts = [(LA0+DG*i, LO0+DG*j) for i in range(NY) for j in range(NX)]
    def go(k):
        c = pts[k:k+22]
        for n in range(4):
            try:
                r = requests.get("https://api.open-meteo.com/v1/forecast", params=dict(latitude=",".join(str(a) for a, _ in c), longitude=",".join(str(b) for _, b in c), hourly=",".join(V), models="gfs_seamless", wind_speed_unit="ms", timezone="UTC", forecast_days=8), timeout=40); r.raise_for_status(); return r.json()
            except requests.RequestException as e: err = e; time.sleep(2*(n+1))
        raise err
    with ThreadPoolExecutor(4) as x: o = [q for r in x.map(go, range(0, 88, 22)) for q in r]
    p.write_text(json.dumps(o)); return o
def transfer(met, days, NP=120, seed=1):
    """K[district, day, slot] for the 22 Pakistani districts; days are offsets from the first forecast day."""
    f = lambda v: np.array([[np.nan if a is None else a for a in p["hourly"][v]] for p in met], float).T.reshape(-1, NY, NX)
    s1, d1, s2, d2, h, pr = map(f, V); uv = lambda s, d: (-s*np.sin(np.radians(d)), -s*np.cos(np.radians(d))); (u1, v1), (u2, v2) = uv(s1, d1), uv(s2, d2)
    F = np.stack([(u1+u2)/2, (v1+v2)/2, h, pr]); need = (max(days)*24+3+12+48); part = F[:, :need]
    if np.isnan(part).mean() > .02: raise RuntimeError("the forecast has gaps for this date")
    F = np.nan_to_num(F); n = F.shape[1]
    def at(t, la, lo):
        y = np.clip((la-LA0)/DG, 0, NY-1.001); x = np.clip((lo-LO0)/DG, 0, NX-1.001); t = np.clip(t, 0, n-1.001); i, j, k = y.astype(int), x.astype(int), t.astype(int); a, b, c = y-i, x-j, t-k; r = 0
        for kk, wc in ((0, 1-c), (1, c)):
            for ii, wa in ((0, 1-a), (1, a)):
                for jj, wb in ((0, 1-b), (1, b)): r = r+F[:, k+kk, i+ii, j+jj]*(wc*wa*wb)
        return r
    P = np.load("data/lahore_pop.npz"); rho, pa, po, tot = gaussian_filter(P["rho"], 3), P["lat"], P["lon"], float(P["total"])
    def dens(la, lo): i = np.round((la-pa[0])/(pa[1]-pa[0])).astype(int); j = np.round((lo-po[0])/(po[1]-po[0])).astype(int); ok = (i >= 0)&(i < rho.shape[0])&(j >= 0)&(j < rho.shape[1]); r = np.zeros(la.shape); r[ok] = rho[i[ok], j[ok]]; return r
    rng = np.random.default_rng(seed); src = sim._f[sim._f.y < 2025]; la, lo, t = [], [], []
    for d in tools.IDX:
        q = src[src.d == d]; k = rng.integers(0, len(q), (len(days)*4, NP)); la.append(q.latitude.values[k]); lo.append(q.longitude.values[k]); t.append(np.array([24*a+3+3*s for a in days for s in range(4)])[:, None]+3*rng.random((len(days)*4, NP)))
    la, lo, t = map(np.concatenate, (la, lo, t)); m = np.ones(la.shape); hm = np.full(la.shape, 100.); K = np.zeros(len(la)); sig = np.sqrt(2*1000*.5*3600)
    for _ in range(96):
        u, v, h, pr = at(t, la, lo); hm = np.maximum(hm, h); la = la+(v*1800+sig*rng.standard_normal(la.shape))/111320; lo = lo+(u*1800+sig*rng.standard_normal(la.shape))/(111320*np.cos(np.radians(la)))
        m *= np.exp(-.5/72-.1*pr*.5); t = t+.5; K += (m*dens(la, lo)/hm).mean(1)/tot*1e9*.5
    return K.reshape(len(tools.IDX), len(days), 4)
class Live:
    """Planning context for one upcoming day and a table of reported fields: {district: (waiting, due that day)}."""
    def __init__(s, day=None, fields=None):
        now = datetime.now(timezone(timedelta(hours=5))); s.met = fetch(); d0 = date.fromisoformat(s.met[0]["hourly"]["time"][0][:10]); d = date.fromisoformat(day) if day else now.date()+timedelta(1); k = (d-d0).days
        if not 0 <= k <= 3: raise ValueError(f"Live planning covers {d0} to {d0+timedelta(3)}.")
        s.day = d.isoformat(); s.first = s.last = s.day; s.names = names; s.today = f"Today is {now.date()}; the plan is for {s.day}. Use {s.day} if the request says tomorrow or gives no date."
        s.raw = transfer(s.met, [k, k+1, k+2]); C = sim.slot_means(2026)[tools.IDX]; s.K = .3*s.raw+.7*C[:, None]; s.clim = C; s.fields = {n: (0, 0) for n in names} | (fields or {})
    def smoke(s, day=None): return s.K[:, 0]*1e6
    def forecast(s, day, district):
        i = tools._dist(district)
        if day != s.day: return "ERROR: only "+s.day
        if i is None: return tools.ERR_D
        return json.dumps(dict(district=names[i], date=day, smoke_index_by_slot={a: round(float(v), 1) for a, v in zip(SLOTS, s.smoke()[i])}, unit="relative index of smoke reaching Lahore; lower is better"))
    def ranking(s, day): m = s.smoke().mean(1); return json.dumps(dict(date=day, ranking=[[nice(names[i]), round(float(m[i]), 1)] for i in np.argsort(-m)])) if day == s.day else "ERROR: only "+s.day
    def inventory(s, day, district):
        i = tools._dist(district)
        if day != s.day: return "ERROR: only "+s.day
        if i is None: return tools.ERR_D
        w, u = s.fields[names[i]]; return json.dumps(dict(district=names[i], date=day, fields_waiting=int(w), fields_due_within_2_days=int(u)))
    def inventory_all(s, day): r = {nice(k): int(v[0]) for k, v in s.fields.items() if v[0]}; return json.dumps(dict(date=day, total=sum(r.values()), by_district=r)) if day == s.day else "ERROR: only "+s.day
    def optimise(s, day):
        if day != s.day: return "ERROR: only "+s.day
        T = tools.T; ps, pn = (T[j, 1:, ..., 1].mean() for j in (3, 4)); bad = s.clim @ sim.W_EVADE; G = s.K.copy(); G[:, 1:] = (1-ps)*G[:, 1:]+ps*bad[:, None, None]; dfr = (1-pn)*s.clim.min(1)+pn*bad
        inv = np.zeros((len(names), 4))
        for i, n in enumerate(names): w, u = s.fields[n]; u = min(u, w); inv[i, 0], inv[i, 3] = u, w-u
        f = sim._f; cap = np.array([max(5, 1.5*np.max([np.bincount(f.t[(f.d == j)&(f.y == y)], minlength=1).max(initial=0) for y in (2023, 2024)])) for j in tools.IDX]); x = sim.lp(inv, G, dfr, np.maximum(cap, inv[:, 0]))[:, 0]
        return json.dumps(dict(date=day, quotas={names[i]: {SLOTS[k]: int(round(x[i, k])) for k in range(4) if x[i, k] > .5} for i in range(len(names)) if x[i].sum() > .5}, note="districts not listed get no burning that day"))
