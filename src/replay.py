"""Planning context for the 2024 season: archived forecast, simulated field inventory."""
import json, numpy as np, tools
from tools import NAMES as names, SLOTS, forecast, inventory, optimise, sim
first, last, today = "2024-10-01", "2024-12-13", "The covered season is autumn 2024."
nice = lambda s: s.replace("Sheikhpura", "Sheikhupura")
def smoke(day): t = tools._day(day); return tools.KF(t, 1)[tools.IDX, 0]*1e6          # district x slot
def ranking(day):
    if tools._day(day) is None: return tools.ERR_T
    m = smoke(day).mean(1); return json.dumps(dict(date=day, ranking=[[nice(names[i]), round(float(m[i]), 1)] for i in np.argsort(-m)]))
def inventory_all(day):
    if tools._day(day) is None: return tools.ERR_T
    r = {nice(n): json.loads(inventory(day, n))["fields_waiting"] for n in names}; r = {k: v for k, v in sorted(r.items(), key=lambda z: -z[1]) if v}
    return json.dumps(dict(date=day, total=sum(r.values()), by_district=r))
