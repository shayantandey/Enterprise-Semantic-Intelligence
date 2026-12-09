"""Checks for the lab exercises.  Run:  python check.py N     where N is 1 to 6

Each check tests the functions you wrote on small cases with known answers, then asks the assistant a question."""
import re, sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
results = []

def check(name, good, hint=""):
    results.append(bool(good))
    print(("  pass  " if good else "  FAIL  ") + name + ("" if good or not hint else f"\n        hint: {hint}"))

def attempt(fn, *args):
    try:
        return fn(*args), None
    except NotImplementedError:
        return None, "the TODO is not written yet"
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

MODEL = {"dimensions": {"region": {"values": ["North", "South"]}, "quarter": {"values": ["FY26-27 Q2"]}, "supplier": {"values": "golden_supplier"}},
         "metrics": {"net_revenue": {"dimensions": ["region", "quarter"]}, "spend_share": {"dimensions": ["supplier", "quarter"], "requires_group_by": ["supplier"]}}}
def req(metric, group_by=(), **filters): return NS(metric=metric, group_by=list(group_by), filters={k: list(v) for k, v in filters.items()})

def check1():
    import lab01_metric_tool as L
    for r, n, why in ((req("net_revenue", region=["South"], quarter=["FY26-27 Q2"]), 0, "a valid request has no problems"),
                      (req("ebitda"), 1, "an unknown metric is one problem"),
                      (req("net_revenue", ["supplier"]), 1, "a dimension the metric does not support"),
                      (req("net_revenue", region=["South India", "South"]), 1, "a filter value the dimension does not have"),
                      (req("spend_share", supplier=["anything"]), 1, "a missing required group_by; any supplier value is accepted"),
                      (req("net_revenue", ["supplier"], region=["South India"], product=["x"]), 3, "every problem is reported, not only the first")):
        got, err = attempt(L.validate_request, r, MODEL)
        check(f"validate_request: {why}", isinstance(got, list) and len(got) == n, err or f"expected {n} problem(s), got {got}")
    import metrics
    got, err = attempt(lambda: metrics.query_metric(metrics.MetricRequest(metric="net_revenue", filters={"region": ["South"], "quarter": ["FY26-27 Q2"]})).rows[0]["value"])
    check("the metrics tool returns net revenue for the South region in FY26-27 Q2: INR 5,242,240", got == 5242240.0, err or f"got {got}")

TERMS = {"metrics": ["revenue", "spend"], "graph": ["supply", "which suppliers"], "documents": ["policy", "notice"]}
def check2():
    import lab02_router as L
    for q, want in (("What was net revenue in the South region?", ["metrics"]), ("Which suppliers supply the Nashik plant?", ["graph"]), ("What is the review POLICY?", ["documents"]),
                    ("What notice applies, and what was spend?", ["metrics", "documents"]), ("Was the certificate suspended?", []), ("Hello", [])):
        got, err = attempt(L.select_sources, q, TERMS)
        check(f"select_sources: {q}", got == want, err or f"expected {want}, got {got}" + (" ('spend' must not match inside 'suspended')" if "suspended" in q else ""))
    for fn, state, want in ((L.route_after_plan, {"plan": NS(steps=[1])}, "authorize"), (L.route_after_plan, {"plan": NS(steps=[])}, "abstain"),
                            (L.route_after_authorize, {"allowed": [1]}, "execute"), (L.route_after_authorize, {"allowed": []}, "refuse"),
                            (L.route_after_execute, {"abstention": None}, "compose"), (L.route_after_execute, {"abstention": "no evidence"}, "abstain")):
        got, err = attempt(fn, state)
        check(f"{fn.__name__} returns '{want}'", got == want, err or f"got {got!r}")
    import assistant
    for q, want in (("What was net revenue in the South region last quarter?", ["metrics"]), ("Which suppliers supply the Nashik plant?", ["graph"]), ("What is the supplier review policy?", ["documents"])):
        state, err = attempt(assistant.ask, q, "asha")
        check(f"the assistant routes '{q}' to {want[0]} and answers", state is not None and state["plan"].sources == want and state["answer"].status == "answered", err or (state and f"sources {state['plan'].sources}, status {state['answer'].status}"))

