# Validation · 20 December 2026

| Check | Observed result |
|---|---|
| Baseline and final unit suite | 12 original tests passed. **19/19 passed** after changes, including simultaneous acknowledgements, expired-slot reuse, transport review, missing routes and two isolated capture tests. |
| Route benchmark | All 10 original OSRM legs retained. Output of `scripts/evaluate.py` matched `data/evaluation.json` byte for byte. No routing service contacted. Capture authentication, timeout and failure behavior used mocked responses. |
| HTTP and SSE | Both sections of `tests/http_smoke.py` passed via `tests/socket_smoke.py`, with Uvicorn h11, FastAPI and a disposable SQLite database. Checked assets, routes, handover, resource release, initial SSE data, invalid access (422), stale version (409), contested slot (409) and alternate offer. This run used socket pairs without a TCP listener. |
| Frontend logic | Four Happy DOM documents executed the application against the same disposable FastAPI service via HTTP socket pairs. Checked unconfirmed state, S1 → S2 → S1, exact values, Leaflet layer and pin labels, focus, departure before acknowledgement, R2 decline, U2 retained, R3 acceptance, handover, case selection, readiness and offline indication. Refreshes were driven explicitly, with tile loading suppressed. [13 actual exercise events and final state](exercise-log.json). |
| JavaScript | Node syntax checks passed for the app and browser harness. |
| Browser acceptance | **Pending.** The Mac sandbox denied TCP listen and Chrome startup. Browser access was also unavailable. No verified screenshots, recording, browser download, mobile layout, console, tile-rendering or tab-to-tab SSE reconnect claims. |

Run the [local checks](../README.md#verify) to reproduce the benchmark, unit and HTTP tests. The optional Playwright walkthrough targets 1440×900 Control and 390×844 Hospital. Confirm labels, contrast, map attribution, actions above the fold and absence of horizontal clipping in the resulting images. Check tile failure and network recovery manually before presenting.

All timings in the event log reflect automated exercise actions. No assessment of operational performance, live ambulance movement, hospital capacity or clinical outcomes was performed.
