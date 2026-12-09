"""Lab 2: run a text-to-SQL baseline against the raw warehouse and classify its failures.

Run:  python lab2_baseline.py
The file baseline_questions.json holds ten questions. For each one it has SQL of the kind a
language model writes from table and column names alone, and the SQL that gives the governed
answer. The model SQL was written for this lab to reproduce common errors, so no model is called
and no API key is needed. This script runs both queries and compares the results.
It writes failures.csv. Fill in the last two columns, then run check_classification.py.
The queries run in the course warehouse (PostgreSQL).
"""
import csv
import json
from datetime import datetime
from pathlib import Path

from warehouse import WarehouseError, scalar

HERE = Path(__file__).parent
KINDS = ["terminological", "structural", "contextual", "temporal", "granularity", "identity"]


def run(sql):
    v = scalar(sql)
    return float(v) if isinstance(v, (int, float)) and "ROUND" in sql.upper() else v


def main():
    questions = json.loads((HERE / "baseline_questions.json").read_text(encoding="utf-8"))
    failures, passed = [], 0
    for q in questions:
        try:
            got, want = run(q["model_sql"]), run(q["expected_sql"])
        except WarehouseError as e:
            raise SystemExit(f"{q['id']}: {e}")
        ok = got == want
        passed += ok
        print(f"{q['id']}  {'PASS' if ok else 'FAIL'}  model: {got!s:>10}  expected: {want!s:>10}  {q['question'][:58]}")
        if not ok:
            failures.append([q["id"], q["question"], q["model_sql"], got, want, "", ""])
    print(f"\npassed {passed} of {len(questions)}")
    out = HERE / "failures.csv"
    if out.exists() and not _same_questions(out, failures):
        old = out.with_name(f"failures_old_{datetime.now():%Y%m%d_%H%M%S}.csv")
        out.rename(old)
        print(f"The failures.csv that was here is for other questions, so it was renamed {old.name}.")
    if out.exists():
        print(f"{out.name} already exists and was left unchanged, so your answers are safe.")
    else:
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "question", "model_sql", "model_result", "expected_result", "kind", "owner"])
            w.writerows(failures)
        print(f"Wrote {out.name}. Fill in kind (one of: {', '.join(KINDS)}) for each row. The owner column is optional in class.")


def _same_questions(path, failures):
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        return [(r["id"], r["question"]) for r in rows] == [(x[0], x[1]) for x in failures]
    except (OSError, KeyError, csv.Error):
        return False


if __name__ == "__main__":
    main()
