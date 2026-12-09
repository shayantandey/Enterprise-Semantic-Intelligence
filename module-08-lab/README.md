# Module 8 lab: the capstone

The enterprise semantic assistant of Modules 1 to 7, with a domain you add, scored once on a sealed test set and presented to a review panel. Veltra Retail is fictional. Every instruction is on the module page, section 8.10. This file is the short version.

The lab reads the course warehouse (data version 1.1.0 or later) and keeps its own views, tables and database roles in the schema `m08`.

## Start

1. The course warehouse must be running: in the repository's `warehouse` folder, `docker compose up -d --build`, then `python check_warehouse.py`. Then, in this folder, `docker compose up -d` (GraphDB on port 7208, Open Policy Agent on 8188)
2. Create and activate a Python environment, then `pip install -r requirements.txt`
3. `python setup_lab.py` until every line says `ok`. It switches on GraphDB's own security. The Workbench at http://localhost:7208 asks for a login: user `lab_service`, password `lab`.

## The six labs

| Lab | Command | You write | Check |
|---|---|---|---|
| 1 End-to-end design | `python cap1_readiness.py` | `readiness` | `python check.py 1` |
| 2 Add your domain | `python cap2_domain.py <returns, rebates or loyalty>` | the files of one pack in `packs/<name>`: definition, metric SQL, entitlements, a SPARQL query, three questions, two authorization tests | `python check.py 2` |
| 3 Robustness | `python cap3_robust.py` | `clarify`, `approval_correction` | `python check.py 3` |
| 4 Held-out test set | `python unseal.py <key>`, then `python cap4_heldout.py` | `improvement`, `cost_per_successful_answer` | `python check.py 4` |
| 5 Grounding review | `python cap5_review.py`, with another pair | `tally`, and the other pair's verdicts on your claims | `python check.py 5` |
| 6 Summary and presentation | `python cap6_summary.py` | three documents in `capstone/` | `python check.py 6` |

The key for `unseal.py` comes from the facilitator at the start of the capstone. Open the set when your build is finished and not before. It is scored once: a second run is recorded as run number 2.

## What is in the folder

- `cap1_readiness.py` to `cap6_summary.py`, `check.py`: the capstone labs
- `packs/`: three domain packs to choose from, each with a brief
- `robustness.py`, `baseline.py`, `heldout.py`, `unseal.py`: provided for this module
- `eval/test_set.sealed`: the held-out test set, encrypted. `eval/validation_set.jsonl`, `eval/change_set.jsonl`, `eval/robustness_dev.jsonl`: the open sets
- `adr/`: the five architecture decision records, in the course's worked versions. Replace them with your own.
- `capstone/`: the three documents you write, and the compiled ADR table
- Everything else is the Module 7 lab in worked form, with the definition of an active customer at version 2: the assistant, the policy, the pipeline (`python lab04_pipeline.py`), the 40 authorization tests (`python lab02_authz_tests.py`), the monitor (`python monitor.py`). You do not edit these files.
- `solutions/`: a worked version of every file you write, including the three packs and the three documents

## What the robustness rules do

`robustness.py` asks back when a question uses a word the glossary marks as ambiguous or a description that fits several plants. It corrects a premise that contradicts the glossary's definition of an active customer, the list of sales regions, a supplier's quality approval, a supplier's audit findings, or which plants a supplier supplies. What rules of this kind missed in the worked run is on the module page, section 8.5, in a part to open after lab 4. The worked documents in `solutions/capstone` describe the same misses: leave that folder closed until you have scored.

## Reset

`python reset.py` and type `yes`. It saves your changed files to `my_work_<date>_<time>`, restores every lab file, removes the unsealed test set, the installed pack's files and the results, removes the two containers with their data, and drops the schema `m08` and the database roles `m08_*` from the course warehouse. The test set is sealed again. Then `docker compose up -d` and `python setup_lab.py`.
