"""Reproducible route estimate comparison. No patient outcomes or live traffic."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.routing import FIXTURE,route,straight
pairs=[
 ("Nearest location only (CT not declared)","A1","H0","S1"),
 ("Nearest unit + CT receiver","A1","H1","S1"),
 ("TraumaLink feasible recommendation","A2","H1","S1"),
 ("H1 declines; retain A2 and re-offer H2","A2","H2","S1"),
 ("Opposite access hypothesis (S2)","A1","H2","S2")]
rows=[]
for desc,a,h,s in pairs:
 r1=route(a,s);r2=route(s,h)
 rows.append(dict(case=desc,unit=a,receiver=h,scene=s,straight_unit_to_scene_m=round(straight(a,s),1),access_distance_m=r1["distance_m"],access_s=r1["duration_s"],transport_s=r2["duration_s"],total_drive_s=round(r1["duration_s"]+r2["duration_s"],1)))
output={"source":"Captured OSRM routes, not real traffic or ambulance trips. Exercise capabilities and resource positions.","rows":rows,
        "access_delta_s":round(rows[0]["access_s"]-rows[2]["access_s"],1),
        "drive_delta_vs_nearest_capable_s":round(rows[1]["total_drive_s"]-rows[2]["total_drive_s"],1)}
print(json.dumps(output,indent=2))
