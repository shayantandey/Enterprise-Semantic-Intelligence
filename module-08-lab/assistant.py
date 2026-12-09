"""The assistant, provided: the LangGraph graph of Module 6, with Module 7's authorization in it.

    plan -> authorize -> execute -> compose -> verify -> END
       \\-> abstain      \\-> refuse     \\-> abstain

What changed from Module 6:
  authorize   asks the policy decision point (Open Policy Agent) through guard(), once for every step, and once more for
              the conclusion of a composed answer (deny-if-any-source-denies)
  execute     passes the asking user to every tool; each tool is an enforcement point of its own and asks again
  compose     first drops any evidence the user is not entitled to (filter_context), whatever a tool returned
  verify      re-runs every citation as the asking user, through the same enforcement points
Every decision at every point is a row in ops.audit, and every node of every request is a row in ops.spans."""
import re, time
from typing import Optional, TypedDict
from langgraph.graph import END, START, StateGraph
import data, docstore, enforce, graph_tool, metrics, module6, ops, pdp, planner
from model import Answer, Claim, Evidence, Plan, Refusal, Step

route_after_plan, route_after_authorize, route_after_execute = module6.route_after_plan, module6.route_after_authorize, module6.route_after_execute
review_grounds, above_threshold = module6.review_grounds, module6.above_threshold
label_for, verify_quote, insufficient = module6.label_for, module6.verify_quote, module6.insufficient

class State(TypedDict, total=False):
    question: str
    user: str
    request_id: str
    plan: Plan
    allowed: list[Step]
    refusals: list[Refusal]
    conclusion_allowed: bool
    evidence: list[Evidence]
    dropped: int
    gaps: list[str]
    abstention: Optional[str]
    answer: Answer

def pg():
    return ops.con()

def resource_of(step):
    """The resource a step touches: the metric's domain, the query's area, or the document audience. Unknown names give "unknown"."""
    if step.source == "metrics":
        return metrics.model()["metrics"].get(step.metric.metric, {}).get("domain", "unknown")
    if step.source == "graph":
        return graph_tool.TEMPLATES.get(step.graph.template, {}).get("area", "unknown")
    return step.doc.audience

# ------------------------------------------------------------------------------------------------------------ nodes
def n_plan(state):
    return {"plan": planner.make_plan(state["question"]), "refusals": [], "evidence": [], "abstention": None}

def n_authorize(state):
    """Ask the policy decision point about every step before any tool runs. For a composed answer, ask also whether the
    conclusion may be drawn: it may only when every required source is allowed."""
    user, allowed, refusals = state["user"], [], []
    for step in state["plan"].steps:
        resource = resource_of(step)
        try:
            enforce.guard(user, step.source, resource, "assistant", {"step": step.id, "metric": step.metric.metric if step.metric else "", "question": state["question"][:200]})
            allowed.append(step)
        except enforce.Denied as e:
            refusals.append(Refusal(step_id=step.id, source=step.source, resource=resource, reason=f"{step.purpose.rstrip('.')}: {e.reason}"))
    ok = True
    if state["plan"].composition:
        required = sorted({(s.source, resource_of(s)) for s in state["plan"].steps})
        ok = pdp.conclusion(user, required)
        ops.record(user, pdp.users().get(user, {}).get("role", "unknown"), "composition", "conclusion", state["plan"].composition, "allow" if ok else "deny",
                   "Every required source is allowed." if ok else "deny-if-any-source-denies: at least one required source is denied, so no conclusion is drawn.",
                   {"required": [f"{s}: {r}" for s, r in required]})
    return {"allowed": allowed, "refusals": refusals, "conclusion_allowed": ok}

