# Comparison tables

Primary algorithm against its baseline on identical inputs, at the largest size where both finished.

| Exp | Primary | Baseline | Size | Primary time (s) | Baseline time (s) | Speed-up | Primary ops | Baseline ops |
|---|---|---|---|---|---|---|---|---|
| A1 | knapsack_dp | greedy_ratio | 1600 | 0.7831 | 0.004355 | 0.01x | 8221238 | 15336 |
| A2 | knapsack_dp | brute_force | 27 | 0.000327 | 18.46 | 56457.11x | 2648 | 134217728 |
| B1 | dijkstra_heap | bellman_ford | 16000 | 0.07241 | 0.06406 | 0.88x | 63998 | 639980 |
| F1 | kruskal | prim_heap | 16000 | 0.09643 | 0.1056 | 1.10x | 31988 | 63998 |
| C1 | weighted_dp | greedy_eft | 32000 | 0.1095 | 0.08005 | 0.73x | 376446 | 376446 |
| D1 | binary_heap | sorted_array | 64000 | 0.179 | 0.134 | 0.75x | 3209251 | 160129821 |
| D1 | binary_heap | bucket_queue | 64000 | 0.179 | 0.04806 | 0.27x | 3209251 | 329242 |
| E1 | kmp | naive | 640000 | 0.04346 | 0.04417 | 1.02x | 680610 | 680738 |
| E1t | kmp | naive | 96000 | 0.009088 | 0.1741 | 19.16x | 189382 | 3736377 |
| E1t | kmp | rabin_karp | 96000 | 0.009088 | 0.02011 | 2.21x | 189382 | 95960 |
| E2r | edit_dp_table | edit_recursive | 10 | 3.2e-05 | 0.7059 | 22060.84x | 100 | 8234603 |
| E3 | huffman | fixed_length | 800000 | 0.03464 | 0.03258 | 0.94x | 950 | 0 |
| G1b | chain_dp | chain_brute | 14 | 7.4e-05 | 0.264 | 3567.01x | 455 | 1594323 |
| G2 | rod_dp | rod_greedy | 2000 | 0.07561 | 0.008635 | 0.11x | 2001000 | 2000 |
| H1 | dpll | sat_brute | 28 | 0.000685 | 2.012 | 2936.83x | 15 | 8807585 |
| H2 | subset_dp | subset_brute | 27 | 0.001623 | 0.000861 | 0.53x | 40756 | 6496 |
| I1 | closest_dc | closest_brute | 16000 | 0.09674 | 17.94 | 185.48x | 17539 | 127992000 |
| I2 | karatsuba | schoolbook | 16000 | 0.1454 | 0.9863 | 6.78x | 2180483 | 16000000 |
| S1 | merge_sort | quicksort_first_pivot | 1775 | 0.001858 | 0.08418 | 45.31x | 9935 | 1574425 |

## Growth fits

log-log rows give the exponent k in time ~ n^k; semi-log rows give the base b in time ~ b^n.

