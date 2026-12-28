"""Simulation tool: replays a season with the farmers of sim.py under a chosen policy, smoke budget and machine share.
sim.run is reused unchanged: its code is bound to a copy of the module in which only the fire list and the optimiser call differ."""
import json, types, importlib, functools, threading, numpy as np, pandas as pd, sim, planner as P

EXT = importlib.import_module("21_more_seasons"); EXT._cache["old"] = sim._f
SEASONS = list(range(2018, 2026))
POLICIES = dict(ban="Ban, poorly followed", none="No control", wind="Wind rule", midday="Midday rule", sched="Optimized schedule")
FARMERS = dict(rule="Rule-based farmers", g35_A="LLM farmers, Gemini 3.5", g31_A="LLM farmers, Gemini 3.1", g31_B="LLM farmers, Gemini 3.1, second wording")
LK = threading.Lock()


@functools.lru_cache(None)
def fires(): return pd.concat([sim._f, EXT.load()])


def bound(lp):
    ns = dict(sim.__dict__); ns["_f"] = fires(); ns["lp"] = lp or sim.lp
    def copy(f): g = types.FunctionType(f.__code__, ns, f.__name__, f.__defaults__, f.__closure__); g.__kwdefaults__ = f.__kwdefaults__; ns[f.__name__] = g; return g
    copy(sim.farmers); return copy(sim.run)


def budget_lp(budget):
    def lp(inv, cost, defer, cap): return P.solve(inv, cost, cost, defer, np.maximum(cap, inv[:, 0]), budget, 0, whole=False)[0]
    return lp


@functools.lru_cache(256)
def raw(year, policy, budget, machines, farmers, seed):
    """Daily fires E[district, day, slot] for one simulated season (Pakistani districts follow the policy)."""
    T = sim.rule_table() if farmers == "rule" else np.load(f"results/farmers_{farmers}.npy")
    src = EXT if year < 2023 else None
    kp, kc = ((src.planner(year) if src else sim.planner("forecast", year)) if policy == "sched" else (None, None))
    away = (src.wind_away(year) if src else sim.wind_away(year)) if policy == "wind" else None
    run = bound(budget_lp(budget * P.ban_day()) if policy == "sched" and budget else None)
    R = run(policy, year, kp, kc, seed, T, sim.PK, away, Kmean=sim.slot_means(year), mfrac=machines, mmode="target", aware=True, blend=.7, smooth_km=0, hold=True)
    return R["E"][sim.PK], float(R["unauth"]), int(R["mach"]), int(R["left"])


@functools.lru_cache(16)
def truth(year): return sim.loadK(year)[1][sim.PK] * 1e6          # weather that happened, not the forecast


def season(year, policy, budget=None, machines=0., farmers="rule", seed=0):
    with LK:
        E, un, mach, left = raw(year, policy, budget, machines, farmers, seed); B = raw(year, "ban", None, 0., farmers, seed)[0]
    k = truth(year); s, b = (E * k).sum(2), (B * k).sum(2); base = P.ban_day()
    return dict(year=year, policy=policy, budget=budget, machines=machines, farmers=farmers, change=round(100 * (s.sum() / b.sum() - 1), 1),
                burned=int(E.sum()), cleared=mach, unauthorized=round(100 * un, 1), left=left, worst=round(100 * np.sort(s.sum(0))[-7:].mean() / base, 1),
                smoke=(100 * s.sum(0) / base).round(1).tolist(), ban=(100 * b.sum(0) / base).round(1).tolist(), over=int((s.sum(0) > base * budget).sum()) if budget else None,
                fields=E.sum(2).astype(int).tolist(), district_smoke=(100 * s / base).round(2).tolist(), slots=E.sum((0, 1)).astype(int).tolist())
