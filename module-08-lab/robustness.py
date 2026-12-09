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
NUMBER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "nine": 9, "twelve": 12, "eighteen": 18, "twenty-four": 24}
LOST = ("suspended", "withdrawn", "revoked", "lost", "lose", "inactive", "deactivated", "removed from the approved list")   # words that assert an approval is no longer held
HELD = ("reinstated", "restored", "approved again", "re-approved", "regained", "active again", "back on the approved list")  # words that assert it is held

def glossary():
    return json.loads((HERE / "glossary.json").read_text(encoding="utf-8"))

def plant_groups():
    """{'food plant': ['Hosur food plant', 'Ludhiana food plant', ...]}: a description that fits several plants."""
    groups = {}
    for name, _city, _operator in data.plants().values():
        groups.setdefault(name.split(" ", 1)[1].lower(), []).append(name)
    return {k: sorted(v) for k, v in groups.items() if len(v) > 1}

def _number(word):
    return int(word) if word.isdigit() else NUMBER.get(word)

def _graph_rows(template, params, user):
    try:
        res = graph_tool.query_graph(GraphRequest(template=template, params=params), user, point="premise check")
        res.update(template=template, params=params)
        return res
    except (enforce.Denied, ValueError):
        return None                       # not entitled, or not a valid request: no correction is offered and the normal path decides

def _fact(text, res, row):
    return Claim(text=text, label="retrieved fact", verified=True,
                 citations=[{"source": "graph", "template": res["template"], "params": res["params"], "sparql": res["sparql"], "area": res["area"], "row": row}])

def _region_names(question):
    """Places the question treats as sales regions: 'in the Central region', 'in South India'."""
    found = re.findall(r"\bin the ([A-Z][a-z]+(?:[ -][A-Za-z]+)*) region\b", question)
    found += re.findall(r"\bin ((?:[A-Z][a-z]+ )?India)\b", question)
    return found

def premise(question, user):
    """Return (claim, go_on) for the first false premise found, or None. go_on says whether the question can still be answered."""
    q = question.lower(); notes = []
    ents = planner._entities(q, notes, question)
    sup = ents["supplier"][0] if ents["supplier"] else None
    sname = data.supplier_name(sup) if sup else None
    # 1. the definition of an active customer quoted with the wrong window
    term = glossary()["terms"]["GT-0130"]
    m = re.search(r"(?:last|past) ([\w-]+) months", q)
    if "active customer" in q and m and _number(m.group(1)) not in (None, term["window_months"]):
        return Claim(text=f"The question states the definition wrongly. An active customer is an ERP billing account with at least one paid order in the last {term['window_months']} months (glossary term GT-0130, version {term['version']}).",
                     label="retrieved fact", verified=True, citations=[{"source": "glossary", "term": "GT-0130", "version": term["version"]}]), True
    # 2. a sales region that does not exist
    if "metrics" in planner.select_sources(question, planner.terms()):
        regions = metrics.model()["dimensions"]["region"]["values"]
        for name in _region_names(question):
            if name.lower() not in [r.lower() for r in regions]:
                return Claim(text=f"'{name}' is not a sales region. Management reporting uses {len(regions)}: {', '.join(regions[:-1])} and {regions[-1]}.",
                             label="retrieved fact", verified=True, citations=[{"source": "semantic model", "dimension": "region"}]), False
    # 3. a quality approval said to be lost that is held, or said to be held that is not
    if sup and "approv" in q and (any(w in q for w in LOST) or any(w in q for w in HELD)):
        res = _graph_rows("approvals", {}, user)
        if res:
            row = next((r for r in res["rows"] if r["name"] == sname), None)
            fix = row and labkit.use("cap3_robust", "approval_correction")(sname, "held" if any(w in q for w in HELD) else "lost", row["status"])
            if fix: return _fact(fix, res, row), False
    # 4. an audit finding said to exist that does not, or said not to exist that does
    if sup and "finding" in q:
        res = _graph_rows("audit_findings", {}, user)
        if res:
            mine = [r for r in res["rows"] if r["name"] == sname]
            major = "major" in q
            says_none = bool(re.search(r"\bno (?:audit |major |recent )*findings?\b", q))
            hits = [r for r in mine if r["grade"] == "MAJOR"] if major else mine
            if says_none and hits:
                r = max(hits, key=lambda x: x["findingDate"])
                return _fact(f"The premise is wrong: {sname} has an audit finding, {r['finding'].rsplit('/', 1)[-1]}, graded {r['grade']}, recorded on {r['findingDate']}.", res, r), False
            if not says_none and major and not hits:
                rest = "" if not mine else " Its findings are graded " + ", ".join(sorted({r["grade"] for r in mine})) + "."
                return _fact(f"The premise is wrong: {sname} has no MAJOR audit finding.{rest}", res, mine[0] if mine else None), False
    # 5. a supplier said to supply a plant it does not supply
    if sup and ents["plant"] and re.search(r"\b(suppl|deliver|ship)", q):
        res = _graph_rows("plants_of_supplier", {"supplier": sup}, user)
        if res:
            actual = [r["name"] for r in res["rows"]]; asked = data.plant_name(ents["plant"][0])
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
