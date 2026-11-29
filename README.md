# LIFELINE relief-command engine (Iteration 2)

Group 45: AbdulHannan (24I-2056, AI-A), Ahmed Khurram (24I-0005, AI-A), Afaan Sohail (24I-0081, AI-A).
Repository link: see `repository.txt`. Data: master_release_v1 (see `data/README.md`).

The engine reads the master dataset, checks each case, and runs nine decision modules (A to I) that we
implemented from first principles. A seven-day campaign ties A, B, C, D and F together on one case.
Every result is checked against an invariant, and each module is compared with a baseline.

## Setup

Python 3.10 or newer. The engine and the tests use only the standard library. The experiment plots and
the report need two extra packages.

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

The master dataset is not in the repository (342 MB). Download it from Kaggle:

Master Dataset: https://www.kaggle.com/datasets/memoshine/lifeline-master-dataset

Unzip it and put the CSV files (with CHECKSUMS.txt) in a folder named `Data_Phase2/` at the root of
the repository, so that `Data_Phase2/cases.csv` exists. To keep it somewhere else, set
`LIFELINE_DATA=/path/to/folder` instead. Then check the download with `python run.py check-data`.

## Run

One command runs the project from the master dataset (checksum check, the campaign on the six report
cases, and a report of all nine modules on each of those cases):

```
python run.py all
```

Other commands:

```
python run.py check-data                 # SHA-256 of every CSV against CHECKSUMS.txt
python run.py ui                         # web interface at http://127.0.0.1:8000 (bonus)
python run.py case 45-03 45-47           # all nine modules on chosen cases
python run.py campaign 45-48             # seven-day campaign on chosen cases
python run.py campaign --default         # the six campaign cases used in the report
python -m unittest discover -s tests -v  # unit, reference, integration tests (about 40 s)
python tests/fault_injection.py          # six injected faults, each must make a test fail
python experiments/run_experiments.py    # all timing experiments (about 40 min, writes results/results.csv)
python experiments/analyze.py            # fits, comparison tables and plots from results.csv
python report/figures.py                 # architecture diagram and console images for the report
python report/build_report.py            # report/report.pdf
python report/build_docx.py              # report/report.docx (same content as the PDF)
python make_submission.py                # the submission ZIP (dataset, venv and .git left out)
```

The Iteration 1 instructions (generator, validator, cases.xlsx) are kept in `data/iteration1_README.md`.

`LIFELINE_FULL=1 python -m unittest tests.test_reference` checks every case of the release instead of a
sample of 12 per tier.

Seeds: the group seed is 45. Samples follow Section 4.3 (positions 45 mod 7 = 3, 10, 17, ... of a tier).
Pools start at master position 3. Synthetic graphs use `random.Random(45 * 1000003 + V)`. Unit tests use
`random.Random(45)`. Nothing else is random.

## Web interface (bonus)

`python run.py ui` starts a local server (standard library only) and the interface opens at
http://127.0.0.1:8000. It needs the same `Data_Phase2/` folder as the engine and calls the engine's own
modules; it adds no algorithm of its own. Pick a case on the left, then:

- Seven-day campaign: one button per day, "Play the week" steps through them. Each day shows a map (cheapest
  route out and back, the fewest-roads route, closed roads, cable layout; scroll to zoom, drag to pan), the
  decisions with their baselines side by side, the constraints checked, the truck load, the rescue windows
  and the alarm backlog, and a week table. A skipped day (destination cut off) says so instead of showing a route.
- All nine modules: every module run on the case, with the match against the tier S claims.
- Tests and experiments: test result, fault injection, comparison table and the experiment plots from `results/`.

"Verify data" compares the dataset files with CHECKSUMS.txt. Errors (missing data, a case that fails the
validation layer) are shown on the page. Code: `ui/server.py` (JSON API) and `ui/static/index.html`.

## Layout

```
run.py                  command-line interface
src/lifeline/
  loader.py             reads the master CSVs through a per-case byte-offset index
  validation.py         validation layer between loader and modules
  campaign.py           seven-day campaign coordinator
  case_report.py        all modules on one case
  heap.py, sorting.py   our binary heap and merge sort (plus the naive quicksort for trap 46)
  ops.py                operation counters
  modules/              inventory (A), routes (B), scheduling (C), equeue (D), radio (E),
                        cable (F), chains (G), hard (H), nearest (I)
ui/                     web interface (server.py, static/index.html)
tests/                  unit, reference, integration and fault-injection tests
experiments/            harness, experiment definitions, analysis and plots
results/                results.csv, fits.csv, comparison_tables.md, plots/, campaign/, test and fault logs
report/                 report.pdf and the scripts that build it
data/                   dataset version, checksums, notes
prediction_log.md       predictions written before each experiment round, then the outcome
```

