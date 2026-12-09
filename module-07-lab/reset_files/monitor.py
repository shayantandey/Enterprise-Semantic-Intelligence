"""The operations monitor, provided.   python monitor.py

It measures what the service level objectives in ops/slo.json promise: how old each asset is, whether the document
index is in step with the files, how long requests take, and whether the services answer. A production monitor runs on a
schedule and raises an alert. This one prints a table."""
import json, sys, urllib.request
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import docstore, gdb, labkit, ops, pdp, warehouse

def _real_decision():
    """A process that is up with no policy loaded answers its health check and denies everything, so the probe asks a
    decision whose answer is known: the executive may read the documents for all staff."""
    d = pdp.decide("asha", "documents", "all_staff", url=pdp.URL)          # url given: ask what is loaded now, without loading the policy first
    if not d["allow"]: raise RuntimeError(d["reason"])

def status(ok):
    return "no data" if ok is None else "met" if ok else "MISSED"

def report():
    """Returns a list of (objective, measured, target, met). met is None when there was nothing to measure."""
    slo = json.loads((LAB / "ops" / "slo.json").read_text(encoding="utf-8")); con = ops.con(); rows = []
    ages = {a: float(h) for a, h in con.execute("SELECT asset, extract(epoch FROM now() - loaded_at) / 3600 FROM m07.loads")}
    for asset, limit in slo["freshness_hours"].items():
        age = ages.get(asset)
        rows.append((f"freshness: {asset}", "never loaded" if age is None else f"{age:.1f} hours old", f"at most {limit} hours", age is not None and age <= limit))
    drift = docstore.out_of_sync(con)
    rows.append(("index synchronisation", f"{len(drift)} documents out of step" + (f": {', '.join(drift)}" if drift else ""), f"{slo['index_out_of_step_documents']} documents", len(drift) <= slo["index_out_of_step_documents"]))
    p95 = lambda xs: xs[min(len(xs) - 1, -(-95 * len(xs) // 100) - 1)] if xs else None
    for kind, cond in (("single", "= 0"), ("composed", "> 0")):
        ms = sorted(float(r[0]) for r in con.execute(f"""SELECT s.ms FROM m07.spans s WHERE s.node = 'request' AND s.at > now() - interval '24 hours'
            AND (SELECT count(*) FROM m07.audit a WHERE a.request_id = s.request_id AND a.point = 'composition') {cond}"""))
        v = p95(ms)
        rows.append((f"latency, {kind}, 95th percentile", "no requests in the last 24 hours" if v is None else f"{v / 1000:.2f} seconds over {len(ms)} requests", f"under {slo['latency_p95_seconds'][kind]} seconds", None if v is None else v / 1000 < slo["latency_p95_seconds"][kind]))
    def up(name, fn):
        try:
            fn(); return (f"availability now: {name}", "answers", "answers", True)
        except Exception as e:
            return (f"availability now: {name}", f"no answer ({type(e).__name__})", "answers", False)
    rows.append(up("PostgreSQL", lambda: con.execute("SELECT 1")))
    rows.append(up("GraphDB", lambda: gdb.repositories()))
    rows.append(up("Open Policy Agent", lambda: _real_decision()))
    policy = pdp.current_data()
    want = sorted((u, f"dom_{d}") for u, v in policy["users"].items() for d in policy["roles"][v["role"]]["metrics"])
    have = warehouse.memberships(con)
    rows.append(("policy and database grants", "agree" if have == want else f"differ in {len(set(have) ^ set(want))} grants", "agree", have == want))
    w = policy.get("withdrawn_metrics", {})
    rows.append(("withdrawn metrics", ", ".join(w) or "none", "none outside an incident", not w))
    return rows

if __name__ == "__main__":
    rows = report()
    labkit.table([[o, m, t, status(ok)] for o, m, t, ok in rows], ["objective", "measured", "target", "status"])
    print(f"\n{sum(1 for r in rows if r[3])} of {len(rows)} objectives met, {sum(1 for r in rows if r[3] is False)} missed, {sum(1 for r in rows if r[3] is None)} without data.")
