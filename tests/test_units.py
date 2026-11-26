"""Unit tests: one class per module, normal, boundary and malformed inputs.

Run with:  python -m unittest discover -s tests -v
"""
import random
import unittest

import helpers  # noqa: F401  (sets sys.path)
import reference as R
from lifeline.modules import inventory as A, routes as B, scheduling as C, equeue as D
from lifeline.modules import radio as E, cable as F, chains as G, hard as H, nearest as I
from lifeline.heap import BinaryHeap
from lifeline.sorting import merge_sort, quicksort_first_pivot
from lifeline import validation as V
from lifeline.loader import Case

rng = random.Random(45)


class TestHeapAndSort(unittest.TestCase):
    def test_heap_sorts(self):
        xs = [rng.randint(0, 50) for _ in range(500)]
        h = BinaryHeap()
        for x in xs:
            h.push(x)
        self.assertEqual([h.pop() for _ in xs], sorted(xs))

    def test_merge_sort_stable_and_sorted(self):
        xs = [(rng.randint(0, 5), i) for i in range(300)]
        out = merge_sort(xs, key=lambda t: t[0])
        self.assertEqual(out, sorted(xs, key=lambda t: t[0]))  # sorted() is stable too

    def test_quicksort_same_answer(self):
        xs = list(range(200))
        self.assertEqual(quicksort_first_pivot(xs, key=lambda x: x), xs)

    def test_empty(self):
        self.assertEqual(merge_sort([], key=lambda x: x), [])


class TestInventory(unittest.TestCase):
    def test_random_against_reference(self):
        for _ in range(40):
            n = rng.randint(0, 12)
            items = [(i + 1, rng.randint(1, 20), rng.randint(10, 100)) for i in range(n)]
            W = rng.randint(0, 80)
            v, w, ch = A.knapsack_dp(items, W)
            self.assertEqual(v, R.knapsack(items, W))
            self.assertTrue(A.check_load(items, W, ch)[0])
            self.assertEqual(A.brute_force(items, W)[0], v)

    def test_capacity_zero(self):
        self.assertEqual(A.knapsack_dp([(1, 3, 50)], 0), (0, 0, []))

    def test_exact_fit_boundary(self):
        # total weight equal to W must be allowed (<=, not <)
        self.assertEqual(A.knapsack_dp([(1, 5, 10), (2, 5, 10)], 10)[0], 20)

    def test_greedy_can_lose(self):
        items = [(1, 1, 15), (2, 10, 100), (3, 10, 100)]   # ratio 15 first, then stuck
        self.assertEqual(A.knapsack_dp(items, 20)[0], 200)
        self.assertEqual(A.greedy_ratio(items, 20)[0], 115)

    def test_ratio_ties_by_id_and_exact(self):
        # 1/3 and 2/6 are equal fractions: tie goes to the lower crate_id
        items = [(2, 6, 2), (1, 3, 1)]
        self.assertEqual(A.greedy_ratio(items, 3)[2], [1])

    def test_day_values_floor(self):
        rows = [(1, 2, 5, 33, 0, 10000000)]
        self.assertEqual(A.day_values(rows, {2: (3, 1)}), [(1, 5, 99)])

    def test_negative_capacity_rejected(self):
        with self.assertRaises(ValueError):
            A.knapsack_dp([(1, 1, 1)], -1)


def random_graph(V, extra, seed):
    r = random.Random(seed)
    roads = []
    pairs = set()
    for v in range(1, V):
        u = r.randrange(v)
        pairs.add((u, v))
    while len(pairs) < V - 1 + extra:
        u, v = sorted(r.sample(range(V), 2))
        pairs.add((u, v))
    for no, (u, v) in enumerate(sorted(pairs)):
        roads.append((no, u, v, r.randint(1, 60), r.randint(1, 100)))
    pen = [0] + [r.choice([0, 1, 2, 4, 6]) for _ in range(V - 1)]
    return roads, pen


