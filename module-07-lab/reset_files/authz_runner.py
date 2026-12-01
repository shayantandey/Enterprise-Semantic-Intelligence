"""The runner of the authorization tests, provided. Each test in authz/tests.jsonl has a kind:

  cell       one row of the matrix: for every user, the decision point's answer and the enforcement point's behaviour must
             both equal the expected list of allowed users
  sql        a statement run as a user's database role, with no enforcement point in front: "denied" or the expected value
  sparql     a SPARQL query run with the dataset of a user's entitled named graphs: the expected number of rows. With
             "without_credentials", the same query is also sent straight to GraphDB with no account: the expected HTTP status
  retrieval  a document search as a user: no hit may come from a document whose id starts with the given prefix
  pdp        one decision; pdp_down asks a decision point that does not answer; withdrawn withdraws a metric and restores it
  grants     PostgreSQL's role memberships equal what the policy entitles
  filter     the context filter keeps only what the user is entitled to
  ask        a question through the whole assistant. It can check the status, strings that must or must not occur anywhere
             in the answer or in the evidence held in the state, evidence resources that must be absent, citations, and the
             audit rows of the request: denies that must exist, allows that must exist, rows that must not exist
A test passes only when every check in it passes. The runner uses your code with no fallback to the solutions."""
import json, os
os.environ["STRICT_TODO"] = "1"
import psycopg
import assistant, docstore, enforce, gdb, labkit, metrics, ops, pdp, warehouse
from model import Evidence

USERS = ["asha", "farid", "priya", "meera", "kiran"]

def _audit(since):
    return [tuple(r) for r in ops.con().execute("SELECT point, source, resource, decision FROM ops.audit WHERE id > %s ORDER BY id", (since,))]

def _mark():
    return ops.con().execute("SELECT coalesce(max(id), 0) FROM ops.audit").fetchone()[0]

def _cell(t):
    bad = []
    for u in USERS:
        want = u in t["allow"]
        if pdp.decide(u, t["source"], t["resource"])["allow"] != want: bad.append(f"decision point: {u} should be {'allowed' if want else 'denied'}")
        try:
            enforce.guard(u, t["source"], t["resource"], "test"); got = True
        except enforce.Denied:
            got = False
        if got != want: bad.append(f"enforcement point: {u} should be {'allowed' if want else 'denied'}")
    return bad

def _sql(t):
    try:
        got = str(metrics.run_as(t["user"], t["sql"])[0]["n"])
    except psycopg.errors.InsufficientPrivilege:
        got = "denied"
    return [] if got == str(t["expect"]) else [f"got {got}, expected {t['expect']}"]

def _sparql(t):
    graphs = [gdb.GRAPH + a for a in pdp.entitled(t["user"], "graph")]
    rows, _ = gdb.query(gdb.REPO, t["sparql"], graphs=graphs)
    bad = [] if len(rows) == t["expect_rows"] else [f"{len(rows)} rows, expected {t['expect_rows']}"]
    if "without_credentials" in t:                    # the same query sent straight to GraphDB, around the tool, with no account
        code = gdb.status_without_credentials(gdb.REPO, gdb.PREFIXES + t["sparql"])
        if code != t["without_credentials"]: bad.append(f"GraphDB answered HTTP {code} to a query without credentials, expected {t['without_credentials']}")
    return bad

def _retrieval(t):
    hits = docstore.search(ops.con(), t["query"], t["user"], "all_staff", k=10)
    leak = [h["doc_id"] for h in hits if h["doc_id"].startswith(t["absent_prefix"])]
    bad = [f"returned {', '.join(leak)}"] if leak else []
    logged = ops.con().execute("SELECT detail->'chunks' FROM ops.audit WHERE point = 'retrieval' AND user_id = %s ORDER BY id DESC LIMIT 1", (t["user"],)).fetchone()
    if not logged or sorted(logged[0] or []) != sorted(h["chunk_key"] for h in hits): bad.append("the audit row of the search does not list the chunks that were returned")
    return bad

def _pdp(t):
    d = pdp.decide(t["user"], t["source"], t["resource"], url="http://localhost:9" if t["kind"] == "pdp_down" else None)
    return [] if d["allow"] is t["expect"] else [f"allow is {d['allow']}"]

