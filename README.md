# LIFELINE: Iteration 1

Contents

- cases.xlsx: the 50 cases, written by the generator
- generator/: generate.py writes cases.xlsx from the group seed (see generator/README.md)
- validator/: validate.py, plus tests/ with valid and broken copies
- validation_report.txt: validator output (all 50 PASS, every broken copy rejected)
- approach.md / approach.pdf: approach note (4 parts)
- proposal.pdf: algorithm selection report and work division (source in docs/proposal.html)
- members.txt, repository.txt

Reproduce everything:

## Create virtual environment
python3 -m venv venv

## Activate virtual environment
source venv/bin/activate

## Install dependencies
pip install -r requirements.txt

## Generate cases
python3 generator/generate.py --seed 1 --out cases.xlsx

## Generate tests
python3 validator/tests/make_tests.py cases.xlsx validator/tests

## Run validation
python3 validator/validate.py cases.xlsx --tests validator/tests > validation_report.txt