## Problem definitions

Notation follows Section 4.4: n elements, m events or pattern length, V locations, E roads, W capacity.

| Module | Input | Output and objective | Primary | Baseline |
|---|---|---|---|---|
| A inventory | n crates (weight, value of the day), capacity W | subset with total weight at most W and maximum value | 0/1 knapsack DP, O(nW) | ratio greedy O(n log n); brute force O(2^n) |
| B routes | V locations, E roads, blocked roads, source, target | cheapest route (step u to v costs minutes + penalty of v) or none; reachable set; fewest-roads route | Dijkstra with our binary heap, O((V+E) log V); BFS for reachability and fewest roads | Bellman-Ford O(VE); fewest-roads route as a cost baseline |
| C windows | n windows (start, finish, value) | compatible set (touching allowed) with most windows, or most value | earliest-finish greedy (count); weighted interval DP with binary search (value), O(n log n) | earliest-finish greedy scored by value; brute force on small n |
| D alarms | m alarms (tick, priority) | release order, one alarm per tick, most urgent present first | binary heap, O(log m) per operation | sorted array with insertion O(m) per insert; bucket queue |
| E radio | log of n symbols, phrases of length m, two reports of lengths p and q | every start position of a phrase; edit distance with an edit script; minimum prefix-free code | KMP O(n+m); Levenshtein DP O(pq); Huffman O(n + k log k) | naive search O(nm), Rabin-Karp; plain recursion; fixed-length code |
| F cable | network after closures | roads linking every location reachable from HQ, minimum total cable | Kruskal with union-find, O(E log E) | Prim with binary heap, O(E log V) |
| G chains | n+1 matrix dims; drum prices for lengths 1..L | bracketing with fewest scalar multiplications; cut with maximum price | matrix-chain DP O(n^3); rod-cutting DP O(L^2) | left-to-right bracketing; every bracketing; density greedy |
| H hard | 3-literal rules over n switches; ration values and target T; n sites; sensor graph and k | satisfying assignment or none; subset summing to T or none; shortest closed tour; cover of at most k nodes or none | DPLL; subset-sum DP O(nT); Held-Karp O(n^2 2^n) for n <= 13, NN + 2-opt above; bounded search tree on k | brute force for each; NN tour; matching 2-approximation |
| I nearest | n sites; crate serials | closest pair by squared distance; product of two long numbers | divide and conquer O(n log n); Karatsuba O(d^1.585) | all pairs O(n^2); schoolbook O(d^2) |

Ties: every ordering is a total order with ties by id ascending (crate_id, window_id, alarm_id), as in
Section 4.4. Crate ratios are compared as exact fractions by cross-multiplication. The closest pair returns
the smallest (distance, id, id) triple, so equal distances are broken by site ids.

The two long numbers of module I: the 8-digit serials of the crates in crate_id order are joined into
one decimal string; the first half of the crates (rounded up) forms A and the rest forms B.

Campaign interpretation: Days 1 to 6 are round trips (HQ to the destination and back, planned separately
because costs are directed); Day 7 is one-way. Wave i means wave (i mod number of waves). Day 6 closes
the union of all waves and the closure stays for Day 7. The extra alarm of Days 2 and 5 gets the next
free alarm_id and tick 0. Values are floor(base value x multiplier), done in integers.

## Operation counts

One counter family per module, defined as follows. Preprocessing is counted separately where it exists.

| Family | What we count |
|---|---|
| Ordering (merge sort, quicksort) | key comparisons; element moves (a swap counts as 2) |
| Queues (D, and the heaps inside B, F, E) | heap: comparisons + moves of the hole; sorted array: binary-search comparisons + element shifts done by insert; buckets: bucket scans |
| String matching (E) | character comparisons; Rabin-Karp adds hash updates and false hits; KMP prefix-table work is counted under `pre_` |
| Map exploration (B) | nodes visited, edges examined, relaxations attempted, queue operations |
| Cable (F) | edges examined, find steps, unions (Kruskal); edges examined and queue operations (Prim) |
| Selection and tabulation (A, C, G, E2) | table cells computed; items examined; subsets evaluated (brute force); calls (plain recursion) |
| Hard problems (H) | search nodes (DPLL, cover); assignments or subsets tried (brute force); DP states (Held-Karp); distance checks (NN, 2-opt); verifier checks (DPLL propagation) |
| Nearest and long numbers (I) | distance checks; limb multiplications |

