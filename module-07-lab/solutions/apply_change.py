"""Apply change request CR-2026-014 to every dependent asset, for a pair that is short of time or a facilitator who wants
to show the green pipeline.   python solutions/apply_change.py

It makes the six edits of lab 3 and runs the three commands that follow them. Do the edits by hand first if you can:
finding them is the exercise."""
import json, re, shutil, subprocess, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

def main():
    g = json.loads((LAB / "glossary.json").read_text(encoding="utf-8")); t = g["terms"]["GT-0130"]
    t.update(version=2, window_months=6, approved_on="2026-10-28", definition="An ERP billing account with at least one paid order in the last 6 months.")
    (LAB / "glossary.json").write_text(json.dumps(g, indent=2) + "\n", encoding="utf-8"); print("1. glossary.json: GT-0130 is version 2, window 6 months")
    p = LAB / "dbt" / "dbt_project.yml"; s = p.read_text(encoding="utf-8")
    s = re.sub(r"active_window_months: \d+", "active_window_months: 6", s); s = re.sub(r"active_definition_version: \d+", "active_definition_version: 2", s)
    p.write_text(s, encoding="utf-8"); print("2. dbt/dbt_project.yml: window 6 months, version 2")
    p = LAB / "semantic_model.json"; m = json.loads(p.read_text(encoding="utf-8")); s = p.read_text(encoding="utf-8")
    for name in ("active_customers", "active_customer_share"):          # the version line inside each of the two customer metrics
        start = s.index(f'"{name}": {{'); end = s.index("}", start)
        s = s[:start] + s[start:end].replace('"version": 1', '"version": 2').replace("in the last 12 months.", "in the last 6 months.") + s[end:]
    p.write_text(s, encoding="utf-8"); print("3. semantic_model.json: both customer metrics are version 2")
    shutil.copy2(LAB / "change" / "STD-CUST-STATUS.md", LAB / "docs" / "STD-CUST-STATUS.md"); print("4. docs/STD-CUST-STATUS.md: replaced by version 2")
    p = LAB / "eval" / "change_set.jsonl"; s = p.read_text(encoding="utf-8")
    for old, new in (("2,478 customers", "2,413 customers"), ("639 customers", "623 customers"), ("80.9 percent", "78.8 percent"), ("paid order in the last 12 months", "paid order in the last 6 months"), ("153 customer accounts in the North region are dormant", "169 customer accounts in the North region are dormant")):
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8"); print("5. eval/change_set.jsonl: the five expected values are those of the change request")
    for cmd in (["run_dbt.py", "build"], ["export_customers.py"], ["refresh_index.py"]):
        r = subprocess.run([sys.executable, str(LAB / cmd[0]), *cmd[1:]], capture_output=True, text=True, cwd=LAB)
        print(f"6. python {' '.join(cmd)}: {'done' if r.returncode == 0 else 'FAILED'}" + ("" if r.returncode == 0 else "\n" + (r.stdout + r.stderr)[-600:]))
    print("\nNow: python lab03_impact.py --status   and   python lab04_pipeline.py")

if __name__ == "__main__":
    main()
