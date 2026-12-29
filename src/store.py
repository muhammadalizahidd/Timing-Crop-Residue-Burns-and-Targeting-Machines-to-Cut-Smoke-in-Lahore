"""Local records in one SQLite file. Rows are added, never changed: the queue of waiting fields is the sum of all movements,
a changed plan is a new version, and each decision is its own row."""
import sqlite3, json, pathlib, hashlib, hmac, secrets, datetime as dt, contextlib

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, role TEXT NOT NULL CHECK(role IN('officer','staff')), salt BLOB NOT NULL, hash BLOB NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user INTEGER NOT NULL REFERENCES users(id), expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY, day TEXT NOT NULL, district TEXT NOT NULL, deadline TEXT NOT NULL, delta INTEGER NOT NULL CHECK(delta<>0),
  kind TEXT NOT NULL CHECK(kind IN('report','correction','burned','machine','other')), who TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS movements_day ON movements(day);
CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY, day TEXT NOT NULL, version INTEGER NOT NULL, source TEXT NOT NULL, body TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', who TEXT NOT NULL, at TEXT NOT NULL, UNIQUE(day, version));
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, plan INTEGER NOT NULL UNIQUE REFERENCES plans(id), approved INTEGER NOT NULL, note TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS closes(day TEXT PRIMARY KEY, plan INTEGER REFERENCES plans(id), body TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, key TEXT NOT NULL, value TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS forecasts(id INTEGER PRIMARY KEY, day TEXT NOT NULL, stamp TEXT NOT NULL, body TEXT NOT NULL, at TEXT NOT NULL, UNIQUE(day, stamp));
"""
DEFAULTS = dict(budget=1.0, machines=0, acres=None, sample=False)
now = lambda: dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Conflict(Exception): "The request does not fit the state of the records."


class Store:
    def __init__(s, path):
        s.path = pathlib.Path(path); s.path.parent.mkdir(parents=True, exist_ok=True)
        with s.open() as c: c.execute("PRAGMA journal_mode=WAL"); c.executescript(SCHEMA)

    @contextlib.contextmanager
    def open(s, write=False):
        c = sqlite3.connect(s.path, timeout=15, isolation_level=None); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
        try:
            if write: c.execute("BEGIN IMMEDIATE")
            yield c
            if write: c.execute("COMMIT")
        except BaseException:
            if c.in_transaction: c.execute("ROLLBACK")
            raise
        finally: c.close()

    def rows(s, q, *a):
        with s.open() as c: return [dict(r) for r in c.execute(q, a)]
    def one(s, q, *a): r = s.rows(q, *a); return r[0] if r else None

    def backup(s, keep=30):
        """One copy a day, the newest `keep` are kept."""
        d = s.path.parent / "backups"; d.mkdir(exist_ok=True); p = d / f"{s.path.stem}_{dt.date.today()}.db"
        if p.exists(): return
        a, b = sqlite3.connect(s.path), sqlite3.connect(p)
        try: a.backup(b)
        finally: a.close(); b.close()
        for old in sorted(d.glob(f"{s.path.stem}_*.db"))[:-keep]: old.unlink()

    # ---- people ----
    @staticmethod
    def _hash(pw, salt): return hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    def add_user(s, name, role, pw, first=False):
        name = " ".join(name.split())
        if not name: raise Conflict("Enter a name.")
        if len(pw) < 8: raise Conflict("The password needs at least 8 characters.")
        salt = secrets.token_bytes(16); h = s._hash(pw, salt)
        with s.open(True) as c:
            if first and c.execute("SELECT 1 FROM users").fetchone(): raise Conflict("An account already exists. Please sign in.")
            if c.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone(): raise Conflict("This name is already in use.")
            c.execute("INSERT INTO users(name,role,salt,hash,created) VALUES(?,?,?,?,?)", (name, role, salt, h, now()))
    def login(s, name, pw):
        u = s.one("SELECT * FROM users WHERE name=?", " ".join(name.split())); h = s._hash(pw, u["salt"] if u else b"0" * 16)
        if not u or not hmac.compare_digest(h, u["hash"]): return None
        t = secrets.token_urlsafe(32)
        with s.open(True) as c:
            c.execute("DELETE FROM sessions WHERE expires<?", (now(),))
            c.execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(t.encode()).hexdigest(), u["id"], (dt.datetime.now() + dt.timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")))
        return t
    def user(s, token): return s.one("SELECT u.id,u.name,u.role FROM sessions x JOIN users u ON u.id=x.user WHERE x.token=? AND x.expires>?", hashlib.sha256(token.encode()).hexdigest(), now()) if token else None
    def logout(s, token):
        with s.open(True) as c: c.execute("DELETE FROM sessions WHERE token=?", (hashlib.sha256((token or "").encode()).hexdigest(),))

    # ---- settings ----
    def settings(s, c=None):
        q = "SELECT key,value FROM settings ORDER BY id"; r = [dict(x) for x in c.execute(q)] if c else s.rows(q)
        return DEFAULTS | {x["key"]: json.loads(x["value"]) for x in r}
    def set(s, who, **kv):
        old = s.settings()
        with s.open(True) as c:
            for k, v in kv.items():
                if old.get(k) != v: c.execute("INSERT INTO settings(key,value,who,at) VALUES(?,?,?,?)", (k, json.dumps(v), who, now()))

    # ---- queue ----
    @staticmethod
    def lots(c, day, district=None):
        q, a = "SELECT district,deadline,SUM(delta) n FROM movements WHERE day<=?", [day]
        if district: q += " AND district=?"; a.append(district)
        return [(r["district"], r["deadline"], r["n"]) for r in c.execute(q + " GROUP BY district,deadline HAVING n>0 ORDER BY deadline", a)]
    def queue(s, day):
        with s.open() as c: return s.lots(c, day)
    @staticmethod
    def move(c, day, district, deadline, delta, kind, who):
        if delta: c.execute("INSERT INTO movements(day,district,deadline,delta,kind,who,at) VALUES(?,?,?,?,?,?,?)", (day, district, deadline, int(delta), kind, who, now()))
    @staticmethod
    def closed_after(c, day): return c.execute("SELECT day FROM closes WHERE day>=? ORDER BY day", (day,)).fetchone()
    def report(s, day, rows, who):
        """rows: (district, first deadline or '', last deadline, count). Sets how many fields fall due inside each span."""
        with s.open(True) as c:
            if s.closed_after(c, day): raise Conflict("This day is closed. Enter the change on the next open day.")
            for d, a, b, n in rows:
                L = [(x, k) for _, x, k in s.lots(c, day, d) if (not a or x > a) and x <= b]; diff = n - sum(k for _, k in L)
                if diff > 0: s.move(c, day, d, b, diff, "report", who)
                for x, k in reversed(L):
                    if diff >= 0: break
                    t = min(k, -diff); s.move(c, day, d, x, -t, "correction", who); diff += t

    # ---- plans ----
    def latest(s, day, c=None):
        q = "SELECT p.*, d.approved, d.note, d.who officer, d.at decided FROM plans p LEFT JOIN decisions d ON d.plan=p.id WHERE p.day=? ORDER BY p.version DESC LIMIT 1"
        r = c.execute(q, (day,)).fetchone() if c else s.one(q, day); return dict(r) if r else None
    def save_plan(s, day, source, body, reason, who, base=None):
        """base: the version the person was looking at; a newer one means somebody else saved in between."""
        with s.open(True) as c:
            if s.closed_after(c, day): raise Conflict("This day is closed, so its plan can no longer change.")
            v = c.execute("SELECT COALESCE(MAX(version),0) FROM plans WHERE day=?", (day,)).fetchone()[0]
            if base is not None and base != v: raise Conflict("Someone saved a newer version of this plan. Reload the page to see it.")
            return c.execute("INSERT INTO plans(day,version,source,body,reason,who,at) VALUES(?,?,?,?,?,?,?)", (day, v + 1, source, json.dumps(body), reason, who, now())).lastrowid
    def open_before(s, day): r = s.one("SELECT p.day FROM plans p JOIN decisions d ON d.plan=p.id AND d.approved=1 WHERE p.day<? AND p.version=(SELECT MAX(version) FROM plans WHERE day=p.day) AND p.day NOT IN (SELECT day FROM closes) ORDER BY p.day LIMIT 1", day); return r and r["day"]
    def decide(s, plan, approved, note, who):
        with s.open(True) as c:
            p = c.execute("SELECT * FROM plans WHERE id=?", (plan,)).fetchone()
            if not p: raise Conflict("This plan does not exist.")
            if c.execute("SELECT MAX(version) FROM plans WHERE day=?", (p["day"],)).fetchone()[0] != p["version"]: raise Conflict("There is a newer version of this plan. Reload the page to see it.")
            if s.closed_after(c, p["day"]): raise Conflict("This day is already closed.")
            if c.execute("SELECT 1 FROM decisions WHERE plan=?", (plan,)).fetchone(): raise Conflict("This version already has a decision.")
            c.execute("INSERT INTO decisions(plan,approved,note,who,at) VALUES(?,?,?,?,?)", (plan, int(approved), note, who, now()))

    def close(s, day, done, who):
        """done: {district: (burned as planned, cleared by machine, burned without permission)}. The most urgent fields leave the queue first."""
        with s.open(True) as c:
            x = s.closed_after(c, day)
            if x: raise Conflict("This day is already closed." if x["day"] == day else f"A later day, {x['day']}, is already closed.")
            p = s.latest(day, c)
            for d, counts in done.items():
                L = [[x, k] for _, x, k in s.lots(c, day, d)]
                if sum(counts) > sum(k for _, k in L): raise Conflict(f"{d}: more fields were entered than are waiting.")
                for kind, n in zip(("burned", "machine", "other"), counts):
                    for z in L:
                        t = min(z[1], n)
                        if t: s.move(c, day, d, z[0], -t, kind, who); z[1] -= t; n -= t
            for r in c.execute("SELECT district,deadline,SUM(delta) n,MAX(day) z FROM movements GROUP BY district,deadline HAVING n<0").fetchall():
                s.move(c, r["z"], r["district"], r["deadline"], -r["n"], "correction", who)      # a later report had already removed fields that burned today
            c.execute("INSERT INTO closes VALUES(?,?,?,?,?)", (day, p["id"] if p and p["approved"] else None, json.dumps(done), who, now()))
