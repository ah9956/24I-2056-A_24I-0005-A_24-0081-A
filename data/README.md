# Data

Iteration 2 uses only the master dataset, release master_release_v1 (2026-11-12):
75 groups, 3,622 cases (tier S 1,429, M 1,461, L 440, X 292).

The CSVs (342 MB in total) are not in the repository. They are the course staff's release,
not our work, and every clone would download them. Download them from

Master Dataset: https://www.kaggle.com/datasets/memoshine/lifeline-master-dataset

put the files in `Data_Phase2/` at the repository root (or point `LIFELINE_DATA` at the folder)
and check them with

    python run.py check-data

which compares every file with `CHECKSUMS_master_release_v1.txt` (a copy of the release's
CHECKSUMS.txt). Our copy matched all 20 checksums.

On first use the loader writes a byte-offset index to `data/cache/` so a case can be read
without loading whole tables. Delete that folder to rebuild it.

Iteration 1 files (our generator, validator, cases.xlsx, approach note and proposal) are kept
at the repository root as they were submitted. The submission ZIP copies them into
`data/iteration1/`.

Our own 50 cases are in the release as 45-00 to 45-49 (group 45, seed 45).
