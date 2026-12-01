"""Checks for the capstone labs.  Run:  python check.py N     where N is 1 to 6

Each check tests what you wrote on small cases with known answers, then against the running lab. The checks use your
code with no fallback to the solutions."""
import json, os, re, sys
os.environ["STRICT_TODO"] = "1"
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
results = []

def check(name, good, hint=""):
    results.append(bool(good))
    print(("  pass  " if good else "  FAIL  ") + name + ("" if good or not hint else f"\n        hint: {hint}"))

def attempt(fn, *args):
    try:
        return fn(*args), None
    except NotImplementedError:
        return None, "the TODO is not written yet"
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:160]}"

def _json(rel):
    p = LAB / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

def check1():
    import cap1_readiness as C
    ok = [{"layer": "A", "state": "ok", "owner": "X"}, {"layer": "B", "state": "taught", "owner": "Y"}]
    r, err = attempt(C.readiness, ok)
    check("readiness: nothing blocks when every layer is ok or taught and has an owner", r == [], err or f"got {r}")
    r, err = attempt(C.readiness, ok + [{"layer": "C", "state": "FAILED", "owner": "Z"}])
    check("readiness: a failed layer blocks, in the stated wording", r == ["C: state is FAILED"], err or f"got {r}")
    r, err = attempt(C.readiness, [{"layer": "D", "state": "ok", "owner": ""}, {"layer": "E", "state": "not installed", "owner": None}])
    check("readiness: a missing owner blocks, and one layer can block twice", r == ["D: no owner is named", "E: state is not installed", "E: no owner is named"], err or f"got {r}")
    comp, err = attempt(C.components)
    check("every layer of the running lab answers", comp is not None and not any(c["state"] == "FAILED" for c in comp), err or "run python setup_lab.py; a layer reported FAILED")
    check("the map has the eleven layers, the virtual graph marked as taught", comp is not None and len(comp) == 11 and any(c["state"] == "taught" for c in comp))

def check2():
    import cap2_domain
    st = cap2_domain.installed()
    check("a domain pack is installed", st is not None, "python cap2_domain.py <returns|rebates|accounts>")
    check("it is your pack and not the worked one", bool(st) and not st.get("worked"), "you installed with --worked; finish the files in packs/<name> and install without it")
    v = _json("results/pack_verified.json")
    check("the installer verified the pack: control values, graph rows, questions, authorization tests", bool(v) and bool(st) and v["pack"] == st["pack"] and v["verified"], "run python cap2_domain.py <name> again and read the lines marked FAIL")
    if st:
        import pdp, validate, labkit, authz_runner
        pdp.load()
        qs = labkit.jsonl(f"packs/{st['pack']}/questions.jsonl")
        check("your questions.jsonl has at least five questions", len(qs) >= 5, "add D03, D04 and D05")
        res = authz_runner.run()
        check("the 40 authorization tests of Module 7 still pass with your domain installed", sum(1 for r in res if r[2]) == len(res) == 40, "; ".join(f"{r[0]} {r[3]}" for r in res if not r[2])[:300])
        m = validate.measures()[0]
        check("the validation set still passes with your domain installed", m["expected_facts"]["k"] == m["expected_facts"]["n"] and m["false_answers"]["k"] == 0, f"expected facts {m['expected_facts']}, false answers {m['false_answers']}: a word of your metric or query may be capturing older questions")