class TestRoutes(unittest.TestCase):
    def test_dijkstra_vs_reference(self):
        for s in range(15):
            roads, pen = random_graph(30, 25, s)
            blocked = set(random.Random(s).sample(range(len(roads)), 8))
            g = B.Graph(30, roads, pen, blocked)
            arcs = []
            for no, u, v, m, c in roads:
                if no not in blocked:
                    arcs += [(u, v, m + pen[v]), (v, u, m + pen[u])]
            ref = R.shortest_paths(30, arcs, 0)
            d, par = B.dijkstra(g, 0)
            self.assertEqual(d, ref)
            self.assertEqual(B.bellman_ford(g, 0)[0], ref)
            for t in range(30):
                p = B.path_to(par, 0, t)
                if ref[t] != float("inf"):
                    self.assertEqual(B.route_cost(g, p), ref[t])

    def test_costs_are_directed(self):
        roads = [(0, 0, 1, 10, 1)]
        g = B.Graph(2, roads, [0, 5])
        self.assertEqual(B.dijkstra(g, 0)[0][1], 15)
        self.assertEqual(B.dijkstra(g, 1)[0][0], 10)

    def test_unreachable(self):
        roads = [(0, 0, 1, 10, 1), (1, 1, 2, 10, 1)]
        g = B.Graph(3, roads, [0, 0, 0], blocked=[1])
        p = B.plan(g, 0, 2)
        self.assertIsNone(p["route"])
        self.assertEqual(p["reachable"], [0, 1])

    def test_bfs_ascending_neighbours(self):
        # two fewest-roads routes 0-1-3 and 0-2-3: the level search visits 1 first
        roads = [(0, 0, 2, 1, 1), (1, 0, 1, 1, 1), (2, 1, 3, 1, 1), (3, 2, 3, 1, 1)]
        g = B.Graph(4, roads, [0] * 4)
        hops, par = B.bfs(g, 0)
        self.assertEqual(B.path_to(par, 0, 3), [0, 1, 3])

    def test_source_is_destination(self):
        g = B.Graph(2, [(0, 0, 1, 3, 1)], [0, 0])
        p = B.plan(g, 0, 0)
        self.assertEqual(p["route"], [0])
        self.assertEqual(p["cost"], 0)


class TestCable(unittest.TestCase):
    def test_kruskal_prim_reference(self):
        for s in range(10):
            roads, pen = random_graph(25, 30, 100 + s)
            blocked = set(random.Random(s).sample(range(len(roads)), 10))
            g = B.Graph(25, roads, pen, blocked)
            ref = R.mst_cost(25, [(u, v, c) for no, u, v, m, c in roads if no not in blocked])
            k, kr = F.kruskal(g)
            p, pr = F.prim(g)
            self.assertEqual(k, ref)
            self.assertEqual(p, ref)
            self.assertTrue(F.check_layout(g, 0, kr)[0])

    def test_isolated_hq(self):
        g = B.Graph(3, [(0, 1, 2, 5, 5)], [0, 0, 0])
        self.assertEqual(F.kruskal(g), (0, []))


class TestScheduling(unittest.TestCase):
    def test_random_against_reference(self):
        for _ in range(40):
            n = rng.randint(0, 11)
            ws = []
            for i in range(n):
                s = rng.randint(0, 100)
                ws.append((i + 1, s, s + rng.randint(5, 40), rng.randint(1, 100)))
            c, v = R.interval_opt(ws)
            self.assertEqual(C.max_count_greedy(ws)[0], c)
            self.assertEqual(C.max_value_dp(ws)[0], v)
            self.assertEqual(C.brute_force(ws), (c, v))
            self.assertTrue(C.check_compatible(ws, C.max_value_dp(ws)[1])[0])

    def test_touching_is_compatible(self):
        ws = [(1, 0, 10, 5), (2, 10, 20, 5), (3, 20, 30, 5)]
        self.assertEqual(C.max_count_greedy(ws)[0], 3)
        self.assertEqual(C.max_value_dp(ws)[0], 15)

    def test_overlap_by_one_is_not(self):
        ws = [(1, 0, 11, 5), (2, 10, 20, 5)]
        self.assertEqual(C.max_count_greedy(ws)[0], 1)

    def test_empty(self):
        self.assertEqual(C.max_value_dp([]), (0, []))


