# TraumaLink

A localhost exercise for comparing directed road access and coordinating a receiving slot at Vandalur. All resource locations, service requirements, readiness declarations and incidents are exercise data. Roles are views without authentication. Use no patient data, live dispatch, real capacity claims or emergency calls.

## Run in three commands

From the extracted project directory, with Python 3.10 or later, run the following in a Mac terminal.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [Control room](http://127.0.0.1:8000/#control), [Reporter](http://127.0.0.1:8000/#citizen), [Ambulance](http://127.0.0.1:8000/#crew) and [Hospital](http://127.0.0.1:8000/#hospital) in separate tabs. Follow the [two-minute demo](docs/DEMO.md). Keep the server on loopback.

SQLite persists at `data/exercise.sqlite3`. To start a fresh exercise without touching prior records, prefix the last command with `TRAUMALINK_DB="$(mktemp -d)/exercise.sqlite3"`. A new database seeds three ready exercise receivers. After 30 minutes, use Hospital → Declare ready for each participating receiver. Offers expire after 120 seconds and holds after 180 seconds. These are exercise settings in `backend/service.py`.

## Verify

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/evaluate.py | diff -u data/evaluation.json -
.venv/bin/python tests/socket_smoke.py
```

The last command runs `tests/http_smoke.py` with real Uvicorn HTTP handling, local socket pairs and temporary SQLite. For a TCP check, run the following in two terminals. Use an unused port and a disposable database because the test creates competing incidents.

```sh
TRAUMALINK_DB="$(mktemp -d)/smoke.sqlite3" .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
# In a second terminal
.venv/bin/python tests/http_smoke.py
```

For optional browser verification run `node tests/browser.cjs` with Node, Playwright and Chrome installed. It uses local Playwright or the installed Codex runtime, starts a temporary server on a free loopback port and opens four tabs. It checks the decision, access reversal, refusal, handover, export and page width. On success it writes `docs/control-desktop.png`, `docs/hospital-mobile.png` and `docs/browser-evidence.json`. Inspect the images before using them in slides. No Node build or browser package is required to serve the application. See [actual validation status](docs/VALIDATION.md).

## Architecture and evidence

- `web/` contains vanilla JavaScript modules, responsive CSS and [Leaflet 1.9.4](web/vendor/LEAFLET-LICENSE.txt). The map requests base tiles from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Cached overlays and decisions use the local fixture. Without tiles the base map may be blank.
- `backend/main.py` exposes FastAPI/Pydantic commands, state and an SSE event sequence. Tabs also poll every five seconds. Network loss marks the view stale and disables commands. There is no delivery queue. Check the activity log before repeating an uncertain submission.
- `backend/service.py` ranks eligible pairs using directed approach plus receiving-leg time. `backend/store.py` uses SQLite WAL, version checks and immediate write transactions. An offer does not hold a slot. One valid acknowledgement can claim it. An expired pre-transport slot may be claimed by another case. Once transport begins the application stops proposing destinations, retains existing commitments for human review and allows crew progress independently of digital acknowledgement. A case arriving without a matching receiver needs manual follow-up outside this prototype.
- UI labels U1/U2 and R1/R2/R3 correspond to fixture keys A1/A2 and H0/H1/H2. `data/vandalur_routes.json` contains ten [OSRM](https://project-osrm.org/) route responses captured on 20 December 2026, with source URLs, UTC times, snapping and geometry. `data/evaluation.json` reports modeled driving only. Excludes live traffic, dispatch, scene time, treatment and handover. These estimates establish no response or survival benefit.
- No refresh is needed for the demo. For an authorized OSRM instance, run `.venv/bin/python scripts/capture_routes.py --base "$OSRM_BASE" --timeout 15`. The base URL must contain no credentials or query string. An optional `TRAUMALINK_OSRM_TOKEN` is sent as a bearer header over HTTPS. The script requests each directed leg once with the driving profile, full GeoJSON, no steps and 6 m snap radiuses. Timeout is per request, 15 seconds by default, maximum 60. It stops on failure and replaces the fixture atomically only after all ten results. Restart the server and evaluate changes before revising the benchmark. Do not load public routing services.

## Private inputs and scope

Optional originals belong only in the ignored `private_inputs/` folder. Keep `Vaazhvu.pdf`, `Trauma Registry a (1).xlsx` and `ambulance_data (1).xlsx` out of source archives and cloud services. They are never read by the running app. The supplied Vaazhvu reference informed the project context. Obtain permission for public attribution or reuse. Only aggregate workbook context appears in `data/sample_profile.json`. Provenance of the copies is unverified and neither workbook supplies operational readiness.

This exercise has no clinical triage, live GPS, traffic feed, offline replay, voice input, police/fire alerts or 108/112/TAEI integration. Production use would require approved identity, privacy and data-sharing controls, clinical validation, infrastructure testing and a supervised shadow pilot.
