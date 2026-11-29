"""Command-line entry point for the LIFELINE engine.

  python run.py check-data              verify the master dataset checksums
  python run.py case 45-07              run every module on one case
  python run.py campaign 45-47 1-43     seven-day campaign on chosen cases
  python run.py campaign --default      the six campaign cases of the report
  python run.py all                     data check + default campaign + case reports
  python run.py experiments [--quick]   timing experiments (writes results/)
  python run.py ui [--port 8000]        web interface (open http://127.0.0.1:8000)

The master CSVs are read from ./Data_Phase2 unless LIFELINE_DATA points elsewhere.
"""
import argparse
import csv
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "src"))

from lifeline.loader import MasterData, verify_checksums, DataError, MASTER_VERSION  # noqa: E402
from lifeline.campaign import run_campaign, render, summary_rows, to_json  # noqa: E402
from lifeline.case_report import case_report  # noqa: E402
from lifeline.validation import ValidationError  # noqa: E402

GROUP_SEED = 45


def default_cases(md):
    """One sampled case per tier (Section 4.3 rule, seed 45) plus our two
    hostile cases: 45-47 (best-looking crate) and 45-48 (shortest looks cheapest)."""
    out = [md.sample(t, 1, GROUP_SEED)[0] for t in ("S", "M", "L", "X")]
    for c in ("45-47", "45-48"):
        if c not in out:
            out.append(c)
    return out


def cmd_check(args):
    res = verify_checksums()
    for name, ok in res:
        print(f"{name:22s} {'OK' if ok else 'CHECKSUM MISMATCH'}")
    bad = [n for n, ok in res if not ok]
    print(f"{MASTER_VERSION}: {len(res) - len(bad)}/{len(res)} files match CHECKSUMS.txt")
    return 1 if bad else 0


def cmd_case(args):
    md = MasterData()
    for cid in args.case_ids:
        try:
            print(case_report(md.load(cid)))
        except DataError as e:
            print(f"{cid}: {e}")
        print()
    return 0


def cmd_campaign(args):
    md = MasterData()
    ids = default_cases(md) if args.default or not args.case_ids else args.case_ids
    os.makedirs(args.out, exist_ok=True)
    rows = []
    for cid in ids:
        try:
            case = md.load(cid)
            res = run_campaign(case)
        except (DataError, ValidationError) as e:
            print(f"{cid}: not played: {e}")
            continue
        text = render(res)
        print(text)
        with open(os.path.join(args.out, f"campaign_{cid}.txt"), "w") as fh:
            fh.write(text + "\n")
        with open(os.path.join(args.out, f"campaign_{cid}.json"), "w") as fh:
            fh.write(to_json(res))
        rows.extend(summary_rows(res))
    if rows:
        path = os.path.join(args.out, "campaign_summary.csv")
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"summary written to {path}")
    return 0


def cmd_all(args):
    if cmd_check(args):
        print("dataset does not match its checksums; stopping")
        return 1
    md = MasterData()
    args.case_ids = default_cases(md)
    args.default = True
    cmd_campaign(args)
    out = os.path.join(args.out, "case_reports.txt")
    with open(out, "w") as fh:
        for cid in args.case_ids:
            fh.write(case_report(md.load(cid)) + "\n\n")
    print(f"case reports written to {out}")
    return 0


def cmd_experiments(args):
    sys.path.insert(0, os.path.join(ROOT, "experiments"))
    import run_experiments
    return run_experiments.main(["--quick"] if args.quick else [])


def cmd_ui(args):
    sys.path.insert(0, os.path.join(ROOT, "ui"))
    import server
    return server.main(["--port", str(args.port), "--host", args.host])


def main(argv=None):
    ap = argparse.ArgumentParser(description="LIFELINE relief-command engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-data").set_defaults(fn=cmd_check)
    p = sub.add_parser("case")
    p.add_argument("case_ids", nargs="+")
    p.set_defaults(fn=cmd_case)
    p = sub.add_parser("campaign")
    p.add_argument("case_ids", nargs="*")
    p.add_argument("--default", action="store_true")
    p.add_argument("--out", default=os.path.join(ROOT, "results", "campaign"))
    p.set_defaults(fn=cmd_campaign)
    p = sub.add_parser("all")
    p.add_argument("--out", default=os.path.join(ROOT, "results", "campaign"))
    p.set_defaults(fn=cmd_all)
    p = sub.add_parser("experiments")
    p.add_argument("--quick", action="store_true")
    p.set_defaults(fn=cmd_experiments)
    p = sub.add_parser("ui")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1")
    p.set_defaults(fn=cmd_ui)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except DataError as e:
        print(f"data error: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
