"""Does carriageway side matter along the whole Tambaram-Chengalpattu GST Road corridor?

Offline, standard library only, deterministic. Reads data/corridor_graph.json (OpenStreetMap),
writes data/corridor.json. Every ambulance position here is HYPOTHETICAL (random on the network).
"""
from datetime import datetime, timezone
from heapq import heappop, heappush
from pathlib import Path
import bisect
import json
import math
import random

DATA = Path(__file__).resolve().parents[1] / "data"
INF = math.inf
# Free-flow km/h by class. Values follow the public OSRM car profile so the fixture can validate them;
# where OSM has a maxspeed tag, 0.8 x maxspeed is used instead (also the OSRM rule).
SPEED = {"motorway": 90, "trunk": 85, "primary": 65, "secondary": 55, "tertiary": 40,
         "unclassified": 25, "residential": 25, "living_street": 10, "service": 15,
         "motorway_link": 45, "trunk_link": 40, "primary_link": 30, "secondary_link": 25,
         "tertiary_link": 20}
SIGNAL_S, UTURN_S, TURN_S, TURN_BIAS = 2.0, 20.0, 7.5, 1 / 1.075  # bias < 1: left-hand traffic
SPACING_M, SEEDS, FLEETS, BASE_FLEET, GPS_SIGMA_M = 250, 200, (5, 10, 20, 40), 10, 10.0


def metres(a, b):
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.radians(1) * math.hypot(a[0] - b[0], (a[1] - b[1]) * k)


def way_speed(w, cap=None):
    v = SPEED[w["c"]]
    try:
        raw = w.get("s", "").split(";")[0]
        tagged = float(raw.replace("mph", "").strip()) * (1.609 if "mph" in raw else 1)
        v = tagged * .8 if tagged > 0 else v
    except ValueError:
        pass
    return min(v, cap) if cap else v