The `ops` column of results.csv holds the counter named in `experiments/run_experiments.py` for that row.

## Libraries

The algorithms use no library routine. Libraries appear only in these places:
- `csv`, `json`, `hashlib`: file handling in the loader.
- `heapq`, `functools.lru_cache` and Python's own `int` multiplication: independent checks inside
  `tests/reference.py` and `tests/test_units.py`. They are never used by the engine.
- `list.insert` inside the sorted-array baseline of module D. It is the baseline's shifting step, and the
  shifts it performs are counted.
- `fractions.Fraction` as the sort key of the drum-cutting density greedy (a baseline).
- `matplotlib` for plots, `reportlab` for the report PDF.

## Changes since the proposal

- B: the proposal listed only cheapest paths. Iteration 2 also returns the reachable set and the
  fewest-roads route (BFS, ascending ids), as the module definition asks.
- D: the proposal mentioned raising an alarm's priority. The release rule never changes a priority after
  arrival, so that operation was dropped. A bucket queue was added as a third candidate.
- E: Rabin-Karp was implemented as well as KMP and naive, and a two-row edit-distance DP was added for memory.
- G: the proposal covered only drum cutting. Matrix-chain ordering was added because module G asks for both.
- H: the proposal covered only the tour. The safety rules (DPLL vs brute force), rations (subset-sum DP vs
  brute force) and sensors (bounded search tree vs brute force and matching) were added because module H
  asks for all four. Held-Karp is used up to 13 sites; above that the engine switches to NN + 2-opt and says
  the answer is not proven optimal.
- I: Karatsuba works on base-10^4 limbs with a 32-limb cutoff, not single digits.

## Recommendation for the lead designer

This is what we would ship, the measurement behind it, and when to stop trusting it. Experiment names refer
to `results/comparison_tables.md` and `results/plots/`.

A, truck loading: ship the 0/1 DP. It is exact, matched all 1,429 tier-S cargo claims, and took 0.78 s for
1,600 crates with W = 5,148 (A1, slope 2.00). It depends on integer weights and a W in the low tens of
thousands. On pooled master crates the ratio greedy reached 99.45% to 100% of the optimum, but on trap 47 it
reached 55%, so the DP stays. It would be wrong to keep it if the capacity grew to millions of kilograms or
weights became fractional. Watch n x W: if it passes about 5 x 10^7 cells (around 5 s here), switch to
branch and bound or a scaled-value approximation.

B, routes: ship Dijkstra with the binary heap for the route, and BFS for reachability and the fewest-roads
route. Dijkstra matched Bellman-Ford on every graph and was 1.20-slope in V (B1). Bellman-Ford was in fact
slightly faster in wall time on our sparse graphs (0.88x), because early stopping ended it after about 10
passes; we still prefer Dijkstra because its cost does not depend on the depth of the shortest-path tree.
On the 40 trap-48 cases the fewest-roads route cost 2.9x to 42x the cheapest route (B2), so road count must
never stand in for cost. The choice assumes every step cost is positive. If a negative cost ever appears
(a toll refund, a shortcut credit), Dijkstra is wrong; the validation layer rejects non-positive minutes, and
that rejection is the signal.

C, rescue windows: ship the earliest-finish greedy for the most windows and the weighted DP for the most value.
Both are O(n log n) and took about 0.1 s for 32,000 windows (C1). The greedy scored by value reached only
71% to 81% of the DP value, so value must not be left to the greedy. The assumption is one crew and
fixed windows; if two crews can work in parallel the problem becomes interval scheduling on k machines and
this DP no longer applies. The sign would be staffed value well below what the crews could cover.

D, alarm queue: ship the bucket queue. It released 64,000 alarms in 0.048 s against 0.18 s for the heap and
0.13 s for the sorted array (D1), and it gives the same release order on every input we tested. It relies on
priorities being the integers 1 to 10 and on alarms arriving in tick order. If priorities ever become fine-grained
or arbitrary, go back to the binary heap: its counted work grew with slope 1.13, while the sorted array's
shifts grew with slope 1.92, which shows up in wall time once the backlog is large enough.

