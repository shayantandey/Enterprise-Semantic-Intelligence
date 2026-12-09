"""Prepare the lab: check Python and the packages, create the schema m05 in the course warehouse, write the policy
documents from the warehouse into corpus/ and incoming/, and download the two local models.

Run:  python setup_lab.py          (after the course warehouse is running, version 1.1.0 or later)

What it writes:
  corpus/      every Veltra document in force on 31 October 2026, the day the index is first built, one Markdown file each
  incoming/    the document version that takes effect on 1 November 2026, and withdrawn.txt with the document withdrawn that day
Both come from the warehouse schema docs (document, document_version, document_access). Running this again writes them again."""
import importlib, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
INDEX_DAY, CHANGE_DAY = "2026-10-31", "2026-11-01"
ok = True

def report(good, text, fix=""):
    global ok
    ok = ok and good
    print(("  ok    " if good else "  FAIL  ") + text + ("" if good or not fix else f"\n        -> {fix}"))

print("1. Python and packages")
report(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}", "Python 3.10 or later is needed")
for mod in ("psycopg", "openai", "fastembed", "numpy"):
    try:
        m = importlib.import_module(mod); report(True, f"{mod} {getattr(m, '__version__', '')}")
    except ImportError:
        report(False, f"{mod} is not installed", "activate the virtual environment, then: pip install -r requirements.txt")
if not ok: sys.exit("\nFix the items marked FAIL and run setup_lab.py again.")

print("2. The course warehouse")
import db
con = db.connect(wait=20)
ver, = con.execute("SHOW server_version").fetchone()
data = con.execute("SELECT obj_description('ref'::regnamespace)").fetchone()[0] or "unknown"
has_docs = con.execute("SELECT to_regclass('docs.document_version') IS NOT NULL").fetchone()[0]
report(has_docs, f"PostgreSQL {ver.split()[0]} on port 5434, warehouse data version {data}",
       "this lab needs warehouse version 1.1.0 or later, which adds the documents: in the warehouse folder run  python reset_warehouse.py")
if not has_docs: sys.exit("\nFix the items marked FAIL and run setup_lab.py again.")
con.execute("CREATE EXTENSION IF NOT EXISTS vector")
con.execute("CREATE SCHEMA IF NOT EXISTS m05")
ext, = con.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
report(True, f"pgvector {ext}; schema m05 is where the lab's index lives")

print("3. Documents from the warehouse")
FRONT = "---\ndoc_id: {0}\ntitle: {1}\nproduct: {2}\nversion: {3}\neffective_date: {4}\naudience: {5}\nstatus: current\n---\n\n{6}"
def write(folder, name, row):
    (LAB / folder).mkdir(exist_ok=True)
    (LAB / folder / name).write_text(FRONT.format(*row), encoding="utf-8")
SQL = """SELECT d.doc_id, d.title, d.subject, v.version, v.effective_from::text,
                (SELECT string_agg(role, ', ' ORDER BY role) FROM docs.document_access a WHERE a.doc_id = d.doc_id), v.body
         FROM docs.document d JOIN docs.document_version v USING (doc_id) WHERE {} ORDER BY d.doc_id"""
for old in list((LAB / "corpus").glob("*.md")) + list((LAB / "incoming").glob("*")):
    old.unlink()
current = con.execute(SQL.format("v.effective_from <= %s AND (v.effective_to IS NULL OR v.effective_to > %s)"), (INDEX_DAY, INDEX_DAY)).fetchall()
for row in current:
    write("corpus", f"{row[0]}.md", row)
changed = con.execute(SQL.format("v.effective_from = %s"), (CHANGE_DAY,)).fetchall()
for row in changed:
    write("incoming", f"{row[0]}_v{row[3]}.md", row)
gone = [r[0] for r in con.execute("SELECT doc_id FROM docs.document WHERE withdrawn_on = %s ORDER BY 1", (CHANGE_DAY,))]
(LAB / "incoming").mkdir(exist_ok=True)
(LAB / "incoming" / "withdrawn.txt").write_text("\n".join(gone) + "\n", encoding="utf-8")
report(len(current) == 30, f"{len(current)} documents in force on {INDEX_DAY} written to corpus/")
report(len(changed) == 1 and len(gone) == 1, f"incoming/: {', '.join(f'{r[0]} version {r[3]}' for r in changed)} takes effect on {CHANGE_DAY}; "
       f"{', '.join(gone)} is withdrawn that day")

print("4. Models")
import embedder
print(f"        embeddings: {embedder.describe()}" + ("" if embedder.PROVIDER == "openai" else "   (no OPENAI_API_KEY in this terminal, so the local model is used)"))
try:
    v = embedder.embed_query("What is the delivery charge?")
    report(len(v) == embedder.DIM, f"embedding call returned {len(v)} numbers")
except Exception as e:                                             # the message from the API or the download says what is wrong
    report(False, f"embedding call failed: {type(e).__name__}: {str(e)[:200]}",
           "with OpenAI: check the key and the network. To work without a key: set EMBED_PROVIDER=local and run again")
try:
    s = embedder.rerank("delivery charge", ["The delivery charge depends on the basket value after discounts.", "Stores open from 8 am to 10 pm every day."])
    report(s[0] > s[1], f"local reranker loaded (scores {s[0]:.1f} and {s[1]:.1f})")
except Exception as e:
    report(False, f"reranker failed: {type(e).__name__}: {str(e)[:200]}", "the first run downloads the model from huggingface.co, which needs internet access")

print("5. Lab files")
g = len((LAB / "gold" / "gold_set.jsonl").read_text(encoding="utf-8").splitlines())
report(g == 60, f"{g} questions in the gold set")
(LAB / "results").mkdir(exist_ok=True)
print("\nReady. Start with: python lab01_enrich.py" if ok else "\nFix the items marked FAIL and run setup_lab.py again.")
sys.exit(0 if ok else 1)
