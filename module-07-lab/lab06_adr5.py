"""Lab 6. Evidence for ADR 5: centralised or distributed authorization.

Run:  python lab06_adr5.py
Nothing to write here. Read the four measurements, then write the ADR, the readiness sheet and the runbook."""
import copy, statistics, sys, time
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

def main():
    import psycopg
    import assistant, labkit, metrics, ops, pdp, warehouse
    con = ops.con(); pdp.load(); data = pdp.current_data()
    print("1. Cost of asking: one decision from the central decision point, against a rule held in the application\n")
    def local(user, source, resource): return resource in data["roles"][data["users"][user]["role"]][source]
    ms = []
    for _ in range(200):
        t = time.perf_counter(); pdp.decide("farid", "graph", "contracts"); ms.append((time.perf_counter() - t) * 1000)
    t = time.perf_counter()
    for _ in range(200): local("farid", "graph", "contracts")
    loc = (time.perf_counter() - t) * 1000 / 200
    ms.sort()
    print(f"   Open Policy Agent over HTTP on this machine: median {statistics.median(ms):.1f} ms, 95th percentile {ms[189]:.1f} ms a decision (200 decisions)")
    print(f"   The same rule as a Python lookup in the application: {loc:.4f} ms")
    n = con.execute("SELECT count(*)::float / nullif(count(DISTINCT request_id), 0) FROM m07.audit WHERE request_id IS NOT NULL").fetchone()[0] or 0
    print(f"   The audit table shows {n:.1f} decisions a request on average, so the central point costs about {n * statistics.median(ms):.0f} ms a request here.")

    print("\n2. One change, how many places: give the finance analyst the quality area of the graph\n")
    changed = copy.deepcopy(data); changed["roles"]["finance_analyst"]["graph"].append("quality")
    q = "Which suppliers have audit findings?"
    before = assistant.ask(q, "farid")["answer"].status
    pdp.load(changed); after = assistant.ask(q, "farid")["answer"].status; pdp.load()
    print(f"   Before: {before}. After one edit to the policy data and one load into OPA: {after}. No tool was changed or restarted.")
    print("   The assistant, the graph tool, retrieval and verification all ask the same decision point, so all changed together.")

    print("\n3. Where the central decision does not reach: the database's own grants\n")
    changed = copy.deepcopy(data); changed["roles"]["procurement_manager"]["metrics"].append("finance")
    pdp.load(changed)
    d = pdp.decide("priya", "metrics", "finance")
    try:
        metrics.run_as("priya", "SELECT count(*) AS n FROM m07.sales_lines"); db = "PostgreSQL lets the query run"
    except psycopg.errors.InsufficientPrivilege:
        db = "PostgreSQL still refuses: permission denied for view sales_lines"
    print(f"   Policy changed to give the procurement manager finance metrics. Decision point: {'allow' if d['allow'] else 'deny'}. {db}.")
    warehouse.sync_grants(con, changed)
    print(f"   After sync_grants: priya's role reads {metrics.run_as('priya', 'SELECT count(*) AS n FROM m07.sales_lines')[0]['n']:,} sales lines.")
    pdp.load(); warehouse.sync_grants(con)
    print("   Restored. Between the policy change and the sync, the decision point and the database disagreed. Test T22 exists to catch that.")

    print("\n4. When the central point is down\n")
    d = pdp.decide("asha", "metrics", "finance", url="http://localhost:9")
    print(f"   Decision with no answer from the decision point: {'allow' if d['allow'] else 'deny'}. {d['reason']}")
    print("   Every enforcement point that asks it fails closed, so the assistant answers nothing while it is down.")
    print(f"   PostgreSQL's grants do not depend on it: as role m07_farid, the sales lines are still readable ({metrics.run_as('farid', 'SELECT count(*) AS n FROM m07.sales_lines')[0]['n']:,} rows).")

    print("\nSummary for the ADR\n")
    labkit.table([["Where the rules are written", "one policy file and one data file", "in every tool and every store, each in its own language"],
                  ["A change of entitlement", "one edit, effective at every enforcement point that asks", "one edit for each place, and they can disagree in between"],
                  ["Cost of a decision", f"about {statistics.median(ms):.1f} ms each on this machine, several a request", "none beyond the store's own check"],
                  ["When the decision point is down", "nothing is answered (fail closed)", "each store keeps enforcing its own copy"],
                  ["What still has to be synchronised", "the database's grants and row-level rules", "everything"],
                  ["Evidence of who was allowed what", "one audit table, same fields at every point", "one log for each store, to be correlated"]],
                 ["question", "centralised decision (this lab)", "distributed"])
    print("\nNext: write adr/0005-centralised-or-distributed-authorization.md, ops/operational-readiness.md and ops/runbook-wrong-metric.md, then python check.py 6")

if __name__ == "__main__":
    main()
