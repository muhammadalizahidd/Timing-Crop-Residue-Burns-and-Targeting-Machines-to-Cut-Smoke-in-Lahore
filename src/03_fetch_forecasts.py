"""Archived GFS forecasts (issued ~2 days before each valid hour) from Open-Meteo previous-runs API."""
import urllib.request as u, json, time
from concurrent.futures import ThreadPoolExecutor
pts=[(29.5+.5*i,72+.5*j) for i in range(8) for j in range(11)]
V=["wind_speed_10m","wind_direction_10m","wind_speed_80m","wind_direction_80m","precipitation"]
def go(a):
    y,k=a; c=pts[k:k+22]
    q=("https://previous-runs-api.open-meteo.com/v1/forecast?latitude="+",".join(str(p[0]) for p in c)+"&longitude="+",".join(str(p[1]) for p in c)
       +f"&start_date={y}-10-01&end_date={y}-12-15&hourly="+",".join(v+"_previous_day2" for v in V)+"&models=gfs_seamless&wind_speed_unit=ms&timezone=UTC")
    for n in range(3):
        try:
            r=json.loads(u.urlopen(q,timeout=45).read()); break
        except Exception as e: r=None; err=e; time.sleep(3)
    if r is None: return a,str(err)
    json.dump(r,open(f"data/gfs/{y}_{k}.json","w"))
    h=r[0]["hourly"]["wind_speed_80m_previous_day2"]; return a,len(h),"missing",sum(x is None for x in h)
with ThreadPoolExecutor(3) as x:
    for r in x.map(go,[(y,k) for y in (2023,2024,2025) for k in range(0,88,22)]): print(r)
