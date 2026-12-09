"""Capstone lab 1: the end-to-end design, read from the running system.

Run:    python cap1_readiness.py
Check:  python check.py 1

The script asks each layer of the architecture what it holds and prints the component map of your assistant: the layer,
what implements it in this lab, what it holds now, who owns it, and its state. You write readiness(), which turns the
map into the list of things that block a capstone run."""
import json, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))


def readiness(components):
    """Return the blockers of a capstone run as a list of sentences. An empty list means ready.

    components is a list of dictionaries with the keys "layer", "state" and "owner" (and others you do not need).
    A component blocks when its state is neither "ok" nor "taught", or when it has no owner (None or an empty string).
    "taught" marks a layer the course covers that this lab does not run, which is no blocker.
    Sentences, in the order of the list:
        "<layer>: state is <state>"          for the first kind
        "<layer>: no owner is named"         for the second kind (a component can produce both)"""
    # Answer. Hint given: one loop, two if statements. About six lines.
    out = []
    for c in components:
        if c["state"] not in ("ok", "taught"): out.append(f"{c['layer']}: state is {c['state']}")
        if not c["owner"]: out.append(f"{c['layer']}: no owner is named")
    return out


def components():
    import cap2_domain, docstore, embedder, gdb, graph_tool, metrics, ops, pdp, planner
    con = ops.con(); out = []
    def add(layer, built_in, impl, fn, owner):
        try: holds, state = fn(), "ok"
        except Exception as e: holds, state = f"{type(e).__name__}: {str(e)[:70]}", "FAILED"
        out.append({"layer": layer, "module": built_in, "implementation": impl, "holds": holds, "owner": owner, "state": state})
    g = json.loads((LAB / "glossary.json").read_text(encoding="utf-8"))
    add("Catalog and glossary", "2", "glossary.json, lineage.py", lambda: f"{len(g['terms'])} governed terms, {len(g.get('ambiguous_terms', []))} words marked ambiguous", "Data stewards of each domain")
    add("Master data", "2", "golden records in the warehouse's schema mdm", lambda: "{} golden suppliers and {} golden customers".format(*con.execute("SELECT (SELECT count(*) FROM mdm.golden_supplier), (SELECT count(*) FROM mdm.golden_customer)").fetchone()), "Master data management")
    add("Metrics layer", "3", "semantic_model.json, metrics.py, dbt", lambda: f"{len(metrics.model()['metrics'])} metrics over {len(metrics.model()['dimensions'])} dimensions", "Business owner of each metric")
    add("Ontology", "4", "graph/ontology.ttl, graph/shapes.ttl", lambda: f"{(LAB / 'graph' / 'ontology.ttl').read_text(encoding='utf-8').count('owl:Class')} classes, shapes validated in the pipeline", "Ontology working group")
    add("Physical graph", "4", "GraphDB, named graphs", lambda: f"{gdb.count(gdb.REPO, 'GRAPH ?g { ?s ?p ?o }', infer=False)} statements, {len(graph_tool.TEMPLATES)} governed queries", "Data Engineering")
    out.append({"layer": "Virtual graph", "module": "4", "implementation": "Ontop over the warehouse", "holds": "not run in this lab", "owner": "Data Engineering", "state": "taught"})
    add("Retrieval index", "5", "pgvector and full text in the course warehouse", lambda: "{} documents, {} chunks, embeddings {}".format(*con.execute("SELECT count(DISTINCT doc_id), count(*) FROM m08.chunks").fetchone(), embedder.describe().split(" ")[0]), "Knowledge Management")
    add("Router and composition", "6", "planner.py, assistant.py, robustness.py", lambda: f"planner: {planner.describe().split(' ')[0]}; five answer outcomes plus clarification and correction", "Assistant product team")
    add("Policy layer", "7", "Open Policy Agent, enforce.py, database roles m08_*", lambda: f"policy version {pdp.current_data()['version']}, {len(pdp.users())} users, {len(pdp.current_data()['roles'])} roles", "Information security")
    add("Audit and traces", "7", "m08.audit, m08.spans, m08.answers", lambda: "{} decisions and {} answers recorded".format(*con.execute("SELECT (SELECT count(*) FROM m08.audit), (SELECT count(*) FROM m08.answers)").fetchone()), "Assistant product team")
    st = cap2_domain.installed()
    out.append({"layer": "Your domain", "module": "8", "implementation": f"packs/{st['pack']}" if st else "packs/<name>", "holds": f"pack '{st['pack']}' installed" if st else "no pack installed yet (lab 2)", "owner": "You", "state": "ok" if st else "not installed"})
    return out

def main():
    import labkit, pdp
    pdp.load()
    comp = components()
    print("The component map of your assistant\n")
    labkit.table([[c["layer"], "Module " + c["module"], c["implementation"], c["holds"], c["owner"] or "-", c["state"]] for c in comp], ["layer", "built in", "implemented by", "holds now", "owner", "state"])
    blockers = labkit.use("cap1_readiness", "readiness")(comp)
    print("\nBlockers of a capstone run:" if blockers else "\nNo blockers: every layer answers and has an owner.")
    for b in blockers: print("  " + b)
    installed = any(c["layer"] == "Your domain" and c["state"] == "ok" for c in comp)
    print("\nYour domain is installed. Next: python lab04_pipeline.py, then lab 3." if installed else "\nNext: python check.py 1, then choose a domain (returns, rebates or loyalty) and read packs/<name>/brief.md")

if __name__ == "__main__":
    main()
