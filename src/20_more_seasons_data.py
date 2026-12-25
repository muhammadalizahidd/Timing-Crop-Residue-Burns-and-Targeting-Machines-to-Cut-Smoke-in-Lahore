"""Fires (VIIRS S-NPP, FIRMS country files) and ERA5 weather for five seasons that no earlier step has opened. Same area, dates, and districts as before."""
import sys, io, json, time, re, pathlib, urllib.request as u, pandas as pd
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "src"); YS = (2018, 2019, 2020, 2021, 2022); O = "data/ext"
def get(q, n=5):
    for k in range(n):
        try: return u.urlopen(q, timeout=120).read()
        except Exception as e: err = e; time.sleep(4+6*k)
    raise RuntimeError(f"{q[:90]} {err}")
def fires(a):
    y, c = a; p = pathlib.Path(f"{O}/fires/{y}_{c}.csv")
    if p.exists(): return pd.read_csv(p, dtype={"acq_time": str})
    d = pd.read_csv(io.BytesIO(get(f"https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/{y}/viirs-snpp_{y}_{c}.csv")), dtype={"acq_time": str})
    d = d[d.latitude.between(28.5, 33.5) & d.longitude.between(71, 77.5) & d.acq_date.between(f"{y}-10-01", f"{y}-12-15")]; d.to_csv(p, index=False); print("fires", y, c, len(d), flush=True); return d
src = open("src/00_fetch_data.py", encoding="utf8").read(); T = re.search(r'q=f"(https://archive-api[^"]+)"', src)[1]      # the very same weather request
pts = [(29.5+.5*i, 72+.5*j) for i in range(8) for j in range(11)]
def met(a):
    y, k = a; p = pathlib.Path(f"{O}/era5/{y}_{k}.json")
    if p.exists(): return
    c = pts[k:k+22]; q = T.replace("{','.join(str(p[0]) for p in c)}", ",".join(str(p[0]) for p in c)).replace("{','.join(str(p[1]) for p in c)}", ",".join(str(p[1]) for p in c)).replace("{y}", str(y))
    assert "{" not in q; r = get(q); assert len(json.loads(r)) == 22; p.write_bytes(r); print("weather", y, k, flush=True)
if __name__ == "__main__":
    from shapely.geometry import shape, Point; from shapely import STRtree
    with ThreadPoolExecutor(5) as x, ThreadPoolExecutor(2) as z:
        m = z.map(met, [(y, k) for y in YS for k in range(0, 88, 22)]); d = pd.concat(x.map(fires, [(y, c) for y in YS for c in ("Pakistan", "India")])); list(m)
    d = d.reset_index(drop=True)
    geo = []
    for c in ("PAK", "IND"):
        for f in json.load(open(f"data/geo/{c}.geojson", encoding="utf8"))["features"]:
            g = shape(f["geometry"]); a, b = g.centroid.coords[0]
            if 28.5 < b < 33.5 and 71 < a < 77.5: geo.append((c, f["properties"]["shapeName"], g))
    i = STRtree([g for *_, g in geo]).query([Point(p) for p in zip(d.longitude, d.latitude)], predicate="within")
    d = d.iloc[i[0]].assign(country=[geo[k][0] for k in i[1]], district=[geo[k][1] for k in i[1]]); d.to_csv(f"{O}/fires.csv", index=False)
    print(d[d.type == 0].assign(y=lambda q: q.acq_date.str[:4].values).groupby(["y", "country"]).size().unstack())
