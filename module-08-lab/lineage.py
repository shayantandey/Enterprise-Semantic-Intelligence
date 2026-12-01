"""Lineage of the lab's semantic assets, provided: which asset depends on which.

Three kinds of edge are DISCOVERED from the tools themselves, so they cannot go stale:
  glossary term -> metric         from the glossary_term each metric declares in semantic_model.json
  warehouse model -> metric       from the tables a metric's SQL reads
  source table -> model -> test   from dbt's manifest (dbt/target/manifest.json), which dbt writes on every run
The rest are RECORDED by hand in lineage_recorded.json, as they would be in a catalog: a tool cannot see that a policy
document quotes a definition or that an export script copies a model into the graph. Recorded edges are the ones that
are forgotten, which is why the pipeline also checks every dependent for agreement (consistency())."""
import json, re
from pathlib import Path
import metrics

LAB = Path(__file__).resolve().parent

def assets_and_edges():
    """Returns (assets, edges). assets: {id: {"kind", "name", "owner", "found"}}; edges: list of (upstream id, downstream id, how found)."""
    assets, edges = {}, []
    def add(i, kind, name, owner, found): assets.setdefault(i, {"kind": kind, "name": name, "owner": owner, "found": found})
    glossary = json.loads((LAB / "glossary.json").read_text(encoding="utf-8"))["terms"]
    for tid, t in glossary.items(): add(tid, "glossary term", t["name"], t["owner"], "glossary.json")
    for name, m in metrics.model()["metrics"].items():
        add(f"metric:{name}", "metric", m["label"], m["owner"], "semantic_model.json")
        edges.append((m["glossary_term"], f"metric:{name}", "discovered: the metric declares its glossary term"))
        for table in sorted(set(re.findall(r"\b(analytics\.\w+)", m["base"]))):
            add(f"model:{table}", "warehouse model", table, "Data Engineering", "dbt")
            edges.append((f"model:{table}", f"metric:{name}", "discovered: the metric's SQL reads the model"))
    manifest = LAB / "dbt" / "target" / "manifest.json"
    if manifest.exists():
        man = json.loads(manifest.read_text(encoding="utf-8"))
        ident = lambda uid: (f"model:analytics.{uid.split('.')[-1]}" if uid.startswith("model.") else f"source:wh.{uid.split('.')[-1]}" if uid.startswith("source.") else f"dbt test:{uid.split('.')[2][:48]}")
        for uid, node in man["nodes"].items():
            if node["resource_type"] not in ("model", "test"): continue
            add(ident(uid), "warehouse model" if node["resource_type"] == "model" else "dbt test", node["name"][:60], "Data Engineering", "dbt manifest")
            for up in node["depends_on"]["nodes"]:
                if up.startswith("source."): add(ident(up), "source table", "wh." + up.split(".")[-1], "Data Engineering", "dbt manifest")
                edges.append((ident(up), ident(uid), "discovered: dbt manifest"))
    recorded = json.loads((LAB / "lineage_recorded.json").read_text(encoding="utf-8"))
    for a in recorded["assets"]: add(a["id"], a["kind"], a["name"], a["owner"], "recorded by hand")
    edges += [(e["from"], e["to"], "recorded by hand: " + e["why"]) for e in recorded["edges"]]
    return assets, sorted(set(edges))

def consistency():
    """Does every dependent of the term 'Active customer' agree with the glossary? Returns a list of (asset, what it says, agrees)."""
    import yaml
    import docstore, gdb, ops
    term = json.loads((LAB / "glossary.json").read_text(encoding="utf-8"))["terms"]["GT-ACTIVECUST"]
    v, window = term["version"], term["window_quarters"]; words = {4: "four", 2: "two", 3: "three", 1: "one"}.get(window, str(window))
    out = [("glossary.json: GT-ACTIVECUST", f"version {v}, window {window} quarters, '{term['definition']}'", f"last {words} complete quarters" in term["definition"])]
    dv = yaml.safe_load((LAB / "dbt" / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
    out.append(("dbt/dbt_project.yml: vars", f"window {dv['active_window_quarters']}, version {dv['active_definition_version']}", dv["active_window_quarters"] == window and dv["active_definition_version"] == v))
    con = ops.con()
    built = con.execute("SELECT max(definition_version), min(definition_version) FROM analytics.customer_status").fetchone()
    out.append(("warehouse model analytics.customer_status", f"built under version {built[0]}", built[0] == v == built[1]))
    for name in ("active_customers", "active_customer_share"):
        m = metrics.model()["metrics"][name]
        ok = m["version"] == v and (name != "active_customers" or f"last {words} complete quarters" in m["description"])
        out.append((f"semantic_model.json: {name}", f"version {m['version']}, '{m['description']}'", ok))
    meta, chunks = docstore.parse(LAB / "docs" / "STD-CUST-STATUS.md")
    out.append(("docs/STD-CUST-STATUS.md", f"version {meta['version']}", meta["version"] == v and f"last {words} complete quarters" in chunks[0]["text"]))
    idx = con.execute("SELECT version FROM doc_index WHERE doc_id = 'STD-CUST-STATUS'").fetchone()
    out.append(("document index: STD-CUST-STATUS", f"version {idx[0] if idx else 'missing'}; " + ("in step with docs/" if not docstore.out_of_sync(con) else "out of step: " + ", ".join(docstore.out_of_sync(con))), bool(idx) and idx[0] == v and not docstore.out_of_sync(con)))
    rows, _ = gdb.query(gdb.REPO, "SELECT DISTINCT ?v WHERE { GRAPH g:customers { ?c ph:definitionVersion ?v } }", infer=False)
    gv = sorted(r["v"] for r in rows)
    out.append(("graph: named graph customers", f"statuses computed under version {', '.join(gv) or 'none'}", gv == [str(v)]))
    return out
