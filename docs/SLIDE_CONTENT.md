# TraumaLink | 10-slide pitch deck content

Submission: Road Safety Hackathon 2027 • Theme 3 — Emergency Care That Saves Crash Victims • 20 December 2026

Use EXACTLY 10 slides (CoERS recommends 10 or fewer). The slide text below is paste-ready; the visual instructions and speaker notes are guidance for the deck creator, not slide body text. Use the attached repository's actual route figure and your own verified screenshots after completing the browser walkthrough. Do not invent UI evidence, clinical outcomes, partner logos, or integration status.

## Design direction
16:9, editorial/public-sector technical briefing. Warm white #F7FAFB background, deep navy #102B3B titles, teal #087D72 for confirmed/recommended, amber #B86D19 for uncertainty, restrained red #C44548 for unresolved conflicts. Inter/Aptos (standard fallback), 32–40 pt titles, 17–22 pt body, 12–14 pt source/qualification. One strong focal point per slide. Real route geometry and real screenshots > stock visuals. Use the same visual grammar as the application but do not copy Vaazhvu's visual identity. Use a single restrained real ambulance photo on cover only if useful. Unsplash is a photo library (not a verified official template source); suitable photo: https://unsplash.com/photos/a-man-standing-next-to-an-ambulance-parked-on-the-side-of-a-road-U_elDBX-QAk — verify the photographer and rights for the specific use; attribute. Official rules: https://coers.iitm.ac.in/road-safety-hackathon-2027/. No event-specific Unsplash template found in the searches. Do not imply IIT Madras or government endorsement.

---

## Slide 01 — The right care starts with the right decision
**TRAUMALINK**  
Access-aware dispatch and receiving-facility coordination for road crash victims  
**Theme 3 | Emergency Care That Saves Crash Victims**  
Team [TEAM NAME] · Shiv Nadar University Chennai [confirm team affiliations]

**Subtitle:** Which accessible responder and confirmed receiving team together minimize avoidable care delays?

Visual: large actual ambulance photograph on right 45% (no patient faces). On left, strong wordmark and subtitle only. Bottom small CoERS challenge name (not a partner/logo).
Speaker note: “India has emergency infrastructure. Our question is how to make the route and destination decision safer and auditable within it.”

## Slide 02 — The stakes: access to appropriate care
**177,175** road deaths in India (2024)  
**487,707** reported crashes · **471,441** people injured  
National highways: **31.0% of crashes; 36.6% of fatalities**  
A 2024 Indian highway survey (225 respondents) found ambulance arrival on core highways commonly reported at **25–35 min**; journeys to some specialist hospitals took **over 40 min**.

**Question:** How much avoidable travel and coordination can be removed before definitive care?

Visual: lead 177,175 in large type; compare NH crash / fatality shares in aligned bars; small research callout (do not present survey intervals as national means). 
Sources on slide: [S1] MoRTH Road Accidents in India 2024, Executive Summary pp. 1–2; [S2] Giribabu et al., J Fam Med Prim Care (2024), n=225 survey. These are different populations; no claim of attributable or preventable fatalities.

## Slide 03 — The response journey has three decision failures
**1. Location & access** — A nearby vehicle may face a detour when carriageways are separated.  
**2. Destination fit** — Reaching a hospital with missing required service can trigger a further transfer.  
**3. Readiness & coordination** — A sent message is not evidence that a receiving team has prepared a slot.

Evidence:
- A retrospective Puducherry single-centre study of 241 trauma deaths (2009–10) found 59% had been referred. This selected, historical cohort is not a population rate.
- An Indian pre-arrival notification study improved notification from 0% to 11% in 471 injured patients across two cohorts; trauma-team/bay preparedness improved. Hospital-discharge mortality was not significantly associated with the intervention.
- Chennai, Besant Nagar, May 2025: media reported differing accounts of ambulance arrival and location communication after a fatal crash. The operator disputed delay allegations and stated 7–8 minutes. Use as an example of the need for auditable timelines, not evidence of negligence or a claim our project could have changed the outcome.

