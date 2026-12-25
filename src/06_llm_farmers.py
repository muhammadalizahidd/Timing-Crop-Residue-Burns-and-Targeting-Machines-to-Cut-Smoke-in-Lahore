"""Ask LLM farmer personas what they would do; save P[state,daybin,size,machine,debt,action]. Usage: 06_llm_farmers.py <prompt variant A|B> <out.npy>"""
import sys, itertools, json, numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "src"); import llm, sim
V, out = sys.argv[1], sys.argv[2]
NOTE = {"none": "There is no rule against burning and you have received no notice.",
 "ban": "Burning is banned all season. Satellites and officers look for fires and a fine is possible, but many neighbours still burn.",
 "permit_today": "An SMS from the district office says: your field may be burned today in a stated time slot chosen so the smoke misses Lahore. No fine applies in that slot. Outside it, a fine is possible.",
 "window_soon": "An SMS from the district office says: do not burn today, the wind would carry smoke to Lahore. You will get a legal burn slot within the next two days. Burning today risks a fine.",
 "no_window": "An SMS from the district office says: do not burn today, the wind would carry smoke to Lahore. No date for your legal burn slot has been set yet. Burning today risks a fine."}
DAY = ["2 days", "5 days", "12 days"]; SZ = ["3 acres", "12 acres", "40 acres"]
MC = ["You have no access to a Happy Seeder or other residue machine.", "You can rent a Happy Seeder or other residue machine nearby, at a cost."]
DB = ["You have no serious debt.", "You owe money to a commission agent and cash is short."]
def ask(k):
    s, b, z, m, q = k
    per = f"You farm {SZ[z]} of rice and wheat in Punjab, Pakistan. The rice is harvested and loose straw covers your field. You have {DAY[b]} left before wheat must be sown. {MC[m]} {DB[q]} {NOTE[sim.STATES[s]]}"
    if V == "A": u = per+"\n\nThink of 100 farmers in exactly this position today. How many would take each action today?"
    else: u = "Predict behaviour realistically, not ideally.\n\n"+per+"\n\nSplit 100 such farmers by what they actually do today."
    u += '\nActions: burn_as_told (burn in the permitted slot; only possible if a slot was given for today), burn_unauthorised (burn today without permission or at another time; if there is no rule, any burning today counts here), wait (do nothing today), machinery (clear the straw by machine today).\nReply with only JSON: {"burn_as_told":int,"burn_unauthorised":int,"wait":int,"machinery":int}, summing to 100.'
    for tr in range(3):
        try:
            j = llm.parse(llm.chat([{"role": "user", "content": u}], tag=f"{V}{tr}")["text"]); a = np.array([float(j[x]) for x in sim.ACTIONS])
            raw = a.copy()
            if s != 2: a[1] += a[0]; a[0] = 0
            if m == 0: a[2] += a[3]; a[3] = 0
            if a.sum() > 0 and (a >= 0).all(): return k, a/a.sum(), raw
        except (ValueError, KeyError, TypeError): pass
    return k, None, None
P = np.full((5, 3, 3, 2, 2, 4), np.nan); bad = 0; raws = {}
with ThreadPoolExecutor(3) as x:
    for k, a, r in x.map(ask, itertools.product(range(5), range(3), range(3), range(2), range(2))):
        if a is None: bad += 1; P[k] = sim.rule_table()[k]
        else: P[k] = a; raws[str(k)] = r.tolist()
np.save(out, P); json.dump(dict(model=llm.MODEL, variant=V, unparsed=bad, raw=raws), open(out.replace(".npy", ".json"), "w"))
print("model", llm.MODEL, "variant", V, "unparsed (rule fallback)", bad)
for s, n in enumerate(sim.STATES): print(n, P[s].mean((1, 2, 3)).round(2).tolist())
