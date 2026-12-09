"""Capstone lab 2: add your domain. The installer and verifier of a domain pack, provided.

    python cap2_domain.py returns          install and verify the pack in packs/returns  (also: rebates, loyalty)
    python cap2_domain.py returns --worked install the worked pack from solutions/packs/returns
    python cap2_domain.py --remove         take the installed pack out again
    python cap2_domain.py --status         which pack is installed

A pack adds one governed term, one metric, one policy document, one named graph with one query, and the entitlements for
them. You complete the pack's files (read packs/<name>/brief.md). This script then does what a release pipeline does:
it refuses a pack with open TODOs, merges the pack into the lab's governed files, applies it to the three stores, and
verifies it against the owner's control values, your development questions and your authorization tests.
Check:  python check.py 2"""
import importlib, json, shutil, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
PACKS = ("returns", "rebates", "loyalty")
STATE = LAB / "results" / "pack.json"
CORE = ("glossary.json", "semantic_model.json", "policy/data.json")

def _read(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def _write(p, obj): Path(p).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

def installed():
    return _read(STATE) if STATE.exists() else None

def open_todos(folder):
    """The pack's files that still hold a TODO, with a word on each."""
    out = []
    for name in ("pack.json", "query.rq", "questions.jsonl", "authz_tests.jsonl"):
        text = (folder / name).read_text(encoding="utf-8")
        n = text.count("TODO")
        if n: out.append(f"{name}: {n} TODO{'s' if n > 1 else ''} left")
    return out

def remove(quiet=False):
    """Take the installed pack out: the governed files go back to their state before the install, and the pack's document,
    query and named graph are removed."""
    import docstore, gdb, ops, pdp, warehouse
    st = installed()
    if not st:
        if not quiet: print("No pack is installed.")
        return
    for rel in CORE:
        shutil.copy2(LAB / "results" / "before_pack" / rel.replace("/", "__"), LAB / rel)
    (LAB / "docs" / f"{st['doc_id']}.md").unlink(missing_ok=True)
    (LAB / "graph" / "queries" / f"{st['query']}.rq").unlink(missing_ok=True)
    gdb.clear_graph(gdb.REPO, gdb.GRAPH + st["domain"])
    con = ops.con()
    role = f"{warehouse.PREFIX}dom_{st['domain']}"
    if con.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():       # the pack's group role goes too, or the grants would no longer agree with the policy
        con.execute(f"DROP OWNED BY {role}"); con.execute(f"DROP ROLE {role}")
    warehouse.sync_grants(con); pdp.load(); docstore.build_index(con); ops.loaded("document index", "pack removed")
    STATE.unlink()
    if not quiet: print(f"Pack '{st['pack']}' removed. The governed files are as they were before the install.")

def install(name, folder):
    import docstore, gdb, graph_tool, ops, pdp, warehouse
    pack = _read(folder / "pack.json"); dom = pack["domain"]
    keep = LAB / "results" / "before_pack"; keep.mkdir(parents=True, exist_ok=True)
    for rel in CORE: shutil.copy2(LAB / rel, keep / rel.replace("/", "__"))
    g = _read(LAB / "glossary.json"); term = dict(pack["term"]); tid = term.pop("id"); g["terms"][tid] = term
    for word, phrases in pack.get("disambiguates", {}).items():          # a new governed meaning of a word the glossary lists as ambiguous
        for entry in g.get("ambiguous_terms", []):
            if entry["term"] == word: entry["unless"] += [p for p in phrases if p not in entry["unless"]]
    _write(LAB / "glossary.json", g)
    m = _read(LAB / "semantic_model.json"); metric = dict(pack["metric"]); mname = metric.pop("name"); m["metrics"][mname] = metric; _write(LAB / "semantic_model.json", m)
    pol = _read(LAB / "policy" / "data.json"); pol.setdefault("domains", {})[dom] = pack["tables"]
    for source in ("metrics", "graph"):
        for role in pack["roles"][source]:
            if role not in pol["roles"]: raise SystemExit(f"pack.json: '{role}' is not a role in policy/data.json. Roles: {', '.join(pol['roles'])}")
            if dom not in pol["roles"][role][source]: pol["roles"][role][source].append(dom)
    _write(LAB / "policy" / "data.json", pol)
    shutil.copy2(LAB / "packs" / name / pack["document"]["file"], LAB / "docs" / f"{pack['document']['doc_id']}.md")
    shutil.copy2(folder / "query.rq", LAB / "graph" / "queries" / f"{pack['graph']['query']}.rq")
    _write(STATE, {"pack": name, "domain": dom, "metric": mname, "term": tid, "doc_id": pack["document"]["doc_id"], "query": pack["graph"]["query"], "worked": folder.parent.parent.name == "solutions"})
    con = ops.con(); held = warehouse.sync_grants(con); pdp.load()
    gdb.clear_graph(gdb.REPO, gdb.GRAPH + dom); gdb.load_turtle(gdb.REPO, LAB / "packs" / name / pack["graph"]["file"], gdb.GRAPH + dom); ops.loaded(f"graph: {dom}", f"pack {name}")
    n = docstore.build_index(con); ops.loaded("document index", f"pack {name}")
    graph_tool.TEMPLATES.clear(); graph_tool.TEMPLATES.update(graph_tool._load())
    print(f"Installed: term {tid}, metric {mname}, domain '{dom}' on {', '.join(pack['tables'])}, document {pack['document']['doc_id']} ({n} chunks indexed in all), named graph g:{dom}, query {pack['graph']['query']}.")
    print(f"Entitled: metrics {', '.join(pack['roles']['metrics'])}; graph {', '.join(pack['roles']['graph'])}. Database grants synchronised ({sum(1 for _, r in held if r == 'dom_' + dom)} users hold {warehouse.PREFIX}dom_{dom}).")
    return pack, mname

def verify(name, folder, pack, mname):
    """Returns a list of (what, passed, detail)."""
    import authz_runner, gdb, labkit, metrics, validate
    from model import MetricRequest
    out = []
    approved = _read(LAB / "packs" / name / "approved.json")
    try:
        got = [round(metrics.compute_for_pipeline(MetricRequest(**a["request"]))[0]["value"], 1) for a in approved["values"]]
        want = [a["value"] for a in approved["values"]]
        out.append(("metric equals the owner's three control values", got == want, f"yours {got}, approved {want}"))
    except Exception as e:
        out.append(("metric equals the owner's three control values", False, f"the SQL failed: {str(e).splitlines()[0][:160]}"))
    try:
        t = importlib.import_module("graph_tool").TEMPLATES[pack["graph"]["query"]]
        rows, _ = gdb.query(gdb.REPO, t["sparql"], graphs=[gdb.GRAPH + pack["domain"]])
        out.append(("graph query returns the approved number of rows", len(rows) == approved["graph_rows"], f"{len(rows)} rows, approved {approved['graph_rows']}"))
    except Exception as e:
        out.append(("graph query returns the approved number of rows", False, f"the SPARQL failed: {str(e).splitlines()[0][:160]}"))
    qs = labkit.jsonl(str(folder.relative_to(LAB) / "questions.jsonl")); rows = []
    for item in qs:
        try: rows.append(validate.judge(item)[0])
        except Exception as e: rows.append({"qid": item.get("qid", "?"), "ok": False, "status": f"{type(e).__name__}: {str(e)[:80]}"})
    bad = [f"{r['qid']} ({r['status']})" for r in rows if not r["ok"]]
    out.append(("at least five development questions, all as expected", len(qs) >= 5 and not bad, f"{len(qs) - len(bad)} of {len(qs)} as expected" + (f"; not as expected: {', '.join(bad)}" if bad else "")))
    cats = {q.get("category") for q in qs}
    out.append(("the questions cover a metric, a document, a graph and an authorization case", {"metric", "document", "graph", "authorization"} <= cats, f"categories: {', '.join(sorted(c for c in cats if c))}"))
    tests = labkit.jsonl(str(folder.relative_to(LAB) / "authz_tests.jsonl"))
    res = authz_runner.run(tests=tests) if tests else []
    failed = [f"{r[0]}: {r[3]}" for r in res if not r[2]]
    kinds = {t.get("kind") for t in tests}
    out.append(("two authorization tests, a cell test and an ask test, both passing", len(tests) >= 2 and {"cell", "ask"} <= kinds and not failed, f"{len(res) - len(failed)} of {len(res)} pass" + (f"; {'; '.join(failed)}" if failed else "")))
    return out

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--status" in sys.argv:
        st = installed(); print(f"Installed pack: {st['pack']}{' (worked version)' if st.get('worked') else ''}" if st else "No pack is installed."); return
    if "--remove" in sys.argv:
        remove(); return
    if len(args) != 1 or args[0] not in PACKS:
        sys.exit(f"Usage: python cap2_domain.py <pack> [--worked]     packs: {', '.join(PACKS)}\n       python cap2_domain.py --remove | --status")
    name = args[0]; folder = (LAB / "solutions" / "packs" / name) if "--worked" in sys.argv else (LAB / "packs" / name)
    todo = open_todos(folder)
    if todo:
        print(f"The pack '{name}' is not finished, so nothing was installed:"); [print("  " + t) for t in todo]
        print(f"Read packs/{name}/brief.md. The worked pack is in solutions/packs/{name}."); sys.exit(1)
    st = installed()
    if st and st["pack"] != name:
        sys.exit(f"The pack '{st['pack']}' is installed. One domain at a time: run  python cap2_domain.py --remove  first.")
    if st: remove(quiet=True)
    pack, mname = install(name, folder)
    results = verify(name, folder, pack, mname)
    print()
    for what, ok, detail in results: print(f"  {'pass' if ok else 'FAIL'}  {what}: {detail}")
    good = all(ok for _, ok, _ in results)
    _write(LAB / "results" / "pack_verified.json", {"pack": name, "verified": good, "checks": [[w, ok, d] for w, ok, d in results]})
    print("\nPack installed and verified." if good else "\nPack installed, not verified. Correct the files in the pack folder and run this command again.")
    print("Next: python lab04_pipeline.py   (the Module 7 pipeline, to confirm that nothing that worked before is broken)" if good else f"The worked pack is in solutions/packs/{name}.")
    sys.exit(0 if good else 1)

if __name__ == "__main__":
    main()