Visual: linear chain (Report → Access → Ambulance → Receiving facility → Handover) with the 3 decision failures annotated; small case note. Cite [S3][S4][S5]. No victim photographs or names.

## Slide 04 — The nearest unit is not always the accessible one
**Real road-network case: Vandalur flyover (Chennai region)**

| Exercise unit | Straight-line distance | Actual road-network distance | Estimated approach duration |
|---|---:|---:|---:|
| U1 | 77 m | 3.00 km | 197.3 s |
| U2 | 541 m | 0.54 km | 51.2 s |

**146.1 s lower estimated approach time** for U2 in this specific exercise. A change in the confirmed access hypothesis reverses the unit ranking (S2: U1 8.5 s; U2 338.3 s).

Visual: insert `docs/route_evidence.png` from the prototype. Use the real route geometry, not a fabricated map. Place the 146.1 s callout beside it. Label U1 and U2 on the route geometry.
Footer: Source: OSRM route capture 20 Dec 2026, OSM contributors. Exercise unit/incident positions; actual route geometry and OSRM estimates; not live traffic, an actual emergency or measured ambulance arrival. [S6]

## Slide 05 — One coordinated journey, with independent safety checks
**REPORT → CONFIRM ACCESS → RANK PAIRS → ASSIGN CREW → PRE-ALERT → ACKNOWLEDGE → HANDOVER**

- Reporter / dispatcher confirms the incident access hypothesis; authorized clinician supplies the service requirement.
- Compute directed routes for each unit–scene–receiver combination.
- Eliminate busy units, missing required services, stale readiness, unavailable routes and occupied exercise slots.
- Operator approves unit assignment and sends receiving offer independently. Hospital explicitly acknowledges or declines.
- Recompute eligible receivers after decline or status change, preserve the assigned crew, and escalate unresolved cases for human follow-up. Do not wait for an app response before clinically necessary transport.

Visual: horizontal seven-node process; below nodes align 4 role lanes (reporter, dispatcher, crew, hospital), or use a simple sequence diagram. Mark human decision/override as dark navy and machine calculations teal. No LLM in decision path.
Speaker: “We work alongside 108/112/TAEI. We are not replacing emergency dispatch.”

## Slide 06 — The technical innovation: eligible pairs and receiving commitments
**Pair selection**  
Minimize estimated driving time: D(unit, scene) + D(scene, receiver) over feasible pairs.  
Constraints: confirmed access • available/assigned unit • declared required service • fresh readiness • free logical receiving slot • valid road routes. Constants such as scene time are not included in driving estimates.

**Receiving commitment**  
REQUESTED → ACKNOWLEDGED (time-bound slot) → ARRIVED → HANDOVER  
DECLINED / EXPIRED / UNAVAILABLE → human review and an updated offer.  
One reservation per declared logical slot; atomic transactions and version checks prevent conflicting acknowledgements. After transport begins, an expired commitment is flagged for human review and is not silently released/reassigned.

**Safety:** No diagnosis, autonomous triage, emergency dispatch, or automated in-transit diversion.

Visual: left pair scoring / constraint funnel; right state machine with expiry and rejection loop. Distinguish candidate eligibility from accepted/committed. This acknowledgement is an exchange of exercise state, not a real bed reservation. Use actual UI labels from prototype.

## Slide 07 — Three-tier architecture and resilient integration
**Presentation**  
Four responsive role-based views (reporter, dispatcher, ambulance, hospital); native fetch + Server-Sent Events; Leaflet real route overlays.
**Application**  
FastAPI/Pydantic → incident service / route adapter / deterministic pair ranking / readiness commitment service / audit writer. REST for validated commands, SSE for updates; polling after reconnect.
**Data**  
SQLite WAL + transactional state / event history; route response cache with capture time and provenance; only aggregate input data. Version checks prevent stale writes.