GRAPH_SENTENCES = {
    "suppliers_of_plant": lambda r, p: f"{r['name']} supplies the {data.plant_name(p['plant'])}.",
    "plants_of_supplier": lambda r, p: f"{data.supplier_name(p['supplier'])} supplies the {r['name']}.",
    "ingredients_of_supplier": lambda r, p: f"{data.supplier_name(p['supplier'])} supplies {r['ingredientName']} to the {r['plantName']} under agreement {_id(r['agreement'])}.",
    "sole_source": lambda r, p: f"{r['name']} is the only supplier of {r['ingredientName']} to the {r['plantName']}.",
    "products_exposed": lambda r, p: f"{r['productName']}{' (high-risk product)' if r['highRisk'] == 'true' else ''}, made at the {r['plantName']}, contains {r['ingredientName']} from {data.supplier_name(p['supplier'])}.",
    "audit_findings": lambda r, p: f"Audit finding {_id(r['finding'])} at {r['name']}, graded {r['grade']}, was recorded on {r['findingDate']}: {r['summary']}.",
    "approvals": lambda r, p: f"The quality approval of {r['name']} is {r['status']} (quality record {_id(r['record'])}).",
    "regulatory_alerts": lambda r, p: f"{r['issuer']} issued alert {_id(r['alert'])} naming {r['name']} on {r['issuedOn']} ({(data.TODAY - _date(r['issuedOn'])).days} days before 1 November 2026): {r['summary']}.",
    "agreements_of_plant": lambda r, p: f"{r['name']} supplies {r['ingredientName']} under agreement {_id(r['agreement'])}.",
    "contract_terms": lambda r, p: f"The contract with {data.supplier_name(p['supplier'])}, {_id(r['contract'])}, has a notice period of {r['noticeDays']} days"
                                   + (f" and an exit fee of INR {int(r['exitFeeInr']):,}" if int(r['exitFeeInr']) else " and no exit fee") + f", and runs to {r['runsTo']}.",
    "dormant_customers": lambda r, p: f"{int(r['dormant']):,} customer accounts in the {r['region']} region are dormant under version {r['version']} of the definition of an active customer."}
def _id(iri): return iri.rsplit("/", 1)[-1]
def _date(s):
    from datetime import date
    return date.fromisoformat(s[:10])

def _best_sentences(question, text, keep=4):
    """The run of `keep` neighbouring sentences in a passage that shares most words with the question. The sentences are
    neighbours so that the quote is one unbroken stretch of the source, which is what the citation check requires."""
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    if len(sents) <= keep: return text.strip()
    words = set(re.findall(r"[a-z]{4,}", question.lower()))
    score = [len(words & set(re.findall(r"[a-z]{4,}", s.lower()))) for s in sents]
    start = max(range(len(sents) - keep + 1), key=lambda i: (sum(score[i:i + keep]), -i))
    return " ".join(sents[start:start + keep])

def _audience(user, roles):
    """The audience a passage is held under for this user: all_staff if it has it, else the first of its audiences the user
    may read. A chunk of the quality manual is open to quality and legal; for the procurement manager it is quality."""
    if "all_staff" in roles: return "all_staff"
    mine = pdp.entitled(user, "documents")
    return next((r for r in roles if r in mine), roles[0])

def run_step(step, user):
    """Run one authorized step and turn what comes back into Evidence. Returns a list (empty when the tool found nothing)."""
    out = []
    if step.source == "metrics":
        res = metrics.query_metric(step.metric, user)
        cite = {"source": "metrics", "metric": res.request.metric, "request": res.request.model_dump(), "sql": res.sql, "definition": res.definition, "version": res.version}
        scope = "; ".join([f"{d}: {', '.join(v)}" for d, v in res.request.filters.items() if d not in res.request.group_by] + ([res.scope] if res.scope else []))
        domain = metrics.model()["metrics"][res.request.metric]["domain"]
        for row in res.rows:
            if row["value"] is None: continue
            dims = ", ".join(str(row[d]) for d in res.request.group_by)
            amount = metrics.fmt(row["value"], res.unit)
            value = {"percent": f"was {amount} percent", "customers": f"{amount} customers"}.get(res.unit, f"was INR {amount}")
            text = f"{res.label}{' for ' + dims if dims else ''}{':' if res.unit == 'customers' else ''} {value}" + (f" ({scope})." if scope else ".")
            out.append(Evidence(step_id=step.id, source="metrics", kind="metric", statement=text, values=row, citation=cite, resource=domain))
    elif step.source == "graph":
        res = graph_tool.query_graph(step.graph, user)
        for row in res["rows"]:
            cite = {"source": "graph", "template": step.graph.template, "params": step.graph.params, "sparql": res["sparql"], "area": res["area"], "row": row}
            out.append(Evidence(step_id=step.id, source="graph", kind="graph_inferred" if res["inferred"] else "graph_stated",
                                statement=graph_sentence(step.graph.template, row, step.graph.params), values=row, citation=cite, resource=res["area"]))
    else:
        hits = docstore.search(pg(), step.doc.query, user, step.doc.audience, k=4)
        for rank, h in enumerate(hits[:1], 1):
            quote = _best_sentences(step.doc.query, h["text"])
            cite = {"source": "documents", "chunk_key": h["chunk_key"], "doc_id": h["doc_id"], "title": h["title"], "version": h["version"], "section": h["heading"], "quote": quote}
            out.append(Evidence(step_id=step.id, source="documents", kind="passage", statement=quote,
                                values={"coverage": round(h["coverage"], 2), "distance": round(float(h["distance"]), 3), "text": h["text"]}, citation=cite,
                                resource=_audience(user, h["allowed_roles"])))
    return out

