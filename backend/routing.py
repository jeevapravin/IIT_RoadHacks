"""Deterministic routing fixture, captured from actual road-network queries."""
from pathlib import Path
import math,json
DATA=Path(__file__).resolve().parents[1]/"data"
FIXTURE=json.loads((DATA/"vandalur_routes.json").read_text())
PINS=FIXTURE["pins"]
def straight(a,b):
    a,b=PINS[a],PINS[b]; lat1,lat2=map(math.radians,[a["lat"],b["lat"]])
    dlat=lat2-lat1;dlon=math.radians(b["lon"]-a["lon"])
    h=math.sin(dlat/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 6371000*2*math.asin(min(1,math.sqrt(h)))
def route(a,b):
    # Missing routes are unknown; never introduce a straight-line travel-time fallback.
    return FIXTURE["routes"].get(a+"-"+b)