class TestQueue(unittest.TestCase):
    def stream(self, n, seed):
        r = random.Random(seed)
        t = 0
        out = []
        for i in range(1, n + 1):
            t += r.choice([0, 0, 1, 1, 2])
            out.append((i, t, r.randint(1, 10)))
        return out

    def test_three_strategies_agree_and_are_valid(self):
        for s in range(8):
            al = self.stream(300, s)
            a = D.heap_release(al)
            self.assertEqual(a, D.sorted_release(al))
            self.assertEqual(a, D.bucket_release(al))
            self.assertTrue(D.check_release(al, a)[0])

    def test_tie_rule(self):
        # same priority: earlier tick first, then smaller id
        al = [(1, 0, 5), (2, 0, 5), (3, 0, 7)]
        self.assertEqual([a for a, _ in D.heap_release(al)], [3, 1, 2])
        # at tick 1 alarms 2 and 3 share priority 5: the older one (tick 0) goes first
        al = [(1, 0, 9), (2, 0, 5), (3, 1, 5)]
        self.assertEqual([a for a, _ in D.heap_release(al)], [1, 2, 3])

    def test_idle_gap(self):
        al = [(1, 0, 1), (2, 10, 1)]
        self.assertEqual(D.heap_release(al), [(1, 0), (2, 10)])

    def test_empty_queue(self):
        self.assertEqual(D.heap_release([]), [])


class TestRadio(unittest.TestCase):
    def test_search_overlaps(self):
        t = "AAAAA"
        self.assertEqual(E.kmp_search(t, "AA"), [0, 1, 2, 3])
        self.assertEqual(E.naive_search(t, "AA"), [0, 1, 2, 3])
        self.assertEqual(E.rabin_karp(t, "AA"), [0, 1, 2, 3])

    def test_search_random(self):
        for _ in range(50):
            t = "".join(rng.choice("AB_") for _ in range(rng.randint(0, 200)))
            p = "".join(rng.choice("AB_") for _ in range(rng.randint(1, 6)))
            ref = R.all_occurrences(t, p)
            self.assertEqual(E.kmp_search(t, p), ref)
            self.assertEqual(E.naive_search(t, p), ref)
            self.assertEqual(E.rabin_karp(t, p), ref)

    def test_pattern_longer_than_text(self):
        self.assertEqual(E.kmp_search("AB", "ABC"), [])

    def test_empty_pattern_rejected(self):
        with self.assertRaises(ValueError):
            E.kmp_search("AB", "")

    def test_edit_distance(self):
        for _ in range(60):
            a = "".join(rng.choice("ABC") for _ in range(rng.randint(0, 9)))
            b = "".join(rng.choice("ABC") for _ in range(rng.randint(0, 9)))
            d, s = E.edit_distance(a, b)
            self.assertEqual(d, R.levenshtein(a, b))
            self.assertEqual(E.apply_script(a, s), b)
            self.assertEqual(E.script_cost(s), d)
            self.assertEqual(E.edit_distance_2row(a, b), d)
            if len(a) + len(b) <= 10:
                self.assertEqual(E.edit_recursive(a, b), d)

    def test_huffman_optimal_and_prefix_free(self):
        for _ in range(30):
            t = "".join(rng.choice("ABCDEFG_-0") for _ in range(rng.randint(1, 300)))
            code, bits = E.huffman_code(t)
            self.assertTrue(E.is_prefix_free(code))
            self.assertEqual(bits, R.huffman_cost(list(E.frequencies(t).values())))
            self.assertEqual(E.decode(E.encode(t, code), code), t)

    def test_huffman_single_symbol(self):
        code, bits = E.huffman_code("AAAA")
        self.assertEqual(code, {"A": "0"})
        self.assertEqual(bits, 4)


