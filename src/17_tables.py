"""Write paper/numbers.tex and every results table from the files in results/."""
import json, glob, os, re, sys, numpy as np, pandas as pd
sys.path.insert(0, "src"); import sim; from scipy.stats import spearmanr
f0 = lambda v: f"{v:.0f}".replace("-", "$-$"); f1 = lambda v: f"{v:.1f}".replace("-", "$-$"); W = lambda n, t: open("paper/"+n, "w", encoding="utf8").write(t); N = {}
def tab(cap, lab, cols, head, rows, note): return "\\begin{table}[htbp]\n\\caption{%s}\\label{%s}\n\\small\n\\begin{tabular}{%s}\n\\toprule\n%s \\\\ \\midrule\n%s\n\\bottomrule\n\\end{tabular}\n\\tablenote{%s}\n\\end{table}\n" % (cap, lab, cols, head, "\n".join(r if r.startswith("\\") else r+" \\\\" for r in rows), note)
R = pd.concat([pd.read_csv("results/machines_dev.csv"), pd.read_csv("results/holdout_2025.csv")]).fillna({"mode": ""}); g = R.groupby(["policy", "machines", "mode", "year"])[["pak", "peak"]].mean()
c = lambda k, y, v="pak": 100*(g.loc[(*k, y), v]/g.loc[("ban", 0, "", y), v]-1)
L = [("Wind rule", ("wind", 0, "")), ("Midday rule", ("midday", 0, "")), ("Agentic schedule", ("sched", 0, "")), ("Ban + targeted machines", ("ban", .1, "target")), ("Midday rule + random machines", ("midday", .1, "random")), ("Agentic schedule + random machines", ("sched", .1, "random")), ("Midday rule + targeted machines", ("midday", .1, "target")), ("Agentic schedule + targeted machines", ("sched", .1, "target"))]
W("tab_policy.tex", tab("Change in Exposure to Pakistani Crop Smoke Relative to the Ban (\\%)", "tab:policy", "@{}lrrrr@{}", "Policy & 2023 & 2024 & 2025 (unseen) & 2025 worst 7 days", [" & ".join([n]+[f1(c(k, y)) for y in (2023, 2024, 2025)]+[f1(c(k, 2025, "peak"))]) for n, k in L], "Rule-based farmers. Machines cover 10\\% of fields. Means over 5 seeds (2023, 2024) or 20 seeds (2025). The last column is the mean of the seven days with the highest exposure."))
H = json.load(open("results/holdout_2025_tests.json")); D = dict(H1="Schedule vs. ban", H2="Schedule vs. wind rule", H3="Schedule vs. midday rule", H4="Targeted vs. random machines, with schedule", H5="Schedule vs. midday rule, both with targeted machines")
W("tab_hyp.tex", tab("Planned Hypothesis Tests on the Unseen 2025 Season", "tab:hyp", "@{}lP{2.35in}rrl@{}", "& Comparison & Difference & 95\\% CI & Supported", [f"{h} & {D[h]} & {f1(H[h]['diff_points'])} & [{f1(H[h]['ci'][0])}, {f1(H[h]['ci'][1])}] & {'Yes' if H[h]['supported'] else 'No'}" for h in H], "Differences are in percentage points of the exposure under the ban. Negative values favor the first policy. CI = confidence interval."))
s = pd.read_csv("results/sensitivity_rule.csv"); nm = {"base": "Main setting", "ban/unauthorised timing: same_as_free": "Unauthorized burning not shifted later", "ban/unauthorised timing: midday_heavy": "Unauthorized burning mostly at midday", "notice reach 25%": "Notices reach 25\\% of farmers", "notice reach 50%": "Notices reach 50\\% of farmers", "notice reach 75%": "Notices reach 75\\% of farmers", "mixing-height floor 300 m": "Mixing-height floor 300 m", "ban obeyed by 25% of burners": "25\\% of burners obey the ban", "ban obeyed by 50% of burners": "50\\% of burners obey the ban", "ban obeyed by 75% of burners": "75\\% of burners obey the ban"}
P = s.groupby(["case", "policy", "year"]).chg.mean().groupby(["case", "policy"]).mean()
W("tab_sens.tex", tab("Sensitivity of the Results to Key Assumptions", "tab:sens", "@{}lrrrr@{}", "Assumption & No control & Wind rule & Midday rule & Schedule", [" & ".join([nm[k]]+[f0(P[(k, p)]) for p in ("none", "wind", "midday", "agentic schedule")]) for k in s.case.unique()], "Change in exposure to Pakistani crop smoke relative to the ban (\\%), mean of the three seasons, rule-based farmers, no machines."))
x = pd.read_csv("results/cross_border.csv").set_index(["scope", "policy", "year"]).chg
W("tab_cross.tex", tab("Change in All Crop Smoke Reaching Lahore by Who Takes Part (\\%)", "tab:cross", "@{}lrrr@{}", "Policy & 2023 & 2024 & 2025", ["\\multicolumn{4}{@{}l}{\\emph{Only Pakistani districts take part}} \\\\"]+[" & ".join([n]+[f0(x[("PAK", p, y)]) for y in (2023, 2024, 2025)]) for n, p in (("Midday rule", "midday"), ("Agentic schedule", "sched"))]+["\\multicolumn{4}{@{}l}{\\emph{Pakistani and Indian districts take part}} \\\\"]+[" & ".join([n]+[f0(x[("BOTH", p, y)]) for y in (2023, 2024, 2025)]) for n, p in (("Midday rule", "midday"), ("Agentic schedule", "sched"))], "Relative to the ban on both sides. Smoke from Indian fires is included in the total."))
f = sim._f; pk = sim.PK[f.d]; N.update(nPakFires=f"{pk.sum():,}", nIndFires=f"{(~pk).sum():,}"); k = [np.mean(sim.loadK(y), 0)[sim.PK].mean((0, 1)) for y in (2023, 2024, 2025)]; e = [a[3]/a[1] for a in k]; N.update(eveMin=f"{min(e):.1f}", eveMax=f"{max(e):.1f}")
d = json.load(open("results/district_share.json")); N.update(topTwoSmoke=f0(d["Sheikhupura"][0]+d["Hafizabad"][0]), topTwoFields=f0(d["Sheikhupura"][1]+d["Hafizabad"][1]), jhangSmoke=f0(d["Jhang"][0]))
N.update(schedHold=f0(-c(("sched", 0, ""), 2025)), schedTarget=f0(-c(("sched", .1, "target"), 2025)), midHold=f0(-c(("midday", 0, ""), 2025)), midTarget=f0(-c(("midday", .1, "target"), 2025)), windHold=f0(-c(("wind", 0, ""), 2025)), HthreeDiff=f1(-H["H3"]["diff_points"]), HfourDiff=f1(-H["H4"]["diff_points"]), HfiveDiff=f1(-H["H5"]["diff_points"]))
v = json.load(open("results/validation.json"))
for y, a in (("2023", "A"), ("2024", "B")): q = v[y]["spearman_p_pearson"]; N.update({"rho"+a: f"{q['smoke'][0]:.2f}", "p"+a: f"{q['smoke'][1]:.2f}".lstrip("0"), "vent"+a: f"{q['invvent'][0]:.2f}", "pakSmoke"+a: f0(100*v[y]["pak_share_of_smoke"]), "pakFire"+a: f0(100*v[y]["pak_share_of_fires"])})
N.update(agentModel="gemini-3.5-flash-lite", judgeModel="gemma-4-26b-a4b-it")
TX = lambda t: re.sub(r"([%&_#])", r"\\\1", re.sub(r"[{}]|(?<![A-Za-z])'|'(?![a-z])", "", str(t))).replace("—", "---").replace("–", "--").replace("Sheikhpura", "Sheikhupura")
C = json.load(open("results/test_cases.json"))
W("tab_cases.tex", "{\\footnotesize\n\\begin{tabular}{@{}lP{2.8in}P{2.95in}@{}}\n\\toprule\nID & Request & Correct answer (computed by the tools) \\\\ \\midrule\n"+"\n".join(f"{a[0]} & {TX(a[2])} & {TX(a[3])} \\\\" for a in C)+"\n\\bottomrule\n\\end{tabular}\n\n\\medskip\\noindent\\emph{Note.} S = standard, B = boundary, A = adversarial.}\n")
# LLM farmers
rows = []; SN = [("g35_A", "Gemini 3.5, wording A"), ("g31_A", "Gemini 3.1, wording A"), ("g31_B", "Gemini 3.1, wording B")]
for a, l in SN:
    p = f"results/llmfarm_{a}.csv"
    if os.path.exists(p):
        r = pd.read_csv(p).fillna({"mode": ""}).groupby(["policy", "machines", "mode", "year"]).pak.mean(); r = r.to_dict(); z = lambda k, y: 100*(r[(*k, y)]/r[("ban", 0, "", y)]-1)
        for k, (n, kk) in enumerate(((n, q) for n, q in L if n in ("Wind rule", "Midday rule", "Agentic schedule", "Midday rule + targeted machines", "Agentic schedule + targeted machines"))):
            if k == 0: rows.append("\\multicolumn{4}{@{}l}{\\emph{%s}} \\\\" % l)
            rows.append(" & ".join([n]+[f0(z(kk, y)) for y in (2023, 2024, 2025)]))