Architecture diagram: 4 small clients at top → REST/SSE API → 4 service modules (Intake, Route/Rank, Commit/Coordinate, Audit) → incident/unit/receiver tables + event log + real route fixture. External: OSM/OSRM read-only; future authorized 108/112/TAEI/ABDM adapters (dashed, not connected).
Stack reasons: Python/FastAPI for typed endpoints and reproducible engineering; Leaflet/OSRM for verifiable geometry; SQLite for a self-contained local demo; migrate PostgreSQL/PostGIS for multi-operator production; no mandatory LLM, Redis, K8s or paid API.
Fallback strip: Unknown route → human review | Stale readiness → reconfirm | Network failure → show stale state/poll or official channel | Concurrent offer → reject and re-rank.
Sources: [S6][S7][S8][S9]. Explicitly distinguish implemented prototype from planned offline queues, auth and production adapters.

## Slide 08 — Data provenance: what we know, what we do not
| Input | Observed sample / source | Use |
|---|---|---|
| Trauma Registry workbook | 99 case rows, 34 columns; 28 RTA rows, 12 of those IFT | Service and transfer schema exercises |
| Ambulance workbook | 50 case rows, 73 columns, 17 IFT; sheet named dummy_ambulance_data | Workflow fields and test design |
| Actual OSRM capture | 10 directed route responses around Vandalur | Routing benchmark |
| App-generated event history | Reporter, dispatcher, crew, receiver actions | Coordination/acknowledgement evidence |

TNHSP describes its public TAEI data as modified research data and 108 training datasets as curated; exact provenance of user-provided copies is not independently established. Neither workbook is a facility directory or live bed/vehicle feed. No patient rows or identifiers in public repo. 16 of the 17 IFT entries in the dummy ambulance sample list facility non-availability; 1 lists specialist non-availability. This describes the sample only; not a Tamil Nadu transfer incidence rate.

Visual: 4 rows with source, size and purpose; one subtle side panel "Verified capabilities require hospital onboarding; readiness requires an explicit fresh update." Cite [S10][S11].
Note: no need for ML training on 149 records; they are different data models and should not be joined on superficially similar identifiers.

## Slide 09 — Working prototype: a reproducible decision
| Policy / controlled result | U → receiver | Estimated drive | Eligibility |
|---|---|---:|---|
| Nearest locations | U1 → R1 | 237.8 s | CT not declared |
| Nearest unit + required service | U1 → R2 | 414.4 s | Feasible initially |
| TraumaLink | U2 → R2 | **268.3 s** | Feasible initially |
| R2 declines | U2 → R3 | 408.8 s | Alternative; re-ack required |

**146.1 s (35.3%) lower estimated driving time vs nearest-unit + required-service baseline in this example.** Not an empirical time saving, clinical outcome, or population average. The purely nearest pair is faster in the model but fails the exercise service requirement.

**Verification** — 19/19 unit tests passed. The local HTTP exercise covered handover, SSE and a contested acknowledgement (409). Four simulated role views produced [13 recorded events](exercise-log.json), including departure before R2 declined and R3 accepted. Browser layout verification remains pending.

Use [the captured route figure](route_evidence.png) and the comparison table. After actual browser verification, place the S1/CT desktop view beside the incoming R2 mobile offer. See [validation status](VALIDATION.md) and [benchmark](../data/evaluation.json). Source [S6].

## Slide 10 — Pilot responsibly, scale through existing systems
**Current stage:** working local three-tier exercise; historical captured routes + real application events; exercise resource locations and service readiness.
**Pilot:** request authorized collaboration with 108/TAEI or a local hospital/ambulance operator. Shadow mode first; verified service directory, time-stamped readiness and crew positions; no operational dispatch. Compare controlled routing and coordination with operator baseline; then staffed advisory mode after approval.
**Measures:** access-route mismatch rate, eligible-pair rate, time to receiving acknowledgement, conflict rate, dispatch time, transfer delays, human override / failure rate. Mortality reduction not established; test clinical outcomes only under appropriate approvals.
**Scale:** regional routing graph, PostgreSQL/PostGIS, authenticated roles, approved data-sharing and clinical protocol validation. No paid API required for exercise, no cost claim for operational roll-out until budgeted.
**Team:** Jeeva Pravin P K — B.Tech CSE (IoT), SNU Chennai; geospatial & backend (Pulse-Chennai). [Teammate 2: frontend], [Teammate 3: backend/data], [Teammate 4: test/pitch; confirm names and roles].
**Ask:** one controlled pilot with dispatch and emergency department validators. 
**Closing line:** “An accessible ambulance. A confirmed destination. A visible handover.”

