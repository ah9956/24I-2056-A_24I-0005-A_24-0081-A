# validator

Checks cases.xlsx against Section 4 (V1 to V8). It recomputes everything and does not trust
the stored fields (pattern counts, edit_bound, tour_length, claims, planted objects).

    python3 validator/validate.py cases.xlsx --tests validator/tests > validation_report.txt

Prints PASS or the broken rules for every case, then runs every file in validator/tests.
Files named valid_* should pass and broken_* should be rejected.

Rebuild the test copies (after regenerating cases.xlsx):

    python3 validator/tests/make_tests.py cases.xlsx validator/tests

What each broken copy breaks is listed in validator/tests/README.txt.

Library use: openpyxl reads the file, heapq/bisect/collections are used as helpers in checks.
Checks use simple methods (knapsack DP, Held-Karp, naive search, edit distance DP) written here.
