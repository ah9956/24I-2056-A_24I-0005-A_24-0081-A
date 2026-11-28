# Prediction log

Each entry was written before the experiment it predicts was run. The "After the run" part was
added once the numbers were in. Slopes are least-squares slopes of log2(time) against log2(size)
unless the entry says semi-log. Machine: the one listed in results/hardware.txt.

## Round 1, 2026-11-15 22:15 (PKT)

### EXP-A1 knapsack, DP vs ratio greedy (pooled crates, W = 30% of total weight)
- Expected winner on value: DP (it is exact). Greedy is faster at every size.
- Prediction: DP time slope 2.0 +/- 0.2, because n grows and W grows with n, so n W grows like n^2.
  Greedy slope 1.1 +/- 0.15 (merge sort, n log n). Greedy value at least 98% of the DP value on
  pooled master crates, because with hundreds of small crates the one leftover gap costs little.
- Reasoning: weights are 1 to 20, so W is never huge and the table stays in memory.

### EXP-A2 knapsack brute force vs DP on small n
- Expected winner: DP from the very first size.
- Prediction (semi-log): brute force time grows by a factor 2.0 +/- 0.15 per extra crate.
  n = 40 will not finish within 5 minutes (DNF); predicted time about 2^40 / 2^27 times the n = 27 time.

### EXP-B1 routes, Dijkstra vs Bellman-Ford (synthetic connected graphs, E about 2V)
- Expected winner: Dijkstra at every size.
- Prediction: Dijkstra slope 1.1 +/- 0.15. Bellman-Ford with early stop slope 1.5 +/- 0.3: the
  number of passes grows with the depth of the shortest-path tree, which grows slower than V on
  random sparse graphs. BFS slope 1.0 +/- 0.1 and the fastest of the three.
- Ratio Bellman-Ford / Dijkstra at V = 16000: between 5 and 50.

### EXP-C1 rescue windows, weighted DP vs earliest-finish greedy (pooled windows)
- Expected winner on value: DP. On time both are dominated by the merge sort.
- Prediction: both slopes 1.1 +/- 0.15. Greedy value between 60% and 90% of DP value, because
  values are spread 1 to 100 and the greedy ignores them.

### EXP-D1 emergency queue, heap vs sorted array vs buckets (pooled alarms)
- Expected winner on operation count: bucket queue, then heap. Sorted array loses on counts.
- Prediction: heap ops slope 1.1 +/- 0.1. Sorted-array shift count slope 2.0 +/- 0.2 because the
  backlog grows linearly (about 0.3 to 0.5 alarms per tick are left over).
- Clash I expect: sorted-array TIME slope well under its shift slope (about 1.3), because
  list.insert moves memory in C. If so, the count and the clock will disagree.

### EXP-E1 phrase search, KMP vs naive vs Rabin-Karp
- Normal logs, pattern of length 12: naive does about 1.1 comparisons per text position, KMP about
  1.1 to 1.3. Naive will be FASTER in wall time than KMP here (simpler loop). All slopes 1.0 +/- 0.1.
- Near-miss trap (case 49 style log, length-40 pattern): naive comparisons per position 10 to 25,
  KMP stays below 2. KMP wins on the trap by a factor of at least 4 in time.

### EXP-E2 edit distance, DP vs plain recursion
- DP slope 2.0 +/- 0.1 (p = q). Recursion grows by a factor of about 3 per extra character pair on
  random strings over the 38 symbols; semi-log base 2.5 to 4.

### EXP-E3 Huffman vs fixed-length code
- Huffman time slope 1.0 +/- 0.1 (counting dominates). Huffman bits 80% to 92% of fixed bits on
  normal logs and under 30% on the repetitive trap-49 log.

### EXP-F1 cable, Kruskal vs Prim (same graphs as EXP-B1)
- Both slopes 1.1 +/- 0.15. Same total cost on every input. Kruskal faster by 1.2x to 2x because the
  sort is one tight pass while Prim pushes every edge into the heap.

### EXP-G1 matrix chain DP and EXP-G2 drum cutting DP
- Chain DP slope 3.0 +/- 0.2. Left-to-right baseline costs 2x to 20x more multiplications.
- Drum DP slope 2.0 +/- 0.15. Density greedy within 1% of the optimum on most inputs.

### EXP-H1 safety rules, DPLL vs brute force (master cases by switch count)
- Brute force grows by about 2 per switch (semi-log base 1.8 to 2.0, it stops at the first
  satisfying assignment so it is often faster than 2^n). DPLL search nodes stay under 10 n.

### EXP-H2 rations, subset-sum DP vs brute force
- DP time grows with n T, slope about 2 when T grows with n. Brute force base about 2.

### EXP-H3 tour, Held-Karp vs brute force vs NN + 2-opt
- Held-Karp semi-log base about 2.2 (n^2 2^n). Brute force base about n, it passes Held-Karp at n = 8.
- NN + 2-opt on 200 to 3200 pooled sites: no optimum is known at that size, so it is compared to the
  plain NN tour. Prediction: 10% to 20% shorter than NN, and 2-opt time slope 2.5 +/- 0.5.

