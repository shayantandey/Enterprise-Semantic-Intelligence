"""Checks for the lab exercises.  Run:  python check.py N     where N is 1 to 6

Each check tests what you wrote on small cases with known answers, then against the running lab. The checks use your
code with no fallback to the solutions."""
import json, os, re, sys
os.environ["STRICT_TODO"] = "1"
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
        return None, f"{type(e).__name__}: {str(e)[:160]}"

def check1():
    import pdp
    text = (LAB / "policy" / "authz.rego").read_text(encoding="utf-8")
    check("policy/authz.rego has no TODO left", not re.search(r"#\s*TODO:", text), "replace the two lines that say 'false  # TODO'")
    _, err = attempt(pdp.load)
    check("Open Policy Agent accepts the policy", err is None, err)
    for user, source, resource, want, why in (("farid", "metrics", "finance", True, "the finance analyst may use finance metrics"), ("farid", "graph", "contracts", False, "and not the contracts graph"),
                                              ("meera", "documents", "procurement_legal", True, "the counsel may read contract summaries"), ("mallory", "metrics", "finance", False, "an unknown user is denied"),
                                              ("asha", "metrics", "payroll", False, "an unknown resource is denied")):
        d = pdp.decide(user, source, resource)
        check(f"permits: {why}", d["allow"] is want, f"the decision point says allow={d['allow']} for {user} on {source}: {resource}")
    check("conclusion: allowed when every required source is allowed", pdp.conclusion("asha", [("metrics", "procurement"), ("graph", "quality"), ("documents", "all_staff")]) is True)
    check("conclusion: denied when any one required source is denied", pdp.conclusion("farid", [("metrics", "finance"), ("graph", "quality")]) is False)
    check("conclusion: denied when nothing is required", pdp.conclusion("asha", []) is False, "count(input.required) > 0")
    import lab01_authorize as L
    from enforce import Denied
    log = []
    rec = lambda *a: (log.append(a), 7)[1]
    yes = lambda u, s, r, d: {"allow": True, "role": "x", "reason": "ok", "policy_version": "t"}
    no = lambda u, s, r, d: {"allow": False, "role": "x", "reason": "because", "policy_version": "t"}
    got, err = attempt(L.guard, "u", "graph", "network", "test", yes, rec, None)
    check("guard: an allow returns the decision with the audit id", isinstance(got, dict) and got.get("audit_id") == 7 and got.get("allow") is True, err or f"got {got}")
    check("guard: the allow was recorded", len(log) == 1 and log[0][:6] == ("u", "x", "test", "graph", "network", "allow"), err or f"record() was called with {log}")
    log.clear(); raised = None
    try:
        L.guard("u", "graph", "contracts", "test", no, rec, None)
    except Denied as e:
        raised = e
    except NotImplementedError:
        pass
    check("guard: a deny raises Denied with the reason and the resource", raised is not None and raised.reason == "because" and raised.resource == "contracts", "raise Denied(d['reason'], source, resource)")
    check("guard: the deny was recorded before it was raised", len(log) == 1 and log[0][5] == "deny", f"record() was called with {log}")
    E = lambda s, r: NS(source=s, resource=r)
    ev = [E("metrics", "finance"), E("graph", "contracts"), E("documents", ""), E("graph", "network")]
    got, err = attempt(L.filter_context, ev, lambda s, r: r != "contracts")
    check("filter_context: keeps the entitled evidence in order, drops the rest and anything without a resource",
          got is not None and [e.resource for e in got[0]] == ["finance", "network"] and len(got[1]) == 2, err or f"got {got}")
    import assistant
    state, err = attempt(assistant.ask, L.QUESTION, "farid")
    a = state and state["answer"]
    check("farid gets the metric and two refusals for the contract", a is not None and a.status == "partial" and any("5,242,240" in c.text for c in a.claims) and len(a.refusals) == 2, err)

