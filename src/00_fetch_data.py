import sys,json,gzip,urllib.request as u,datetime as d,time
from concurrent.futures import ThreadPoolExecutor
S=sys.argv[1]
def get(url,n=3):
    for k in range(n):
        try: return u.urlopen(url,timeout=40).read()
        except Exception as e: err=e; time.sleep(2+3*k)
    return err
def pm(day):
    r=get(f"https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid=8664/year={day:%Y}/month={day:%m}/location-8664-{day:%Y%m%d}.csv.gz")
    if isinstance(r,Exception): return f"{day} {r}"
    open(f"{S}/pm25/{day}.csv","wb").write(gzip.decompress(r))
days=[d.date(y,10,1)+d.timedelta(i) for y in (2023,2024,2025) for i in range(76)]
pts=[(29.5+.5*i,72+.5*j) for i in range(8) for j in range(11)]
def met(a):
    y,k=a; c=pts[k:k+22]
    q=f"https://archive-api.open-meteo.com/v1/archive?latitude={','.join(str(p[0]) for p in c)}&longitude={','.join(str(p[1]) for p in c)}&start_date={y}-10-01&end_date={y}-12-15&hourly=wind_speed_10m,wind_direction_10m,wind_speed_100m,wind_direction_100m,boundary_layer_height,precipitation&wind_speed_unit=ms&timezone=UTC"
    r=get(q)
    if isinstance(r,Exception): return f"met {a} {r}"
    open(f"{S}/era5/{y}_{k}.json","wb").write(r)
with ThreadPoolExecutor(12) as x, ThreadPoolExecutor(2) as z:
    f=x.map(pm,days); g=z.map(met,[(y,k) for y in (2023,2024,2025) for k in range(0,88,22)])
    print("PM failures",[e for e in f if e]); print("met failures",[e for e in g if e])