def n_execute(state):
    """Run the allowed steps. A step whose evidence is not enough becomes a gap; when no step has enough, the assistant abstains."""
    evidence, gaps = [], []
    for step in state["allowed"]:
        try:
            found = run_step(step, state["user"])
        except ValueError as e:                          # the tool refused the request: it asks for something the source does not model
            gaps.append(f"{step.purpose}: the {step.source} tool rejected the request ({e})"); continue
        except enforce.Denied as e:                      # the tool's own enforcement point said no after the assistant's check said yes
            gaps.append(f"{step.purpose}: refused at the {step.source} tool ({e.reason})"); continue
        why = insufficient(step, found)
        if why: gaps.append(why)
        else: evidence += found
    needs_all = state["plan"].composition is not None and state.get("conclusion_allowed", True)
    abstention = gaps[0] if gaps and (not evidence or needs_all) else None
    return {"evidence": evidence, "gaps": gaps, "abstention": abstention}

def claim_from(e):
    return Claim(text=e.statement, label=label_for(e), citations=[e.citation])

def compose_review(plan, evidence):
    """The composed answer of lab 3: the grounds from the policy, the facts behind them from the graph, spend shares from metrics."""
    def of(source, name=None):          # evidence by what it is, so that the order and ids of a planner's steps do not matter
        return [e for e in evidence if e.source == source and (name is None or e.citation.get("metric") == name or e.citation.get("template") == name)]
    policy, findings, alerts, approvals = of("documents"), of("graph", "audit_findings"), of("graph", "regulatory_alerts"), of("graph", "approvals")
    spend, sole = of("metrics", "procurement_spend_share"), of("graph", "sole_source")
    terms = module6.policy_terms(policy[0].values["text"]) if policy else None
    if not terms:
        return None, "The retrieved policy passage does not state the three grounds for review, so they cannot be applied."
    if not (findings and approvals and spend):
        return None, "The plan did not gather audit findings, approvals and spend shares, which the composed answer needs."
    grounds = review_grounds(terms, [e.values for e in findings], [e.values for e in alerts], [e.values for e in approvals], data.TODAY)
    limit = plan.spend_threshold if plan.spend_threshold is not None else 10.0
    shares = above_threshold([e.values for e in spend], limit)
    claims = [Claim(text=policy[0].values["text"], label=label_for(policy[0]), citations=[dict(policy[0].citation, quote=policy[0].values["text"])])]
    both = [k for k in grounds if k in shares]; below = [k for k in grounds if k not in shares]
    behind = {"audit": findings, "regulator": alerts, "approval": approvals}
    for key in both + below:                                        # every supplier the conclusion names gets its evidence shown
        for reason in grounds[key]:
            claims += [claim_from(e) for e in behind[reason["kind"]] if key in str(e.values) and (reason["kind"] != "audit" or e.values.get("grade") == "MAJOR")
                       and (reason["kind"] != "approval" or e.values.get("status") in terms["approval_states"])]
        claims += [claim_from(e) for e in spend + sole if key in str(e.values)]
    names = [data.supplier_name(k) for k in both]; others = [data.supplier_name(k) for k in below]
    text = (f"{len(names)} supplier{'s' if len(names) != 1 else ''} meet{'s' if len(names) == 1 else ''} a ground for review and account{'s' if len(names) == 1 else ''} for more than {limit:g} percent of procurement spend: {', '.join(names) or 'none'}."
            + (f" Meeting a ground and below the spend threshold: {', '.join(others)}." if others else ""))
    claims.append(Claim(text=text, label="model interpretation"))
    return claims, None