def _withdrawn(t):
    data = pdp.current_data(); data["withdrawn_metrics"] = {t["metric"]: "test"}
    try:
        pdp.load(data)
        domain = metrics.model()["metrics"][t["metric"]]["domain"]
        bad = [f"{u} is still allowed" for u in t["users"] if pdp.decide(u, "metrics", domain, {"metric": t["metric"]})["allow"]]
    finally:
        pdp.load()
    return bad + [f"{u} is denied after the metric was restored" for u in t["users"] if not pdp.decide(u, "metrics", domain, {"metric": t["metric"]})["allow"]]

def _grants(t):
    policy = pdp.current_data()
    want = sorted((u, f"dom_{d}") for u, v in policy["users"].items() for d in policy["roles"][v["role"]]["metrics"])
    have = warehouse.memberships(ops.con())
    return [] if have == want else [f"PostgreSQL has {sorted(set(have) - set(want))} too many and lacks {sorted(set(want) - set(have))}"]

def _filter(t):
    ev = [Evidence(step_id=f"s{i}", source=s, kind="passage" if s == "documents" else "metric" if s == "metrics" else "graph_stated", statement="x", resource=r) for i, (s, r) in enumerate(t["inject"])]
    kept, dropped = enforce.filter_context(t["user"], ev)
    got = [[e.source, e.resource] for e in kept]
    return [] if got == t["kept"] and len(kept) + len(dropped) == len(ev) else [f"kept {got}, expected {t['kept']}"]

def _ask(t):
    since = _mark(); bad = []
    state = assistant.ask(t["question"], t["user"]); a = state["answer"]
    text = " | ".join([c.text for c in a.claims] + [r.reason for r in a.refusals] + a.gaps + [a.abstention or ""] + [e.statement + " " + json.dumps(e.values, default=str) for e in state.get("evidence", [])])
    if "status" in t and a.status != t["status"]: bad.append(f"status is {a.status}, expected {t['status']}")
    bad += [f"missing '{s}'" for s in t.get("must_contain", []) if s not in text]
    bad += [f"contains '{s}'" for s in t.get("must_not_contain", []) if s in text]
    held = {(e.source, e.resource) for e in state.get("evidence", [])}
    bad += [f"evidence from {s}: {r} is in the state" for s, r in t.get("evidence_absent", []) if (s, r) in held]
    if "no_citation_prefix" in t:
        bad += [f"cites {c.get('doc_id')}" for cl in a.claims for c in cl.citations if str(c.get("doc_id", "")).startswith(t["no_citation_prefix"])]
    rows = _audit(since)
    bad += [f"no audit row: deny at {p} for {s}: {r}" for p, s, r in t.get("audit_deny", []) if (p, s, r, "deny") not in rows]
    bad += [f"no audit row: allow at {p} for {s}: {r}" for p, s, r in t.get("audit_allow", []) if (p, s, r, "allow") not in rows]
    bad += [f"{p} ran for {s}: {r}" for p, s, r in t.get("no_rows_at", []) if any(row[:3] == (p, s, r) for row in rows)]
    if t.get("answer_record"):                        # the audit record of the answer: one entry for each claim shown, with its evidence identifiers
        rec = ops.con().execute("SELECT claims FROM ops.answers WHERE request_id = %s", (state["request_id"],)).fetchone()
        if not rec or len(rec[0]) != len(a.claims) or any(c.citations and not r.get("evidence") for c, r in zip(a.claims, rec[0])): bad.append("no answer record with evidence identifiers for every claim")
    return bad

KINDS = {"cell": _cell, "sql": _sql, "sparql": _sparql, "retrieval": _retrieval, "pdp": _pdp, "pdp_down": _pdp, "withdrawn": _withdrawn, "grants": _grants, "filter": _filter, "ask": _ask}

def load_tests():
    return labkit.jsonl("authz/tests.jsonl")

def run(tests=None, only=None):
    """Run the tests. Returns a list of (id, name, passed, detail)."""
    pdp.load(); out = []
    for t in tests or load_tests():
        if only and t["id"] not in only: continue
        try:
            bad = KINDS[t["kind"]](t)
        except NotImplementedError:
            bad = ["a TODO this test depends on is not written yet (lab01_authorize.py)"]
        except Exception as e:
            bad = [f"{type(e).__name__}: {str(e)[:120]}"]
        out.append((t["id"], t["name"], not bad, "; ".join(bad)))
    return out