def check3():
    import cap3_robust as R
    T = [{"term": "revenue", "unless": ["net revenue", "gross revenue"], "ask": "Net or gross?"}, {"term": "notice", "unless": ["termination"], "ask": "Which notice?"}]
    G = {"injectables plant": ["Ahmedabad injectables plant", "Visakhapatnam injectables plant"]}
    for q, want, why in (("What was revenue in Europe?", "Net or gross?", "a bare ambiguous term asks back"), ("What was net revenue in Europe?", None, "the term with one of its 'unless' phrases does not"),
                         ("What were the REVENUE figures?", "Net or gross?", "case is ignored"), ("How are revenues recognised?", None, "'revenue' does not match inside 'revenues'"),
                         ("What notice applies?", "Which notice?", "the second entry applies when the first does not"), ("Who supplies the injectables plant?", "Which plant do you mean: the Ahmedabad injectables plant or the Visakhapatnam injectables plant?", "a description that fits two plants asks which"),
                         ("Which suppliers supply the Ahmedabad injectables plant?", None, "a plant named in full is not ambiguous"), ("Which suppliers supply Plant H?", None, "an ordinary question returns None")):
        r, err = attempt(R.clarify, q, T, G)
        check(f"clarify: {why}", err is None and r == want, err or f"for {q!r} got {r!r}")
    for args, want, why in ((("Acme", "lost", "valid", "2027-01-31"), "The premise is wrong: the GMP certificate of Acme is valid until 2027-01-31.", "said to be lost, is valid"),
                            (("Acme", "held", "lapsed", "2026-08-31"), "The premise is wrong: the GMP certificate of Acme is lapsed. It was valid until 2026-08-31.", "said to be held, has lapsed"),
                            (("Acme", "lost", "lapsed", "2026-08-31"), None, "said to be lost and has lapsed: the premise is true"), (("Acme", "held", "valid", "2027-01-31"), None, "said to be held and is valid: the premise is true")):
        r, err = attempt(R.certificate_correction, *args)
        check(f"certificate_correction: {why}", err is None and r == want, err or f"got {r!r}")
    import assistant, labkit
    good = 0
    for item in labkit.jsonl("eval/robustness_dev.jsonl"):
        a, err = attempt(lambda: assistant.ask(item["question"], item["user"])["answer"])
        if a and a.status == item["status"] and all(m in " ".join(([a.summary] if a.summary else []) + [c.text for c in a.claims]) for m in item["must_contain"]): good += 1
    check("the ten development examples are handled as expected", good == 10, f"{good} of 10; run python cap3_robust.py to see which")

def check4():
    import cap4_heldout as C
    r, err = attempt(C.improvement, [True, False, False, False, True], [True, True, True, False, False])
    check("improvement: counts base, cap, gained and lost", err is None and (r["n"], r["base"], r["cap"], r["gained"], r["lost"]) == (5, 2, 3, 2, 1), err or f"got {r}")
    check("improvement: exact sign test, 2 gained and 1 lost gives p = 1.0", err is None and abs(r["p_value"] - 1.0) < 1e-9, err or f"got {r and r.get('p_value')}")
    r, err = attempt(C.improvement, [False] * 10, [True] * 10)
    check("improvement: 10 gained and 0 lost gives p = 2 / 1024", err is None and abs(r["p_value"] - 2 / 1024) < 1e-12, err or f"got {r and r.get('p_value')}")
    r, err = attempt(C.improvement, [True, False], [True, False])
    check("improvement: nothing changed gives p = 1.0", err is None and r["p_value"] == 1.0 and r["gained"] == r["lost"] == 0, err or f"got {r}")
    r, err = attempt(C.cost_per_successful_answer, 2_000_000, 500_000, 3.0, 12.0, 0.5, 1800, 0.4, 25)
    check("cost: model, embedding and compute add up (6 + 6 + 0.5 + 0.2 = 12.7)", err is None and abs(r["model"] - 12.0) < 1e-9 and abs(r["compute"] - 0.2) < 1e-9 and abs(r["total"] - 12.7) < 1e-9, err or f"got {r}")
    check("cost: per successful answer is the total divided by the successes", err is None and abs(r["per_success"] - 12.7 / 25) < 1e-9, err or f"got {r and r.get('per_success')}")
    r, err = attempt(C.cost_per_successful_answer, 0, 0, 0.0, 0.0, 0.0, 10, 0.2, 0)
    check("cost: with no successful answer the cost per success is None", err is None and r["per_success"] is None, err or f"got {r and r.get('per_success')}")
    check("the test set is unsealed", (LAB / "eval" / "test_set.jsonl").exists(), "python unseal.py <key>, with the key from the facilitator")
    h = _json("results/heldout.json")
    check("the held-out set has been scored", h is not None, "python cap4_heldout.py")
    check("it was scored once", bool(h) and h["run"] == 1, f"this is run number {h and h['run']}: say so in your presentation, and say what changed between the runs")
    check("the stored improvement equals your function on the stored rows", bool(h) and attempt(C.improvement, [b["ok"] for b in h["baseline_rows"]], [c["ok"] for c in h["rows"]])[0] == h["improvement"], "run python cap4_heldout.py after finishing improvement()")

