"""Robustness, provided: what the assistant does before it plans, new in Module 8.

Two kinds of question should not be answered as asked. An ambiguous question uses a word that has more than one governed
meaning, or a name that fits more than one thing: the right response is a clarifying question. A question with a false
premise states something the sources contradict: the right response corrects the premise, with its source, before
anything else is said.

check() runs the participant's clarify() first, then five premise checks. Each check reads a governed source: the glossary,
the semantic model or the graph (as the asking user, through the graph tool, so authorization applies to a correction as
it does to an answer). They are rules, and rules miss things. What the worked run missed is described on the module
page, section 8.5, in a part to read after you have scored your own run."""
import json, re
from pathlib import Path
import data, enforce, graph_tool, labkit, metrics, planner
from model import Answer, Claim, GraphRequest

HERE = Path(__file__).resolve().parent
NUMBER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8}
LOST = ("withdrawn", "revoked", "suspended", "lapsed", "expired", "lost", "lose", "loss of")       # words that assert a certificate is no longer held
HELD = ("renewed", "regained", "reinstated", "restored", "still valid", "holds a valid")             # words that assert it is held

def glossary():
    return json.loads((HERE / "glossary.json").read_text(encoding="utf-8"))

def plant_groups():
    """{'injectables plant': ['Ahmedabad injectables plant', 'Visakhapatnam injectables plant'], ...}: a description that fits several plants."""
    groups = {}
    for name, _alias in data.PLANTS.values():
        groups.setdefault(name.split(" ", 1)[1].lower(), []).append(name)
    return {k: v for k, v in groups.items() if len(v) > 1}

def _graph_rows(template, params, user):
    try:
        return graph_tool.query_graph(GraphRequest(template=template, params=params), user, point="premise check")
    except (enforce.Denied, ValueError):
        return None                       # not entitled, or not a valid request: no correction is offered and the normal path decides

def _fact(text, res, row):
    return Claim(text=text, label="retrieved fact", verified=True,
                 citations=[{"source": "graph", "template": res["template"], "params": res["params"], "sparql": res["sparql"], "area": res["area"], "row": row}])

def premise(question, user):
    """Return (claim, go_on) for the first false premise found, or None. go_on says whether the question can still be answered."""
    q = question.lower(); notes = []
    ents = planner._entities(q, notes, question)
    sup = ents["supplier"][0] if ents["supplier"] else None
    sname = data.SUPPLIERS[sup][0] if sup else None
    # 1. a definition quoted with the wrong window
    term = glossary()["terms"]["GT-ACTIVECUST"]
    m = re.search(r"(?:last|past) (\w+) (?:complete )?quarters", q)
    if "active customer" in q and m and NUMBER.get(m.group(1), None) not in (None, term["window_quarters"]):
        word = next(k for k, v in NUMBER.items() if v == term["window_quarters"])
        return Claim(text=f"The question states the definition wrongly. An active customer is one invoiced at least once in the last {word} complete quarters (glossary term GT-ACTIVECUST, version {term['version']}).",
                     label="retrieved fact", verified=True, citations=[{"source": "glossary", "term": "GT-ACTIVECUST", "version": term["version"]}]), True
    # 2. a sales region that does not exist
    if "metrics" in planner.select_sources(question, planner.terms()):
        regions = metrics.model()["dimensions"]["region"]["values"]
        for name in re.findall(r"\bin ((?:[A-Z][a-z]+)(?: [A-Z][a-z]+)*)", question):
            if name.lower() not in [r.lower() for r in regions] and not any(name.lower() in e or e in name.lower() for e in graph_tool.entity_index()):
                return Claim(text=f"'{name}' is not a sales region. Management reporting uses {len(regions)}: {', '.join(regions[:-1])} and {regions[-1]}.",
                             label="retrieved fact", verified=True, citations=[{"source": "semantic model", "dimension": "region"}]), False
    # 3. a certificate said to be lost that is held, or said to be held that is not
    if sup and "certificate" in q and (any(w in q for w in LOST) or any(w in q for w in HELD)):
        res = _graph_rows("certificates", {}, user)
        if res:
            res.update(template="certificates", params={})
            row = next((r for r in res["rows"] if r["name"] == sname), None)
            fix = row and labkit.use("cap3_robust", "certificate_correction")(sname, "held" if any(w in q for w in HELD) else "lost", row["status"], row["validUntil"])
            if fix: return _fact(fix, res, row), False
    # 4. an audit finding said to be open that is not, or the reverse
    if sup and "finding" in q and "open" in q:
        res = _graph_rows("open_findings", {}, user)
        if res:
            res.update(template="open_findings", params={})
            mine = [r for r in res["rows"] if r["name"] == sname]
            says_none = bool(re.search(r"\bno (?:open|outstanding)\b", q))
            if says_none and mine:
                r = mine[0]; return _fact(f"The premise is wrong: {sname} has an open {r['severity']} audit finding, {r['finding'].rsplit('/', 1)[-1]}, opened on {r['openedOn']}.", res, r), False
            if not says_none and not mine:
                return Claim(text=f"The premise is wrong: {sname} has no open audit finding. The query for open findings returns none for it.", label="retrieved fact", verified=True,
                             citations=[{"source": "graph", "template": "open_findings", "params": {}, "sparql": res["sparql"], "area": res["area"], "row": None}]), False
    # 5. a supplier said to supply a plant it does not supply
    if sup and ents["plant"] and re.search(r"\b(suppl|deliver|ship)", q):
        res = _graph_rows("plants_of_supplier", {"supplier": sup}, user)
        if res:
            res.update(template="plants_of_supplier", params={"supplier": sup})
            actual = [r["name"] for r in res["rows"]]; asked = data.PLANTS[ents["plant"][0]][0]
            if actual and asked not in actual:
                return _fact(f"The premise is wrong: {sname} does not supply the {asked}. It supplies the {' and the '.join(actual)}.", res, res["rows"][0]), False
    return None

def check(question, user):
    """An Answer when the question should not be answered as asked, or None. The second value is a correction to put in
    front of a normal answer."""
    try:
        ask = labkit.use("cap3_robust", "clarify")(question, glossary().get("ambiguous_terms", []), plant_groups())
        if ask:
            return Answer(status="clarification", summary=ask), None
        found = premise(question, user)
    except NotImplementedError:           # lab 3 is not written yet and the caller asked for no fallback: the assistant behaves as in Module 7
        return None, None
    if found is None:
        return None, None
    claim, go_on = found
    return (None, claim) if go_on else (Answer(status="corrected", claims=[claim]), None)
