"""Build the sources, the policy decision point and the pipeline tools, and check that the lab can run. Run it after 'docker compose up -d' and 'pip install -r requirements.txt'.

Run:  python setup_lab.py            add --rebuild to load the warehouse, the graph and the document index again"""
import importlib, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
ok = True

def report(good, text, fix=""):
    global ok
    ok = ok and good
    print(("  ok    " if good else "  FAIL  ") + text + ("" if good or not fix else f"\n        -> {fix}"))

print("1. Python and packages")
report(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}", "Python 3.10 or later is needed")
DIST = {"dbt.version": "dbt-core"}          # the import name and the package name differ for dbt
for mod in ("langgraph", "pydantic", "psycopg", "openai", "fastembed", "dbt.version", "pyshacl"):
    try:
        importlib.import_module(mod); from importlib.metadata import version; report(True, f"{DIST.get(mod, mod)} {version(DIST.get(mod, mod))}")
    except ImportError as e:
        if "DLL load failed" in str(e):
            report(False, f"{mod} is installed but cannot load: {e}", "install the Microsoft Visual C++ Redistributable 2015-2022 (x64) from https://aka.ms/vs/17/release/vc_redist.x64.exe, open a new terminal, activate .venv and run setup_lab.py again")
        else:
            report(False, f"{mod} cannot be imported: {e}", "activate the virtual environment, then: pip install -r requirements.txt")
if not ok: sys.exit("\nFix the items marked FAIL and run setup_lab.py again.")

rebuild = "--rebuild" in sys.argv
print("2. PostgreSQL: warehouse, audit tables and database roles (port 5438)")
import docstore, ops, warehouse
con = docstore.connect(wait=30)
ops.setup()
if rebuild or not con.execute("SELECT to_regclass('wh.invoices')").fetchone()[0]:
    warehouse.build(con); ops.loaded("warehouse", "schema wh loaded from data.py")
n, = con.execute("SELECT count(*) FROM wh.invoices").fetchone(); c, = con.execute("SELECT count(*) FROM wh.dim_customer").fetchone()
pgv = con.execute("SHOW server_version").fetchone()[0].split()[0]
report(n == 480 and c == 60, f"PostgreSQL {pgv}: {n} invoices, {c} customers, {len(warehouse.memberships(con))} grants of a domain role to a user")

print("3. Policy decision point (Open Policy Agent, port 8188)")
import json, pdp, urllib.request
try:
    pdp.load()
    v = json.loads(urllib.request.urlopen(pdp.URL + "/health", timeout=5).read() or b"{}") is not None
    d = pdp.decide("farid", "graph", "contracts")
    report(d["allow"] is False and d["role"] == "finance_analyst", f"OPA answers: policy version {d['policy_version']}, farid on graph: contracts is a deny")
except pdp.PolicyError as e:
    report(False, str(e), "correct policy/authz.rego at the line OPA names, then run setup_lab.py again")

print("4. dbt: the customer status model and its tests")
import run_dbt
from importlib.metadata import version as _v
if rebuild or not con.execute("SELECT to_regclass('analytics.customer_status')").fetchone()[0]:
    code, out = run_dbt.run(["build"], quiet=True)
    if code != 0: print("\n".join("        " + l for l in out.splitlines()[-14:]))
    ops.loaded("dbt: customer_status", "built by dbt")
row = con.execute("SELECT count(*), count(*) FILTER (WHERE status = 'active'), max(definition_version) FROM analytics.customer_status").fetchone() if con.execute("SELECT to_regclass('analytics.customer_status')").fetchone()[0] else (0, 0, 0)
report(row[0] == 60, f"dbt-core {_v('dbt-core')}, dbt-postgres {_v('dbt-postgres')}: analytics.customer_status has {row[0]} customers, {row[1]} active under definition version {row[2]}",
       "python run_dbt.py build   shows what dbt reports")