def check5():
    import cap5_review as C
    r, err = attempt(C.tally, ["s", "s", "p", "u", "s"])
    check("tally: counts each verdict", err is None and r == {"reviewed": 5, "supported": 3, "partial": 1, "unsupported": 1}, err or f"got {r}")
    r, err = attempt(C.tally, ["s", "x"])
    check("tally: a letter other than s, p or u raises ValueError", r is None and err is not None and err.startswith("ValueError"), "raise ValueError(\"verdicts must be s, p or u\")")
    g = _json("results/grounding_review.json")
    listed = len(C.claims())
    check(f"a second pair's review of every listed claim is recorded ({listed} claims)", bool(g) and g["reviewed"] == listed, 'python cap5_review.py <one letter for each claim, separated by commas> "names"   with the other pair\'s verdicts')
    check("the reviewers are named", bool(g) and g.get("reviewer") not in (None, "", "the other pair"), "give the reviewers' names as the second argument")

def check6():
    adr = sorted((LAB / "adr").glob("000*.md"))
    check("adr/ holds the five ADRs", len(adr) == 5)
    check("capstone/adr-table.md has been compiled", (LAB / "capstone" / "adr-table.md").exists(), "python cap6_summary.py")
    docs = {n: (LAB / "capstone" / n).read_text(encoding="utf-8") for n in ("architecture-summary.md", "value-hypothesis.md", "presentation.md")}
    for n, t in docs.items(): check(f"{n}: no TODO left", "TODO" not in t)
    a = docs["architecture-summary.md"]; h = _json("results/heldout.json")
    check("summary: names all five decisions", all(f"ADR {i}" in a for i in range(1, 6)))
    check("summary: quotes the held-out score as k of 40 with an interval", bool(re.search(r"\d+ of 40", a)) and bool(re.search(r"\d+\.\d to \d+\.\d", a)), "for example: 30 of 40, 75.0 percent (95 percent interval 59.8 to 85.8)")
    check("summary: the score quoted is the one stored", bool(h) and f"{h['improvement']['cap']} of 40" in a and f"{h['improvement']['base']} of 40" in a, "quote capstone and baseline from python cap6_summary.py")
    check("summary: the limits name at least four missed questions by id", len(set(re.findall(r"\bH\d\d\b", a))) >= 4, "the scorecard lists every miss")
    check("summary: says that the set was scored once, or how many times", bool(re.search(r"scored once|run number \d", a, re.I)))
    check("summary: says what the virtual graph's status is", "virtual" in a.lower())
    v = docs["value-hypothesis.md"].lower()
    check("value hypothesis: names one of the four measures", any(m in v for m in ("reconciliation effort", "time to find", "wrong-answer rate", "investigation effort")))
    check("value hypothesis: has a baseline section that says how or when it is measured", "baseline" in v and bool(re.search(r"\b(log|measured|taken|sample|quarter|weeks?|months?)\b", v)))
    check("value hypothesis: quotes the cost per successful answer", "cost per successful answer" in v)
    check("value hypothesis: says what would prove it wrong", len(re.split(r"## what would prove it wrong", v)[-1].strip()) > 80)
    p = docs["presentation.md"]
    check("presentation: has the seven parts", len(re.findall(r"^## \d\. ", p, re.M)) == 7)
    check("presentation: part 7 states limits in at least 40 words", len(p.split("## 7.")[-1].split()) >= 40)
    check("presentation: quotes an interval", bool(re.search(r"\d+\.\d to \d+\.\d", p)))

CHECKS = {"1": check1, "2": check2, "3": check3, "4": check4, "5": check5, "6": check6}
if __name__ == "__main__":
    which = sys.argv[1:] or list(CHECKS)
    if any(w not in CHECKS for w in which): sys.exit("Usage: python check.py [1-6]")
    for w in which:
        print(f"Lab {w}"); CHECKS[w]()
    print(f"\n{sum(results)} of {len(results)} checks pass." + ("" if all(results) else "  The solutions folder has a worked version of each file."))
    sys.exit(0 if all(results) else 1)
