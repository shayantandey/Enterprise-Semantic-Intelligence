"""Build the lab's part of the course warehouse, the graph, the policy decision point and the pipeline tools, and check
that the lab can run. Run it after the course warehouse is up, 'docker compose up -d' in this folder and
'pip install -r requirements.txt'.

Run:  python setup_lab.py            add --rebuild to create schema m08, the graph and the document index again"""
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
for mod in ("langgraph", "pydantic", "psycopg", "openai", "fastembed", "dbt.version", "pyshacl", "cryptography"):
    try:
        importlib.import_module(mod); from importlib.metadata import version; report(True, f"{DIST.get(mod, mod)} {version(DIST.get(mod, mod))}")
    except ImportError as e:
        if "DLL load failed" in str(e):
            report(False, f"{mod} is installed but cannot load: {e}", "install the Microsoft Visual C++ Redistributable 2015-2022 (x64) from https://aka.ms/vs/17/release/vc_redist.x64.exe, open a new terminal, activate .venv and run setup_lab.py again")
        else:
            report(False, f"{mod} cannot be imported: {e}", "activate the virtual environment, then: pip install -r requirements.txt")
if not ok: sys.exit("\nFix the items marked FAIL and run setup_lab.py again.")

rebuild = "--rebuild" in sys.argv
print("2. Course warehouse (PostgreSQL, port 5434): the lab's views, audit tables and database roles in schema m08")
import ops, warehouse, wh
con = wh.connect(wait=20)
pgv = con.execute("SHOW server_version").fetchone()[0].split()[0]
has_docs = con.execute("SELECT to_regclass('docs.document_version')").fetchone()[0] is not None
report(has_docs, f"PostgreSQL {pgv}, warehouse with the schema docs (data version 1.1.0 or later)",
       "the warehouse is older than 1.1.0: in the repository's warehouse folder run python reset_warehouse.py")
if not has_docs: sys.exit("\nFix the items marked FAIL and run setup_lab.py again.")
if rebuild:
    con.execute("DROP SCHEMA IF EXISTS m08 CASCADE")
if not con.execute("SELECT to_regclass('m08.sales_lines')").fetchone()[0]:
    warehouse.build(con)
ops.setup()
if rebuild or not con.execute("SELECT 1 FROM m08.loads WHERE asset = 'warehouse'").fetchone():
    ops.loaded("warehouse", "views of schema m08 over the course warehouse")
n, = con.execute("SELECT count(*) FROM m08.sales_lines").fetchone(); c, = con.execute("SELECT count(*) FROM m08.customer_accounts").fetchone()
report(c == 3064 and len(warehouse.memberships(con)) == 7, f"PostgreSQL {pgv}: {n:,} sales lines, {c:,} customer accounts, {len(warehouse.memberships(con))} grants of a domain role to a user")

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
if rebuild or not con.execute("SELECT to_regclass('m08.customer_status')").fetchone()[0]:
    code, out = run_dbt.run(["build"], quiet=True)
    if code != 0: print("\n".join("        " + l for l in out.splitlines()[-14:]))
    ops.loaded("dbt: customer_status", "built by dbt")
row = con.execute("SELECT count(*), count(*) FILTER (WHERE status = 'active'), max(definition_version) FROM m08.customer_status").fetchone() if con.execute("SELECT to_regclass('m08.customer_status')").fetchone()[0] else (0, 0, 0)
report(row[0] == 3064, f"dbt-core {_v('dbt-core')}, dbt-postgres {_v('dbt-postgres')}: m08.customer_status has {row[0]:,} customer accounts, {row[1]:,} active under definition version {row[2]}",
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
    gdb.materialise_inferred(gdb.REPO, ["vr:suppliesPlant", "vr:suppliesIngredient"], gdb.GRAPH + "network")      # inferred relationships get a home graph
    (LAB / "entity_index.json").unlink(missing_ok=True)
if not gdb.ask(gdb.REPO, "GRAPH g:customers { ?c a vr:Customer }", infer=False) and con.execute("SELECT to_regclass('m08.customer_status')").fetchone()[0]:
    export_customers.export()                              # the customers graph is a copy of the warehouse model
stated = gdb.count(gdb.REPO, "?s ?p ?o", infer=False); named = gdb.count(gdb.REPO, "GRAPH ?g { ?s ?p ?o } FILTER(STRSTARTS(STR(?g), 'https://example.org/graph/'))", infer=False); inferred = gdb.count(gdb.REPO, "GRAPH g:network { ?s vr:suppliesPlant ?o }", infer=False)
graphs = sorted(r["g"].rsplit("/", 1)[-1] for r in gdb.query(gdb.REPO, "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }", infer=False)[0] if r["g"].startswith(gdb.GRAPH))
pack_graphs = [g for g in graphs if g in ("returns", "rebates", "loyalty")]      # a domain pack installed in lab 2 adds one graph and one document
report(inferred > 0 and len(graphs) - len(pack_graphs) == 4 and len(pack_graphs) <= 1, f"GraphDB {v}, repository '{gdb.REPO}': {named} statements in the named graphs {', '.join(graphs)} and {stated - named} of the ontology outside them; {inferred} inferred 'supplies plant' relationships copied into network")
code = gdb.status_without_credentials(gdb.REPO, "SELECT * WHERE { ?s ?p ?o } LIMIT 1")
report(code == 401, f"GraphDB security is on: a query without the service account is refused (HTTP {code})", "run python setup_lab.py again; if it stays, docker compose down -v and start over")
import graph_tool
report(("plant", "PL-NSK") == graph_tool.entity_index().get("nashik plant"), f"entity index: {len(graph_tool.entity_index())} names and aliases, 'Nashik plant' is PL-NSK")

print("6. Policy documents (pgvector in the warehouse, schema m08)")
import docstore, embedder
exists = con.execute("SELECT to_regclass('m08.chunks')").fetchone()[0]
dim = exists and con.execute("SELECT atttypmod FROM pg_attribute WHERE attrelid = 'm08.chunks'::regclass AND attname = 'embedding'").fetchone()[0]
print(f"        embeddings: {embedder.describe()}" + ("" if embedder.PROVIDER == "openai" else "   (no OPENAI_API_KEY in this terminal, so the local model is used)"))
try:
    if rebuild or not exists or dim != embedder.DIM:
        docstore.build_index(con); ops.loaded("document index", "built from docs/")
    n, d = con.execute("SELECT count(*), count(DISTINCT doc_id) FROM m08.chunks").fetchone()
    vecv = con.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
    report(d == 12 + len(pack_graphs), f"pgvector {vecv}: {d} documents ({d - len(docstore.WAREHOUSE_DOCS)} from docs/, {len(docstore.WAREHOUSE_DOCS)} from the warehouse), {n} chunks indexed"
           + (f"; one of them is the standard of the domain pack '{pack_graphs[0]}'" if pack_graphs else ""))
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
