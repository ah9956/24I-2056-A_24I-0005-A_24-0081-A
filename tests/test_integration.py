"""Integration tests: the seven-day campaign on real cases of the master data."""
import unittest

from helpers import master
from lifeline.campaign import run_campaign, day_world, play_day
from lifeline.loader import Case
from lifeline.validation import ValidationError


class TestCampaign(unittest.TestCase):
    def cases(self, md):
        return [md.sample("S", 1, 45)[0], md.sample("M", 1, 45)[0], "45-47", "45-48"]

    def test_all_invariants_hold(self):
        md = master()
        for cid in self.cases(md):
            res = run_campaign(md.load(cid))
            self.assertEqual(len(res["days"]), 7)
            for d in res["days"]:
                for side in ("primary", "baseline"):
                    self.assertTrue(d[side]["all_checks_ok"], f"{cid} day {d[side]['day']} {side}")

    def test_primary_never_worse_than_baseline(self):
        md = master()
        for cid in self.cases(md):
            for d in run_campaign(md.load(cid))["days"]:
                p, b = d["primary"], d["baseline"]
                if p["route_cost"] is not None:
                    self.assertLessEqual(p["route_cost"], b["route_cost"])
                if "load_value" in p:
                    self.assertGreaterEqual(p["load_value"], b["load_value"])
                self.assertGreaterEqual(p["windows_value"], b["windows_value"])
                self.assertEqual(p["cable_cost"], b["cable_cost"])
                self.assertEqual(p["alarm_mean_wait"], b["alarm_mean_wait"])

    def test_calendar_changes_applied(self):
        md = master()
        c = md.load(md.sample("M", 1, 45)[0])
        w2 = day_world(c, 2)
        # storm: minutes x1.5 rounded up
        m0 = c.roads[0][3]
        live = {no: m for no, u, v, m, cab in w2["graph"].live_roads}
        if c.roads[0][0] in live:
            self.assertEqual(live[c.roads[0][0]], -(-3 * m0 // 2))
        self.assertEqual(w2["extra_alarm"][2], 9)
        self.assertTrue(all((w[0] + 2) % 5 for w in w2["windows"]))
        w4 = day_world(c, 4)
        self.assertEqual(w4["graph"].penalty, [p * 2 if p >= 2 else p for _, _, p in c.locations])
        w6 = day_world(c, 6)
        self.assertEqual(set(w6["blocked"]), {r for w in c.waves for r in w})
        d7 = play_day(c, 7)
        self.assertNotIn("load_value", d7)

    def test_flood_can_cut_off_destination(self):
        # 45-04 is a landslide-corridor case: the union of waves leaves a target cut off
        md = master()
        found = False
        for cid in [f"45-{k:02d}" for k in range(4, 46, 6)]:
            c = md.load(cid)
            d6 = play_day(c, 6)
            if d6["route"] is None:
                found = True
                self.assertIn("unreachable", d6["trip"])
                self.assertEqual(d6["load"], "no loading (no trip)")
        self.assertTrue(found, "expected at least one skipped trip in the landslide cases")

    def test_bad_case_refused(self):
        md = master()
        c = md.load(md.sample("S", 1, 45)[0])
        c.roads[0] = (0, 0, 10_000, 5, 5)
        with self.assertRaises(ValidationError):
            run_campaign(c)


if __name__ == "__main__":
    unittest.main()