def check3():
    import lab03_compose as L
    terms = {"audit_months": 12, "alert_days": 90, "approval_states": ["INACTIVE", "SUSPENDED"]}
    I = "https://example.org/id/"
    finds = [{"supplier": I + "G-SUP-0001", "finding": I + "AF-11", "grade": "MAJOR", "findingDate": "2025-11-01"},
             {"supplier": I + "G-SUP-0002", "finding": I + "AF-12", "grade": "MAJOR", "findingDate": "2025-10-31"},
             {"supplier": I + "G-SUP-0003", "finding": I + "AF-13", "grade": "MINOR", "findingDate": "2026-10-01"}]
    alerts = [{"supplier": I + "G-SUP-0004", "alert": I + "RN-1", "issuedOn": "2026-08-03"}, {"supplier": I + "G-SUP-0005", "alert": I + "RN-2", "issuedOn": "2026-08-02"}]
    apps = [{"supplier": I + "G-SUP-0006", "status": "SUSPENDED"}, {"supplier": I + "G-SUP-0007", "status": "APPROVED"}, {"supplier": I + "G-SUP-0001", "status": "INACTIVE"}]
    got, err = attempt(L.review_grounds, terms, finds, alerts, apps, date(2026, 11, 1))
    check("review_grounds: a MAJOR finding on or after the same day 12 months earlier counts", got is not None and "G-SUP-0001" in got and "G-SUP-0002" not in got, err or f"got keys {sorted(got or {})}; 1 November 2025 counts, 31 October 2025 does not")
    check("review_grounds: a MINOR finding does not count", got is not None and "G-SUP-0003" not in got, err)
    check("review_grounds: an alert issued at most 90 days before today", got is not None and "G-SUP-0004" in got and "G-SUP-0005" not in got, err or "3 August to 1 November is 90 days, which counts; 2 August is 91 days")
    check("review_grounds: an approval that is SUSPENDED or INACTIVE", got is not None and "G-SUP-0006" in got and "G-SUP-0007" not in got, err)
    check("review_grounds: a supplier can have two reasons, and a reason carries the finding's id", got is not None and sorted(r["kind"] for r in got.get("G-SUP-0001", [])) == ["approval", "audit"]
          and {"kind": "audit", "id": "AF-11"} in got.get("G-SUP-0001", []), err or f"reasons for G-SUP-0001: {got and got.get('G-SUP-0001')}")
    got, err = attempt(L.above_threshold, [{"supplier": "G-SUP-0001 A", "value": 10.0}, {"supplier": "G-SUP-0002 B", "value": 10.1}], 10)
    check("above_threshold: more than the threshold, not equal to it", got == {"G-SUP-0002": 10.1}, err or f"got {got}")
    import assistant
    state, err = attempt(assistant.ask, L.QUESTION, "asha")
    text = "" if state is None else " ".join(c.text for c in state["answer"].claims)
    check("the composed answer names Deccan Spice Mills above the threshold and Malabar Agro Foods below it", "procurement spend: Deccan Spice Mills." in text and "below the spend threshold: Malabar Agro Foods." in text,
          err or "run python lab03_compose.py and read the labelled conclusion")
    check("the composed answer used all three sources", state is not None and {e.source for e in state["evidence"]} == {"documents", "metrics", "graph"}, err)

def check4():
    import lab04_authorize as L
    from metrics import MetricRequest
    from model import DocRequest, GraphRequest, Step
    fin = {"metrics": ["finance"], "graph": ["network"], "documents": ["all_staff"]}
    for step, want, why in ((Step(id="s", source="metrics", purpose="p", metric=MetricRequest(metric="net_revenue")), (True, "finance"), "a finance metric for a finance role"),
                            (Step(id="s", source="metrics", purpose="p", metric=MetricRequest(metric="procurement_spend")), (False, "procurement"), "a procurement metric for a finance role"),
                            (Step(id="s", source="graph", purpose="p", graph=GraphRequest(template="suppliers_of_plant", params={"plant": "PL-NSK"})), (True, "network"), "the supply network"),
                            (Step(id="s", source="graph", purpose="p", graph=GraphRequest(template="audit_findings")), (False, "quality"), "audit findings"),
                            (Step(id="s", source="documents", purpose="p", doc=DocRequest(query="q", audience="procurement_legal")), (False, "procurement_legal"), "the contract collection"),
                            (Step(id="s", source="metrics", purpose="p", metric=MetricRequest(metric="ebitda")), (False, "unknown"), "a metric that does not exist is denied, with resource 'unknown'"),
                            (Step(id="s", source="graph", purpose="p", graph=GraphRequest(template="drop_everything")), (False, "unknown"), "a query that does not exist is denied")):
        got, err = attempt(L.decide, fin, step)
        check(f"decide: {why}", got is not None and tuple(got[:2]) == want and isinstance(got[2], str) and got[2], err or f"expected {want}, got {got and got[:2]}")
    got, err = attempt(L.decide, {}, Step(id="s", source="documents", purpose="p", doc=DocRequest(query="q")))
    check("decide: a role with no entitlements is denied everything", got is not None and got[0] is False, err or "use entitlements.get(source, [])")
    import assistant
    con = assistant.pg()
    state, err = attempt(assistant.ask, L.QUESTION, "farid")
    a = state and state["answer"]
    check("the finance analyst gets the metric: INR 5,242,240", a is not None and any("5,242,240" in c.text for c in a.claims), err)
    check("the finance analyst gets one refusal, for the contract documents", a is not None and [r.resource for r in a.refusals] == ["procurement_legal"], err or (a and f"refusals: {[r.resource for r in a.refusals]}"))
    check("no claim in that answer comes from a contract", a is not None and not any("120 days" in c.text for c in a.claims))
    rows = con.execute("SELECT decision, count(*) FROM m06.audit_log WHERE id > (SELECT coalesce(max(id), 0) - 2 FROM m06.audit_log) GROUP BY 1 ORDER BY 1").fetchall()
    check("the two decisions are in the audit log: one allow, one deny", rows == [("allow", 1), ("deny", 1)], f"last two log rows: {rows}")
    state, err = attempt(assistant.ask, "Which suppliers have audit findings?", "farid")
    check("the finance analyst asking for audit findings is refused", state is not None and state["answer"].status == "refused", err or (state and f"status {state['answer'].status}"))