print("5. Supply graph (GraphDB, port 7208)")
import data, export_customers, gdb
v = gdb.wait_until_ready()
gdb.secure()                                               # GraphDB's own access control: on, with one service account for the graph tool
if rebuild: gdb.delete_repository(gdb.REPO)
if gdb.REPO not in gdb.repositories():
    gdb.create_repository(LAB / "graph" / "supply-repo.ttl")
    gdb.load_turtle(gdb.REPO, LAB / "graph" / "ontology.ttl")
    for name, turtle in data.graph_turtle().items():
        gdb.load_turtle(gdb.REPO, turtle, gdb.GRAPH + name); ops.loaded(f"graph: {name}", "loaded from data.py")
    gdb.materialise_inferred(gdb.REPO, ["ph:suppliesPlant", "ph:suppliesComponent"], gdb.GRAPH + "network")      # inferred relationships get a home graph
    (LAB / "entity_index.json").unlink(missing_ok=True)
if not gdb.ask(gdb.REPO, "GRAPH g:customers { ?c a ph:Customer }", infer=False) and con.execute("SELECT to_regclass('analytics.customer_status')").fetchone()[0]:
    export_customers.export()                              # the customers graph is a copy of the warehouse model
stated = gdb.count(gdb.REPO, "?s ?p ?o", infer=False); named = gdb.count(gdb.REPO, "GRAPH ?g { ?s ?p ?o } FILTER(STRSTARTS(STR(?g), 'https://example.org/graph/'))", infer=False); inferred = gdb.count(gdb.REPO, "GRAPH g:network { ?s ph:suppliesPlant ?o }", infer=False)
graphs = sorted(r["g"].rsplit("/", 1)[-1] for r in gdb.query(gdb.REPO, "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }", infer=False)[0] if r["g"].startswith(gdb.GRAPH))
pack_graphs = [g for g in graphs if g in ("returns", "rebates", "accounts")]      # a domain pack installed in lab 2 adds one graph and one document
report(inferred > 0 and len(graphs) - len(pack_graphs) == 4 and len(pack_graphs) <= 1, f"GraphDB {v}, repository '{gdb.REPO}': {named} statements in the named graphs {', '.join(graphs)} and {stated - named} of the ontology outside them; {inferred} inferred 'supplies plant' relationships copied into network")
code = gdb.status_without_credentials(gdb.REPO, "SELECT * WHERE { ?s ?p ?o } LIMIT 1")
report(code == 401, f"GraphDB security is on: a query without the service account is refused (HTTP {code})", "run python setup_lab.py again; if it stays, docker compose down -v and start over")
import graph_tool
report(("plant", "PL-AHM") == graph_tool.entity_index().get("plant a"), f"entity index: {len(graph_tool.entity_index())} names and aliases, 'Plant A' is PL-AHM")

print("6. Policy documents (pgvector in the same PostgreSQL)")
import embedder
exists = con.execute("SELECT to_regclass('chunks')").fetchone()[0]
dim = exists and con.execute("SELECT atttypmod FROM pg_attribute WHERE attrelid = 'chunks'::regclass AND attname = 'embedding'").fetchone()[0]
print(f"        embeddings: {embedder.describe()}" + ("" if embedder.PROVIDER == "openai" else "   (no OPENAI_API_KEY in this terminal, so the local model is used)"))
try:
    if rebuild or not exists or dim != embedder.DIM:
        docstore.build_index(con); ops.loaded("document index", "built from docs/")
    n, d = con.execute("SELECT count(*), count(DISTINCT doc_id) FROM chunks").fetchone()
    vecv = con.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
    report(d == 11 + len(pack_graphs), f"pgvector {vecv}: {d} documents, {n} chunks indexed" + (f" (one of them the standard of the domain pack '{pack_graphs[0]}')" if pack_graphs else ""))
except Exception as e:
    report(False, f"indexing failed: {type(e).__name__}: {str(e)[:200]}", "with OpenAI: check the key and the network. To work without a key: set EMBED_PROVIDER=local and run again")

print("7. Planner and pipeline tools")
import planner
print(f"        planner: {planner.describe()}")
bad = planner.strict_schema_problems()
report(not bad, "the plan schema for the model planner is closed and has every field required" if not bad else f"plan schema: {bad[0]}")
try:
    import pyshacl; report(True, f"pyshacl {_v('pyshacl')}")
except ImportError as e:
    report(False, f"pyshacl cannot be imported: {e}", "activate the virtual environment, then: pip install -r requirements.txt")
print("\nReady. Start with: python cap1_readiness.py" if ok else "\nFix the items marked FAIL and run setup_lab.py again.")
sys.exit(0 if ok else 1)
