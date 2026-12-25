"""Finishes the grading of the second agent test with the registered judge after its daily limit resets (see results/PROTOCOL_JUDGE_CHANGE.md).
Batches graded before the limit are kept. Every request counts against the limit of 20 a day, also a refused one, so there are few, spaced retries. A second call continues where the first stopped.
19b_judge.py [HH:MM]      waits until that time first and keeps the computer awake"""
import sys, json, random, time, hashlib, pathlib, requests, importlib.util
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "src"); import llm
sp = importlib.util.spec_from_file_location("te", "src/19_team_eval.py"); te = importlib.util.module_from_spec(sp); sp.loader.exec_module(te)
M = te.JU; R = pathlib.Path("results"); USED = [0]
def path(prompt, model=M, tag="team0"): return llm.C/(hashlib.sha256((tag+json.dumps(dict(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=12000), sort_keys=True)).encode()).hexdigest()[:24]+".json")
def text(L, g): return te.JP.format(items="\n".join(f"--- Item {i}\nQuestion: {L[i]['question']}\nGround truth: {L[i]['truth']}\nAnswer: {L[i]['answer'][:1500] or '(no answer)'}" for i in g))
def saved(prompt, g, model=M):
    for t in range(4):
        p = path(prompt, model, f"team{t}")
        if p.exists():
            a = {int(x["n"]): x for x in llm.parse(json.loads(p.read_text(encoding="utf8"))["text"])["grades"]}
            if all(i in a for i in g): return {i: a[i] for i in g}
def ask(prompt, g):
    for n in range(6):
        if USED[0] >= 17: return None
        USED[0] += 1; t = time.time()
        try: r = requests.post(llm.URL+"/chat/completions", headers=llm._h(), json=dict(model=M, messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=12000), timeout=240)
        except requests.exceptions.RequestException as e: print(time.strftime("%H:%M:%S"), type(e).__name__, flush=True); time.sleep(30); continue
        print(time.strftime("%H:%M:%S"), r.status_code, round(time.time()-t), "s", flush=True)
        if r.ok:
            x = r.json()["choices"][0]["message"].get("content") or ""; p = path(prompt); p.write_text(json.dumps(dict(text=x)), encoding="utf8")
            try: a = saved(prompt, g)
            except Exception: a = None
            if a: return a
            p.unlink(); print("unreadable or incomplete grades", flush=True)
        elif "PerDay" in r.text: USED[0] = 99; print("daily limit reached", flush=True); return None
        time.sleep(45)
if __name__ == "__main__":
    if len(sys.argv) > 1:
        import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        while time.strftime("%H:%M") < sys.argv[1]: time.sleep(20)
    L = [json.loads(l) for l in te.OUT.open(encoding="utf8")]; o = list(range(len(L))); random.Random(7).shuffle(o); G = [o[i:i+15] for i in range(0, 180, 15)]
    old = [dict(j) for j in L]; net = [i for i, j in enumerate(L) if "getaddrinfo" in str(j.get("error"))]; T = {}
    if (R/"team_test_third_try.jsonl").exists(): T = {(j["id"], j["system"]): j for j in map(json.loads, (R/"team_test_third_try.jsonl").open(encoding="utf8"))}
    for i in net:
        k = (L[i]["id"], L[i]["system"])
        if k == ("A8", "single_no_tools"): L[i] = {**L[i], "answer": "", "error": "no usable reply from the model in three tries"}
        elif k in T: L[i] = T[k]
        else: raise SystemExit(f"{k} still needs its last try")
    ok, todo = {}, []
    for g in G:
        a = saved(text(old, g), g)
        if a: ok.update({i: a[i] for i in g if L[i]["answer"] == old[i]["answer"]})
        else: todo.append(g)
    rest = [i for g in G if g not in todo for i in g if i not in ok]; todo += [rest] if rest else []; print("graded before:", len(ok), "| batches to do:", len(todo), flush=True)
    with ThreadPoolExecutor(2) as x:
        for g, a in zip(todo, x.map(lambda g: saved(text(L, g), g) or ask(text(L, g), g), todo)): ok.update(a or {})
    print("graded", len(ok), "of 180, requests used", USED[0])
    if len(ok) < 180: sys.exit(3)
    e2 = {}
    for g in G: e2.update(saved(text(old, g), g, "gemini-3.8-flash") or {})
    for i in o:
        L[i].update(score=int(ok[i]["score"]), invented=bool(ok[i]["invented"]), reason=ok[i]["reason"], judge=M)
        if i in e2 and L[i]["answer"] == old[i]["answer"]: L[i].update(score_38=int(e2[i]["score"]), reason_38=e2[i]["reason"])
    te.OUT.write_text("".join(json.dumps(j, ensure_ascii=False)+"\n" for j in L), encoding="utf8"); import pandas as pd; r = pd.DataFrame(L); r["ok"] = r.score >= 4
    print(r.pivot_table(index="category", columns="system", values="ok", aggfunc="sum", margins=True).to_string()); print(r.groupby("system")[["score", "invented", "tokens", "calls"]].mean().round(2).to_string()); b = r[r.score_38.notna()]; print("second judge", len(b), "same pass/fail", int(((b.score >= 4) == (b.score_38 >= 4)).sum()))
    for j in L:
        if j["score"] < 4 and j["system"] not in ("single_no_tools", "code_only"): print(j["id"], j["system"], j["score"], j["reason"], "|", j["answer"][:160].replace("\n", " "))