def check5():
    import lab05_provenance as L
    for kind, want in (("metric", "calculated metric"), ("passage", "retrieved fact"), ("graph_stated", "retrieved fact"), ("graph_inferred", "inferred relationship")):
        got, err = attempt(L.label_for, NS(kind=kind))
        check(f"label_for: {kind} is a {want}", got == want, err or f"got {got!r}")
    got, err = attempt(L.label_for, NS(kind="guess"))
    check("label_for: an unknown kind raises ValueError", bool(err) and err.startswith("ValueError"), "do not default to a label: raise")
    src = "A MAJOR finding is closed\nwithin 15 days.  A MINOR finding is closed within 45 days."
    for quote, want, why in (("closed within 15 days", True, "a line break in the source does not fail a correct quote"), ("CLOSED WITHIN 15 DAYS", True, "case is ignored"),
                             ("closed within 25 days", False, "a changed number fails"), ("A MAJOR finding is closed within 45 days", False, "words from two sentences stitched together fail"), ("  ", False, "an empty quote is never verified")):
        got, err = attempt(L.verify_quote, quote, src)
        check(f"verify_quote: {why}", got is want, err or f"expected {want}, got {got!r}")
    step = NS(purpose="the policy", doc=NS(query="What is the notice period in the contract with Acme Foods?"))
    P = lambda cov, text="The agreement may be terminated with 90 days' notice.": NS(kind="passage", values={"coverage": cov, "text": text})
    for found, want, why in (([], "No evidence", "nothing found"), ([P(0.36)], "coverage 0.36", "coverage below 0.5"), ([P(0.8)], "Acme", "a name the passage does not mention"),
                             ([P(0.8, "Acme Foods may end it with 90 days' notice.")], None, "enough evidence returns None"), ([NS(kind="metric", values={"value": 1})], None, "a metric row is enough")):
        got, err = attempt(L.insufficient, step, found)
        check(f"insufficient: {why}", (got is None) if want is None else (isinstance(got, str) and want in got), err or f"got {got!r}")
    import assistant
    for q, user in (("What was EBITDA in the South region last quarter?", "asha"), ("What is the policy on remote working?", "asha"), ("What is the notice period in the contract with Acme Foods?", "meera")):
        state, err = attempt(assistant.ask, q, user)
        check(f"the assistant abstains on: {q}", state is not None and state["answer"].status == "abstained", err or (state and f"status {state['answer'].status}"))
    state, err = attempt(assistant.ask, "What corrective action deadline applies to a MAJOR finding?", "priya")
    check("an answerable question is still answered, with a verified citation", state is not None and state["answer"].status == "answered" and all(c.verified for c in state["answer"].claims if c.citations), err)

def check6():
    f = LAB / "results" / "validation.json"
    check("results/validation.json exists (python lab06_validate.py has been run)", f.exists())
    text = (LAB / "adr" / "0004-retrieval-or-graph-traversal.md").read_text(encoding="utf-8")
    check("ADR 4 has no TODO left", "TODO" not in text)
    for head, words in (("Decision", 25), ("Evidence", 40), ("Consequences", 25), ("When retrieval is the right tool", 20), ("Revisit when", 10)):
        m = re.search(rf"## {head}\s+(.+?)(\n## |\Z)", text, re.S)
        check(f"section '{head}' has at least {words} words", bool(m) and len(m.group(1).split()) >= words)
    m = re.search(r"## Evidence\s+(.+?)(\n## |\Z)", text, re.S)
    check("the evidence quotes at least two results of lab06_adr4.py in the form '4 of 6'", bool(m) and len(re.findall(r"\b\d of \d\b", m.group(1))) >= 2)
    check("the evidence names the memo and says why it is wrong or incomplete", bool(m) and "memo" in m.group(1).lower())

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else ""
    if which not in list("123456"):
        sys.exit("Usage: python check.py N    where N is 1, 2, 3, 4, 5 or 6")
    globals()[f"check{which}"]()
    print(f"\n{sum(results)} of {len(results)} checks pass." + ("" if all(results) else "  A worked answer is in the solutions folder."))
    sys.exit(0 if all(results) else 1)
