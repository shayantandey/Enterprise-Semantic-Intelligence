"""Lab 4. The pipeline that a semantic change has to pass before it ships.

Run:  python lab04_pipeline.py            every stage, then the gate. Exit code 0 means the change may ship.
      python lab04_pipeline.py --fast     without the authorization tests and the validation run (the slow stages)
You write wilson() and gate(). You also finish one dbt test (dbt/models/schema.yml) and one SHACL shape (graph/shapes.ttl).

Stages: 1 dbt build and tests, 2 SHACL shapes, 3 consistency of the dependents, 4 reconciliation,
        5 the 40 authorization tests, 6 the validation set and the change set, then the gate."""
import json, math, sys, time
from pathlib import Path
LAB = Path(__file__).resolve().parent; LAB = LAB.parent if LAB.name == "solutions" else LAB
sys.path.insert(0, str(LAB))

def wilson(k, n, z=1.96):
    """The Wilson score interval for a share: k successes out of n trials. Return (low, high), both between 0 and 1.

    With p = k / n:
        centre = (p + z*z / (2*n)) / (1 + z*z / n)
        half   = z * sqrt(p * (1 - p) / n + z*z / (4*n*n)) / (1 + z*z / n)
        low, high = centre - half, centre + half
    z = 1.96 gives a 95 percent interval. For n = 0 return (0.0, 1.0): nothing was measured, so nothing is known.
    Unlike p plus or minus a margin, this interval never leaves the range 0 to 1 and is not zero-width at 40 of 40."""
    # Answer. Hint given: handle n == 0 first, then compute the three lines above with math.sqrt; clamp low at 0.0 and high at 1.0
    if n == 0:
        return 0.0, 1.0
    p = k / n; denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)

def gate(measures, thresholds):
    """Decide whether the measured results pass. Return a list of failures, one sentence each; an empty list means pass.

    measures     {name: {"k": int, "n": int}}: k out of n. For a "min" threshold k counts successes; for a "max" threshold k counts failures
    thresholds   {name: {"min": share}} or {name: {"max": share}}, optionally with "min_n": the smallest n that counts as a run
    For every name in thresholds (skip the key "note"):
      - the measure is missing, or its n is 0                -> "<name>: not measured"
      - "min_n" is given and n is below it                   -> "<name>: <n> run, at least <min_n> are required"
      - "min" is given and k / n is below it                 -> "<name>: <k> of <n> is below the minimum of <min as a percentage> percent"
      - "max" is given and k / n is above it                 -> "<name>: <k> of <n> is above the maximum of <max as a percentage> percent"
    The gate compares the measured share with the threshold. It does not use the interval: the interval is reported
    beside it so that a reader knows how far 40 questions can be trusted."""
    # Answer. Hint given: loop over thresholds.items(); look the measure up with measures.get(name); append the sentences above; format a percentage with f"{100 * share:g}"
    failures = []
    for name, t in thresholds.items():
        if name == "note": continue
        m = measures.get(name)
        if not m or not m.get("n"):
            failures.append(f"{name}: not measured"); continue
        if "min_n" in t and m["n"] < t["min_n"]:
            failures.append(f"{name}: {m['n']} run, at least {t['min_n']} are required")
        if "min" in t and m["k"] / m["n"] < t["min"]:
            failures.append(f"{name}: {m['k']} of {m['n']} is below the minimum of {100 * t['min']:g} percent")
        if "max" in t and m["k"] / m["n"] > t["max"]:
            failures.append(f"{name}: {m['k']} of {m['n']} is above the maximum of {100 * t['max']:g} percent")
    return failures

# ------------------------------------------------------------------------------------------------ the stages, provided
def stage_dbt():
    import re, run_dbt
    code, out = run_dbt.run(["build"], quiet=True)
    m = re.search(r"PASS=(\d+) WARN=(\d+) ERROR=(\d+)", out)
    todo = "# TODO:" in (LAB / "dbt" / "models" / "schema.yml").read_text(encoding="utf-8")
    detail = f"dbt build: {m.group(1)} passed, {m.group(3)} failed" if m else "dbt did not finish: " + " ".join(out.split()[-25:])
    if todo: detail += "; the TODO in dbt/models/schema.yml is not written, so the status column is untested"
    failed = [l.split("FAIL")[1].strip()[:90] for l in out.splitlines() if " FAIL " in l and "of" in l]
    return code == 0 and not todo, detail + ("".join("\n          failed: " + f for f in failed))

def stage_shacl():
    import pyshacl, rdflib, export_customers
    export_customers.export(load=False)                                  # write the file from the warehouse model; loading is a separate step
    shapes_text = (LAB / "graph" / "shapes.ttl").read_text(encoding="utf-8")
    data = rdflib.Graph().parse(LAB / "graph" / "export" / "customers.ttl")
    conforms, report, _ = pyshacl.validate(data, shacl_graph=rdflib.Graph().parse(data=shapes_text, format="turtle"), inference="none")
    n = len(list(report.subjects(rdflib.RDF.type, rdflib.URIRef("http://www.w3.org/ns/shacl#ValidationResult"))))
    todo = "# TODO:" in shapes_text
    return conforms and not todo, f"pySHACL on graph/export/customers.ttl: {len(set(data.subjects(rdflib.RDF.type, None))):,} customer accounts, {n} violations" + ("; the TODO in graph/shapes.ttl is not written, so the status is unchecked" if todo else "")

