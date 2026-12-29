# Smoke-aware burn planning for Lahore

Code, data and paper for the Agent Based Modeling project.

## Set up (once)
Use Python 3.11. In a terminal inside this folder:

    py -3.11 -m venv venv
    venv\Scripts\pip install -r requirements.txt

Put your key in `.env` as `GEMINI_API_KEY=...`. Never upload or share `.env`. Model names are in `models.env`.

## Use the planner

    venv\Scripts\python server.py

Then open http://127.0.0.1:7860. The front page explains the project. **Open the planner** leads to the system at `/app`.

1. **First start:** create the first account. It is the EPA officer, who approves plans, sets the limits and adds other people. District staff can report, plan and close days.
2. **Choose the workspace:** *Real days* uses the current forecast for today and the next two days. *Practice, 2024* replays autumn 2024 for training, and its records are kept apart. *Load sample data* in Settings fills either one with two past weeks: the fires are real (NASA VIIRS, autumn 2024, the paper's data set), the decisions and closings are simulated and marked as sample data. Remove it before entering real numbers.
3. **Waiting fields:** enter or import (CSV) how many fields still have straw, by days left before sowing.
4. **Plan:** the optimizer fills in the best plan. Change any number, and the smoke, the limit and a better option are shown at once.
5. **Officer's decision:** approve or reject, then download the PDF in English and Urdu (needs Microsoft Edge or Google Chrome).
6. **Close the day:** enter what really burned. The rest moves to the next day.

*Three weeks* gives every field a day before its deadline. *Simulation* compares two policies over a season from 2018 to 2025. *Records* keeps every version, decision and closed day. *Assistant* answers questions about the plan or the research.

**Smoke limit.** 100% is the modelled smoke of an average day under the ban in 2023-24. It is a planning limit, not a health limit. A low limit can make smoke worse, because farmers who must wait may burn in the evening.

**If something is down.** Without a forecast the plan uses averages and burns only from 11:00 to 14:00. Without a language model the assistant answers from code. Planning never needs a language model.

**Records** are SQLite files in `data/records/`, with a daily copy in the same folder (the last 30 are kept). They are not uploaded to git. The server only accepts connections from this computer.

This is a prototype. A plan is not an official permit, and nothing is sent to farmers.
The free Gemini tier allows 500 requests a day per model, so do not run tests on the day of a demo. The earlier Gradio version is still at `/classic`.

### Files of the planner
| File | What it does |
|---|---|
| `server.py`, `src/routes.py` | Web server and its requests |
| `src/planner.py` | Day plan and three-week plan with smoke limit, machines and deadlines |
| `src/workspace.py`, `src/store.py` | Real and practice days, database |
| `src/sample.py` | Sample data for both workspaces |
| `src/advisor.py` | AI explanations, with every number checked by code |
| `src/report_pdf.py` | Bilingual PDF |
| `src/simlab.py` | Simulation tool. It runs `sim.py` unchanged |
| `src/26_system_checks.py` | Tests of all of the above, without internet or language model |
| `web/index.html`, `web/landing.*`, `web/scene.js` | Front page and its 3D scene (Three.js is in `web/vendor/`) |
| `web/app.*` | The planner |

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