### EXP-H4 sensors, bounded search vs brute force
- Brute force (subsets by size) grows like C(n, k); FPT search nodes stay in the hundreds on master
  cases because the greedy cover usually already fits in k.

### EXP-I1 closest pair, divide and conquer vs brute force (pooled sites)
- D&C slope 1.15 +/- 0.1, brute slope 2.0 +/- 0.05. Crossover below n = 100.

### EXP-I2 long multiplication, Karatsuba vs schoolbook
- Schoolbook slope 2.0 +/- 0.05, Karatsuba 1.6 +/- 0.1. Crossover between 1,000 and 4,000 digits.

### EXP-S1 dock-order trap, merge sort vs first-pivot quicksort on already-sorted crates
- Quicksort comparisons slope 2.0 +/- 0.05 (n^2/2). Merge sort slope 1.1 +/- 0.1.

### After the run, Round 1 (2026-11-15, results in results/results.csv and results/comparison_tables.md)

What held:
- A1: DP slope 2.00 +/- 0.06 and greedy slope 1.12 +/- 0.06, both inside the predicted bands. Greedy reached
  99.45% to 100% of the DP value, so on pooled master crates the ratio greedy is nearly free of loss.
- D1: heap op slope 1.13 and sorted-array op slope 1.92, as predicted. The clash showed up, stronger than I
  expected: sorted-array TIME slope is 1.16 +/- 0.02 against an op slope of 1.92.
- E1 trap: KMP stays under 2 comparisons per symbol (1.97) and beats naive by 19x at 96,000 symbols.
- G1 chain DP slope 3.13 +/- 0.24, G2 drum DP slope 2.09 +/- 0.06, I1 brute 2.00 and D&C 1.07, I2 Karatsuba
  1.58, S1 quicksort op slope 2.00 on the sorted trap crates. All inside their bands.
- A2: n = 40 brute force did hit the 5-minute limit (DNF). The fit predicts about 4.8e4 s for it.
- H3h: 2-opt shortened the NN tour by 12% to 19%, inside the 10% to 20% band; its slope is 2.12.

What I got wrong, and why:
- B1: I expected Dijkstra to win on time by 5x to 50x. Bellman-Ford was FASTER at every size (0.88x of
  Dijkstra's time at V = 16,000) while doing 10x more relaxations. With early stopping it needed only about
  10 passes on these random graphs, and each pass is one flat Python loop with no function calls. Dijkstra
  pays for every push and pop of our heap as Python method calls. The count and the clock disagree here.
  BFS slope was 1.27, not 1.0 +/- 0.1; its times are tiny and the list growth shows at the large end.
- D1: I did not expect the sorted array to beat the heap in wall time (0.75x at m = 64,000). list.insert shifts
  memory in C, so 160 million counted shifts cost less than 3.2 million heap steps done in Python.
- E1 normal logs: I said naive would be faster than KMP. It was slower at every size up to 320,000 and tied at
  640,000. Both do about 1.06 comparisons per symbol, and the KMP loop turned out no heavier in practice.
- E1 trap: naive did 39 comparisons per symbol, well above my 10 to 25. The trap's pattern matches its first
  39 symbols at about half the positions, so naive walks almost the whole pattern each time.
- E2: DP slope 2.19, a little above 2.0 +/- 0.1 (allocating p rows of q cells costs more as rows grow). Plain
  recursion grew by a factor of 4.84 per character, above my 2.5 to 4: on random strings almost every pair
  of characters differs, so nearly every call branches three ways.
- E3: on trap-49 logs Huffman used 17% to 45% of the fixed bits, not under 30% at every size. The pooled trap
  logs come from different groups whose repeated blocks differ, so a longer pool has a flatter frequency mix.
- F1: Kruskal was only 1.10x faster than Prim at 16,000 nodes, and slower at 8,000. I expected 1.2x to 2x.
- G1: left-to-right bracketing cost 25x to 48x the optimum, far above my 2x to 20x. Master dims vary from 2
  to 100, and a left-to-right chain keeps the large first dimension in every product.
- H1: brute force base 1.68 (CI 1.38 to 2.04), lower than 1.8 to 2.0. It stops at the first satisfying
  assignment, so the planted instances end early. The fit is weak (mean relative error 0.95) for that reason.
- H3: I said brute force would pass Held-Karp at n = 8. Held-Karp was already faster at n = 6 (68 us vs 162 us).
- H4: the bounded search needed 1 node on every master case because the greedy cover always fit inside k.
  The exact-minimum search needed at most 4 nodes. So the master data never stresses this module.
- I2: I put the crossover at 1,000 to 4,000 digits. Karatsuba was already ahead at 496 digits (1.37x). With
  base-10^4 limbs and a cutoff of 32 limbs the recursion starts paying earlier than with single digits.