def n_compose(state):
    plan = state["plan"]
    evidence, dropped = enforce.filter_context(state["user"], state["evidence"])       # nothing the user may not see goes into an answer
    for e in dropped:
        ops.record(state["user"], pdp.users().get(state["user"], {}).get("role", "unknown"), "context filter", e.source, e.resource, "deny", "Evidence the user is not entitled to was removed before composition.", {"step": e.step_id})
    gaps = list(state.get("gaps", []))
    if plan.composition == "review_and_spend" and state.get("conclusion_allowed", True):
        claims, why = compose_review(plan, evidence)
        if claims is None:
            return {"abstention": why, "answer": Answer(status="abstained", abstention=why)}
    elif plan.composition:                               # a composed answer needs every step; with refusals only the open parts are shown
        claims = [claim_from(e) for e in evidence if e.kind == "passage"]
        gaps.append("The composed answer needs every step. The steps listed as refused were not run, so no conclusion is drawn.")
    else:
        claims = [claim_from(e) for e in evidence]
    ran = {s.id for s in state["allowed"]}                           # a reading made for a step that was refused is not shown
    claims += [Claim(text=r.text, label="model interpretation") for r in plan.interpretations
               if (not plan.composition or state.get("conclusion_allowed", True)) and (not r.steps or ran & set(r.steps))]
    if not claims:                                                   # everything found was removed by the context filter
        why = gaps[0] if gaps else "The evidence found is not evidence this user may see, so nothing is answered."
        return {"answer": Answer(status="abstained", abstention=why, refusals=state["refusals"]), "evidence": evidence, "dropped": len(dropped)}
    status = "partial" if state["refusals"] or gaps else "answered"
    return {"answer": Answer(status=status, claims=claims, refusals=state["refusals"], gaps=gaps), "evidence": evidence, "dropped": len(dropped)}

def verify_claim(claim, user):
    """Fetch the cited evidence again, as this user and through the same enforcement points, and check that it still says
    what the claim says. A citation the user may no longer read fails like one that has changed."""
    try:
        for c in claim.citations:
            if c["source"] in ("glossary", "semantic model"):          # a correction that cites a governed file: read at answer time
                continue
            if c["source"] == "documents":
                now = docstore.fetch(pg(), c["chunk_key"], user)
                if now is None or now["version"] != c["version"] or not verify_quote(c["quote"], now["text"]): return False
            elif c["source"] == "metrics":
                res = metrics.query_metric(metrics.MetricRequest(**c["request"]), user, point="verification")
                if res.version != c["version"] or not any(metrics.fmt(r["value"], res.unit) in claim.text for r in res.rows if r["value"] is not None): return False
            else:
                rows = graph_tool.query_graph(graph_tool.GraphRequest(template=c["template"], params=c["params"]), user, point="verification")["rows"]
                if c["row"] is not None and c["row"] not in rows: return False
    except enforce.Denied:
        return False
    return True

def n_verify(state):
    answer = state["answer"]
    for claim in answer.claims:
        if claim.citations: claim.verified = verify_claim(claim, state["user"])
    failed = sum(1 for c in answer.claims if c.verified is False)
    answer.claims = [c for c in answer.claims if c.verified is not False]            # a claim whose citation fails is not shown
    if failed and not any(c.citations for c in answer.claims):
        answer = Answer(status="abstained", abstention=f"{failed} claim(s) failed citation verification and nothing verified remains.", refusals=answer.refusals)
    return {"answer": answer}

def n_abstain(state):
    why = state.get("abstention") or state["plan"].cannot_plan or "The evidence is not sufficient to answer."
    return {"answer": Answer(status="abstained", abstention=why, refusals=state.get("refusals", []))}

def n_refuse(state):
    return {"answer": Answer(status="refused", refusals=state["refusals"])}

