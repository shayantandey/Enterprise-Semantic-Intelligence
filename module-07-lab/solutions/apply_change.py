"""Apply change request CR-2026-014 to every dependent asset, for a pair that is short of time or a facilitator who wants
to show the green pipeline.   python solutions/apply_change.py

It makes the six edits of lab 3 and runs the three commands that follow them. Do the edits by hand first if you can:
finding them is the exercise."""
import json, re, shutil, subprocess, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

def main():
    g = json.loads((LAB / "glossary.json").read_text(encoding="utf-8")); t = g["terms"]["GT-ACTIVECUST"]
    t.update(version=2, window_quarters=2, approved_on="2026-10-28", definition="A customer that has been invoiced at least once in the last two complete quarters.")
    (LAB / "glossary.json").write_text(json.dumps(g, indent=2) + "\n", encoding="utf-8"); print("1. glossary.json: GT-ACTIVECUST is version 2, window 2 quarters")
    p = LAB / "dbt" / "dbt_project.yml"; s = p.read_text(encoding="utf-8")
    s = re.sub(r"active_window_quarters: \d+", "active_window_quarters: 2", s); s = re.sub(r"active_definition_version: \d+", "active_definition_version: 2", s)
    p.write_text(s, encoding="utf-8"); print("2. dbt/dbt_project.yml: both variables are 2")
    p = LAB / "semantic_model.json"; s = p.read_text(encoding="utf-8")
    s = s.replace('"glossary_term": "GT-ACTIVECUST", "version": 1', '"glossary_term": "GT-ACTIVECUST", "version": 2').replace("in the last four complete quarters.", "in the last two complete quarters.")
    p.write_text(s, encoding="utf-8"); print("3. semantic_model.json: both customer metrics are version 2")
    shutil.copy2(LAB / "change" / "STD-CUST-STATUS.md", LAB / "docs" / "STD-CUST-STATUS.md"); print("4. docs/STD-CUST-STATUS.md: replaced by version 2")
    p = LAB / "eval" / "change_set.jsonl"; s = p.read_text(encoding="utf-8")
    for old, new in (("55 customers", "45 customers"), ("28 customers", "23 customers"), ("91.7 percent", "75.0 percent"), ("four complete quarters", "two complete quarters"), ("5 dormant customers", "15 dormant customers")):
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8"); print("5. eval/change_set.jsonl: the five expected values are those of the change request")
    for cmd in (["run_dbt.py", "build"], ["export_customers.py"], ["refresh_index.py"]):
        r = subprocess.run([sys.executable, str(LAB / cmd[0]), *cmd[1:]], capture_output=True, text=True, cwd=LAB)
        print(f"6. python {' '.join(cmd)}: {'done' if r.returncode == 0 else 'FAILED'}" + ("" if r.returncode == 0 else "\n" + (r.stdout + r.stderr)[-600:]))
    print("\nNow: python lab03_impact.py --status   and   python lab04_pipeline.py")

if __name__ == "__main__":
    main()
