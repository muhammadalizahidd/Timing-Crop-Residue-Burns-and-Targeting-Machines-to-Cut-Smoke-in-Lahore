"""Second agent test: one substitute judge grades all 180 answers in 4 batches of 45 (see results/PROTOCOL_JUDGE_CHANGE.md). Grades are saved per batch, so a second call continues where the first stopped.
19c_judge_substitute.py MODEL"""
import sys, json, random, time, hashlib, requests, importlib.util
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "src"); import llm
sp = importlib.util.spec_from_file_location("jb", "src/19b_judge.py"); jb = importlib.util.module_from_spec(sp); sp.loader.exec_module(jb); te = jb.te
M = sys.argv[1]; L = [json.loads(l) for l in te.OUT.open(encoding="utf8")]; o = list(range(len(L))); random.Random(7).shuffle(o); NET = [i for i, j in enumerate(L) if "getaddrinfo" in str(j.get("error"))]
def grade(g, L=L, tries=3):
    x = jb.text(L, g); p = llm.C/("judge45_"+hashlib.sha256((M+x).encode()).hexdigest()[:20]+".json")
    if p.exists(): return {int(k): v for k, v in json.loads(p.read_text(encoding="utf8")).items()}
    for n in range(tries):
        t = time.time()
        try: r = requests.post(llm.URL+"/chat/completions", headers=llm._h(), json=dict(model=M, messages=[{"role": "user", "content": x}], temperature=0.0, max_tokens=40000), timeout=280)
        except requests.exceptions.RequestException as e: print(type(e).__name__, flush=True); continue
        print(time.strftime("%H:%M:%S"), r.status_code, round(time.time()-t), "s", "daily limit" if "PerDay" in r.text and not r.ok else "", flush=True)
        if r.ok:
            try: a = {int(q["n"]): q for q in llm.parse(r.json()["choices"][0]["message"]["content"])["grades"]}
            except Exception: print("unreadable", flush=True); continue
            if all(i in a for i in g): p.write_text(json.dumps(a), encoding="utf8"); return a
        elif "PerDay" in r.text: return {}
        time.sleep(15)
    return {}
if __name__ == "__main__":
    ok = {}
    with ThreadPoolExecutor(2) as x: [ok.update(a) for a in x.map(grade, [o[i:i+45] for i in range(0, 180, 45)])]
    print("graded", len(ok), "of 180")
    if len(ok) == 180: (jb.R/"team_test_grades_substitute.json").write_text(json.dumps(dict(judge=M, grades={str(k): v for k, v in ok.items()}, network_errors=NET), indent=0), encoding="utf8"); print("SAVED")
    if len(ok) == 180:                                      # apply: scores, last tries, agreement with the two judges that ran out
        T = {(j["id"], j["system"]): j for j in map(json.loads, (jb.R/"team_test_third_try.jsonl").open(encoding="utf8"))} if (jb.R/"team_test_third_try.jsonl").exists() else {}; L2 = [dict(j) for j in L]; new, wait = [], []
        G = [o[i:i+15] for i in range(0, 180, 15)]; e1, e2 = {}, {}
        for g in G: e1.update(jb.saved(jb.text(L, g), g) or {}); e2.update(jb.saved(jb.text(L, g), g, "gemini-3.8-flash") or {})
        for i in NET:
            k = (L[i]["id"], L[i]["system"])
            if k == ("A8", "single_no_tools"): L2[i] = {**L[i], "error": "no usable reply from the model in three tries"}
            elif k in T:
                L2[i] = T[k]
                if T[k]["answer"]: new.append(i)
            else: wait.append(k)
        if new: ok.update(grade(new, L2) or sys.exit("extra batch not graded"))
        for i in range(180):
            L2[i].update(score=int(ok[i]["score"]), invented=bool(ok[i]["invented"]), reason=ok[i]["reason"], judge=M)
            for e, n in ((e1, "score_reg"), (e2, "score_38")):
                if i in e and i not in new: L2[i][n] = int(e[i]["score"])
        import pandas as pd; r = pd.DataFrame(L2); r["ok"] = r.score >= 4; print("still waiting for:", wait)
        print(r.pivot_table(index="category", columns="system", values="ok", aggfunc="sum", margins=True).to_string()); print(r.groupby("system")[["score", "invented"]].agg(dict(score="mean", invented="sum")).round(2).to_string())
        for n in ("score_reg", "score_38"): b = r[r[n].notna()]; print(n, len(b), "same pass/fail", int(((b.score >= 4) == (b[n] >= 4)).sum())); [print("   DISAGREE", q.id, q.system, q.score, q[n], q.reason, "|", q.answer[:150].replace("\n", " ")) for _, q in b[(b.score >= 4) != (b[n] >= 4)].iterrows()]
        for j in L2:
            if j["score"] < 4 and j["system"] not in ("single_no_tools", "code_only"): print(j["id"], j["system"], j["score"], j["invented"], j["reason"], "|", j["answer"][:170].replace("\n", " "))
            elif j["score"] >= 4 and j["invented"]: print("PASS+INVENTED", j["id"], j["system"], j["reason"])
        if not wait: te.OUT.write_text("".join(json.dumps(j, ensure_ascii=False)+"\n" for j in L2), encoding="utf8"); print("WRITTEN")
