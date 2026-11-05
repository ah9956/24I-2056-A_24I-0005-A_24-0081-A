# generator

Writes cases.xlsx (50 cases, 20 sheets) from our group seed.

One command, run from the project folder:

    python3 generator/generate.py --seed 45 --out cases.xlsx

Same seed gives the same data every time. Takes about 10 seconds.

Needs: Python 3.8+ and openpyxl (`pip install openpyxl`).

Library use: openpyxl only writes the excel file. `random` gives the random numbers,
`heapq` is used inside the generator to check route traps. Nothing in here is an
Iteration 2 algorithm being evaluated.
