"""Two workspaces with the same screens: `live` plans real days with the current forecast, `practice` replays autumn 2024 for training.
Each has its own database file, so practice never touches real records."""
import json, os, threading, time, datetime as dt, numpy as np, planner as P, store, live, tools, sim

ROOT = os.environ.get("BURN_RECORDS", "data/records"); BY = "2024 replay"
SPANS = [("today", None, 0), ("3", 0, 3), ("7", 3, 7), ("14", 7, 14), ("21", 14, 21)]      # days left: more than a, up to b
iso = lambda d: d.isoformat(); day_of = dt.date.fromisoformat
IDN = {n: i for i, n in enumerate(P.SHOW)}


class Live:
    kind = "live"
    def __init__(s, path=None): s.db = store.Store(path or f"{ROOT}/live.db"); s.K, s.lk, s.down = {}, threading.Lock(), 0
    def today(s): return dt.datetime.now(dt.timezone(dt.timedelta(hours=5))).date()
    def days(s): return [s.today() + dt.timedelta(k) for k in range(3)]
    def prepare(s, day): pass
    def forecast(s, day):
        """Transfer factors for `day` and up to four days after it, in the units of planner.py. Raises if the weather service is down."""
        met = live.fetch(); stamp = met[0]["hourly"]["time"][0]; k = (day - day_of(stamp[:10])).days
        if not 0 <= k <= 3: raise ValueError("no forecast for this date")
        a = live.transfer(met, [k, k + 1, k + 2]); more = [j for j in range(k + 3, 6)]            # the first call is the one the paper's planner makes
        return np.concatenate([a, live.transfer(met, more)], 1) if more else a
    def weather(s, day):
        """(K for the whole horizon, number of forecast days, label). Without a forecast: averages, and the plan falls back to the midday rule."""
        with s.lk:
            now = dt.datetime.now(dt.timezone.utc); key = (iso(day), s.stamp(now))
            if key not in s.K:
                old = s.db.one("SELECT body FROM forecasts WHERE day=? AND stamp=?", *key)
                if old: raw = np.array(json.loads(old["body"]))
                else:
                    raw = None
                    if time.time() > s.down:                                   # after a failure, try again in two minutes and not on every click
                        try: raw = s.forecast(day)
                        except Exception as e: print("no forecast:", type(e).__name__); s.down = time.time() + 120
                    if raw is not None:
                        with s.db.open(True) as c: c.execute("INSERT OR IGNORE INTO forecasts(day,stamp,body,at) VALUES(?,?,?,?)", (*key, json.dumps(raw.tolist()), store.now()))
                if raw is None: return np.repeat(P.CLIM[:, None], P.HORIZON, 1), 0, "average"
                if len(s.K) > 12: s.K.clear()
                s.K[key] = raw
            raw = s.K[key]
        K = np.repeat(P.CLIM[:, None], P.HORIZON, 1); n = raw.shape[1]; K[:, :n] = P.blend(raw); return K, n, "forecast"
    def stamp(s, now): return f"{now:%Y%m%d}_{now.hour // 3}"
    def queue(s, day):
        """fields[district, days left]; overdue fields count as due today."""
        q = np.zeros((P.N, P.HORIZON), int)
        for d, x, n in s.db.queue(iso(day)): q[IDN[d], min(max((day_of(x) - day).days, 0), P.HORIZON - 1)] += n
        return q


class Practice(Live):
    """Autumn 2024 with archived forecasts. Fields become ready as in the simulated inventory of the paper; the clock moves when a day is closed."""
    kind = "practice"; START, END = dt.date(2024, 10, 20), dt.date(2024, 12, 13)
    def __init__(s, path=None): super().__init__(path or f"{ROOT}/practice.db")
    def today(s):
        r = s.db.one("SELECT MAX(day) d FROM closes"); return min(day_of(r["d"]) + dt.timedelta(1), s.END) if r and r["d"] else s.START
    def days(s): return [s.today()]
    def stamp(s, now): return "gfs2024"
    def forecast(s, day):
        t = (day - dt.date(2024, 10, 1)).days; h = min(3, sim.ND - t); a = tools._kp(t, h)[P.IDX]
        return a if h == 3 else np.concatenate([a, np.repeat(P.CLIM[:, None], 3 - h, 1)], 1)
    def prepare(s, day):
        t = (day - dt.date(2024, 10, 1)).days; F = tools.F; first = s.db.one("SELECT 1 FROM movements WHERE who=? LIMIT 1", BY) is None
        if s.db.one("SELECT 1 FROM movements WHERE who=? AND day=? LIMIT 1", BY, iso(day)) or s.db.one("SELECT 1 FROM closes WHERE day=?", iso(day)): return
        m = sim.PK[F["d"]] & ((F["ready"] <= t) & (F["dead"] >= t) & (F["obs"] >= t) if first else F["ready"] == t); pos = {j: i for i, j in enumerate(P.IDX)}
        g = {}
        for d, x in zip(F["d"][m], F["dead"][m]): k = (P.SHOW[pos[d]], iso(dt.date(2024, 10, 1) + dt.timedelta(int(max(x, t))))); g[k] = g.get(k, 0) + 1
        with s.db.open(True) as c:
            if c.execute("SELECT 1 FROM movements WHERE who=? AND day=? LIMIT 1", (BY, iso(day))).fetchone(): return
            for (d, x), n in sorted(g.items()): s.db.move(c, iso(day), d, x, n, "report", BY)
    def reset(s):
        with s.db.open(True) as c:
            for t in ("closes", "decisions", "plans", "movements", "settings", "forecasts"): c.execute(f"DELETE FROM {t}")