Visual: 3-stage roadmap (shadow → supervised advisory → validated integration) with measures beneath; small team row and QR to repo/demo only after URL real. Provide source IDs in footers, full references in README and an accessible linked evidence note. Do not add 11th slide.

---

## Source ledger (paste into speaker notes / repository; each slide has source IDs)
S1. Ministry of Road Transport and Highways, Road Accidents in India – 2024, Executive Summary, PDF page 28: https://morth.gov.in/backend/documents/uploaded/Road%20Accidents%20in%20India%20-%202024.pdf#page=28
S2. Giribabu et al., Road accidents on Indian national highways, ambulance reachability and transportation of injured to trauma facility, J Family Med Prim Care 13(2), 2024: https://pubmed.ncbi.nlm.nih.gov/38605810/
S3. “Where do I go? A trauma victim's plea in an informal trauma system,” Puducherry cohort, historical referral data: https://pubmed.ncbi.nlm.nih.gov/23960371/
S4. Mitra et al., BMJ Open 2020;10:e033236, prospective cohort study in India: https://pubmed.ncbi.nlm.nih.gov/32565447/ (note no significant discharge-mortality association; observational design).
S5. The New Indian Express, Chennai report, 30 May 2025, competing accounts of ambulance arrival; not a determination of negligence: https://www.newindianexpress.com/cities/chennai/2025/May/30/teenager-dies-in-bike-crash-passersby-allege-delay-in-medical-aid-108-says-ambulance-reached-in-7-to-8-mins
S6. OSRM documentation: https://project-osrm.org/docs/v5.24.0/api/ ; actual route capture source URLs, timestamps and snap coordinates in repository data/vandalur_routes.json; attribution: https://www.openstreetmap.org/copyright
S7. TNHSP 108 service: https://tnhsp.org/pages/view/108_EMS
S8. MHA ERSS: https://www.mha.gov.in/emergency-response-support-system-erss
S9. NHM Tamil Nadu TAEI official programme (132 centres and pre-arrival intimation already described): https://nhm.tn.gov.in/about-taei/
S10. TNHSP 108 training data form and field dictionary: https://www.tnhsp.org/pages/view/108_Application ; user-provided ambulance_data (1).xlsx, dummy_ambulance_data, 50 nonempty rows after header.
S11. TNHSP TAEI modified research data form: https://www.tnhsp.org/pages/view/TAEI_Application ; user-provided Trauma Registry a (1).xlsx, TN_Anonymized_Trauma Registry D, 99 nonempty rows after header.
S12. Mappls traffic routing documentation (credentials and terms required): https://developer.mappls.com/mapping/Routing-API-methods/
S13. HL7 FHIR 4 HealthcareService conceptual adapter: https://hl7.org/fhir/R4/healthcareservice.html ; no current compliance claim.
S14. Vaazhvu.pdf, user-supplied reference deck (13 pp.), especially solution, architecture, fallback, evaluation and source slides. Do not copy its content/results/visuals. Acknowledge prior/inspiration work with permission.
S15. Hackathon rule, judging and first-round guidance: https://coers.iitm.ac.in/road-safety-hackathon-2027/
S16. Unsplash license: https://unsplash.com/license ; cover photo link in design direction.

## Why this deck works
It addresses the official scoring: impact (25), working proof (20), novelty/soundness/evidence (30), feasibility/demo (20), scalability/cost (5). No fake deployment, no medical predictions, no over-promising.

## Two-minute demo (record actual app, avoid cinematic filler)
0–20 s: explain Vandalur road geometry and capability gap, show real route case. 
20–50 s: reporter files incident; control confirms access and CT requirement; compares route estimates and assigns U2; offer sent to R2.
50–75 s: hospital view declines R2; control retains U2 and sends R3 offer; R3 acknowledges.
75–90 s: ambulance progresses; receiver acknowledges handover; show events across tabs.
90–120 s: actual benchmark table (compare nearest capable), 19 passed unit tests, explicit exercise boundary and pilot ask.
