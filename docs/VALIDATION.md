# Validation, 20 December 2026

All checks ran on Windows 11 with Python 3.12 and Chrome.

| Check | Result |
|---|---|
| Unit tests | **26 of 26 passed**: ranking, offers, holds, simultaneous acknowledgement, expiry, reset, missing routes, road network rules and corridor results |
| Browser demo | **Passed** in four tabs. Covers unknown side (no suggestion shown), both sides, assign, decline, second offer, accept, handover and export. Checks for script errors and sideways overflow |
| Server checks | Passed: full workflow, live event stream, invalid input (422), out-of-date command (409), contested slot (409) |
| Vandalur figures | `scripts/evaluate.py` reproduces `data/evaluation.json` |
| Corridor road model | Compared with 10 OSRM routes. Largest error: 0.5% distance, 5.3% time |

Browser evidence: [control room](control-desktop.png), [hospital on a phone](hospital-mobile.png), [event record](browser-evidence.json).

**Not tested**

- Real ambulances, hospitals, callers, dispatchers or live traffic.
- How often callers identify the side correctly, including at night, in rain or on rural roads.
- Mac and Linux for this version.
- Tamil wording with a panel of native speakers.
- `scripts/fetch_corridor.py` downloading by itself. The map server returned an error, so the saved road data came from the same query sent with curl.

App times in the event record show automated test clicks, not ambulance travel.
