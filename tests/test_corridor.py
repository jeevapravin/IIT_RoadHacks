"""Offline checks for the corridor study. Run: python -m unittest tests.test_corridor"""
from pathlib import Path
import json
import math
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import corridor_study as cs  # noqa: E402

RAW = cs.load()
G = cs.Graph(RAW)


def toy(restrictions=()):
    """Dual carriageway: way 1 north (0-1-2), way 2 south (3-4-5), links 3 (2-3) and 4 (5-0)."""
    return cs.Graph({
        "nodes": [[12.80, 80.0], [12.81, 80.0], [12.82, 80.0], [12.82, 80.0002], [12.81, 80.0002], [12.80, 80.0002]],
        "ways": [{"id": 1, "c": "trunk", "o": 1, "n": [0, 1, 2]}, {"id": 2, "c": "trunk", "o": 1, "n": [3, 4, 5]},
                 {"id": 3, "c": "trunk_link", "n": [2, 3]}, {"id": 4, "c": "trunk_link", "o": 1, "n": [5, 0]}],
        "restrictions": list(restrictions)})


def seconds(g, a, b):
    return g.seconds(a, b, g.to_target(*b))


class Routing(unittest.TestCase):
    def test_oneway_forces_detour(self):
        g = toy()
        north = next(e for e in range(len(g.tail)) if (g.tail[e], g.head[e]) == (0, 1))
        south = next(e for e in range(len(g.tail)) if (g.tail[e], g.head[e]) == (4, 5))
        self.assertLess(cs.metres(g.point((north, .5)), g.point((south, .5))), 30)
        self.assertGreater(seconds(g, (north, .5), (south, .5)), 2000 / (85 / 3.6))
        # Behind on the same one-way segment means driving all the way round.
        self.assertGreater(seconds(g, (north, .6), (north, .4)), 4000 / (85 / 3.6))
        self.assertAlmostEqual(seconds(g, (north, .4), (north, .6)), .2 * g.time[north])

    def test_turn_restriction(self):
        g = toy([[3, 3, 2, "no_right_turn"]])
        self.assertEqual(seconds(g, (0, .5), (next(
            e for e in range(len(g.tail)) if (g.tail[e], g.head[e]) == (4, 5)), .5)), math.inf)

    def test_real_graph_never_reverses_a_oneway(self):
        for w in RAW["ways"]:
            if w.get("o") == 1:
                a, b = w["n"][0], w["n"][1]
                self.assertFalse(any(G.way[e] == w["id"] and G.head[e] == a for e in G.out[b]) and len(w["n"]) == 2)
        legal = {(w["id"], a, b) for w in RAW["ways"] for a, b in zip(w["n"], w["n"][1:]) if w.get("o", 0) >= 0}
        legal |= {(w["id"], b, a) for w in RAW["ways"] for a, b in zip(w["n"], w["n"][1:]) if w.get("o", 0) <= 0}
        self.assertTrue(all((G.way[e], G.tail[e], G.head[e]) in legal for e in range(len(G.tail))))


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads((ROOT / "data" / "corridor.json").read_text(encoding="utf-8"))

    def test_fixture_tolerance(self):
        fixture = json.loads((ROOT / "data" / "vandalur_routes.json").read_text(encoding="utf-8"))
        v = cs.validate(G, fixture)
        self.assertEqual(v["legs_routed"], 10)
        self.assertLess(v["max_abs_distance_error_pct"], 5)
        self.assertLess(v["max_abs_duration_error_pct"], 15)
        self.assertEqual(v, self.saved["validation"])

    def test_deterministic(self):
        def run():
            r = cs.build(RAW, seeds=4, every=40, sensitivity=False)
            r.pop("generated_at")
            return json.dumps(r)
        self.assertEqual(run(), run())

    def test_schema(self):
        d = self.saved
        self.assertLess((ROOT / "data" / "corridor.json").stat().st_size, 400_000)
        for key in ("generated_at", "source", "license", "assumptions", "validation", "headline", "points", "mainline"):
            self.assertIn(key, d)
        self.assertEqual(d["license"], "(c) OpenStreetMap contributors, ODbL")
        self.assertTrue(any("HYPOTHETICAL" in a for a in d["assumptions"]))
        self.assertEqual(len(d["points"]), d["headline"]["crash_points"])
        for p in d["points"]:
            self.assertTrue({"id", "name", "lat_n", "lon_n", "lat_s", "lon_s", "km",
                             "wrong_side_penalty_s", "flip_rate"} <= p.keys())
            self.assertTrue(12.6 < p["lat_n"] < 13 and 79.9 < p["lon_n"] < 80.2)
            self.assertTrue(0 <= p["flip_rate"] <= 1 and p["wrong_side_penalty_s"] >= 0)
        self.assertLess(d["mainline"]["tambaram_bound"][0][0], d["mainline"]["tambaram_bound"][-1][0])
        self.assertGreater(d["mainline"]["chengalpattu_bound"][0][0], d["mainline"]["chengalpattu_bound"][-1][0])


if __name__ == "__main__":
    unittest.main()
