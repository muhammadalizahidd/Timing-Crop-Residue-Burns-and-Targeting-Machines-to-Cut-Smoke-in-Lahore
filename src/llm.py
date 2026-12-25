"""LLM access (Gemini or Groq) with caching, rate-limit handling and token logging. The key is read from .env and never printed."""
import os, json, time, hashlib, pathlib, re, requests, threading
from dotenv import dotenv_values
ROOT = pathlib.Path(__file__).parent.parent
CFG = {k: (v or "").strip() for k, v in {**dotenv_values(ROOT/"models.env"), **dotenv_values(ROOT/".env", encoding="utf-8-sig")}.items()}
KEY = os.getenv("LLM_TEST_KEY") or CFG.get("GEMINI_API_KEY") or CFG.get("GOOGLE_API_KEY") or CFG.get("GROQ_API_KEY") or ""
PROVIDER = "groq" if KEY.startswith("gsk_") else "gemini"      # works whichever line the key was pasted on
URL = {"groq": "https://api.groq.com/openai/v1", "gemini": "https://generativelanguage.googleapis.com/v1beta/openai"}[PROVIDER]
MODEL = os.getenv("LLM_MODEL") or CFG.get("LLM_MODEL", ""); JUDGE = os.getenv("LLM_JUDGE_MODEL") or CFG.get("LLM_JUDGE_MODEL", "") or MODEL
C = ROOT/"results/llm_cache"; C.mkdir(parents=True, exist_ok=True)
_lk, _next = threading.Lock(), [0.0]
def pace(gap=float(os.getenv("LLM_GAP", 4.6))):               # about 13 requests a minute; the free tier allows 15 per model
    with _lk: w = max(0, _next[0]-time.time()); _next[0] = time.time()+w+gap
    time.sleep(w)
def key():
    if not KEY: raise SystemExit("No API key found in smoke_agents/.env")
    return KEY
def _h(): return {"Authorization": "Bearer "+key()}
def models():
    r = requests.get(URL+"/models", headers=_h(), timeout=30); r.raise_for_status(); return sorted(m["id"].replace("models/", "") for m in r.json()["data"])
def chat(messages, model=None, temperature=0.0, max_tokens=3000, tag=""):
    body = dict(model=model or MODEL, messages=messages, temperature=temperature, max_tokens=max_tokens)
    p = C/(hashlib.sha256((tag+json.dumps(body, sort_keys=True)).encode()).hexdigest()[:24]+".json")
    if p.exists(): return json.loads(p.read_text(encoding="utf8"))
    for n in range(12):
        pace(); t = time.time()
        try: r = requests.post(URL+"/chat/completions", headers=_h(), json=body, timeout=float(os.getenv('LLM_TIMEOUT', 60)))
        except requests.exceptions.RequestException: time.sleep(5); continue
        if r.status_code == 429 or r.status_code >= 500:
            if "PerDay" in r.text: raise RuntimeError("daily free limit reached: "+r.text[:300])
            m = re.search(r"retry in ([\d.]+)s", r.text); time.sleep(min(float(m.group(1)) if m else 6*(n+1), 65)+.5); continue
        if not r.ok: raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        j = r.json(); o = dict(text=j["choices"][0]["message"].get("content") or "", usage=j["usage"], latency=time.time()-t, model=j.get("model", body["model"]))
        if o["text"]: p.write_text(json.dumps(o), encoding="utf8")
        return o
    raise RuntimeError("the provider kept refusing the request")
def parse(s):
    s = s.split("</thought>")[-1]; m = re.search(r"\{.*\}", s, re.S); return json.loads(m.group(0)) if m else None
if __name__ == "__main__": print("provider", PROVIDER, "| key found", bool(KEY)); print(models())