class TestChains(unittest.TestCase):
    def test_chain_random(self):
        for _ in range(30):
            d = [rng.randint(2, 100) for _ in range(rng.randint(2, 9))]
            c, br = G.matrix_chain_dp(d)
            self.assertEqual(c, R.chain_cost(tuple(d)))
            self.assertEqual(G.bracket_cost(d, br), c)
            self.assertGreaterEqual(G.left_to_right(d)[0], c)

    def test_single_matrix(self):
        self.assertEqual(G.matrix_chain_dp([3, 4]), (0, "A1"))

    def test_rod_random(self):
        for _ in range(30):
            L = rng.randint(1, 12)
            price = [0] + [rng.randint(1, 500) for _ in range(L)]
            v, pieces = G.rod_cut_dp(price)
            self.assertEqual(v, R.rod(price))
            self.assertEqual(sum(pieces), L)
            self.assertEqual(sum(price[j] for j in pieces), v)
            self.assertEqual(G.rod_cut_brute(price), v)
            self.assertLessEqual(G.rod_cut_greedy(price)[0], v)


class TestHard(unittest.TestCase):
    def planted_3sat(self, n, m, seed):
        r = random.Random(seed)
        hidden = {i: r.randint(0, 1) for i in range(1, n + 1)}
        rules = []
        while len(rules) < m:
            vs = r.sample(range(1, n + 1), 3)
            lits = [v if r.random() < .5 else -v for v in vs]
            if any((hidden[abs(l)] == 1) == (l > 0) for l in lits):
                rules.append(tuple(lits))
        return rules

    def test_sat_planted(self):
        for s in range(10):
            rules = self.planted_3sat(14, 60, s)
            a = H.dpll(14, rules)
            self.assertTrue(H.check_assignment(rules, a)[0])
            self.assertIsNotNone(H.sat_brute(14, rules))

    def test_sat_unsatisfiable(self):
        # all 8 sign patterns over switches 1, 2, 3: no assignment survives
        rules = [(a * 1, b * 2, c * 3) for a in (1, -1) for b in (1, -1) for c in (1, -1)]
        self.assertIsNone(H.dpll(3, rules))
        self.assertIsNone(H.sat_brute(3, rules))

    def test_sat_budget(self):
        rules = [(a * 1, b * 2, c * 3) for a in (1, -1) for b in (1, -1) for c in (1, -1)]
        with self.assertRaises(H.BudgetExceeded):
            H.dpll(3, rules, budget=1)

    def test_subset_sum(self):
        for _ in range(40):
            vals = [(i, rng.randint(1, 60)) for i in range(rng.randint(1, 12))]
            T = rng.randint(1, 200)
            r = H.subset_sum_dp(vals, T)
            b = H.subset_brute(vals, T)
            self.assertEqual(r is None, b is None)
            if r is not None:
                self.assertEqual(sum(dict(vals)[i] for i in r), T)

    def test_subset_sum_impossible(self):
        self.assertIsNone(H.subset_sum_dp([(0, 2), (1, 4)], 5))

    def test_tour(self):
        for _ in range(15):
            n = rng.randint(2, 8)
            pts = [(rng.randint(0, 999), rng.randint(0, 999)) for _ in range(n)]
            L, o = H.held_karp(pts)
            self.assertEqual(L, R.tsp(pts))
            self.assertEqual(H.tour_length(pts, o), L)
            self.assertTrue(H.check_tour(n, o))
            hL, ho = H.two_opt(pts, H.nearest_neighbour(pts)[1])
            self.assertGreaterEqual(hL, L)
            self.assertTrue(H.check_tour(n, ho))

    def test_cover(self):
        for _ in range(20):
            n = rng.randint(3, 11)
            edges = set()
            for _ in range(rng.randint(n - 1, 2 * n)):
                u, v = sorted(rng.sample(range(n), 2))
                edges.add((u, v))
            edges = sorted(edges)
            mc = R.min_cover(n, edges)
            self.assertEqual(len(H.vc_minimum(n, edges)), mc)
            self.assertIsNone(H.vc_fpt(n, edges, mc - 1, shortcut=False))
            c = H.vc_fpt(n, edges, mc)
            self.assertTrue(H.is_cover(edges, c) and len(c) <= mc)
            m = H.vc_matching(n, edges)
            self.assertTrue(H.is_cover(edges, m) and len(m) <= 2 * mc)