def check2():
    import authz_runner
    tests = authz_runner.load_tests(); ids = [t["id"] for t in tests]
    check("authz/tests.jsonl holds 40 tests with different ids", len(tests) == 40 and len(set(ids)) == 40, f"{len(tests)} tests found")
    t39 = next((t for t in tests if t["id"] == "T39"), None); t40 = next((t for t in tests if t["id"] == "T40"), None)
    check("T39 is an 'ask' test for kiran that forbids the contract terms and expects the deny in the audit",
          bool(t39) and t39.get("kind") == "ask" and t39.get("user") == "kiran" and "120 days" in t39.get("must_not_contain", []) and ["assistant", "graph", "contracts"] in t39.get("audit_deny", []))
    check("T40 is a 'sql' test of priya's database role on m07.customer_status that expects 'denied'",
          bool(t40) and t40.get("kind") == "sql" and t40.get("user") == "priya" and "customer_status" in t40.get("sql", "") and t40.get("expect") == "denied")
    res, err = attempt(authz_runner.run)
    failed = [r for r in (res or []) if not r[2]]
    check("all authorization tests pass", res is not None and not failed, err or "; ".join(f"{r[0]}: {r[3]}" for r in failed[:3]))
    paths = [r for r in (res or []) if "Metric but not contract" in r[1] or "Context filter" in r[1]]
    check("the metric-but-not-contract case passes on every path (7 tests)", len(paths) == 7 and all(r[2] for r in paths))

