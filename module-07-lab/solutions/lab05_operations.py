"""Lab 5. Operations: service levels, and an incident in which the assistant gives a wrong metric.

Run:  python lab05_operations.py           the monitor, then the incident drill from fault to recovery
You write affected_answers() and withdraw(). The drill changes semantic_model.json and puts it back at the end."""
import copy, json, shutil, sys, time
from pathlib import Path
LAB = Path(__file__).resolve().parent; LAB = LAB.parent if LAB.name == "solutions" else LAB
sys.path.insert(0, str(LAB))

def affected_answers(con, metric, since):
    """Who was given a value of this metric since a point in time? Return a list of rows, oldest first:
    (at, user_id, request_id, filters, result_hash).

    The audit table m07.audit has one row for every decision at every enforcement point. The rows written by the
    metrics tool have point = 'metrics tool' and a jsonb column `detail` holding the metric name, its version, the
    filters, and the hash of the result:   detail->>'metric'   detail->>'filters'   detail->>'result_hash'
    Keep the rows where the decision was 'allow', the metric is the one asked for and `at` is at or after `since`.
    Use %s placeholders for the two values: con.execute(sql, (metric, since)).fetchall()"""
    # Answer. Hint given: one SELECT on m07.audit with three conditions in the WHERE clause and ORDER BY at
    return con.execute("""SELECT at, user_id, request_id, detail->>'filters', detail->>'result_hash' FROM m07.audit
                          WHERE point = 'metrics tool' AND decision = 'allow' AND detail->>'metric' = %s AND at >= %s ORDER BY at""", (metric, since)).fetchall()

def withdraw(policy_data, metric, reason):
    """Return a copy of the policy data in which the metric is withdrawn. Do not change the dict you were given.

    policy_data is policy/data.json as a dict. Its key "withdrawn_metrics" maps a metric name to the reason it is
    withdrawn. The policy denies a withdrawn metric to every user and gives the reason, so this one change at the
    decision point stops the wrong number at every enforcement point at once."""
    # Answer. Hint given: copy.deepcopy the data, set new["withdrawn_metrics"][metric] = reason, return the copy
    new = copy.deepcopy(policy_data)
    new["withdrawn_metrics"][metric] = reason
    return new

Q = "What was net revenue in the South region last quarter?"
FAULT = (" - discount_amount - refund_amount AS amount", " - refund_amount AS amount")   # someone 'simplifies' the SQL of net revenue and drops the discounts; the version stays 2

def main():
    import assistant, labkit, lab04_pipeline, monitor, ops, pdp
    _affected, _withdraw = labkit.use("lab05_operations", "affected_answers"), labkit.use("lab05_operations", "withdraw")
    con = ops.con(); pdp.load()
    print("1. The monitor before the incident\n")
    rows = monitor.report()
    labkit.table([[o, m, t, monitor.status(ok)] for o, m, t, ok in rows], ["objective", "measured", "target", "status"])

    model_file, backup = LAB / "semantic_model.json", LAB / "semantic_model.before-drill.json"
    text = model_file.read_text(encoding="utf-8")
    if FAULT[0] not in text:
        sys.exit("\nsemantic_model.json does not hold the expected SQL for net_revenue, so the drill cannot plant its fault. Restore the file with: python reset.py")
    print("\n2. The fault: a change to the SQL of net revenue goes out without the pipeline. The metric's version stays 2.\n")
    shutil.copy2(model_file, backup); started = con.execute("SELECT now()").fetchone()[0]
    try:
        model_file.write_text(text.replace(*FAULT), encoding="utf-8")
        for user in ("asha", "farid", "asha"):
            a = assistant.ask(Q, user)["answer"]
            c = a.claims[0]; print(f"   {user} asks: {Q}\n      [{c.label}; verified: {c.verified}] {c.text}")
        print("\n   Every answer carries a verified citation. Verification re-runs the same wrong SQL and gets the same wrong number.")
        print("\n3. Detection: the reconciliation check against the finance ledger's control totals\n")
        ok, detail = lab04_pipeline.stage_reconciliation(); print(f"   {'pass' if ok else 'FAIL'}  {detail}")
        print("\n4. Containment: withdraw the metric at the policy decision point\n")
        pdp.load(_withdraw(pdp.current_data(), "net_revenue", "incident INC-0042, values under review by the finance controller"))
        a = assistant.ask(Q, "asha")["answer"]
        print(f"   asha asks again: status {a.status}" + "".join(f"\n      [refused; {r.source}: {r.resource}] {r.reason}" for r in a.refusals))
        print("\n5. Scope: who was given a value of net_revenue since the change (from the audit table)\n")
        hit = _affected(con, "net_revenue", started)
        labkit.table([[str(at)[11:19], user, req, filters, h] for at, user, req, filters, h in hit], ["time", "user", "request", "filters", "result hash"])
        print(f"\n   {len(hit)} answers to {len(set(r[1] for r in hit))} users. Every answer logged since the change went out is in scope; they share one result hash, so they all carry the same wrong value.")
    finally:
        shutil.copy2(backup, model_file); backup.unlink()
    print("\n6. Recovery: the file is restored, the reconciliation is run again, and only then is the metric released\n")
    ok, detail = lab04_pipeline.stage_reconciliation(); print(f"   {'pass' if ok else 'FAIL'}  {detail}")
    pdp.load()
    c = assistant.ask(Q, "asha")["answer"].claims[0]
    print(f"   asha asks again: [{c.label}; verified: {c.verified}] {c.text}")
    print("\n   Still to do by people: tell the two users which answers were wrong and what the right value is, and record why the change skipped the pipeline.")
    print("\nNext: python check.py 5, then write ops/runbook-wrong-metric.md from these six steps")

if __name__ == "__main__":
    main()