class Graph:
    """Edge-based directed graph: search states are directed road segments, so turn rules apply."""

    def __init__(self, raw, cap=None):
        self.nodes = raw["nodes"]
        self.ways = {w["id"]: w for w in raw["ways"]}
        self.tail, self.head, self.len, self.time, self.way, self.rev = [], [], [], [], [], []
        self.out = [[] for _ in self.nodes]
        self.into = [[] for _ in self.nodes]
        neighbours = [set() for _ in self.nodes]
        for w in raw["ways"]:
            v = way_speed(w, cap) / 3.6
            for a, b in zip(w["n"], w["n"][1:]):
                if a == b:
                    continue
                neighbours[a].add(b)
                neighbours[b].add(a)
                d = metres(self.nodes[a], self.nodes[b])
                one = w.get("o", 0)
                ids = []
                for x, y, ok in ((a, b, one >= 0), (b, a, one <= 0)):
                    if ok:
                        e = len(self.tail)
                        ids.append(e)
                        self.tail.append(x)
                        self.head.append(y)
                        self.len.append(d)
                        self.time.append(d / v)
                        self.way.append(w["id"])
                        self.rev.append(-1)
                        self.out[x].append(e)
                        self.into[y].append(e)
                if len(ids) == 2:
                    self.rev[ids[0]], self.rev[ids[1]] = ids[1], ids[0]
        self.degree = [len(s) for s in neighbours]
        self.signals = set(raw.get("signals", ()))
        self.banned, self.only = set(), {}
        for f, via, to, kind in raw.get("restrictions", ()):
            if kind.startswith("no_"):
                self.banned.add((f, via, to))
            elif kind.startswith("only_"):
                self.only.setdefault((f, via), set()).add(to)
        self.pred = [[(e, c) for e in self.into[self.tail[f]] if (c := self.turn(e, f)) is not None]
                     for f in range(len(self.tail))]

    def bearing(self, e):
        a, b = self.nodes[self.tail[e]], self.nodes[self.head[e]]
        return math.atan2((b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0])

    def turn(self, e, f):
        """Seconds to pass from edge e to edge f, or None when not allowed."""
        n, we, wf = self.head[e], self.way[e], self.way[f]
        if (we, n, wf) in self.banned or ((we, n) in self.only and wf not in self.only[we, n]):
            return None
        cost = SIGNAL_S if n in self.signals else 0.0
        uturn = self.rev[e] == f or self.head[f] == self.tail[e]
        if uturn:
            if self.degree[n] > 1:
                return None  # no about-turn mid-road; U-turns need a mapped link or a dead end
            return cost + UTURN_S
        if self.degree[n] > 2:
            a = math.degrees(self.bearing(f) - self.bearing(e))
            a = (a + 180) % 360 - 180  # positive = right
            b = TURN_BIAS if a >= 0 else 1 / TURN_BIAS
            cost += TURN_S / (1 + math.exp(-((13 / b) * abs(a) / 180 - 6.5 * b)))
        return cost

    def to_target(self, edge, frac, want_paths=False):
        """Reverse Dijkstra. after[e] = seconds from the END of e to the target point."""
        after = [INF] * len(self.tail)
        nxt = [-1] * len(self.tail) if want_paths else None
        heap, time, pred = [(frac * self.time[edge], edge)], self.time, self.pred
        done = bytearray(len(self.tail))
        while heap:
            h, f = heappop(heap)
            if done[f]:
                continue
            done[f] = 1
            for e, c in pred[f]:
                a = h + c
                if a < after[e]:
                    after[e] = a
                    if want_paths:
                        nxt[e] = f
                    if e != edge:
                        heappush(heap, (a + time[e], e))
        return (after, nxt) if want_paths else after

    def seconds(self, pos, target, after):
        """pos/target = (edge, fraction). Leaves in either direction where the road is two-way."""
        best = INF
        for e, x in ((pos[0], pos[1]), (self.rev[pos[0]], 1 - pos[1])):
            if e < 0:
                continue
            t = after[e] + (1 - x) * self.time[e]
            if e == target[0] and x <= target[1]:
                t = min(t, (target[1] - x) * self.time[e])
            best = min(best, t)
        return best

    def point(self, pos):
        a, b = self.nodes[self.tail[pos[0]]], self.nodes[self.head[pos[0]]]
        return [a[i] + (b[i] - a[i]) * pos[1] for i in (0, 1)]

    def project(self, p, e):
        a, b = self.nodes[self.tail[e]], self.nodes[self.head[e]]
        k = math.cos(math.radians(p[0]))
        dy, dx = b[0] - a[0], (b[1] - a[1]) * k
        x = max(0, min(1, ((p[0] - a[0]) * dy + (p[1] - a[1]) * k * dx) / ((dy * dy + dx * dx) or 1)))
        return metres(p, self.point((e, x))), x

    def snap(self, p, edges=None):
        near = (e for e in (edges if edges is not None else range(len(self.tail)))
                if abs(self.nodes[self.tail[e]][0] - p[0]) < .02)
        d, e, x = min((lambda q: (q[0], e, q[1]))(self.project(p, e)) for e in near)
        return (e, x), d

    def snaps(self, p, tol=.1):
        """All edges tied for nearest: a pin exactly on a junction belongs to every edge meeting there."""
        best = self.snap(p)[1]
        near = [(e, *self.project(p, e)) for e in range(len(self.tail))
                if abs(self.nodes[self.tail[e]][0] - p[0]) < .02]
        return [(e, x) for e, d, x in near if d <= best + tol], best

    def path(self, pos, target, nxt, after):
        """Edge list and metres of the fastest path (for validation and hand checks)."""
        options = []
        for e, x in ((pos[0], pos[1]), (self.rev[pos[0]], 1 - pos[1])):
            if e < 0:
                continue
            if e == target[0] and x <= target[1]:
                options.append(((target[1] - x) * self.time[e], e, x, True))
            options.append((after[e] + (1 - x) * self.time[e], e, x, False))
        t, e, x, direct = min(options)
        if t == INF:
            return [], INF
        if direct:
            return [e], (target[1] - x) * self.len[e]
        edges, d = [e], (1 - x) * self.len[e]
        while True:
            e = nxt[e]
            edges.append(e)
            if e == target[0]:
                return edges, d + target[1] * self.len[e]
            d += self.len[e]

    def core(self):
        """Edges that can both reach and be reached from the main network (excludes OSM islands)."""
        def sweep(start, step):
            seen, stack = {start}, [start]
            while stack:
                for e in step[stack.pop()]:
                    if e not in seen:
                        seen.add(e)
                        stack.append(e)
            return seen
        back = [[e for e, _ in p] for p in self.pred]
        fwd = [[] for _ in self.tail]
        for f, p in enumerate(back):
            for e in p:
                fwd[e].append(f)
        best = set()
        trunk = [e for e in range(len(self.tail)) if self.ways[self.way[e]]["c"] == "trunk"]
        for s in trunk[::max(1, len(trunk) // 5)]:
            if s not in best:
                c = sweep(s, back) & sweep(s, fwd)
                best = max(best, c, key=len)
        return best


def load():
    return json.loads((DATA / "corridor_graph.json").read_text(encoding="utf-8"))


# Approximate locality centres along GST Road, for human-readable labels only.
PLACES = [("Tambaram", 12.9249, 80.1170), ("Irumbuliyur", 12.9130, 80.1040), ("Perungalathur", 12.9050, 80.0950),
          ("Vandalur flyover", 12.8790, 80.0800), ("Urapakkam", 12.8670, 80.0700),
          ("Guduvanchery", 12.8450, 80.0600), ("Potheri", 12.8230, 80.0440),
          ("Maraimalai Nagar", 12.7930, 80.0250), ("Singaperumal Koil", 12.7600, 80.0040),
          ("Paranur", 12.7250, 79.9890), ("Chengalpattu", 12.6950, 79.9800)]
NORTH, SOUTH = (12.9235, 80.1155), (12.7000, 79.9830)


def pct(values, q):
    v = sorted(values)
    if not v:
        return None
    i = (len(v) - 1) * q
    lo = int(i)
    return round(v[lo] + (v[min(lo + 1, len(v) - 1)] - v[lo]) * (i - lo), 1)


def share(hits, n):
    return round(100 * hits / n, 1) if n else None


def validate(g, fixture):
    legs = []
    for key, r in fixture["routes"].items():
        ends = [g.snaps((fixture["pins"][k]["lat"], fixture["pins"][k]["lon"])) for k in (r["from"], r["to"])]
        (starts, da), (stops, db) = ends
        t, d = INF, INF
        for b in stops:
            after, nxt = g.to_target(*b, want_paths=True)
            for a in starts:
                if g.seconds(a, b, after) < t:
                    t, d = g.seconds(a, b, after), g.path(a, b, nxt, after)[1]
        legs.append({"leg": key, "osrm_m": r["distance_m"], "graph_m": round(d, 1) if d < INF else None,
                     "osrm_s": r["duration_s"], "graph_s": round(t, 1) if t < INF else None,
                     "distance_error_pct": round(100 * (d / r["distance_m"] - 1), 1) if d < INF else None,
                     "duration_error_pct": round(100 * (t / r["duration_s"] - 1), 1) if t < INF else None,
                     "snap_m": round(max(da, db), 1)})
    ok = [x for x in legs if x["graph_s"] is not None]
    return {"legs": legs, "legs_routed": len(ok),
            "median_abs_distance_error_pct": pct([abs(x["distance_error_pct"]) for x in ok], .5),
            "max_abs_distance_error_pct": max(abs(x["distance_error_pct"]) for x in ok),
            "median_abs_duration_error_pct": pct([abs(x["duration_error_pct"]) for x in ok], .5),
            "max_abs_duration_error_pct": max(abs(x["duration_error_pct"]) for x in ok)}


def mainline(g, core):
    """Trunk-class one-way edges along the fastest end-to-end drive in each direction."""
    trunk = [e for e in core if g.ways[g.way[e]]["c"] == "trunk" and g.rev[e] < 0]
    north = {True: [], False: []}
    for e in trunk:
        north[g.nodes[g.head[e]][0] > g.nodes[g.tail[e]][0]].append(e)
    result = {}
    for side, start, end in (("tambaram_bound", SOUTH, NORTH), ("chengalpattu_bound", NORTH, SOUTH)):
        pool = north[side == "tambaram_bound"]
        a, b = g.snap(start, pool)[0], g.snap(end, pool)[0]
        after, nxt = g.to_target(*b, want_paths=True)
        result[side] = g.path(a, b, nxt, after)[0]
    return result


def crash_pairs(g, lines):
    """Walk the Chengalpattu-bound side; pair each sample with the point opposite on the other side."""
    def usable(e):
        return g.ways[g.way[e]]["c"] == "trunk" and g.rev[e] < 0
    other = [e for e in lines["tambaram_bound"] if usable(e)]
    pairs, skipped, walked, due = [], 0, 0.0, SPACING_M / 2
    for e in lines["chengalpattu_bound"]:
        while walked + g.len[e] >= due:
            pos = (e, (due - walked) / g.len[e])
            p = g.point(pos)
            opp, gap = g.snap(p, other)
            if usable(e) and 4 <= gap <= 60:
                pairs.append({"s": pos, "n": opp, "gap": gap, "km": round(due / 1000, 2)})
            else:
                skipped += 1
            due += SPACING_M
        walked += g.len[e]
    names = {}
    for i, c in enumerate(pairs):
        p = g.point(c["s"])
        near = min(PLACES, key=lambda q: metres(p, q[1:]))
        names[near[0]] = names.get(near[0], 0) + 1
        c["id"], c["name"] = f"P{i + 1:03d}", f"near {near[0]} (km {c['km']:.1f})"
    return pairs, skipped, walked


def draw_units(g, edges, seeds, count):
    edges = sorted(edges)
    cum, total = [], 0
    for e in edges:
        total += g.len[e]
        cum.append(total)
    out = []
    for seed in range(seeds):
        rng = random.Random(1000 + seed)
        out.append([(edges[min(bisect.bisect(cum, rng.random() * total), len(edges) - 1)], rng.random())
                    for _ in range(count)])
    return out


def simulate(g, pairs, units, fleets):
    """Every count is over (crash point x side x random fleet) cases."""
    where = [[g.point(u) for u in fleet] for fleet in units]
    flat = [u for fleet in units for u in fleet]
    k = len(units[0])
    S = {f: {"cases": 0, "dropped": 0, "near_wrong": 0, "near_extra": [], "flip": 0, "pairs": 0,
             "wrong_extra": [], "drive_round": [], "seed": {}} for f in fleets}
    points, unreachable, total = [], 0, 0
    for c in pairs:
        targets = {side: g.to_target(*c[side]) for side in "ns"}
        T = {side: [g.seconds(u, c[side], targets[side]) for u in flat] for side in "ns"}
        cross = {"n": g.seconds(c["s"], c["n"], targets["n"]), "s": g.seconds(c["n"], c["s"], targets["s"])}
        here = {side: g.point(c[side]) for side in "ns"}
        total += 2 * len(flat)
        unreachable += sum(t == INF for side in "ns" for t in T[side])
        mine = {"extra": [], "flip": 0, "pairs": 0}
        for s in range(len(units)):
            D = {side: [metres(here[side], p) for p in where[s]] for side in "ns"}
            row = {side: T[side][s * k:(s + 1) * k] for side in "ns"}
            for f in fleets:
                z = S[f]
                best = {side: min(range(f), key=row[side].__getitem__) for side in "ns"}
                if any(row[a][best[b]] == INF for a in "ns" for b in "ns"):
                    z["dropped"] += 2
                    continue
                flip = best["n"] != best["s"]
                z["pairs"] += 1
                z["flip"] += flip
                tally = z["seed"].setdefault(s, [0, 0, 0, 0])
                tally[0] += flip
                tally[1] += 1
                for side, opp in ("ns", "sn"):
                    fastest = row[side][best[side]]
                    near = min(range(f), key=D[side].__getitem__)
                    wrong = row[side][best[opp]] - fastest
                    z["cases"] += 1
                    if row[side][near] < INF:
                        z["near_wrong"] += near != best[side]
                        z["near_extra"].append(row[side][near] - fastest)
                        tally[2] += near != best[side]
                        tally[3] += 1
                    z["wrong_extra"].append(wrong)
                    if cross[side] < INF:
                        z["drive_round"].append(row[opp][best[opp]] + cross[side] - fastest)
                    if f == BASE_FLEET:
                        mine["extra"].append(wrong)
                if f == BASE_FLEET:
                    mine["flip"] += flip
                    mine["pairs"] += 1
        points.append({"mine": mine, "cross": cross})
    table = {}
    for f, z in S.items():
        # Chance that a 10 m (1 sigma) GPS error puts the pin nearer the opposite carriageway.
        table[f] = {
            "cases": z["cases"], "cases_excluded_unreachable": z["dropped"],
            "nearest_not_fastest_pct": share(z["near_wrong"], len(z["near_extra"])),
            "side_flip_pct": share(z["flip"], z["pairs"]),
            "nearest_extra_s": {"median": pct(z["near_extra"], .5), "p90": pct(z["near_extra"], .9),
                                "mean": round(sum(z["near_extra"]) / len(z["near_extra"]), 1)},
            "wrong_side_extra_s": {"median": pct(z["wrong_extra"], .5), "p90": pct(z["wrong_extra"], .9),
                                   "mean": round(sum(z["wrong_extra"]) / len(z["wrong_extra"]), 1)},
            "wrong_side_extra_when_unit_flips_s": {
                "median": pct([x for x in z["wrong_extra"] if x > 0], .5),
                "p90": pct([x for x in z["wrong_extra"] if x > 0], .9)},
            "wrong_side_over_60s_pct": share(sum(x > 60 for x in z["wrong_extra"]), len(z["wrong_extra"])),
            "wrong_side_over_180s_pct": share(sum(x > 180 for x in z["wrong_extra"]), len(z["wrong_extra"])),
            "arrive_wrong_side_then_drive_round_s": {"median": pct(z["drive_round"], .5),
                                                     "p90": pct(z["drive_round"], .9)},
            "seed_to_seed_p10_p90": {
                "side_flip_pct": [pct([100 * a / b for a, b, _, _ in z["seed"].values()], q) for q in (.1, .9)],
                "nearest_not_fastest_pct": [pct([100 * a / b for _, _, a, b in z["seed"].values() if b], q)
                                            for q in (.1, .9)]}}
    return table, points, {"unit_to_crash_pairs": total, "unreachable": unreachable}


def simplify(line, tol=4.0):
    if len(line) < 3:
        return line
    a, b, k = line[0], line[-1], math.cos(math.radians(line[0][0]))
    dy, dx = b[0] - a[0], (b[1] - a[1]) * k
    norm = math.hypot(dy, dx) or 1e-12
    d, i = max((abs((p[0] - a[0]) * dx - (p[1] - a[1]) * k * dy) / norm * 111195, i)
               for i, p in enumerate(line[1:-1], 1))
    return simplify(line[:i + 1], tol)[:-1] + simplify(line[i:], tol) if d > tol else [a, b]


def build(raw=None, seeds=SEEDS, every=1, sensitivity=True):
    raw = raw or load()
    g = Graph(raw)
    fixture = json.loads((DATA / "vandalur_routes.json").read_text(encoding="utf-8"))
    core = g.core()
    lines = mainline(g, core)
    pairs, skipped, length = crash_pairs(g, lines)
    pairs = pairs[::every]
    # One physical road segment counts once, so two-way streets are not sampled twice.
    roads = {e for e in core if g.rev[e] < 0 or g.rev[e] > e or g.rev[e] not in core}
    highway = {e for side in lines.values() for e in side if g.ways[g.way[e]]["c"] == "trunk"}
    units = draw_units(g, roads, seeds, max(FLEETS))
    base, pts, reach = simulate(g, pairs, units, FLEETS)
    scenarios = {"units anywhere on the road network": base}
    if sensitivity:
        scenarios["units only on GST Road itself"] = simulate(
            g, pairs, draw_units(g, highway, seeds, max(FLEETS)), FLEETS)[0]
        slow = Graph(raw, cap=40)
        scenarios["units anywhere, all roads capped at 40 km/h"] = simulate(slow, pairs, units, FLEETS)[0]
    cells = [v for table in scenarios.values() for v in table.values()]

    def span(key, sub=None):
        v = [c[key][sub] if sub else c[key] for c in cells]
        return [min(v), max(v)]
    crossing = [t for p in pts for t in p["cross"].values() if t < INF]
    points = []
    for c, p in zip(pairs, pts):
        n, s = g.point(c["n"]), g.point(c["s"])
        m = p["mine"]
        points.append({"id": c["id"], "name": c["name"], "lat_n": round(n[0], 6), "lon_n": round(n[1], 6),
                       "lat_s": round(s[0], 6), "lon_s": round(s[1], 6), "km": c["km"],
                       "wrong_side_penalty_s": pct(m["extra"], .5), "wrong_side_penalty_p90_s": pct(m["extra"], .9),
                       "wrong_side_penalty_mean_s": round(sum(m["extra"]) / len(m["extra"]), 1),
                       "flip_rate": round(m["flip"] / m["pairs"], 3),
                       "carriageway_gap_m": round(c["gap"], 1),
                       "drive_to_other_side_s": {k: round(t, 1) if t < INF else None
                                                 for k, t in p["cross"].items()}})
    worst = []  # one entry per stretch: at least 1.5 km apart
    for p in sorted(points, key=lambda p: (-p["wrong_side_penalty_mean_s"], p["id"])):
        if len(worst) < 6 and all(abs(p["km"] - w["km"]) >= 1.5 for w in worst):
            worst.append(p)

    def group(rows):
        n = len(rows) or 1
        return {"crash_points": len(rows), "side_flip_pct": round(100 * sum(p["flip_rate"] for p in rows) / n, 1),
                "wrong_side_extra_mean_s": round(sum(p["wrong_side_penalty_mean_s"] for p in rows) / n, 1)}
    hot = [p for p in points if p["wrong_side_penalty_mean_s"] >= 50]
    cold = [p for p in points if p["wrong_side_penalty_mean_s"] < 50]
    total_penalty = sum(p["wrong_side_penalty_mean_s"] for p in points) or 1
    gaps = [c["gap"] for c in pairs]
    wrong_pin = sum(.5 * math.erfc(x / 2 / GPS_SIGMA_M / math.sqrt(2)) for x in gaps) / len(gaps)
    b = base[BASE_FLEET]
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": f"OpenStreetMap via Overpass API, data as of {raw.get('osm_base')}; scripts/corridor_study.py",
        "license": "(c) OpenStreetMap contributors, ODbL",
        "assumptions": [
            "Ambulance positions are HYPOTHETICAL: random points on the road network. Real 108 standby positions are not public and are not used.",
            f"Crash points are evenly spaced every {SPACING_M} m along GST Road, not taken from crash records.",
            "Free-flow driving times, not live traffic. Speeds by road class follow the public OSRM car profile; tagged maxspeed x 0.8 where present; signal 2 s; turn penalty up to about 7.5 s.",
            "Ambulances obey one-way rules, node-based turn restrictions and mapped U-turns only. Wrong-side running and police-opened medians are not modelled. Via-way restrictions are ignored.",
            "U-turns are allowed only at mapped links, junction roads or dead ends. A median gap missing from OpenStreetMap would overstate the detour.",
            f"The network stops {raw.get('buffer_m')} m from GST Road, so routes outside that strip are not seen.",
            "Private roads, driveways and parking aisles are removed. Roads not connected both ways to the main network are not used for units.",
            "'Wrong side' means the dispatcher picks the fastest unit for the opposite carriageway; the crew is then assumed to drive straight to the true side. Crews crossing the median on foot are not modelled.",
            "Wrong-side results are conditional on the side being wrong. How often that happens in real calls is not measured here."],
        "validation": validate(g, fixture) if sensitivity else None,
        "headline": {
            "baseline": f"{BASE_FLEET} hypothetical units anywhere on the network, {seeds} random fleets",
            "corridor_km": round(length / 1000, 1), "crash_points": len(pairs), "sides": 2, "random_fleets": seeds,
            **b, "reachability": reach,
            "side_blind_baseline": {
                "meaning": "Road-fastest dispatch to a pin snapped to the nearest road with side ignored. Right unit when the snap is right; the wrong-side cost applies when it is not.",
                "median_carriageway_gap_m": pct(gaps, .5),
                f"wrong_side_snap_pct_at_{GPS_SIGMA_M:.0f}m_gps_error": round(100 * wrong_pin, 1),
                "wrong_unit_pct": round(b["side_flip_pct"] * wrong_pin, 1),
                "mean_extra_s_over_all_calls": round(b["wrong_side_extra_s"]["mean"] * wrong_pin, 1),
                "wrong_unit_pct_if_side_is_a_coin_toss": round(b["side_flip_pct"] / 2, 1)},
            "drive_to_point_directly_opposite_s": {"median": pct(crossing, .5), "p90": pct(crossing, .9),
                                                   "max": round(max(crossing), 1), "n": len(crossing)},
            "sensitivity_range": {
                "settings": len(cells), "side_flip_pct": span("side_flip_pct"),
                "nearest_not_fastest_pct": span("nearest_not_fastest_pct"),
                "wrong_side_extra_median_s": span("wrong_side_extra_s", "median"),
                "wrong_side_extra_p90_s": span("wrong_side_extra_s", "p90"),
                "nearest_extra_median_s": span("nearest_extra_s", "median"),
                "nearest_extra_p90_s": span("nearest_extra_s", "p90")},
            "concentration": {
                "note": "Split made after seeing results: crash points whose mean wrong-side cost is at least 50 s, versus all others.",
                "hot": {**group(hot), "km_range": [min(p["km"] for p in hot), max(p["km"] for p in hot)] if hot else None,
                        "share_of_total_cost_pct": round(100 * sum(p["wrong_side_penalty_mean_s"] for p in hot) / total_penalty, 1)},
                "rest": group(cold)},
            "worst_locations": [{k: p[k] for k in ("id", "name", "km", "wrong_side_penalty_s", "wrong_side_penalty_mean_s",
                                                   "wrong_side_penalty_p90_s", "flip_rate", "drive_to_other_side_s")}
                                for p in worst]},
        "sensitivity": scenarios,
        "sampling": {"crash_points_used": len(pairs), "crash_points_skipped_not_dual_carriageway": skipped,
                     "road_segments_excluded_as_disconnected": len(g.tail) - len(core),
                     "road_segments_total": len(g.tail)},
        "points": points,
        "mainline": {k: [[round(x, 6) for x in p] for p in simplify(
            [g.nodes[g.tail[v[0]]]] + [g.nodes[g.head[e]] for e in v])] for k, v in lines.items()}}
    return out


if __name__ == "__main__":
    result = build()
    (DATA / "corridor.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("validation", "headline", "sensitivity", "sampling")}, indent=1))
