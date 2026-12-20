"""Fetch the Tambaram-Chengalpattu road network once from Overpass and cache a compact graph.

Usage: python scripts/fetch_corridor.py            (network; one request)
       python scripts/fetch_corridor.py raw.json   (rebuild from a saved Overpass reply)
Data (c) OpenStreetMap contributors, ODbL. Does not call any OSRM server.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import sys
import urllib.parse
import urllib.request

OUT = Path(__file__).resolve().parents[1] / "data" / "corridor_graph.json"
ENDPOINT = "https://overpass-api.de/api/interpreter"
BUFFER_M = 2500
# Rough GST Road centreline, only used to define the download buffer.
LINE = [(12.935, 80.127), (12.924, 80.117), (12.905, 80.095), (12.879, 80.080), (12.845, 80.060),
        (12.815, 80.040), (12.790, 80.025), (12.760, 80.005), (12.725, 79.990), (12.690, 79.980)]
CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
           "living_street", "service", "motorway_link", "trunk_link", "primary_link",
           "secondary_link", "tertiary_link"]
NO_ACCESS = {"no", "private", "agricultural", "forestry", "emergency", "customers", "delivery"}


def query():
    pts = ",".join(f"{a},{b}" for a, b in LINE)
    return f"""[out:json][timeout:120];
way(around:{BUFFER_M},{pts})["highway"~"^({'|'.join(CLASSES)})$"]["service"!~"driveway|parking_aisle"]->.w;
.w out body;
node(w.w)->.n;
.n out skel;
node.n["highway"="traffic_signals"];
out ids tags;
rel(bw.w)["type"="restriction"];
out body;"""


def reduce(raw, fetched_at):
    coords, signals, ways, rels = {}, set(), [], []
    for e in raw["elements"]:
        if e["type"] == "node":
            if "lat" in e:
                coords[e["id"]] = [round(e["lat"], 6), round(e["lon"], 6)]
            if e.get("tags", {}).get("highway") == "traffic_signals":
                signals.add(e["id"])
        elif e["type"] == "way":
            ways.append(e)
        elif e["type"] == "relation":
            rels.append(e)
    index, nodes, out, seen = {}, [], [], set()

    def idx(n):
        if n not in index:
            index[n] = len(nodes)
            nodes.append(coords[n])
        return index[n]
    for w in sorted(ways, key=lambda w: w["id"]):
        t = w["tags"]
        access = t.get("motor_vehicle", t.get("vehicle", t.get("access", "")))
        if access in NO_ACCESS or w["id"] in seen:
            continue
        seen.add(w["id"])
        rec = {"id": w["id"], "c": t["highway"], "n": [idx(n) for n in w["nodes"] if n in coords]}
        one = t.get("oneway", "")
        if one == "-1":
            rec["o"] = -1
        elif one in ("yes", "true", "1") or (one != "no" and (
                t.get("junction") in ("roundabout", "circular") or t["highway"] == "motorway")):
            rec["o"] = 1
        for key, short in (("maxspeed", "s"), ("name", "name"), ("ref", "ref"), ("bridge", "b"), ("junction", "j")):
            if t.get(key):
                rec[short] = t[key]
        out.append(rec)
    restr = []
    for r in sorted(rels, key=lambda r: r["id"]):
        t = r["tags"]
        kind = t.get("restriction") or t.get("restriction:motorcar")
        if not kind or "motorcar" in t.get("except", ""):
            continue
        role = {k: [m["ref"] for m in r["members"] if m["role"] == k and m["type"] == ty]
                for k, ty in (("from", "way"), ("via", "node"), ("to", "way"))}
        if len(role["via"]) == 1 and role["via"][0] in index:
            restr += [[f, index[role["via"][0]], to, kind] for f in role["from"] for to in role["to"]]
    return {"source": "Overpass API", "license": "(c) OpenStreetMap contributors, ODbL",
            "fetched_at": fetched_at, "osm_base": raw.get("osm3s", {}).get("timestamp_osm_base"),
            "buffer_m": BUFFER_M, "nodes": nodes, "signals": sorted(index[s] for s in signals if s in index),
            "ways": out, "restrictions": restr}


def main():
    if len(sys.argv) > 1:
        raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    else:
        req = urllib.request.Request(ENDPOINT, urllib.parse.urlencode({"data": query()}).encode(),
                                     {"User-Agent": "road-network-study/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r:
            raw = json.loads(r.read().decode("utf-8"))
    if "error" in raw.get("remark", ""):
        raise SystemExit("Overpass returned a partial result: " + raw["remark"])
    g = reduce(raw, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    OUT.write_text(json.dumps(g, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(len(g["nodes"]), "nodes", len(g["ways"]), "ways", len(g["restrictions"]), "restrictions",
          len(g["signals"]), "signals", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
