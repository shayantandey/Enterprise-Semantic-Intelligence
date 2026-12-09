"""Copy the customer status from the warehouse model into the graph, provided.   python export_customers.py

Reads m08.customer_status, writes graph/export/customers.ttl and loads it into the named graph 'customers',
replacing what was there. The graph's copy is a dependent of the warehouse model: after the model changes, the copy is
out of date until this script has run again. The pipeline's reconciliation stage catches that."""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import gdb, ops
from data import _q

PREFIXES = ("@prefix vr: <https://example.org/veltra#> . @prefix id: <https://example.org/id/> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")

def turtle():
    rows = ops.con().execute("SELECT customer_key, customer_name, region, status, definition_version FROM m08.customer_status ORDER BY 1").fetchall()
    return PREFIXES + "\n".join(f'id:{k} a vr:Customer ; rdfs:label {_q(name)} ; vr:region "{region}" ; vr:customerStatus "{status}" ; vr:definitionVersion {version} .'
                                for k, name, region, status, version in rows) + "\n", len(rows)

def export(load=True):
    text, n = turtle()
    out = LAB / "graph" / "export" / "customers.ttl"; out.parent.mkdir(exist_ok=True); out.write_text(text, encoding="utf-8")
    if load:
        gdb.clear_graph(gdb.REPO, gdb.GRAPH + "customers"); gdb.load_turtle(gdb.REPO, text, gdb.GRAPH + "customers")
        ops.loaded("graph: customers", f"{n} customer accounts from m08.customer_status")
    return n

if __name__ == "__main__":
    print(f"Exported {export()} customer accounts to graph/export/customers.ttl and loaded them into the named graph 'customers'.")
