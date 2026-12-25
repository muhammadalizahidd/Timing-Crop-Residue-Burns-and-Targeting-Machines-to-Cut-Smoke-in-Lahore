"""Grade every stored answer with one judge model and the clarified rubric. The first scores are kept as judge_score_v1."""
import sys, json, glob, importlib; sys.path.insert(0, "src"); import llm; ev = importlib.import_module("12_agent_eval"); from concurrent.futures import ThreadPoolExecutor
def grade(j):
    for k in range(4):
        try:
            g = llm.parse(llm.chat([{"role": "user", "content": ev.JP.format(q=j["question"], t=j["truth"], a=j["answer"] or "(no answer)")}], model=llm.JUDGE, tag=f"v2{j['rep']}{j['system']}{k}")["text"])
            if g and 1 <= int(g["score"]) <= 5: return g
        except (ValueError, KeyError, TypeError): pass
    raise RuntimeError("no valid grade for "+j["case"])
for p in glob.glob("results/agent_runs_*.jsonl"):
    L = [json.loads(l) for l in open(p, encoding="utf8")]
    with ThreadPoolExecutor(6) as x: G = list(x.map(grade, L))
    for j, g in zip(L, G):
        if "judge_score_v1" not in j: j["judge_score_v1"], j["judge_hallucinated_v1"], j["judge_v1"] = j["judge_score"], j["judge_hallucinated"], j["judge"]
        j.update(judge_score=int(g["score"]), judge_hallucinated=bool(g["hallucinated"]), judge_reason=g["reason"], judge=llm.JUDGE)
    open(p, "w", encoding="utf8").write("".join(json.dumps(j, ensure_ascii=False)+"\n" for j in L)); print(p, len(L), "graded by", llm.JUDGE)
