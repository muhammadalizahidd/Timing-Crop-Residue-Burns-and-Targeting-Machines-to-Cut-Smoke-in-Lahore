# Smoke-aware burn planning for Lahore

Code, data and paper for the Agent Based Modeling project.

## Set up (once)
Use Python 3.11. In a terminal inside this folder:

    py -3.11 -m venv venv
    venv\Scripts\pip install -r requirements.txt

Put your key in `.env` as `GEMINI_API_KEY=...`. Never upload or share `.env`. Model names are in `models.env`.

## Demo

    venv\Scripts\python server.py

Then open http://127.0.0.1:7860. The page has the plan (2024 season or an upcoming day), questions to the agents, the evidence, and a research assistant (round button, bottom right).
The Gradio version is at http://127.0.0.1:7860/classic, or run `app.py` alone.
The web page is in `web/`, its server is `server.py`. The assistant is `src/kb.py` with its checked answers in `src/faq.py`; run `src/kb.py` to test it.
Planning needs no language model. In the agents tab, spare models take over when one is busy; if none answers, code reads the request and the page says so.
Approvals and notices are written to `approvals/`. Nothing is sent to anyone.
The free Gemini tier allows 500 requests a day per model and one question uses about five, so do not run tests on the day of a demo.

## Run order
| Script (in `src/`) | What it does |
|---|---|
| `00`, `03` | Download weather, PM2.5 and archived forecasts |
| `01_prepare_fires.py`, `01b_prepare_population.py` | Match fires to districts, prepare population |
| `02_dispersion.py` | Smoke transport model |
| `04_validate.py` | Compare modelled smoke with measured PM2.5 |
| `05_experiments.py` | Pilot comparison that led to the redesign |
| `09_develop.py`, `10_machines.py` | Design search on 2023-24, then policies with machines |
| `11_holdout_stats.py` | Planned tests on the unseen 2025 season |
| `06_llm_farmers.py`, `08_farmer_timing.py` | LLM farmers and check of fire timing |
| `07_sensitivity.py`, `16_cross_border.py` | Stress tests |
| `12_agent_eval.py`, `12b_rejudge.py` | First agent test: 15 requests, single agent vs. first team (`crew.py`) |
| `18_test_checks.py` | Offline tests of the rule check, answer check and offline mode |
| `19_team_eval.py` | Second agent test: 30 frozen requests, six systems (`team.py`) |
| `19c_judge_substitute.py`, `25_number_check.py` | Grades by the substitute judge, and the check of exact figures without an LLM. `19b_judge.py` can finish the grading with the originally planned judge |
| `20_more_seasons_data.py`, `21_more_seasons.py` | Five more unseen seasons, 2018-2022: `check`, `score`, `stats` |
| `22_more_pm25.py`, `23_validate_more.py` | PM2.5 for 2019-2022 and the comparison with modelled smoke |
| `24_break_even.py` | How wrong the evening smoke would have to be (exploratory) |
| `13`, `14`, `17` | Figures, architecture diagram, tables and numbers for the paper |

`sim.py` holds the farmers, policies and optimiser. `tools.py` and `crew.py` hold the agent tools and the first CrewAI team. `team.py` is the verified team, `replay.py` and `live.py` supply its data for 2024 and for upcoming days.
The raw files for `01` and `01b` are not included because of their size. Fires: https://firms.modaps.eosdis.nasa.gov/country/ (VIIRS S-NPP, Pakistan and India, 2023-2025). Population: WorldPop 2020, 1 km, UN adjusted, Pakistan (ASCII XYZ). Their processed versions are in `data/`, so everything after step `01` runs without them.
`00_fetch_data.py` takes the folder `data` as its argument.

`results/FROZEN_PROTOCOL.md` records the design and hypotheses fixed before 2025 was scored.
`results/PROTOCOL_EXTENSION.md` does the same for the five extra seasons, `results/team_test_frozen.json` for the second agent test, and `results/PROTOCOL_JUDGE_CHANGE.md` records why its judge was replaced.
`DEMO_AND_DEFENSE.md` has a demo script and likely questions.
