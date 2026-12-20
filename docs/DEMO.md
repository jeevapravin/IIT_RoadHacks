# Two-minute Vandalur exercise

Before presenting, start with a fresh database. Open the four [role links](../README.md) in separate tabs. Check that the server status is local and the three exercise receivers are fresh. Keep U2 selected in Ambulance and R2 in Hospital. If a prior case is selected, choose the same new TL number in every tab. Use only synthetic records.

## 0–20 seconds · The approach problem

- [ ] Show the [captured route comparison](route_evidence.png). On S1, U1 is 77.4 m away directly but travels 3000.6 m by road, estimated at 197.3 s. U2 is 541.4 m away directly and travels 539.2 m by road, estimated at 51.2 s.
- [ ] Explain that CT is an explicit exercise requirement. R1 lacks the declaration. No live traffic or emergency service is connected.

## 20–90 seconds · Four roles

- [ ] **20–40** Reporter creates a test incident. Control shows no ranking until confirmation. Confirm S1 and CT. Select S2 and confirm to see U1 lead. Return to S1 and confirm U2 → R2.
- [ ] **40–55** Assign U2 and offer to R2. Ambulance selects **Accept & depart** before the receiver answers. Hospital selects R2 and **Decline request**.
- [ ] **55–70** Show the decline and retained U2 on Control. Send the new offer to R3. Hospital selects R3 and confirms the receiving slot.
- [ ] **70–90** Ambulance selects **Arrive at scene**, **Begin transport**, then **Arrive at receiver**. R3 acknowledges handover. Show the event times, actors and released slot. Export exercise evidence.

## 90–120 seconds · What the result means

- [ ] Compare U1 → R2 at 414.4 s with U2 → R2 at 268.3 s. The modeled difference is 146.1 s (35.3%). U2 → R3 after decline is 408.8 s. All three estimates cover driving only. App timestamps measure test interactions, not ambulance travel.
- [ ] Show the [test record](VALIDATION.md). Describe the first valid acknowledgement winning a contested slot. Ask for a supervised shadow pilot comparing access mismatch, acknowledgement time and conflicts with an operator baseline. No clinical benefit has been established.
