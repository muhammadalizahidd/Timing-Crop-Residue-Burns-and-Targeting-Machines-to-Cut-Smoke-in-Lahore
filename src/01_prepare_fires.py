"""Assign VIIRS (S-NPP) fire detections to districts. Usage: python 01_prepare_fires.py <folder with FIRMS csv files>"""
import sys, json
import pandas as pd
from shapely.geometry import shape, Point
from shapely import STRtree

raw = sys.argv[1]
geo = []
for c in ("PAK", "IND"):
    for f in json.load(open(f"data/geo/{c}.geojson", encoding="utf8"))["features"]:
        g = shape(f["geometry"]); x, y = g.centroid.coords[0]
        if 28.5 < y < 33.5 and 71 < x < 77.5:
            geo.append((c, f["properties"]["shapeName"], g))
tree = STRtree([g for *_, g in geo])
rows = []
for y in (2023, 2024, 2025):
    for c in ("Pakistan", "India"):
        d = pd.read_csv(f"{raw}/viirs_{y}_{c}.csv", dtype={"acq_time": str})
        rows.append(d[d.latitude.between(28.5, 33.5) & d.longitude.between(71, 77.5)
                      & d.acq_date.between(f"{y}-10-01", f"{y}-12-15")])
d = pd.concat(rows)
i = tree.query([Point(p) for p in zip(d.longitude, d.latitude)], predicate="within")
d = d.iloc[i[0]].assign(country=[geo[k][0] for k in i[1]], district=[geo[k][1] for k in i[1]])
d.to_csv("data/fires.csv", index=False)
print("detections", len(d), "by FIRMS type", d.type.value_counts().to_dict())
