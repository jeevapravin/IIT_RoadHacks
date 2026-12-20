# Thunai (துணை)

*Thunai* is Tamil for companion or support. It helps a dispatcher send the ambulance that can reach the right side of a divided road, and get a clear yes from a hospital.

> **Controlled exercise only.** Ambulances, hospitals and incidents are invented. It is not connected to 108, has no sign-in, and must never guide a real emergency. Use no patient data.

![Control room](docs/control-desktop.png)

## 1. Theme and problem

Road Safety Hackathon 2027, Theme 3: Emergency Care that Saves Crash Victims.

At Vandalur on GST Road, an ambulance 77 m from a crash can face a 3.0 km drive because it is on the opposite side. Another ambulance 541 m away arrives first. Phone GPS cannot reliably separate two points 12 m apart. Later, a hospital that cannot treat the patient means another transfer.

## 2. Solution overview

1. **Ask:** "Is the traffic beside you heading to Tambaram or Chengalpattu?", in Tamil and English.
2. **Rank:** every ambulance and hospital pair, by one-way road time and the care needed.
3. **Offer:** the crew leaves at once. The hospital has 120 seconds to accept or decline.
4. **Hold:** a yes holds one slot for 180 seconds. Two ambulances cannot hold the same slot.

Nothing is suggested until a person confirms the side.

## 3. How it works

| Part | Role |
|---|---|
| `web/` | Story, corridor and four role screens. Plain JavaScript and [Leaflet](web/vendor/LEAFLET-LICENSE.txt) |
| `backend/main.py` | FastAPI commands and a live event stream |
| `backend/service.py` | Ranking, offers, holds and conflict checks |
| `backend/store.py` | SQLite with immediate write transactions |
| `scripts/corridor_study.py` | Offline simulation of 29 km of GST Road |

No AI model makes a medical or dispatch decision. If the hospital declines, the crew stays assigned and the next hospital is suggested. If the network drops, the screen says it is out of date and locks its buttons.

## 4. Setup and run

Needs Python 3.10 or later.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Mac or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. Screens: `#story`, `#corridor`, `#control`, `#citizen`, `#crew`, `#hospital`.

**New exercise** in Control clears all incidents and marks every hospital ready. **Report test incident** in Reporter adds one to the list. To keep data in another file, set `TRAUMALINK_DB` before starting. (The variable keeps the project's earlier name.)

**Tests**

```sh
python -m unittest discover -s tests -v
python scripts/evaluate.py
node tests/browser.cjs
```

The browser test needs Node and Chrome. Run `npm i playwright-core` in any folder and set `PLAYWRIGHT_DIR` to that folder.

## 5. Data and costs

| Data | Source | Note |
|---|---|---|
| `data/vandalur_routes.json` | [OSRM](https://project-osrm.org/), 20 December 2026 | 10 real road routes. Example ambulance positions |
| `data/corridor_graph.json`, `data/corridor.json` | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL | Road network and simulation results |
| `data/sample_profile.json` | Two workbooks supplied to the team | Totals only. One sheet is labelled dummy data. Originals stay private and are not in this repository |

The prototype uses no paid licences or APIs and runs on one laptop. A pilot would need one server, staff time and training. No budget has been quoted.

## 6. Results, including where it fails

**One real road case, Vandalur:** the faster unit needs 51.2 s against 197.3 s, a difference of 146.1 s. Swap the side and the result reverses.

**29 km simulation:** 115 points, both sides, 200 random layouts of 10 hypothetical ambulances (46,000 cases).

| Result | Value | Range over 12 setups |
|---|---|---|
| Best ambulance changes when only the side changes | 27.4% | 16% to 74% |
| Straight-line nearest is not the fastest | 38.3% | 19% to 60% |
| Extra time from choosing for the wrong side, median | 0 s | 0 to 55 s |
| Same, slowest 10% of cases | 124 s or more | 78 to 242 s |

**Where it does not help, or may fail**

- In most simulated cases the side makes no difference. The cost is concentrated between Irumbuliyur and Urapakkam. Vandalur is the worst stretch, not a typical one.
- A road router that already knows the correct side also picks the right unit. If GPS error is 10 m and side is ignored, we estimate about 5% of calls get the wrong unit.
- We have not measured how often callers get the side right, including at night, in rain or on rural roads.
- No live traffic, real 108 positions, wrong-side driving or crews crossing on foot. Gaps in the divider that are missing from OpenStreetMap would overstate detours.
- No claim is made about response times or lives saved.

Checks: [docs/VALIDATION.md](docs/VALIDATION.md). Sources and prior work: [docs/EVIDENCE.md](docs/EVIDENCE.md).

## 7. Demo and pitch

- Pitch deck: [docs/Thunai.pptx](docs/Thunai.pptx)
- Demo video: https://youtu.be/iI3f_mFcHTc
- Demo script: [docs/DEMO.md](docs/DEMO.md)

## 8. Team

Third-year students, Shiv Nadar University Chennai.

| Name | Department | Role |
|---|---|---|
| Uvan Adhithya | AI and Data Science | Product and full-stack engineering |
| Ajay Saravana Chockalingam | AI and Data Science | Problem research and data collection |
| Jeeva Pravin | IoT | Geospatial and backend |
| Nhavyae US | IoT | Design and UI/UX |

Built with AI assistance (Claude Code and Codex).

**Photos in the deck, Wikimedia Commons, CC BY-SA 3.0:** [GST Road](https://commons.wikimedia.org/wiki/File:GST_Road.jpg) by Braveman2, cropped. [The 108 Ambulance](https://commons.wikimedia.org/wiki/File:The_108_Ambulance.jpg) by UY Scuti, cropped, number plate covered.
