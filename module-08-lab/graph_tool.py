"""The graph tool, provided. The assistant does not write SPARQL: it names one of the queries in graph/queries and gives
its parameters. Each query file declares the part of the graph it reads (its area) and whether its rows are stated or inferred."""
import json, re
from pathlib import Path
import enforce, gdb, ops, pdp
from model import GraphRequest

HERE = Path(__file__).resolve().parent

def _load():
    out = {}
    for path in sorted((HERE / "graph" / "queries").glob("*.rq")):
        text = path.read_text(encoding="utf-8")
        head = re.search(r"# area: (\w+)\s+parameters: ([\w, ]+)", text)
        params = [] if head.group(2).strip() == "none" else [p.strip() for p in head.group(2).split(",")]
        out[path.stem] = {"sparql": "\n".join(l for l in text.splitlines() if not l.startswith("#")), "area": head.group(1),
                          "params": params, "description": text.splitlines()[0].lstrip("# ")}
        words = re.search(r"^# words: (.+)$", text, re.M); sentence = re.search(r"^# sentence: (.+)$", text, re.M)
        if words: out[path.stem]["words"] = [w.strip().lower() for w in words.group(1).split(",") if w.strip()]      # a domain pack's query says which words route to it
        if sentence: out[path.stem]["sentence"] = sentence.group(1).strip()                                            # and how one row reads as a sentence
    return out

TEMPLATES = _load()
INFERRED = {"suppliers_of_plant": "the reasoner derives vr:suppliesPlant from agreements in force", "plants_of_supplier": "the reasoner derives vr:suppliesPlant from agreements in force",
            "sole_source": "the query derives it by counting the suppliers of each ingredient at each plant"}      # relationships that no single stated fact holds

def catalog():
    return {name: {"description": t["description"], "area": t["area"], "parameters": t["params"]} for name, t in TEMPLATES.items()}

def entity_index():
    """{lower-case name or alias: (kind, id)} for suppliers and plants, read from the graph. 'nashik plant' -> ('plant', 'PL-NSK')."""
    cache = HERE / "entity_index.json"
    if cache.exists():
        return {k: tuple(v) for k, v in json.loads(cache.read_text(encoding="utf-8")).items()}
    rows, _ = gdb.query(gdb.REPO, """SELECT ?e ?kind ?name WHERE { VALUES (?c ?kind) { (vr:Supplier "supplier") (vr:Plant "plant") }
                                     ?e a ?c . { ?e rdfs:label ?name } UNION { ?e skos:altLabel ?name } }""", infer=False, graphs=[gdb.GRAPH + "network"])
    index = {}
    for r in rows:
        ident = r["e"].rsplit("/", 1)[-1]; name = r["name"].lower()
        index[name] = (r["kind"], ident); index[ident.lower()] = (r["kind"], ident)
        first = name.split()[0]
        if r["kind"] == "supplier": index.setdefault(first, (r["kind"], ident))          # "Deccan" for Deccan Spice Mills
        elif name.endswith("plant") and not name.startswith("plant"): index.setdefault(first + " plant", (r["kind"], ident)); index.setdefault(first, (r["kind"], ident))
    cache.write_text(json.dumps(index, indent=0), encoding="utf-8")
    return index

def validate(req):
    """Problems with a graph request: unknown query, a missing parameter, or a parameter that is not an identifier the
    graph knows. Only identifiers from the entity index reach a query, whichever planner wrote the request."""
    t = TEMPLATES.get(req.template)
    if t is None:
        return [f"'{req.template}' is not a graph query. Available: {', '.join(TEMPLATES)}"]
    problems = [f"query {req.template} needs the parameter '{p}'" for p in t["params"] if p not in req.params]
    known = {ident: kind for kind, ident in entity_index().values()}
    for k, v in req.params.items():
        if not re.fullmatch(r"[A-Za-z0-9-]+", v): problems.append(f"parameter {k}='{v}' is not an identifier")
        elif known.get(v) != k: problems.append(f"parameter {k}='{v}' is not a {k} the graph knows")
    return problems

def query_graph(req, user, point="graph tool"):
    """Run a graph request for a user. Returns {'rows', 'sparql', 'area', 'inferred', 'graphs'}. Raises ValueError on a request
    that does not validate and enforce.Denied when the user may not use the query's area.

    Three things are enforced. guard() asks the policy decision point about the area the query file declares. The query's
    dataset is limited to the named graphs of the areas this user is entitled to, so a query whose text reads a graph
    outside its declared area gets nothing from it. And rows of the customers graph, which is a copy of the warehouse's
    customer status model, are limited to the user's regions, the same rule as the model's row-level security."""
    problems = validate(req)
    if problems:
        raise ValueError("; ".join(problems))
    t = TEMPLATES[req.template]; sparql = t["sparql"]
    for k, v in req.params.items():
        sparql = sparql.replace("{" + k + "}", v)
    decision = enforce.guard(user, "graph", t["area"], point, {"query": req.template, "params": req.params})
    graphs = [gdb.GRAPH + area for area in pdp.entitled(user, "graph")]
    rows, _ = gdb.query(gdb.REPO, sparql, graphs=graphs)
    scope = pdp.users().get(user, {}).get("regions")
    if t["area"] == "customers" and scope:            # the copy keeps the row rule of its source: a user limited to some regions sees only their rows
        rows = [r for r in rows if r.get("region") in scope]
    if decision.get("audit_id"):
        ops.add_detail(decision["audit_id"], {"named_graphs": [g.rsplit("/", 1)[-1] for g in graphs], "rows": len(rows)})
    return {"rows": rows, "sparql": sparql.strip(), "area": t["area"], "inferred": req.template in INFERRED, "graphs": graphs}