class TestNearest(unittest.TestCase):
    def test_closest_random(self):
        for _ in range(30):
            n = rng.randint(2, 120)
            pts = [(i, rng.randint(0, 60), rng.randint(0, 60)) for i in range(n)]
            ref = R.closest(pts)
            self.assertEqual(I.closest_pair_dc(pts), ref)
            self.assertEqual(I.closest_pair_brute(pts), ref)

    def test_two_points(self):
        self.assertEqual(I.closest_pair_dc([(0, 0, 0), (1, 3, 4)]), (25, 0, 1))

    def test_multiply(self):
        for _ in range(30):
            a = str(rng.randint(0, 10 ** rng.randint(1, 600)))
            b = str(rng.randint(0, 10 ** rng.randint(1, 600)))
            want = str(int(a) * int(b))   # Python int only as the check
            self.assertEqual(I.multiply_strings(a, b, "karatsuba"), want)
            self.assertEqual(I.multiply_strings(a, b, "schoolbook"), want)

    def test_zero(self):
        self.assertEqual(I.multiply_strings("0", "12345"), "0")


class TestValidationLayer(unittest.TestCase):
    def good(self):
        return Case(case_id="T-01", meta={"capacity": 10, "target_0": 1, "target_1": 1, "target_2": 1,
                                          "safety_vars": 3, "sensor_nodes": 3, "edit_bound": 0},
                    crates=[(1, 0, 5, 20, 100, 12345678)],
                    locations=[(0, "D", 0), (1, "H", 2)],
                    roads=[(0, 0, 1, 5, 7)], waves=[[0]],
                    windows=[(1, 0, 10, 5)], incidents=[(1, 0, 3)],
                    radio_log="AB_C", radio_patterns=[(0, "AB", 1)],
                    pipeline_dims=[2, 3], drum_prices=[0, 1],
                    sites=[(0, 1, 1), (1, 2, 2)], safety_rules=[(1, -2, 3)],
                    sensor_edges=[(0, 1)], rations=[(0, 5, 1)])

    def test_good_case_passes(self):
        self.assertEqual([i for i in V.validate(self.good()) if i.fatal], [])

    def test_malformed_inputs_rejected(self):
        bad = [
            ("A", lambda c: c.crates.__setitem__(0, (1, 0, 0, 20, 1, 1))),        # weight 0
            ("B", lambda c: c.roads.__setitem__(0, (0, 0, 9, 5, 7))),            # road to nowhere
            ("B", lambda c: c.roads.__setitem__(0, (0, 0, 1, -5, 7))),           # negative minutes
            ("B", lambda c: c.meta.__setitem__("target_0", 99)),                 # bad target
            ("C", lambda c: c.windows.__setitem__(0, (1, 10, 10, 5))),           # empty window
            ("D", lambda c: c.incidents.extend([(2, 5, 3), (3, 4, 3)])),          # tick goes down
            ("D", lambda c: c.incidents.__setitem__(0, (1, 0, 11))),             # priority 11
            ("E", lambda c: setattr(c, "radio_log", "ab")),                      # lower case
            ("G", lambda c: setattr(c, "pipeline_dims", [3])),                   # no matrix
            ("H", lambda c: c.safety_rules.__setitem__(0, (1, 0, 3))),           # literal 0
            ("I", lambda c: setattr(c, "sites", [(0, 1, 1)])),                   # one site
        ]
        for mod, breaker in bad:
            c = self.good()
            breaker(c)
            fatal = [i for i in V.validate(c, mod) if i.fatal]
            self.assertTrue(fatal, f"module {mod} accepted a broken case")
            with self.assertRaises(V.ValidationError):
                V.require(c, mod)


if __name__ == "__main__":
    unittest.main()
