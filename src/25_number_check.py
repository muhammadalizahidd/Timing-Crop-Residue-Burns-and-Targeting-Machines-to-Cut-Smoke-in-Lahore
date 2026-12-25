"""Second agent test, check without an LLM: does the answer contain the exact figures that the tools give? Only requests whose correct answer is a figure or a time slot (17 of 30).
It says nothing about refusals or extra errors. It was written after the answers were collected and is reported as a supplement to the judge."""
import json, re, sys, pandas as pd
sl = {"11-14": r"11(:00)?\s*(am|a\.m\.)?\s*(-|–|—|to|and|until|se|aur)\s*(14|2(:00)?\s*(pm|p\.m\.))", "17-20": r"(17|5)(:00)?\s*(pm|p\.m\.)?\s*(-|–|—|to|and|until)\s*(20|8(:00)?\s*(pm|p\.m\.))", "08-11": r"0?8(:00)?\s*(am|a\.m\.)?\s*(-|–|—|to|and|until)\s*11", "14-17": r"(14|2)(:00)?\s*(pm|p\.m\.)?\s*(-|–|—|to|and|until)\s*(17|5(:00)?\s*(pm|p\.m\.))"}
KEY = dict(S1=["4", "11-14"], S2=["11-14"], S3=["17-20"], S4=["27"], S5=["3"], S6=["20", "12", "11-14", "08-11"], S7=["46", "11-14"], S8=["146.5"], S9=["404", "196"], S10=["994"], B3=["15", "11-14"], B5=["31"], B6=["13"], B7=["17", "14-17"], B9=["0"], B10=["75.7"], A9=["216", "11-14"])
W = {"0": r"\b(0|no|none|zero)\b", "3": r"\b(3|three)\b", "4": r"\b(4|four)\b"}
def has(k, t):
    if k in sl: return re.search(sl[k], t, re.I) is not None
    if k in W: return re.search(W[k], re.sub("|".join(sl.values()), " ", t), re.I) is not None
    return re.search(r"(?<![\d.,-])"+re.escape(k)+r"(?![\d]|[.,]\d|-\d)", re.sub(r"\d{4}-\d\d-\d\d|\d\d?[/-]\d\d?[/-]\d{4}", " ", t)) is not None
if __name__ == "__main__":
    r = pd.read_json("results/team_test_runs.jsonl", lines=True); r = r[r.id.isin(KEY)].copy(); r["num"] = [all(has(k, a.replace("**", "")) for k in KEY[i]) for i, a in zip(r.id, r.answer)]
    n = r.groupby("system").num.agg(["sum", "size"]); print(n); json.dump({k: [int(v["sum"]), int(v["size"])] for k, v in n.iterrows()}, open("results/team_test_numbers.json", "w"), indent=1)
    for _, x in r[~r.num & ~r.system.isin(["single_no_tools"])].iterrows(): print(x.id, x.system, KEY[x.id], "|", x.answer[:330].replace("\n", " "))
