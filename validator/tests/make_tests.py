# makes the test copies for the validator
# takes a few valid cases out of cases.xlsx and then breaks each one in different ways
#
#   python3 validator/tests/make_tests.py cases.xlsx validator/tests

import sys
import os
import copy
from openpyxl import load_workbook, Workbook


def read_case(path, case_no):
    wb = load_workbook(path, read_only=True)
    out = {}
    cid = None
    for name in wb.sheetnames:
        rows = list(wb[name].iter_rows(values_only=True))
        if name == "cases":
            for r in rows[1:]:
                if r[2] == case_no:
                    cid = r[0]
        out[name] = [list(rows[0])] + [list(r) for r in rows[1:] if r[0] == cid]
    wb.close()
    return out


def write(data, path):
    wb = Workbook(write_only=True)
    for name, rows in data.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
    wb.save(path)


def col(data, sheet, name):
    return data[sheet][0].index(name)


# ---------- ways to break case A (a tier S case)

def a1_heavy_crate(d):
    d["crates"][1][col(d, "crates", "weight")] = 25
    return "crate weight 25 kg (max is 20)"


def a2_bad_road_end(d):
    d["roads"][1][col(d, "roads", "v")] = 99
    return "road goes to location 99 that does not exist"


def a3_wrong_pattern_count(d):
    d["radio_patterns"][1][col(d, "radio_patterns", "count")] += 1
    return "pattern count is one too high"


def a4_wrong_tour_length(d):
    d["cases"][1][col(d, "cases", "tour_length")] += 7
    return "tour_length does not match the planted tour"


def a5_wrong_claim(d):
    d["claims"][1][col(d, "claims", "cargo_opt")] += 5
    return "cargo_opt claim is bigger than the real optimum"


def a6_story_broken(d):
    c = col(d, "crates", "cat")
    for r in d["crates"][1:]:
        r[c] = 0
    return "all crates are food, so the earthquake medicine/tool rule fails"


def a7_bad_edit_bound(d):
    d["cases"][1][col(d, "cases", "edit_bound")] = 0
    return "edit_bound 0 is below the true edit distance"


# ---------- ways to break case B (a tier M case)

def b1_wave_overlap(d):
    w = d["waves"]
    first = w[1]
    other = [r for r in w[1:] if r[1] != first[1]][0]
    other[2] = first[2]
    return "the same road is closed in two different waves"


def b2_cover_missing(d):
    d["sensor_cover"].pop()
    return "planted sensor cover lost a node"


def b3_safety_flip(d):
    for r in d["safety_planted"][1:]:
        r[2] = 1 - r[2]
    return "planted switches flipped, rules are no longer satisfied"


def b4_rations_sum(d):
    d["cases"][1][col(d, "cases", "rations_target")] += 1
    return "rations_target no longer equals the planted sum"


def b5_tick_goes_down(d):
    rows = d["incidents"]
    rows[5][2] = rows[-1][2] + 5
    return "a tick goes backwards"


def b6_header(d):
    d["roads"][0][col(d, "roads", "minutes")] = "mins"
    return "roads header renamed"


def b7_too_many_alarms(d):
    # squeeze all ticks into half the time, so alarms per tick goes above 1.8
    for r in d["incidents"][1:]:
        r[2] = r[2] // 2
    return "ticks halved, alarms per tick is now above 1.8"


# ---------- trap case

def c1_greedy_ok(d):
    # make the cheap tiny crate heavy, now greedy is fine
    c = col(d, "crates", "weight")
    v = col(d, "crates", "value")
    for r in d["crates"][1:]:
        if r[c] == 1:
            r[c] = 20
            r[v] = 10
    return "tiny decoy crate removed, greedy is no longer bad"


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "cases.xlsx"
    out = sys.argv[2] if len(sys.argv) > 2 else "validator/tests"
    plans = [
        (1, "A", [a1_heavy_crate, a2_bad_road_end, a3_wrong_pattern_count, a4_wrong_tour_length,
                  a5_wrong_claim, a6_story_broken, a7_bad_edit_bound]),
        (22, "B", [b1_wave_overlap, b2_cover_missing, b3_safety_flip, b4_rations_sum,
                   b5_tick_goes_down, b6_header, b7_too_many_alarms]),
        (47, "C", [c1_greedy_ok]),
    ]
    notes = []
    for case_no, tag, breaks in plans:
        base = read_case(src, case_no)
        write(base, os.path.join(out, "valid_case_%s.xlsx" % tag))
        notes.append("valid_case_%s.xlsx: case %02d unchanged" % (tag, case_no))
        for i, f in enumerate(breaks):
            d = copy.deepcopy(base)
            what = f(d)
            name = "broken_%s%d.xlsx" % (tag, i + 1)
            write(d, os.path.join(out, name))
            notes.append("%s: %s" % (name, what))
    with open(os.path.join(out, "README.txt"), "w") as fh:
        fh.write("test copies made by make_tests.py\n\n")
        fh.write("\n".join(notes) + "\n")
    print("\n".join(notes))


if __name__ == "__main__":
    main()