| Exp | Algorithm | Instance | Model | Points | Slope (95% CI) | Base (95% CI) | R^2 | Mean rel. error | Ops slope |
|---|---|---|---|---|---|---|---|---|---|
| A1 | greedy_ratio | pooled crates | log-log | 6 | 1.12 +/- 0.06 |  | 0.998 | 0.04 | 1.22 |
| A1 | knapsack_dp | pooled crates | log-log | 6 | 2.00 +/- 0.06 |  | 1.000 | 0.04 | 1.99 |
| A2 | brute_force | pooled tier-S crates | semi-log | 5 | 0.91 +/- 0.17 | 1.88 (1.67 to 2.12) | 0.990 | 0.46 | 1.00 |
| A2 | knapsack_dp | pooled tier-S crates | log-log | 6 | 1.31 +/- 0.36 |  | 0.961 | 0.17 | 2.14 |
| B1 | bellman_ford | synthetic E=2V | log-log | 6 | 1.29 +/- 0.11 |  | 0.996 | 0.09 | 1.14 |
| B1 | bfs | synthetic E=2V | log-log | 6 | 1.27 +/- 0.21 |  | 0.986 | 0.17 | 1.00 |
| B1 | dijkstra_heap | synthetic E=2V | log-log | 6 | 1.20 +/- 0.06 |  | 0.999 | 0.04 | 1.00 |
| B2 | dijkstra_heap | master cases | log-log | 40 | 1.38 +/- 0.63 |  | 0.345 | 0.37 | 1.09 |
| C1 | greedy_eft | pooled windows | log-log | 6 | 1.19 +/- 0.08 |  | 0.998 | 0.06 | 1.09 |
| C1 | weighted_dp | pooled windows | log-log | 6 | 1.17 +/- 0.08 |  | 0.998 | 0.06 | 1.09 |
| D1 | binary_heap | pooled alarms | log-log | 6 | 1.10 +/- 0.04 |  | 0.999 | 0.02 | 1.13 |
| D1 | bucket_queue | pooled alarms | log-log | 6 | 0.99 +/- 0.15 |  | 0.988 | 0.11 | 1.09 |
| D1 | sorted_array | pooled alarms | log-log | 6 | 1.16 +/- 0.02 |  | 1.000 | 0.02 | 1.92 |
| E1 | kmp | pooled logs, m=12 | log-log | 6 | 1.05 +/- 0.18 |  | 0.985 | 0.14 | 0.99 |
| E1 | naive | pooled logs, m=12 | log-log | 6 | 0.98 +/- 0.04 |  | 0.999 | 0.03 | 0.98 |
| E1 | rabin_karp | pooled logs, m=12 | log-log | 6 | 1.00 +/- 0.01 |  | 1.000 | 0.01 | 1.00 |
| E1t | kmp | trap-49 log 49-49, m=40 | log-log | 5 | 0.97 +/- 0.08 |  | 0.998 | 0.04 | 0.99 |
| E1t | naive | trap-49 log 49-49, m=40 | log-log | 5 | 1.00 +/- 0.04 |  | 1.000 | 0.02 | 0.99 |
| E1t | rabin_karp | trap-49 log 49-49, m=40 | log-log | 5 | 1.00 +/- 0.03 |  | 1.000 | 0.01 | 1.00 |
| E2 | edit_dp_table | random reports | log-log | 6 | 2.19 +/- 0.09 |  | 0.999 | 0.06 | 2.00 |
| E2 | edit_dp_two_rows | random reports | log-log | 6 | 2.11 +/- 0.09 |  | 0.999 | 0.06 | 2.00 |
| E2r | edit_dp_table | random reports | log-log | 7 | 0.58 +/- 0.33 |  | 0.800 | 0.08 | 2.00 |
| E2r | edit_recursive | random reports | semi-log | 7 | 2.28 +/- 0.15 | 4.84 (4.36 to 5.38) | 0.997 | 0.15 | 2.34 |
| E3 | fixed_length | pooled logs | log-log | 6 | 0.99 +/- 0.03 |  | 1.000 | 0.02 |  |
| E3 | fixed_length | trap-49 logs | log-log | 6 | 1.00 +/- 0.04 |  | 0.999 | 0.03 |  |
| E3 | huffman | pooled logs | log-log | 6 | 0.98 +/- 0.04 |  | 0.999 | 0.02 | -0.00 |
| E3 | huffman | trap-49 logs | log-log | 6 | 0.95 +/- 0.16 |  | 0.986 | 0.11 | 0.03 |
| F1 | kruskal | synthetic E=2V | log-log | 6 | 1.17 +/- 0.09 |  | 0.997 | 0.06 | 1.01 |
| F1 | prim_heap | synthetic E=2V | log-log | 6 | 1.17 +/- 0.03 |  | 1.000 | 0.03 | 1.00 |
| G1 | chain_dp | pooled dims | log-log | 6 | 3.13 +/- 0.24 |  | 0.997 | 0.17 | 3.00 |
| G1b | chain_brute | pooled dims | semi-log | 5 | 1.53 +/- 0.05 | 2.90 (2.79 to 3.01) | 1.000 | 0.05 | 1.58 |
| G1b | chain_dp | pooled dims | log-log | 6 | 1.09 +/- 0.42 |  | 0.929 | 0.11 | 3.05 |
| G2 | rod_dp | master drum prices | log-log | 5 | 2.09 +/- 0.06 |  | 1.000 | 0.03 | 2.00 |
| G2 | rod_greedy | master drum prices | log-log | 5 | 1.12 +/- 0.12 |  | 0.997 | 0.06 | 1.00 |
| H1 | dpll | master cases | semi-log | 6 | 0.10 +/- 0.05 | 1.08 (1.04 to 1.11) | 0.907 | 0.19 | 0.06 |
| H1 | sat_brute | master cases | semi-log | 5 | 0.75 +/- 0.28 | 1.68 (1.38 to 2.04) | 0.959 | 0.95 | 0.83 |
| H2 | subset_brute | no solution, T = total + 1 | semi-log | 5 | 0.95 +/- 0.10 | 1.93 (1.80 to 2.07) | 0.997 | 0.26 | 1.00 |
| H2 | subset_brute | planted target | semi-log | 5 | 0.26 +/- 0.18 | 1.20 (1.06 to 1.36) | 0.877 | 0.49 | 0.42 |
| H2 | subset_dp | no solution, T = total + 1 | log-log | 7 | 1.90 +/- 0.14 |  | 0.996 | 0.10 | 2.04 |
| H2 | subset_dp | planted target | log-log | 7 | 1.70 +/- 0.57 |  | 0.921 | 0.40 | 1.92 |
| H3 | held_karp | pooled sites | semi-log | 6 | 1.21 +/- 0.01 | 2.32 (2.30 to 2.34) | 1.000 | 0.02 | 1.16 |
| H3b | tsp_brute | pooled sites | semi-log | 7 | 2.87 +/- 0.32 | 7.30 (5.84 to 9.12) | 0.991 | 0.33 | 2.88 |
| H3h | nearest_neighbour | pooled sites | log-log | 5 | 1.90 +/- 0.10 |  | 0.999 | 0.05 | 2.00 |
| H3h | nn_plus_2opt | pooled sites | log-log | 5 | 2.12 +/- 0.14 |  | 0.999 | 0.07 | 2.14 |
| H4 | vc_brute | master cases | semi-log | 5 | 0.87 +/- 0.29 | 1.83 (1.49 to 2.24) | 0.968 | 0.91 | 0.96 |
| H4 | vc_fpt | master cases | semi-log | 6 | 0.02 +/- 0.00 | 1.01 (1.01 to 1.01) | 0.991 | 0.10 | 0.00 |
| H4 | vc_fpt_exact_min | master cases | semi-log | 6 | 0.02 +/- 0.03 | 1.02 (0.99 to 1.04) | 0.475 | 0.13 | 0.02 |
| I1 | closest_brute | pooled sites | log-log | 6 | 2.00 +/- 0.01 |  | 1.000 | 0.01 | 2.00 |
| I1 | closest_dc | pooled sites | log-log | 6 | 1.07 +/- 0.12 |  | 0.993 | 0.09 | 0.99 |
| I2 | karatsuba | pooled serials | log-log | 6 | 1.58 +/- 0.03 |  | 1.000 | 0.02 | 1.59 |
| I2 | schoolbook | pooled serials | log-log | 6 | 2.06 +/- 0.05 |  | 1.000 | 0.03 | 2.00 |
| S1 | merge_sort | case 2-46 by value | log-log | 5 | 1.12 +/- 0.25 |  | 0.985 | 0.11 | 1.17 |
| S1 | quicksort_first_pivot | case 2-46 by value | log-log | 5 | 1.83 +/- 0.34 |  | 0.990 | 0.16 | 2.00 |

## DNF and refused runs, with predicted time

| Exp | Algorithm | Size | Predicted time (s) |
|---|---|---|---|
| A2 | brute_force | 40 | 4.84e+04 |
| H1 | sat_brute | 40 | 579 |
| H2 | subset_brute | 64 | 4.58e+11 |
| H2 | subset_brute | 128 | 7.69e+29 |
| H2 | subset_brute | 64 | 0.733 |
| H2 | subset_brute | 128 | 8.36e+04 |
| H4 | vc_brute | 40 | 8.14e+03 |
| H4 | vc_brute | 100 | 4e+19 |
| H4 | vc_brute | 300 | 8.04e+71 |
| H4 | vc_fpt_exact_min | 100 | 0.000202 |
| H4 | vc_fpt_exact_min | 300 | 0.00518 |
