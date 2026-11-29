# LIFELINE Relief-Command Engine (Iteration 2)

**Group 45:** Abdul Hannan (24I-2056, AI-A), Ahmed Khurram (24I-0005, AI-A), Afaan Sohail (24I-0081, AI-A).

**Repository:** See `repository.txt`  
**Dataset:** `master_release_v1` (see `data/README.md`).

The engine reads the master dataset, validates each case, and runs nine algorithm modules (A–I). It also runs a seven-day relief campaign that connects modules A, B, C, D, and F using the same case.

Each module checks its results against required conditions and compares its algorithm with other approaches.

## Setup

Requirements: Python 3.10 or newer.

The engine and tests use only Python's standard library. The experiments and PDF report require two additional packages.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

The master dataset (342 MB) must be downloaded separately:

https://www.kaggle.com/datasets/memoshine/lifeline-master-dataset

Extract the CSV files and `CHECKSUMS.txt` into `Data_Phase2/` in the repository.

The following file must exist:

```text
Data_Phase2/cases.csv
```

Alternatively, set the dataset location:

```bash
export LIFELINE_DATA=/path/to/folder
```

Check the dataset:

```bash
python run.py check-data
```

## Running the Project

Run the complete project:

```bash
python run.py all
```

This checks the dataset, runs the seven-day campaign on six selected cases, and generates reports for all nine modules.

Other commands:

```bash
python run.py check-data
python run.py ui
python run.py case 45-03 45-47
python run.py campaign 45-48
python run.py campaign --default
python -m unittest discover -s tests -v
python tests/fault_injection.py
python experiments/run_experiments.py
python experiments/analyze.py
```

To test every case instead of a sample:

```bash
LIFELINE_FULL=1 python -m unittest tests.test_reference
```

The experiment script takes approximately 40 minutes. The test suite takes around 40 seconds.

## Web Interface (Bonus)

Start the interface using:

```bash
python run.py ui
```

Open:

http://127.0.0.1:8000

The interface uses the same algorithms as the main engine.

It provides:

- **Seven-day campaign:** Run each day separately or play the complete week.
- **Maps:** View routes, blocked roads, and cable connections.
- **Module results:** View the outputs of all nine modules and compare them with the expected results.
- **Constraints:** Check whether each result follows the required conditions.
- **Truck and rescue information:** View truck loads, rescue windows, and alarm queues.
- **Tests and experiments:** View test results, comparisons, and experiment plots.
- **Data verification:** Check dataset files against their checksums.

If a destination is unreachable, the interface shows that the day was skipped.

Code: `ui/server.py` and `ui/static/index.html`.

## Project Structure

```text
run.py                  Main command-line interface
src/lifeline/
  loader.py             Reads the dataset
  validation.py         Checks input cases
  campaign.py           Runs the seven-day campaign
  case_report.py        Reports all modules for one case
  heap.py, sorting.py   Heap and sorting algorithms
  ops.py                Counts algorithm operations
  modules/              Modules A to I
ui/                     Web interface
tests/                  Unit and integration tests
experiments/            Experiment scripts and analysis
results/                Results, tables, plots and logs
report/                 PDF report and build scripts
data/                   Dataset information and checksums
prediction_log.md       Experiment predictions and results
```

## Algorithm Modules

| Module | Problem | Main Algorithm | Baseline |
|---|---|---|---|
| A | Select the best crates within truck capacity | 0/1 Knapsack DP | Greedy and brute force |
| B | Find routes between locations | Dijkstra and BFS | Bellman-Ford |
| C | Select rescue time windows | Greedy and Weighted Interval DP | Greedy by value and brute force |
| D | Release alarms by priority | Binary Heap and Bucket Queue | Sorted Array |
| E | Search messages, compare reports, compress data | KMP, Levenshtein DP and Huffman | Naive Search, Rabin-Karp and fixed-length coding |
| F | Connect locations with minimum cable cost | Kruskal with Union-Find | Prim |
| G | Find the best matrix order and drum cuts | Dynamic Programming | Basic ordering and greedy |
| H | Solve safety, ration, route and sensor problems | DPLL, Subset-Sum DP, Held-Karp and Bounded Search | Brute force and heuristics |
| I | Find the closest sites and multiply large numbers | Divide and Conquer and Karatsuba | All Pairs and Schoolbook Multiplication |

All algorithms were implemented from first principles.

## Important Rules

- Ties are resolved using IDs in ascending order.
- Crate ratios are compared exactly.
- The closest pair is selected using distance first, then site IDs.
- Campaign Days 1–6 use separate routes to and from the destination.
- Day 7 uses a one-way route.
- Day 6 closes all roads affected by the campaign waves. These closures remain for Day 7.
- Additional alarms on Days 2 and 5 receive the next available ID and tick 0.
- All random experiments use the group seed 45.