def stage_consistency():
    import lineage
    rows = lineage.consistency(); bad = [f"{a} ({said[:70]})" for a, said, ok in rows if not ok]
    return not bad, f"{len(rows) - len(bad)} of {len(rows)} dependents of GT-0130 agree with the glossary" + "".join("\n          differs: " + b for b in bad)

def stage_reconciliation():
    import gdb, metrics, ops
    con = ops.con(); out = []
    model = con.execute("SELECT count(*) FROM m07.customer_status WHERE status = 'active'").fetchone()[0]
    metric = int(metrics.compute_for_pipeline(metrics.MetricRequest(metric="active_customers"))[0]["value"])
    graph = int(gdb.query(gdb.REPO, "SELECT (count(?c) AS ?n) WHERE { GRAPH g:customers { ?c vr:customerStatus 'active' } }", infer=False)[0][0]["n"])
    out.append((model == metric == graph, f"active customers: warehouse model {model:,}, metrics layer {metric:,}, graph {graph:,}"))
    import data
    rows = metrics.compute_for_pipeline(metrics.MetricRequest(metric="net_revenue", group_by=["region", "quarter"], filters={"quarter": list(data.QUARTERS)}))
    ledger = {(r, q): float(v) for q, r, v in con.execute("SELECT quarter, region, net_revenue FROM m07.finance_control_totals")}
    off = [(r["region"], r["quarter"]) for r in rows if abs(r["value"] - ledger[(r["region"], r["quarter"])]) > 0.5]
    out.append((not off, f"net revenue: {len(rows) - len(off)} of {len(rows)} region and quarter totals equal the finance ledger's control totals"))
    return all(ok for ok, _ in out), "\n          ".join(text for _, text in out)

def main():
    import labkit, ops
    fast = "--fast" in sys.argv; started = time.perf_counter()
    stages = [("1 dbt build and tests", stage_dbt), ("2 SHACL shapes", stage_shacl), ("3 consistency", stage_consistency), ("4 reconciliation", stage_reconciliation)]
    measures, all_ok = {}, True
    for name, fn in stages:
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"{type(e).__name__}: {str(e)[:160]}"
        all_ok = all_ok and ok
        print(f"  {'pass' if ok else 'FAIL'}  {name}: {detail}")
    if not fast:
        import authz_runner, validate
        results = authz_runner.run(); failed = [r for r in results if not r[2]]
        measures["authorization_tests"] = {"k": len(results) - len(failed), "n": len(results)}
        print(f"  {'pass' if not failed and len(results) >= 40 else 'FAIL'}  5 authorization tests: {len(results) - len(failed)} of {len(results)} pass" + "".join(f"\n          failed: {r[0]} {r[1][:70]}" for r in failed[:6]))
        try:
            m, rows = validate.measures(); measures.update({k: v for k, v in m.items() if "k" in v})
            bad = [r["qid"] for r in rows if not r["ok"]]; all_ok = all_ok and not bad
            print(f"  {'pass' if not bad else 'FAIL'}  6 validation set and change set: {len(rows) - len(bad)} of {len(rows)} questions as expected" + (f"\n          unexpected: {', '.join(bad)}   (python validate.py {bad[0]} shows the answer)" if bad else ""))
        except NotImplementedError:
            print("  FAIL  6 validation set and change set: not run, because guard() in lab01_authorize.py is not written yet. The pipeline runs your code, with no fallback to the solutions.")
        thresholds = json.loads((LAB / "ci" / "thresholds.json").read_text(encoding="utf-8"))
        _wilson, _gate = labkit.use("lab04_pipeline", "wilson"), labkit.use("lab04_pipeline", "gate")
        try:
            rows = []
            for name, t in thresholds.items():
                if name == "note": continue
                v = measures.get(name, {"k": 0, "n": 0}); lo, hi = _wilson(v["k"], v["n"])
                rows.append([name, f"{v['k']} of {v['n']}", f"{100 * v['k'] / v['n']:.1f} percent" if v["n"] else "-", f"{100 * lo:.1f} to {100 * hi:.1f}", ("at least " if "min" in t else "at most ") + f"{100 * t.get('min', t.get('max')):g} percent"])
            failures = _gate(measures, thresholds)
            print("\n  The gate"); labkit.table(rows, ["measure", "result", "share", "95 percent interval", "threshold"])
        except NotImplementedError:
            failures = ["the gate did not run: wilson() and gate() in lab04_pipeline.py are not written yet"]
        for f in failures: print(f"  gate failure  {f}")
        all_ok = all_ok and not failures
        (LAB / "results").mkdir(exist_ok=True)
        (LAB / "results" / "pipeline.json").write_text(json.dumps({"passed": all_ok, "measures": measures, "gate_failures": failures}, indent=1), encoding="utf-8")
        ops.loaded("pipeline", "passed" if all_ok else "failed")
    print(f"\n{'PIPELINE PASSED: the change may ship.' if all_ok else 'PIPELINE FAILED: the change does not ship.'}  ({time.perf_counter() - started:.0f} seconds{', fast run without stages 5 and 6' if fast else ''})")
    print("Next: python check.py 4")
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