E, radio: ship KMP for phrase search, the full Levenshtein table when an edit script is needed (two rows
otherwise), and Huffman for transmission. On the near-miss trap KMP was 19x faster than naive search and
did 1.97 comparisons per symbol against 39 (E1t). Huffman used about 82% of the fixed-length bits on normal
logs and 17% to 45% on beacon logs (E3). The edit table needs p x q cells; for two 1,000-symbol reports that is
a million cells, so if reports grow past about 5,000 symbols switch to the two-row version or Hirschberg's
method and watch memory in results.csv.

F, cable: ship Kruskal. It gave the same cost as Prim on every input and the times were within 10% of each
other (F1). It assumes a sparse network (E about 2V). If E approaches V^2, an array-based Prim at O(V^2)
becomes the better choice; the E/V ratio of the day's map tells you when.

G, chains and drums: ship both DPs. The left-to-right bracketing cost 25x to 48x more multiplications than the
best bracketing (G1). The chain DP is cubic and took 5.5 s for 600 matrices, so beyond about 1,000 stages
a heuristic bracketing is needed. The drum DP took 0.08 s for length 2,000 (G2); the density greedy matched it
on these prices, but it has no guarantee, and the claims check would show the first miss.

H, hard questions: ship DPLL, the subset-sum DP, Held-Karp up to 13 sites with NN + 2-opt above, and the
bounded search tree for sensors. DPLL needed at most 18 search nodes on master cases with up to 40 switches
while brute force at 28 switches took 2 s (H1). The subset DP solved 128 items in 0.22 s even with no answer
(H2). Held-Karp grows by 2.32x per site (H3), so 16 sites take 0.3 s and 20 would take about 8 s.
2-opt shortened NN tours by 12% to 19% (H3h). The search budget is the safety net: if a module reports
"budget exceeded", the instance is harder than anything in the release, which is the signal to change method.

I, nearest sites and checksums: ship divide and conquer and Karatsuba. D&C was 185x faster than all pairs at
16,000 sites (I1), and Karatsuba was 6.8x faster than schoolbook at 16,000 digits (I2). If the sites
ever come with many exact duplicates, D&C still works, but the strip gets crowded; distance checks per
site in results.csv would show it.

The three failure modes of the whole engine that worry us most, worst first:
1. A day where the HQ or the destination is cut off. The flood closes the union of all waves, and on
   45-47 Days 6 and 7 the HQ itself was cut off (cable layout over zero roads). The engine reports "skipped",
   but the relief plan then has no truck at all on the two worst days.
2. Alarm backlog. In tier-L cases alarms arrive 1.2 to 1.8 per tick and one is answered per tick, so the
   mean wait reached 389 to 883 ticks. The queue is correct, and priority 9 and 10 alarms still waited
   0.64 ticks or less on average, but low-priority alarms wait for most of the stream. No algorithm fixes a
   capacity of one answer per tick.
3. Pseudo-polynomial modules meeting larger numbers. Knapsack, subset sum and the edit table are fast only
   because W, T and report lengths are small in the release. A tenfold larger capacity makes the knapsack
   ten times slower, and nothing in the data warns before it happens except the n x W product, which we print.

## Known limitations

- The engine is pure Python. Absolute times are slower than a compiled version, and constant factors
  (function calls, C-level list operations) decide several head-to-head results: Bellman-Ford beat Dijkstra
  and the sorted array beat the heap in wall time while doing far more counted work.
- Held-Karp is used only up to 13 sites in the campaign path; above that the tour is heuristic and is not
  proven optimal. Over the 732 tier L and X cases, NN + 2-opt beat the planted tour in 662 and was longer
  in 70, so on those 70 the planted tour is the better plan. No optimum is known at those sizes.
- The sensor-cover search found every cover with its greedy shortcut; the bounded search tree itself was
  stressed only by the unit tests, never by master data.
- The DNF rule was applied by running the n = 40 knapsack brute force into the 5-minute limit. Other brute
  forces past their limits (SAT at 40 switches, subset sum at 64 items, cover above 30 nodes) were refused
  without running, and their predicted times come from the fits.
- The edit-distance check on the release is one-sided: edit_bound is only an upper bound, so we check
  distance <= edit_bound and that the script rebuilds report_b, which together prove the script valid but
  only the DP proves it minimal.
- Measured times come from one machine (results/hardware.txt). Rankings with less than a 1.2x gap
  (Kruskal vs Prim, KMP vs naive on normal logs) may flip on other hardware.
