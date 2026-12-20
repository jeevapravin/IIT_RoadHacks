# Idea submission answers

**Theme.** Theme 3: Emergency Care that Saves Crash Victims.

**Problem definition.** On a divided highway, the nearest ambulance can be on the wrong side of the road. At Vandalur on GST Road, a unit 77 m away must drive 3.0 km to reach the crash. A second delay follows when the first hospital cannot treat the patient: a government audit found 12,276 of 1,57,377 crash victims at sampled Tamil Nadu trauma centres (2013-18) were sent on for lack of facilities.

**Road users and place.** Crash victims on GST Road between Tambaram and Chengalpattu, Tamil Nadu. Chengalpattu district recorded 472 road deaths from January to June 2026 (provisional). Users are 108 dispatchers, ambulance crews and emergency departments.

**Proposed solution.** Thunai gives the dispatcher one question to ask, in Tamil or English: is the traffic beside you heading to Tambaram or Chengalpattu? It then ranks each ambulance and hospital pair by one-way road time and the care needed. The hospital gets 120 seconds to accept or decline, and a yes holds one slot for 180 seconds. A person confirms every step.

**Novelty.** Direction-aware crash alerts and hospital acceptance systems exist in Europe and South Korea. Thunai combines a caller-confirmed side of the road with a hospital slot that expires and cannot be promised twice, using an ordinary phone call. In our search we did not find this combination documented for Tamil Nadu.

**Road safety impact.** Aim: shorter vehicle access time and fewer avoidable onward transfers. In simulation over 29 km with 10 hypothetical ambulances, switching only the side of the road changed the fastest ambulance in 27% of cases (16% to 74% across 12 setups), and up to 82% near Vandalur. We make no claim about lives saved.

**Evidence.** Working prototype with a full browser test from report to handover. Road model checked against 10 OSRM routes, with time error up to 5.3%. Sources and limits: `docs/EVIDENCE.md`.

**Feasibility (deployer and rough cost).** Deployer: the 108 operator with TAEI hospitals, starting as a silent trial beside dispatchers. The prototype runs on one laptop with no paid licences or APIs. A pilot needs one server, staff time and training. We do not have a quoted budget yet and would set it with the operator.
