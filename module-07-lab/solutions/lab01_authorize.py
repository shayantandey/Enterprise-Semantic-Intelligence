"""Lab 1. The authorization matrix, end to end.

Run:  python lab01_authorize.py
You write the two rules of the policy (policy/authz.rego) and the two functions below. Together they are the decision
and the enforcement of every row of the matrix: one policy source decides, and each source asks it before it reads."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent; LAB = LAB.parent if LAB.name == "solutions" else LAB
sys.path.insert(0, str(LAB))

def guard(user, source, resource, point, decide, record, detail=None):
    """The policy enforcement point. Every tool and the assistant call it before they read anything.

    user, source, resource   who asks for what: for example "farid", "graph", "contracts"
    point                    the name of the enforcement point that is calling: "assistant", "metrics tool", "graph tool", "retrieval", "verification"
    decide(user, source, resource, detail)   asks the policy decision point. Returns a dict: {"allow": bool, "role": str, "reason": str, "policy_version": str}
    record(user, role, point, source, resource, decision, reason, detail)   writes one audit row and returns its id. decision is the string "allow" or "deny"
    detail                   a dict with what was asked (metric, query, question), or None

    Do three things, in this order:
      1. ask decide();
      2. record the decision, whichever way it went: an allow is audited like a deny;
      3. if the decision is a deny, raise Denied(reason, source, resource). Otherwise return the decision dict with one key added,
         "audit_id", the id that record() returned.
    Never decide here. This function holds no rule of its own."""
    from enforce import Denied
    # Answer. Hint given: d = decide(...); audit_id = record(...); raise Denied(d["reason"], source, resource) on a deny; return dict(d, audit_id=audit_id)
    d = decide(user, source, resource, detail)
    audit_id = record(user, d["role"], point, source, resource, "allow" if d["allow"] else "deny", d["reason"], detail)
    if not d["allow"]:
        raise Denied(d["reason"], source, resource)
    return dict(d, audit_id=audit_id)

def filter_context(evidence, permitted):
    """Remove evidence the user is not entitled to before anything is composed from it. Return (kept, dropped), two lists.

    evidence    a list of Evidence. Each has .source ("metrics", "graph" or "documents") and .resource (the metric domain,
                graph area or document audience it came from)
    permitted(source, resource)   returns True when the decision point allows this user that resource
    Evidence whose .resource is empty has no entitlement recorded: drop it. Keep the order of the kept items.
    The tools already refuse what the user may not read, so in normal running nothing is dropped. This is the second line:
    it holds when a tool has a fault."""
    # Answer. Hint given: loop once; an item is kept when e.resource is non-empty and permitted(e.source, e.resource) is True
    kept, dropped = [], []
    for e in evidence:
        (kept if e.resource and permitted(e.source, e.resource) else dropped).append(e)
    return kept, dropped

QUESTION = "What was net revenue in the South region last quarter, and what notice period does the Deccan Spice Mills contract require?"
RESOURCES = [("metrics", "finance"), ("metrics", "procurement"), ("metrics", "customer"), ("graph", "network"), ("graph", "quality"),
             ("graph", "contracts"), ("graph", "customers"), ("documents", "all_staff"), ("documents", "procurement_legal")]

def main():
    import assistant, enforce, graph_tool, labkit, metrics, ops, pdp
    from model import GraphRequest
    pdp.load()
    print(f"Policy version {pdp.current_data()['version']}, decided by Open Policy Agent at {pdp.URL}\n")
    print("1. The entitlement table as the decision point answers it (every cell is one question to OPA)\n")
    users = list(pdp.users())
    labkit.table([[f"{s}: {r}"] + ["allow" if pdp.decide(u, s, r)["allow"] else "-" for u in users] for s, r in RESOURCES], ["resource"] + users)
    print("\n2. A user entitled to the metric and not to the supplier contract\n")
    since = ops.con().execute("SELECT coalesce(max(id), 0) FROM m07.audit").fetchone()[0]
    assistant.show(assistant.ask(QUESTION, "farid"))
    print("   Audit rows of that request:")
    labkit.table(ops.con().execute("SELECT point, source, resource, decision, left(reason, 60) FROM m07.audit WHERE id > %s ORDER BY id", (since,)).fetchall(),
                 ["enforcement point", "source", "resource", "decision", "reason"])
    print("\n3. The same contract, asked of the tools directly, without the assistant in front\n")
    for user in ("farid", "meera"):
        try:
            rows = graph_tool.query_graph(GraphRequest(template="contract_terms", params={"supplier": "G-SUP-0006"}), user)["rows"]
            print(f"   graph tool, {user}: {len(rows)} row, notice {rows[0]['noticeDays']} days")
        except enforce.Denied as e:
            print(f"   graph tool, {user}: denied. {e.reason}")
    for user in ("farid", "priya"):
        try:
            res = metrics.query_metric(metrics.MetricRequest(metric="net_revenue", filters={"region": ["South"], "quarter": ["FY26-27 Q2"]}), user)
            print(f"   metrics tool, {user}: {res.unit} {res.rows[0]['value']:,.0f}")
        except enforce.Denied as e:
            print(f"   metrics tool, {user}: denied. {e.reason}")
    print("\n4. Below the tools: the database itself, with the enforcement point bypassed\n")
    import psycopg
    seen = {}
    for user, sql in (("farid", "SELECT count(*) AS n FROM m07.sales_lines"), ("priya", "SELECT count(*) AS n FROM m07.sales_lines"), ("kiran", "SELECT count(*) AS n FROM m07.customer_status"), ("asha", "SELECT count(*) AS n FROM m07.customer_status")):
        try:
            seen[user] = metrics.run_as(user, sql)[0]['n']
            print(f"   as database role m07_{user}: {sql}  ->  {seen[user]:,}")
        except psycopg.errors.InsufficientPrivilege as e:
            print(f"   as database role m07_{user}: {sql}  ->  PostgreSQL: {str(e).splitlines()[0]}")
    if "kiran" in seen and "asha" in seen:
        print(f"\n   kiran sees {seen['kiran']:,} of the {seen['asha']:,} customer accounts: row-level security limits her role to the North and East regions.")
    import gdb
    code = gdb.status_without_credentials(gdb.REPO, "SELECT ?c ?n WHERE { GRAPH <" + gdb.GRAPH + "contracts> { ?c <https://example.org/veltra#noticeDays> ?n } }")
    print(f"\n   straight to GraphDB on port 7207, with no account: the contract query  ->  HTTP {code}" + (" (refused: GraphDB's own security is on)" if code == 401 else " (ANSWERED: run python setup_lab.py to switch GraphDB's security on)"))
    print("\nNext: python check.py 1")

if __name__ == "__main__":
    main()
