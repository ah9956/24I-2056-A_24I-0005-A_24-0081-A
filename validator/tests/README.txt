test copies made by make_tests.py

valid_case_A.xlsx: case 01 unchanged
broken_A1.xlsx: crate weight 25 kg (max is 20)
broken_A2.xlsx: road goes to location 99 that does not exist
broken_A3.xlsx: pattern count is one too high
broken_A4.xlsx: tour_length does not match the planted tour
broken_A5.xlsx: cargo_opt claim is bigger than the real optimum
broken_A6.xlsx: all crates are food, so the earthquake medicine/tool rule fails
broken_A7.xlsx: edit_bound 0 is below the true edit distance
valid_case_B.xlsx: case 22 unchanged
broken_B1.xlsx: the same road is closed in two different waves
broken_B2.xlsx: planted sensor cover lost a node
broken_B3.xlsx: planted switches flipped, rules are no longer satisfied
broken_B4.xlsx: rations_target no longer equals the planted sum
broken_B5.xlsx: a tick goes backwards
broken_B6.xlsx: roads header renamed
broken_B7.xlsx: ticks halved, alarms per tick is now above 1.8
valid_case_C.xlsx: case 47 unchanged
broken_C1.xlsx: tiny decoy crate removed, greedy is no longer bad