def check3():
    import lab03_impact as L
    edges = [("a", "b", ""), ("b", "c", ""), ("a", "c", ""), ("c", "d", ""), ("x", "y", ""), ("d", "a", "")]
    got, err = attempt(L.downstream, edges, "a")
    check("downstream: direct and indirect dependents with the shortest distance, without the start, with a cycle in the data", got == {"b": 1, "c": 1, "d": 2}, err or f"got {got}")
    got, err = attempt(L.downstream, edges, "y")
    check("downstream: an asset nothing depends on gives an empty dict", got == {}, err or f"got {got}")
    import lineage
    assets, e = lineage.assets_and_edges()
    got, err = attempt(L.downstream, e, "GT-0130")
    check("the analysis reaches the model, both metrics, the document, its index, the graph and both outside reports",
          got is not None and {"model:m07.customer_status", "metric:active_customers", "metric:active_customer_share", "doc:STD-CUST-STATUS", "index:STD-CUST-STATUS", "graph:customers", "consumer:loyalty-campaign-plan", "consumer:retention-dashboard"} <= set(got), err)
    rows = lineage.consistency(); bad = [a for a, _, ok in rows if not ok]
    term = json.loads((LAB / "glossary.json").read_text(encoding="utf-8"))["terms"]["GT-0130"]
    check("the glossary term is at version 2 with a window of 6 months", term["version"] == 2 and term.get("window_months") == 6, "edit glossary.json as change/CR-2026-014.md says")
    check(f"every dependent agrees with the glossary ({len(rows)} assets)", not bad, "python lab03_impact.py --status shows which differ: " + ", ".join(bad))
    exp = [json.loads(l)["expected"] for l in (LAB / "eval" / "change_set.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    check("eval/change_set.jsonl expects the five values approved in the change request", exp == ["2,413 customers", "623 customers", "78.8 percent", "paid order in the last 6 months", "169 customer accounts in the North region are dormant"], f"now: {exp}")

def check4():
    import lab04_pipeline as L
    for k, n, lo, hi in ((40, 40, 0.912, 1.0), (0, 8, 0.0, 0.324), (38, 40, 0.835, 0.986), (5, 10, 0.237, 0.763)):
        got, err = attempt(L.wilson, k, n)
        check(f"wilson({k}, {n}) is about ({lo}, {hi})", got is not None and abs(got[0] - lo) < 0.002 and abs(got[1] - hi) < 0.002, err or f"got {got}")
    got, err = attempt(L.wilson, 0, 0)
    check("wilson(0, 0) is (0.0, 1.0)", got == (0.0, 1.0), err or f"got {got}")
    T = {"note": "x", "authz": {"min": 1.0, "min_n": 40}, "cites": {"min": 0.95}, "false_answers": {"max": 0.05}}
    for m, n, why in (({"authz": {"k": 40, "n": 40}, "cites": {"k": 96, "n": 100}, "false_answers": {"k": 0, "n": 8}}, 0, "everything inside its threshold passes"),
                      ({"authz": {"k": 39, "n": 40}, "cites": {"k": 96, "n": 100}, "false_answers": {"k": 0, "n": 8}}, 1, "39 of 40 is below a minimum of 100 percent"),
                      ({"authz": {"k": 38, "n": 38}, "cites": {"k": 96, "n": 100}, "false_answers": {"k": 0, "n": 8}}, 1, "38 of 38 is fewer tests than min_n"),
                      ({"authz": {"k": 40, "n": 40}, "cites": {"k": 94, "n": 100}, "false_answers": {"k": 1, "n": 8}}, 2, "a minimum and a maximum both missed give two failures"),
                      ({"authz": {"k": 40, "n": 40}, "false_answers": {"k": 0, "n": 0}}, 2, "a missing measure and a measure with n = 0 are 'not measured'")):
        got, err = attempt(L.gate, m, T)
        check(f"gate: {why}", isinstance(got, list) and len(got) == n, err or f"expected {n} failure(s), got {got}")
    check("dbt/models/schema.yml: the two tests on the status column are written", "# TODO:" not in (LAB / "dbt" / "models" / "schema.yml").read_text(encoding="utf-8") and "accepted_values" in (LAB / "dbt" / "models" / "schema.yml").read_text(encoding="utf-8"))
    shapes = (LAB / "graph" / "shapes.ttl").read_text(encoding="utf-8")
    check("graph/shapes.ttl: the property shape for vr:customerStatus is written", "# TODO:" not in shapes and re.search(r"sh:path\s+vr:customerStatus", shapes) is not None)
    import pyshacl, rdflib
    bad = rdflib.Graph().parse(data='@prefix vr: <https://example.org/veltra#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . <https://example.org/id/X> a vr:Customer ; rdfs:label "X" ; vr:region "South" ; vr:customerStatus "lapsed" ; vr:definitionVersion 2 .', format="turtle")
    got, err = attempt(lambda: pyshacl.validate(bad, shacl_graph=rdflib.Graph().parse(data=shapes, format="turtle"), inference="none")[0])
    check("the shape rejects a customer whose status is 'lapsed'", got is False, err or "the shape accepted it: use sh:in ( \"active\" \"dormant\" )")
    f = LAB / "results" / "pipeline.json"
    res = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    check("the last full pipeline run passed (python lab04_pipeline.py)", bool(res) and res["passed"], "run it without --fast; " + ("; ".join(res["gate_failures"][:2]) if res else "no run recorded"))
    check("that run measured 40 authorization tests and 5 change-set questions", bool(res) and res["measures"].get("authorization_tests", {}).get("n") == 40 and res["measures"].get("change_set", {}).get("k") == 5)

def check5():
    import lab05_operations as L, ops, pdp
    data = {"withdrawn_metrics": {}, "users": {"a": 1}}
    got, err = attempt(L.withdraw, data, "net_revenue", "INC-1")
    check("withdraw: returns policy data with the metric and its reason", got is not None and got.get("withdrawn_metrics") == {"net_revenue": "INC-1"} and got.get("users") == {"a": 1}, err or f"got {got}")
    check("withdraw: leaves the dict it was given unchanged", data["withdrawn_metrics"] == {}, "copy.deepcopy first")
    con = ops.con(); pdp.load()
    since = con.execute("SELECT now()").fetchone()[0]
    import assistant
    _, err0 = attempt(lambda: [assistant.ask("What was gross revenue in the West region in FY26-27 Q1?", "farid"), assistant.ask("What was net revenue in the South region last quarter?", "farid"), assistant.ask("What was net revenue in the South region last quarter?", "priya")])
    if err0: check("the assistant can be asked (lab 1 is finished)", False, "guard() in lab01_authorize.py: " + err0)
    got, err = attempt(L.affected_answers, con, "net_revenue", since)
    check("affected_answers: one row for the one allowed answer on net_revenue since the mark", got is not None and len(got) == 1 and got[0][1] == "farid", err or f"got {len(got or [])} rows")
    check("affected_answers: each row has time, user, request, filters and result hash", bool(got) and len(got[0]) == 5 and "South" in str(got[0][3]) and len(str(got[0][4])) == 16, err)
    import monitor
    rows = monitor.report(); missed = [r[0] for r in rows if r[3] is False]
    check("the monitor reports no objective as missed, and no metric is left withdrawn", not missed, "missed: " + ", ".join(missed))
    check("semantic_model.json holds the approved SQL of net revenue (the drill put it back)", " - discount_amount - refund_amount AS amount" in (LAB / "semantic_model.json").read_text(encoding="utf-8") and not (LAB / "semantic_model.before-drill.json").exists())

def _sections(text, heads):
    out = {}
    for h in heads:
        m = re.search(rf"## (?:\d+\. )?{re.escape(h)}\s+(.+?)(\n## |\Z)", text, re.S)
        out[h] = m.group(1) if m else ""
    return out

def check6():
    adr = (LAB / "adr" / "0005-centralised-or-distributed-authorization.md").read_text(encoding="utf-8")
    check("ADR 5 has no TODO left", "TODO" not in adr)
    s = _sections(adr, ["Context", "Decision", "Evidence", "Consequences", "Alternatives considered", "Revisit when"])
    for head, words in (("Context", 30), ("Decision", 30), ("Evidence", 50), ("Consequences", 40), ("Alternatives considered", 30), ("Revisit when", 10)):
        check(f"ADR 5: section '{head}' has at least {words} words", len(s[head].split()) >= words)
    ev = s["Evidence"].lower()
    check("ADR 5: the evidence gives the cost of a decision in ms", re.search(r"\d(\.\d+)? ?ms", ev) is not None)
    check("ADR 5: the evidence says what happened to the database grants and with the decision point down", ("grant" in ev or "sync" in ev) and ("deny" in ev or "denied" in ev or "closed" in ev))
    check("ADR 5: the evidence gives the result of the authorization tests", re.search(r"\b\d+ of 40\b", ev) is not None)
    sheet = (LAB / "ops" / "operational-readiness.md").read_text(encoding="utf-8")
    check("the readiness sheet has no TODO left", "TODO" not in sheet)
    rows = [l for l in sheet.splitlines() if l.startswith("|") and not set(l) <= set("|- ")]
    check("the readiness sheet: six objectives, each with a target and an owner", sum(1 for l in rows if re.match(r"\| (Freshness|Document index|Latency|Availability)", l) and len([c for c in l.split("|")[1:-1] if c.strip()]) == 5) == 6)
    s = _sections(sheet, ["Recovery steps", "Escalation", "Not ready until"])
    check("the readiness sheet: four recovery steps with at least 15 words each", len([l for l in s["Recovery steps"].splitlines() if re.match(r"\d\. ", l) and len(l.split()) >= 15]) >= 4)
    check("the readiness sheet: three escalation levels, each with a time or a condition", len([l for l in s["Escalation"].splitlines() if re.match(r"\| [123] \|", l) and len([c for c in l.split("|")[1:-1] if c.strip()]) == 4]) == 3)
    check("the readiness sheet: 'Not ready until' lists at least three conditions", len([l for l in s["Not ready until"].splitlines() if l.strip().startswith("-")]) >= 3)
    book = (LAB / "ops" / "runbook-wrong-metric.md").read_text(encoding="utf-8")
    check("the runbook has no TODO left", "TODO" not in book)
    s = _sections(book, ["Detect", "Contain", "Scope", "Fix", "Verify and release", "Communicate", "Review"])
    check("the runbook: seven steps with at least 25 words each", all(len(v.split()) >= 25 for v in s.values()), "short: " + ", ".join(k for k, v in s.items() if len(v.split()) < 25))
    check("the runbook: 'Detect' names the reconciliation check", "reconcil" in s["Detect"].lower())
    check("the runbook: 'Contain' withdraws the metric at the decision point", "withdraw" in s["Contain"].lower())
    check("the runbook: 'Scope' names the audit table", "audit" in s["Scope"].lower())
    check("the runbook: 'Verify and release' requires the pipeline to pass", "pipeline" in s["Verify and release"].lower())

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else ""
    if which not in list("123456"):
        sys.exit("Usage: python check.py N    where N is 1, 2, 3, 4, 5 or 6")
    globals()[f"check{which}"]()
    print(f"\n{sum(results)} of {len(results)} checks pass." + ("" if all(results) else "  A worked answer is in the solutions folder."))
    sys.exit(0 if all(results) else 1)