if rows: W("tab_llmfarm.tex", tab("Policy Results With LLM Farmers (\\%)", "tab:llmfarm", "@{}lrrr@{}", "Policy & 2023 & 2024 & 2025", rows, "Change in exposure to Pakistani crop smoke relative to the ban simulated with the same farmers."))
F = glob.glob("results/agent_runs_*.jsonl")
if F:
    r = pd.concat(pd.read_json(q, lines=True) for q in F); o = []
    for s_, n in (("single_no_tools", "Single agent, no tools"), ("single_tools", "Single agent, tools"), ("multi", "First five-agent team")):
        q = r[r.system == s_]; o.append(f"{n} & {q.judge_score.mean():.2f} & {100*(q.judge_score >= 4).mean():.0f} & {100*q.judge_hallucinated.astype(float).mean():.0f} & {q.latency.median():.1f} & {q.tokens.mean():,.0f} & {q.calls.mean():.1f}")
    W("tab_agents.tex", tab("Results of the First Agent Test", "tab:agenttest", "@{}lrrrrrr@{}", "System & Score & Pass (\\%) & Invented (\\%) & Time (s) & Tokens & Calls", o, f"Fifteen requests per system, each run {r.rep.nunique()} times. Score is the mean judge score from 1 to 5. Pass means a score of at least 4. Invented is the share of answers flagged for invented facts. Time is the median response time. Tokens and calls are means per request.")); print("\n".join(o))
    WORD = dict(single_no_tools="None", single_tools="Tools", multi="Multi")
    for s_, n in WORD.items():
        q = r[r.system == s_]; N.update({"pass"+n: f0(100*(q.judge_score >= 4).mean()), "score"+n: f"{q.judge_score.mean():.2f}", "time"+n: f"{q.latency.median():.1f}", "tok"+n: f"{q.tokens.mean():,.0f}"})
        if "judge_score_v1" in r: N["passOld"+n] = f0(100*(q.judge_score_v1 >= 4).mean())
        z = q[q.numbers_ok.notna()]; N["num"+n] = f"{int(z.numbers_ok.astype(float).sum())} of {len(z)}"
    N.update(tokRatio=f"{r[r.system == 'multi'].tokens.mean()/r[r.system == 'single_tools'].tokens.mean():.1f}", nReps=str(r.rep.nunique()), nAnswers=str(len(r)), nPerSystem=str(len(r)//3))
# second agent test (30 frozen requests, five systems)
N["teamModel"] = "gemma-4-26b-a4b-it"; p = "results/team_test_runs.jsonl"
if os.path.exists(p) and "score" in (r := pd.read_json(p, lines=True)):
    from scipy.stats import binomtest
    NM = [("single_no_tools", "Single agent, no tools", "NoTool"), ("single_tools", "Single agent, tools", "Tool"), ("multi", "First team, no checks", "First"), ("single_verified", "Single agent, tools and checks", "SingleV"), ("verified", "Verified team", "Team"), ("code_only", "Code only, no LLM", "Code")]; r["ok"] = r.score >= 4; o = []
    for s_, n, k in NM:
        q = r[r.system == s_]; ci = binomtest(int(q.ok.sum()), len(q)).proportion_ci(method="wilson"); z = q.groupby("category").ok.sum(); a_ = q[q.answer.str.len() > 0]
        o.append(f"{n} & {int(q.ok.sum())} of {len(q)} & [{100*ci.low:.0f}, {100*ci.high:.0f}] & {z['standard']} & {z['boundary']} & {z['adversarial']} & {int(q.invented.sum())} & {a_.tokens.mean():,.0f} & {a_.calls.mean():.1f}")
        N.update({"tt"+k: str(int(q.ok.sum())), "ttp"+k: f0(100*q.ok.mean()), "tti"+k: str(int(q.invented.sum())), "ttk"+k: f"{a_.tokens.mean():,.0f}", "ttn"+k: str(int((q.answer.str.len() == 0).sum()))})
    W("tab_team.tex", tab("Results of the Second Agent Test on 30 New Requests", "tab:team", "@{}P{1.45in}lrrrrrrr@{}", "System & Passed & 95\\% CI (\\%) & S & B & A & Invented & Tokens & Calls", o, "S, B, and A are the requests passed out of ten standard, ten boundary, and ten adversarial ones. Invented is the number of answers flagged for invented facts. Tokens and calls are means per answered request. CI = Wilson confidence interval for the pass rate.")); print("\n".join(o))
    w = r.pivot(index="id", columns="system", values="ok")
    for a, b, k in (("verified", "multi", "First"), ("verified", "single_tools", "Tool"), ("verified", "single_verified", "SingleV"), ("verified", "code_only", "Code")):
        x, y = int((w[a] & ~w[b]).sum()), int((~w[a] & w[b]).sum()); pv = binomtest(x, x+y).pvalue if x+y else 1.; N.update({"win"+k: str(x), "lose"+k: str(y), "mc"+k: "< .001" if pv < .001 else "= "+(f"{pv:.3f}" if pv < .1 else f"{pv:.2f}").lstrip("0") if pv < .995 else "= 1.00"})
    v = r[r.system.isin(["verified"])]; N.update(ttRewr=str(int((v.rewrites > 0).sum())), ttRep=str(int(v.repairs.map(lambda q: isinstance(q, list) and len(q) > 0).sum())), ttTempl=str(int(v.repairs.map(lambda q: "template" in str(q)).sum())))
    for c_, k in (("score_reg", "A"), ("score_38", "B")): b = r[r[c_].notna()]; N.update({"jgN"+k: str(len(b)), "jgSame"+k: str(int(((b.score >= 4) == (b[c_] >= 4)).sum()))})
    N["teamJudge"] = str(r.judge.iloc[0]); nk = json.load(open("results/team_test_numbers.json")); N.update({"num"+k+"Two": str(nk[s_][0]) for s_, _, k in NM}, numAll=str(nk["verified"][1]), ttkExtra=f0(100*(r[(r.system == "verified") & (r.answer.str.len() > 0)].tokens.mean()/r[r.system == "single_verified"].tokens.mean()-1)))
    C2 = json.load(open("results/team_test_frozen.json", encoding="utf8"))["cases"]
    W("tab_cases2.tex", "\n\n\\clearpage\n\\noindent".join("{\\footnotesize\n\\begin{tabular}{@{}lP{2.8in}P{2.95in}@{}}\n\\toprule\nID & Request & Correct answer (computed by the tools) \\\\ \\midrule\n"+"\n".join(f"{a['id']} & {TX(a['question'])} & {TX(a['truth'])} \\\\" for a in part)+"\n\\bottomrule\n\\end{tabular}}" for part in (C2[:10], C2[10:20], C2[20:]))+"\n")
# five more unseen seasons
if os.path.exists("results/more_seasons_tests.json"):
    t = pd.read_csv("results/more_seasons_table.csv", index_col=0); E = json.load(open("results/more_seasons_tests.json")); V = json.load(open("results/validation_more.json"))
    W("tab_seasons.tex", tab("The Frozen Design in Five More Unseen Seasons (\\%)", "tab:seasons", "@{}lrrrrrr@{}", "Policy & 2018 & 2019 & 2020 & 2021 & 2022 & Mean", [" & ".join([k]+[f0(v) for v in r]) for k, r in t.iterrows()], "Change in exposure to Pakistani crop smoke relative to the ban, rule-based farmers, 10 seeds a season. Machines cover 10\\% of fields."))
    NT = dict(E1="Schedule vs. ban", E2="Schedule vs. wind rule", E3="Schedule vs. midday rule", E4="Targeted vs. random machines", E5="Schedule vs. midday rule, both with targeted machines", E6="Midday rule vs. schedule: loss below 5 points")
    W("tab_ext.tex", tab("Planned Tests on the Five Additional Seasons", "tab:ext", "@{}lP{2.9in}rlr@{}", "Test & Comparison & Difference & 95\\% CI & Supported", [f"{h} & {n} & {f1(E[h]['diff_points'])} & [{f1(E[h]['ci'][0])}, {f1(E[h]['ci'][1])}] & {'Yes' if E[h]['supported'] else 'No'}" for h, n in NT.items()], "Differences are percentage points of the exposure under the ban, averaged over the five seasons. Negative values favor the first policy. In E6 a positive value is the loss from using the simpler rule."))
    m = V["mean"]; n = V["mean_new_seasons"]; g = lambda v: f1(abs(v)); N.update(xSched=f0(-t.loc["Agentic schedule", "mean"]), xMid=f0(-t.loc["Midday rule", "mean"]), xWind=f0(-t.loc["Wind rule", "mean"]), xSchedT=f0(-t.loc["Agentic schedule + targeted machines", "mean"]), xMidT=f0(-t.loc["Midday rule + targeted machines", "mean"]), xMidLo=f0(min(-t.loc["Midday rule"].iloc[:5])), xMidHi=f0(max(-t.loc["Midday rule"].iloc[:5])), xSchedLo=f0(min(-t.loc["Agentic schedule"].iloc[:5])), xSchedHi=f0(max(-t.loc["Agentic schedule"].iloc[:5])), xThree=g(E["E3"]["diff_points"]), xFour=g(E["E4"]["diff_points"]), xSix=g(E["E6"]["diff_points"]), xSixHi=f1(E["E6"]["ci"][1]),
        vAll=f"{m['V1']:.2f}", vAllLo=f"{m['V1_ci'][0]:.2f}", vAllHi=f"{m['V1_ci'][1]:.2f}", vPart=f"{m['V2']:.2f}", vPartLo=f"{m['V2_ci'][0]:.2f}", vPartHi=f"{m['V2_ci'][1]:.2f}", vN=str(m["seasons"]), vPartNew=f"{n['V2']:.2f}", vPartNewLo=f"{n['V2_ci'][0]:.2f}", vPartNewHi=f"{n['V2_ci'][1]:.2f}")
if os.path.exists("results/break_even.json"): z = json.load(open("results/break_even.json")); N.update(beHalf=f0(-z["evening"]["0.5"][0]), beQuarter=f0(-z["evening"]["0.25"][0]), beQuarterMin=f0(-z["evening"]["0.25"][1]), beBoth=f0(100*z["afternoon_and_evening"]["break_even"]), beTimes=f0(1/z["afternoon_and_evening"]["break_even"]), beEve=f0(z["ban_share_by_slot"][3]))
Q = {"R": sim.rule_table(), **{a: np.load(f"results/farmers_{a}.npy") for a, _ in SN}}
b = [100*Q[a][1, ..., 1].mean() for a, _ in SN]; w = [100*Q[a][3:5, ..., 1].mean() for a, _ in SN]; p = [100*Q[a][2, ..., 0].mean() for a, _ in SN]
N.update(banLo=f0(min(b)), banHi=f0(max(b)), waitLo=f0(min(w)), waitHi=f0(max(w)), permLo=f0(min(p)), permHi=f0(max(p)), banRule=f0(100*Q["R"][1, ..., 1].mean()), waitRule=f0(100*Q["R"][3:5, ..., 1].mean()))
def rng(kk, y=2025):
    v = []
    for a, _ in SN: h = pd.read_csv(f"results/llmfarm_{a}.csv").fillna({"mode": ""}).groupby(["policy", "machines", "mode", "year"]).pak.mean().to_dict(); v.append(-100*(h[(*kk, y)]/h[("ban", 0, "", y)]-1))
    return f"{min(v):.0f}\\% to {max(v):.0f}\\%"
N.update(llmSched=rng(("sched", 0, "")), llmMid=rng(("midday", 0, "")), llmWind=rng(("wind", 0, "")), llmSchedT=rng(("sched", .1, "target")), llmMidT=rng(("midday", .1, "target")))
W("numbers.tex", "".join("\\newcommand{\\%s}{%s}\n" % kv for kv in N.items())); print(N)