## Operation Counts

We count the work performed by each algorithm rather than measuring time alone.

The main measurements include:

- Sorting: comparisons and element movements.
- Queues: comparisons, movements and bucket checks.
- String matching: character comparisons.
- Routes: visited locations, checked roads and queue operations.
- Cable networks: checked roads and union operations.
- Dynamic programming: table cells and examined items.
- Hard problems: search steps, tested assignments and DP states.
- Nearest sites and multiplication: distance checks and digit operations.

The `ops` column in `results.csv` contains the main operation count for each experiment.

## Libraries Used

The algorithms do not depend on external algorithm libraries.

Python's standard library is used for file handling, data processing and independent testing.

Additional packages:

- `matplotlib`: Experiment plots.
- `reportlab`: PDF report.

Some built-in functions are used only in baseline algorithms and reference tests, not in the main engine.

## Main Results and Recommendations

### A. Inventory

Use 0/1 Knapsack DP. It found the optimal result for all 1,429 tier-S cases.

Greedy achieved 99.45%–100% of the optimal value on normal cases but dropped to 55% on one difficult case.

The DP works well when truck capacity is relatively small. For very large capacities, a different approach may be needed.

### B. Routes

Use Dijkstra for the cheapest route and BFS for reachability and the route with the fewest roads.

Dijkstra matched Bellman-Ford on every tested graph.

The cheapest route and the route with the fewest roads can be very different. Therefore, road count should not be used to estimate route cost.

Dijkstra requires positive edge costs.

### C. Rescue Windows

Use earliest-finish greedy to select the maximum number of windows and weighted interval DP to maximize total value.

Both algorithms handled 32,000 windows in approximately 0.1 seconds.

Greedy by value achieved only 71%–81% of the DP result.

The solution assumes one rescue crew. Multiple crews would require a different approach.

### D. Alarm Queue

Use the bucket queue.

It released 64,000 alarms in 0.048 seconds, compared with 0.18 seconds for the heap and 0.13 seconds for the sorted array.

This approach depends on priorities being integers from 1 to 10 and alarms arriving in tick order.

### E. Radio

Use KMP for phrase searching, Levenshtein DP for edit scripts, and Huffman coding for compression.

KMP was 19 times faster than naive search on the near-match test.

Huffman coding used approximately 82% of the fixed-length bits on normal logs and 17%–45% on beacon logs.

For large reports, the two-row edit-distance version saves memory when an edit script is not required.

### F. Cable

Use Kruskal with Union-Find.

It produced the same total cable cost as Prim on every tested network.

For very dense networks, an array-based Prim implementation may be more suitable.

### G. Chains and Drums

Use dynamic programming for both problems.

The matrix-chain DP used 25–48 times fewer scalar multiplications than left-to-right ordering.

The drum-cutting DP handled a length of 2,000 in approximately 0.08 seconds.

Greedy matched the DP on the tested prices but does not guarantee an optimal result.

### H. Hard Problems

Use:
- DPLL for safety rules.
- Subset-Sum DP for ration selection.
- Held-Karp for tours with up to 13 sites.
- Nearest Neighbour with 2-opt for larger tours.
- Bounded search for sensor coverage.

DPLL solved the tested master cases with at most 18 search nodes.

2-opt improved Nearest Neighbour tour lengths by 12%–19%.

For larger tours, the result is not guaranteed to be optimal.

### I. Nearest Sites and Large Numbers

Use divide and conquer for finding the closest pair and Karatsuba for multiplying large numbers.

At 16,000 sites, divide and conquer was 185 times faster than checking every pair.

At 16,000 digits, Karatsuba was 6.8 times faster than normal multiplication.

## Main System Limitations

The three biggest concerns are:

1. **Blocked routes:** Some cases become unreachable after road closures. In case 45-47, the HQ itself becomes unreachable on Days 6 and 7. The engine skips these days, meaning no truck can be dispatched.
2. **Alarm delays:** Only one alarm can be answered per tick. When alarms arrive faster than they can be handled, the backlog grows. Low-priority alarms may wait a long time.
3. **Large input sizes:** Knapsack, subset sum and edit-distance DP become slower as their inputs grow. Their performance depends on capacity, target value and report length.

## Known Limitations

- The engine uses pure Python, so execution times may differ from compiled implementations.
- Held-Karp is limited to smaller tours. Larger tours use a heuristic and are not guaranteed to be optimal.
- The sensor search was mainly tested using unit tests rather than master dataset cases.
- Some brute-force experiments were stopped because they exceeded the time limit.
- The edit-distance validation checks that the generated script is valid, but the DP is what guarantees minimum edit distance.
- All experiment timings come from one machine. Small performance differences may change on other hardware.