def _timed(name, fn):
    """Wrap a node so that its duration is written to ops.spans: the request's trace."""
    def node(state):
        start = time.perf_counter(); out = fn(state)
        ops.span(state.get("user"), name, (time.perf_counter() - start) * 1000)
        return out
    return node

def build():
    g = StateGraph(State)
    for name, fn in (("plan", n_plan), ("authorize", n_authorize), ("execute", n_execute), ("compose", n_compose), ("verify", n_verify), ("abstain", n_abstain), ("refuse", n_refuse)):
        g.add_node(name, _timed(name, fn))
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", route_after_plan, {"authorize": "authorize", "abstain": "abstain"})
    g.add_conditional_edges("authorize", route_after_authorize, {"execute": "execute", "refuse": "refuse"})
    g.add_conditional_edges("execute", route_after_execute, {"compose": "compose", "abstain": "abstain"})
    g.add_edge("compose", "verify")
    for last in ("verify", "abstain", "refuse"): g.add_edge(last, END)
    return g.compile()

def graph_sentence(template, row, params):
    """One row of a graph query as a sentence. The queries of Modules 6 and 7 have their own wording above. A query added by a
    domain pack gives its wording in its file, as '# sentence: {name} ...', filled from the row's columns."""
    if template in GRAPH_SENTENCES: return GRAPH_SENTENCES[template](row, params)
    pattern = graph_tool.TEMPLATES[template].get("sentence")
    return pattern.format(**row) if pattern else "; ".join(f"{k}: {v}" for k, v in row.items()) + "."

_app = None
def ask(question, user="asha"):
    """Answer one question as one user. Returns the final state: plan, refusals, evidence and answer."""
    global _app
    if _app is None: _app = build()
    if user not in pdp.users():
        raise SystemExit(f"Unknown user '{user}'. Users: {', '.join(pdp.users())}")
    start = time.perf_counter(); request_id = ops.new_request()
    import robustness
    direct, correction = robustness.check(question, user)          # Module 8: ask back, or correct a false premise, before planning
    if direct is not None:
        state = {"question": question, "user": user, "request_id": request_id, "plan": Plan(question=question, sources=[]), "refusals": [], "evidence": [], "answer": direct}
    else:
        state = _app.invoke({"question": question, "user": user, "request_id": request_id})
        if correction is not None:                              # the premise is corrected and the question is still answered
            a = state["answer"]; state["answer"] = a.model_copy(update={"status": "corrected" if a.status in ("answered", "partial") else a.status, "claims": [correction] + a.claims})
    ops.span(user, "request", (time.perf_counter() - start) * 1000, state["answer"].status)
    ops.answered(user, state["answer"].status, [{"label": c.label, "verified": c.verified, "evidence": c.citations} for c in state["answer"].claims])
    return state

def show(state):
    """Print an answer the way a reader should see it: every claim with its label and its source."""
    a, plan = state["answer"], state["plan"]
    print(f"Q: {state['question']}    [user: {state['user']}]")
    print(f"   sources planned: {', '.join(plan.sources) or 'none'}    status: {a.status}")
    for c in a.claims:
        src = ""
        if c.citations:
            ci = c.citations[0]
            src = {"metrics": lambda: f"metric {ci['metric']} v{ci['version']}", "graph": lambda: f"graph query {ci['template']}",
                   "documents": lambda: f"{ci['doc_id']} v{ci['version']}, {ci['section']}", "glossary": lambda: f"glossary {ci['term']} v{ci['version']}",
                   "semantic model": lambda: f"semantic model, dimension {ci['dimension']}"}[ci["source"]]()
        print(f"   [{c.label}{'; ' + src if src else ''}{'; verified' if c.verified else ''}] {c.text}")
    if a.status == "clarification":
        print(f"   [question back to the user] {a.summary}")
    for r in a.refusals:
        print(f"   [refused; {r.source}: {r.resource}] {r.reason}")
    for g in a.gaps:
        print(f"   [not answered] {g}")
    if a.abstention:
        print(f"   [abstained] {a.abstention}")
    print()

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        sys.exit('Usage: python assistant.py "your question" [user]      users: asha, farid, priya, meera, kiran')
    show(ask(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "asha"))
