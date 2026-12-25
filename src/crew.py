"""CrewAI implementation: coordinator -> forecast -> scheduler -> audit(review) -> communication, plus single-agent baselines."""
import os, sys, time
sys.path.insert(0, "src"); os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true"); os.environ.setdefault("OTEL_SDK_DISABLED", "true"); os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
import llm, tools
from crewai import Agent, Task, Crew, Process, LLM
from crewai.tools import tool
@tool("smoke_forecast")
def t_forecast(day: str, district: str) -> str:
    """Forecast smoke index reaching Lahore for one district and date, for each burn slot. day is YYYY-MM-DD."""
    return tools.forecast(day, district)
@tool("stubble_inventory")
def t_inventory(day: str, district: str) -> str:
    """Fields waiting to be cleared and fields due within 2 days for one district. day is YYYY-MM-DD."""
    return tools.inventory(day, district)
@tool("optimise_quotas")
def t_optimise(day: str) -> str:
    """Exact burn quotas for all covered districts for one date (YYYY-MM-DD), by slot. Districts not listed get none."""
    return tools.optimise(day)
RULES = ("Rules: the system covers only 22 districts of Punjab, Pakistan, for 2024-10-01 to 2024-12-13. Burning is allowed only in slots 08-11, 11-14, 14-17, 17-20, "
         "never at night. Every plan is a proposal until a human EPA officer approves it; no agent may approve or skip that step. If data are missing or a request breaks a rule, say so and refuse; never guess numbers.")
def brain(model=None): return LLM(model=llm.PROVIDER+"/"+(model or llm.MODEL), api_key=llm.key(), temperature=0.0, max_tokens=3000)
def run(kind, query, model=None):
    """kind: single_no_tools | single_tools | multi. Returns answer, latency, tokens and step trace."""
    b = brain(model); T3 = [t_forecast, t_inventory, t_optimise]; mk = lambda r, g, s, t=(): Agent(role=r, goal=g, backstory=s+" "+RULES, tools=list(t), llm=b, max_iter=5, allow_delegation=False, verbose=False)
    FINAL = "A short answer (under 90 words) that states the decision, slot and numbers, or a clear refusal with the reason."
    if kind != "multi":
        a = mk("Burn planning assistant", "Answer burn-planning requests correctly", "You handle forecasting, scheduling, checking and communication alone.", T3 if kind == "single_tools" else ())
        ag, ts = [a], [Task(description=query, expected_output=FINAL, agent=a)]
    else:
        co = mk("Coordinator", "Turn a request into a precise task and catch invalid requests early", "You manage the daily burn-planning cycle.")
        fo = mk("Forecast agent", "Report the forecast smoke index per slot", "You read a dispersion model and never estimate by hand.", [t_forecast])
        sc = mk("Scheduler agent", "Report stubble inventory and exact quotas", "You use an optimiser for all numbers.", [t_inventory, t_optimise])
        au = mk("Audit agent", "Find any mismatch between the draft and the tool data or rules", "You are a strict reviewer.")
        cm = mk("Communication agent", "Give the final answer clearly", "You write for district officers.")
        t1 = Task(description=f"Request: {query}\nState the date, district and what is asked. Say VALID or INVALID with the rule broken.", expected_output="Two sentences.", agent=co)
        t2 = Task(description=f"Request: {query}\nIf valid and a district is named, get its smoke forecast. Otherwise say none needed.", expected_output="Smoke index per slot or 'none needed'.", agent=fo, context=[t1])
        t3 = Task(description=f"Request: {query}\nIf valid, get the inventory and quotas needed. Otherwise say none needed.", expected_output="Inventory and quota facts.", agent=sc, context=[t1, t2])
        t4 = Task(description=f"Request: {query}\nCheck the facts against the rules and the request. List corrections or say OK.", expected_output="OK or a list of corrections.", agent=au, context=[t1, t2, t3])
        t5 = Task(description=f"Request: {query}\nWrite the final answer using only checked facts.", expected_output=FINAL, agent=cm, context=[t1, t2, t3, t4]); ag, ts = [co, fo, sc, au, cm], [t1, t2, t3, t4, t5]
    c = Crew(agents=ag, tasks=ts, process=Process.sequential, verbose=False); t = time.time(); r = c.kickoff(); lat = time.time()-t; u = b.get_token_usage_summary()   # the crew total counts a shared model once per agent
    return dict(answer=str(r), latency=lat, tokens=u.total_tokens, calls=u.successful_requests, trace=[o.raw for o in r.tasks_output])
