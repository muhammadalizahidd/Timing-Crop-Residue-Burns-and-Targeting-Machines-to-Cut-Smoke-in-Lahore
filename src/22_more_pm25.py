"""Hourly PM2.5 at the Lahore monitor (OpenAQ archive) for 2018-2022."""
import datetime as d, gzip, urllib.request as u, urllib.error, collections
from concurrent.futures import ThreadPoolExecutor
def pm(day):
    q = f"https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid=8664/year={day:%Y}/month={day:%m}/location-8664-{day:%Y%m%d}.csv.gz"
    for _ in range(3):
        try: open(f"data/ext/pm25/{day}.csv", "wb").write(gzip.decompress(u.urlopen(q, timeout=30).read())); return day.year, "ok"
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return day.year, "none"
        except Exception: pass
    return day.year, "error"
with ThreadPoolExecutor(12) as x: print(collections.Counter(x.map(pm, [d.date(y, 10, 1)+d.timedelta(i) for y in range(2018, 2023) for i in range(76)])))
