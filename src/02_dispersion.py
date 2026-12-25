"""Lagrangian particle model: population-weighted Lahore exposure per kg PM2.5 released,
for every district, day and burn slot (source-receptor matrix K).
Usage: python 02_dispersion.py <year> <met_dir> <out.npz> [n_particles] [seed]
Units of K: (ug/m3 * h) per kg.  Slots (local, UTC+5): 08-11, 11-14, 14-17, 17-20."""
import sys, json, glob, os
import numpy as np, pandas as pd
from scipy.ndimage import gaussian_filter
year, metdir, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
NP = int(sys.argv[4]) if len(sys.argv) > 4 else 200
rng = np.random.default_rng(int(sys.argv[5]) if len(sys.argv) > 5 else 1)
DT, HOURS = 0.5, 48                 # step (h), tracking time (h)
KH = 1000.0                          # horizontal diffusivity, m2/s
TAU_DRY = 72.0                       # dry-removal e-folding time, h
WET = 0.1                            # wet scavenging per h per mm/h
HMIN = float(os.environ.get("HMIN", 100))                         # floor on mixing height, m
la0, lo0, dg, ny, nx = 29.5, 72.0, 0.5, 8, 11
pts = []
for k in range(0, 88, 22):
    pts += json.load(open(f"{metdir}/{year}_{k}.json"))
def fld(v): return np.array([[np.nan if a is None else a for a in p["hourly"][v]] for p in pts]).T.reshape(-1, ny, nx)
GFS = "gfs" in metdir               # archived forecast issued ~2 days before each valid hour
SFX, TOP = ("_previous_day2", "80m") if GFS else ("", "100m")
s1, d1, s2, d2 = (fld(v+SFX) for v in ("wind_speed_10m", "wind_direction_10m", "wind_speed_"+TOP, "wind_direction_"+TOP))
uv = lambda s, d: (-s*np.sin(np.radians(d)), -s*np.cos(np.radians(d)))
u1, v1 = uv(s1, d1); u2, v2 = uv(s2, d2)
if GFS:   # mixing height is not archived in the forecasts: use the 2023 ERA5 value averaged over +-7 days at the same hour
    q = []
    for k in range(0, 88, 22): q += json.load(open(f"data/era5/2023_{k}.json"))
    b = np.array([p["hourly"]["boundary_layer_height"] for p in q], float).T.reshape(-1, 24, ny, nx)
    blh = np.stack([b[max(0, i-7):i+8].mean(0) for i in range(len(b))]).reshape(-1, ny, nx)
else: blh = fld("boundary_layer_height")
F = np.stack([(u1+u2)/2, (v1+v2)/2, blh, fld("precipitation"+SFX)])  # layer-mean wind
print(year, "met", F.shape, "missing", int(np.isnan(F).sum()))
F = np.nan_to_num(F); T = F.shape[1]
def interp(t, la, lo):
    y = np.clip((la-la0)/dg, 0, ny-1.001); x = np.clip((lo-lo0)/dg, 0, nx-1.001); t = np.clip(t, 0, T-1.001)
    i, j, k = y.astype(int), x.astype(int), t.astype(int); a, b, c = y-i, x-j, t-k
    r = 0
    for kk, wc in ((0, 1-c), (1, c)):
        for ii, wa in ((0, 1-a), (1, a)):
            for jj, wb in ((0, 1-b), (1, b)):
                r = r + F[:, k+kk, i+ii, j+jj]*(wc*wa*wb)
    return r
pop = np.load("data/lahore_pop.npz"); rho, plat, plon = pop["rho"], pop["lat"], pop["lon"]; P = float(pop["total"])
rho = gaussian_filter(rho, 3)        # ~2.8 km smoothing, persons/m2
def dens(la, lo):
    i = np.round((la-plat[0])/(plat[1]-plat[0])).astype(int); j = np.round((lo-plon[0])/(plon[1]-plon[0])).astype(int)
    ok = (i >= 0) & (i < rho.shape[0]) & (j >= 0) & (j < rho.shape[1]); r = np.zeros(la.shape); r[ok] = rho[i[ok], j[ok]]; return r
fires = pd.read_csv("data/fires.csv"); fires = fires[fires.type == 0]
D = pd.read_csv("data/districts.csv"); ND = 74 # release days Oct 1 - Dec 13
K = np.zeros((len(D), ND, 4), np.float32); A = np.zeros((len(D), ND, 4, 5), np.float32)  # A: split by arrival lag in 12-h bins
for n, r in D.iterrows():
    f = fires[(fires.country == r.country) & (fires.district == r.district)]
    dd, ss = np.meshgrid(np.arange(ND), np.arange(4), indexing="ij")
    base = (dd*24 + 3 + ss*3).ravel()[:, None]                  # 08 local = 03 UTC
    pick = rng.integers(0, len(f), (base.shape[0], NP))
    la = f.latitude.values[pick].copy(); lo = f.longitude.values[pick].copy()
    t = base + rng.random(la.shape)*3; m = np.ones(la.shape); hm = np.full(la.shape, HMIN)
    for step in range(int(HOURS/DT)):
        u, v, h, pr = interp(t, la, lo); hm = np.maximum(hm, h)   # smoke stays mixed through deepest layer reached
        sig = np.sqrt(2*KH*DT*3600)
        la += (v*DT*3600 + sig*rng.standard_normal(la.shape))/111320
        lo += (u*DT*3600 + sig*rng.standard_normal(la.shape))/(111320*np.cos(np.radians(la)))
        m *= np.exp(-DT/TAU_DRY - WET*pr*DT); t += DT
        e = (m*dens(la, lo)/hm).mean(1)/P*1e9*DT                 # kg/m3 -> ug/m3, integrated over h
        A[n, dd.ravel(), ss.ravel(), min(int(step*DT//12), 4)] += e
    K[n] = A[n].sum(-1)
np.savez_compressed(out, K=K, A=A)
g = pd.DataFrame({"district": D.district, "country": D.country, "K_mean": K.mean((1, 2)), "am": K[:, :, 0].mean(1), "noon": K[:, :, 1].mean(1), "aft": K[:, :, 2].mean(1), "eve": K[:, :, 3].mean(1)})
print(g.sort_values("K_mean", ascending=False).head(14).round(6).to_string())
