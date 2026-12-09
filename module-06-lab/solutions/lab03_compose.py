"""Lab 3. Compose one answer from all three sources.

Run:  python lab03_compose.py
Question: which suppliers meet a ground for review and account for more than 10 percent of procurement spend?
The policy's grounds come from the documents, audit findings, regulators' alerts and quality approvals from the graph, and
spend shares from the metrics layer. You write the two functions that join them."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent; LAB = LAB.parent if LAB.name == "solutions" else LAB
sys.path.insert(0, str(LAB))
import re
from datetime import date

def policy_terms(passage):
    """Provided. Read the three grounds for review out of the retrieved policy passage. Returns None if any is missing,
    in which case the assistant abstains: it must not fall back on grounds it was not shown."""
    a = re.search(r"MAJOR audit finding was recorded at one of its sites in the last (\d+) months", passage)
    r = re.search(r"issued an alert naming the supplier in the last (\d+) days", passage)
    q = re.search(r"quality approval is ([A-Z]+) or ([A-Z]+)", passage)
    if not (a and r and q): return None
    return {"audit_months": int(a.group(1)), "alert_days": int(r.group(1)), "approval_states": [q.group(1), q.group(2)]}

def supplier_key(text):
    """Provided. 'G-SUP-0006 Deccan Spice Mills' or 'https://example.org/id/G-SUP-0006' -> 'G-SUP-0006'."""
    return re.search(r"G-SUP-\d{4}", text).group(0)

def months_before(day, months):
    """Provided. The same day of the month, `months` months earlier: months_before(date(2026, 11, 1), 12) is 2025-11-01."""
    y, m = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(y, m + 1, min(day.day, 28))

def review_grounds(terms, finding_rows, alert_rows, approval_rows, today):
    """Return {supplier key: [reason, ...]} for every supplier that meets at least one ground for review.

    terms          the dict from policy_terms(): {"audit_months": 12, "alert_days": 90, "approval_states": ["INACTIVE", "SUSPENDED"]}
    finding_rows   graph rows: {"supplier": "<iri>", "finding": "<iri>", "grade": "MAJOR", "findingDate": "2026-09-02", ...}
                   a finding counts when its grade is MAJOR and its date is on or after months_before(today, terms["audit_months"])
    alert_rows     graph rows: {"supplier": "<iri>", "alert": "<iri>", "issuedOn": "2026-10-20", ...}
                   an alert counts when it was issued no more than terms["alert_days"] days before today
    approval_rows  graph rows: {"supplier": "<iri>", "status": "APPROVED" or "INACTIVE" or "SUSPENDED", ...}
    today          a datetime.date
    A reason is a dict: {"kind": "audit", "id": "AF-02"}, {"kind": "regulator", "id": "RN-2026-014"} or {"kind": "approval", "status": "INACTIVE"}.
    The id is the last part of the finding's or the alert's IRI. Use supplier_key() for the supplier, and date.fromisoformat(row["findingDate"][:10]) for a date."""
    # Answer. Hint given: build the result in three passes, one per ground, with out.setdefault(key, []).append(reason)
    out = {}
    since = months_before(today, terms["audit_months"])
    for r in finding_rows:
        if r["grade"] == "MAJOR" and date.fromisoformat(r["findingDate"][:10]) >= since:
            out.setdefault(supplier_key(r["supplier"]), []).append({"kind": "audit", "id": r["finding"].rsplit("/", 1)[-1]})
    for r in alert_rows:
        if (today - date.fromisoformat(r["issuedOn"][:10])).days <= terms["alert_days"]:
            out.setdefault(supplier_key(r["supplier"]), []).append({"kind": "regulator", "id": r["alert"].rsplit("/", 1)[-1]})
    for r in approval_rows:
        if r["status"] in terms["approval_states"]:
            out.setdefault(supplier_key(r["supplier"]), []).append({"kind": "approval", "status": r["status"]})
    return out

def above_threshold(share_rows, threshold):
    """Return {supplier key: share} for the suppliers whose share of procurement spend is MORE than threshold percent.
    share_rows are metric rows: {"supplier": "G-SUP-0006 Deccan Spice Mills", "value": 19.0}."""
    # Answer. Hint given: a dict comprehension over share_rows with supplier_key()
    return {supplier_key(r["supplier"]): r["value"] for r in share_rows if r["value"] > threshold}

QUESTION = "Which suppliers meet a ground for review and account for more than 10 percent of procurement spend?"

def main():
    import assistant
    state = assistant.ask(QUESTION, "asha")
    print("The plan:\n")
    for s in state["plan"].steps:
        what = s.metric.metric if s.metric else s.graph.template if s.graph else "search"
        print(f"  {s.id}  {s.source:<9}  {what:<24}  {s.purpose}")
    print(f"\n  evidence items gathered: {len(state['evidence'])}\n")
    assistant.show(state)
    print("Next: python check.py 3")

if __name__ == "__main__":
    main()
