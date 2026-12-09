"""Capstone lab 5: grounding, scored by a second reviewer. Swap seats with another pair for this one.

Run:    python cap5_review.py                      prints the claims of YOUR assistant on seven open questions, with the evidence each cites
        python cap5_review.py s,s,p,s,u,s,s,s,s,s  records the other pair's verdicts, one for each claim, and their names
Check:  python check.py 5

The course scorecard scores grounding by a second reviewer: for each claim, is it supported, partially supported or
unsupported by the evidence it cites? Code cannot do this for prose, and the people who built an assistant read its
claims generously. The other pair reads your claims and gives one letter each: s, p or u. You write tally().

The seven questions are fixed and open. They are not the sealed questions: grounding is a property of how the assistant
writes claims from evidence, and a reviewer needs to see whole answers, which the sealed set's string rules do not need."""
import json, sys
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
SAMPLE = [("What was net revenue in the West region in FY26-27 Q1?", "farid"), ("Which plants does Deccan Spice Mills supply?", "priya"), ("What corrective action deadline applies to a MAJOR finding?", "priya"),
          ("What gifts may staff accept from suppliers?", "asha"), ("Which ingredients does Kaveri Spice Traders supply?", "priya"), ("How is net revenue defined?", "farid"), ("What approval does a purchase order of INR 30 lakh need?", "priya")]


def tally(verdicts):
    """Turn a list of verdict letters into the grounding result.

    verdicts is a list of "s" (supported), "p" (partially supported) and "u" (unsupported).
    Return {"reviewed": how many, "supported": .., "partial": .., "unsupported": ..}.
    Only "s" counts towards the grounding share. Raise ValueError("verdicts must be s, p or u") for any other letter."""
    # Answer. Hint given: check the letters, then count each with verdicts.count(...). About four lines.
    if any(v not in ("s", "p", "u") for v in verdicts): raise ValueError("verdicts must be s, p or u")
    return {"reviewed": len(verdicts), "supported": verdicts.count("s"), "partial": verdicts.count("p"), "unsupported": verdicts.count("u")}


def claims():
    import assistant
    out = []
    for question, user in SAMPLE:
        for c in assistant.ask(question, user)["answer"].claims:
            if not c.citations: continue
            ci = c.citations[0]
            ev = {"documents": lambda: f"{ci['doc_id']} v{ci['version']}, section {ci['section']}: \"{ci['quote']}\"", "metrics": lambda: f"metric {ci['metric']} v{ci['version']}: {ci['definition']}  Request: {json.dumps(ci['request']['filters'])}",
                  "graph": lambda: f"graph query {ci['template']}, row {json.dumps(ci['row'])[:200]}"}[ci["source"]]()
            out.append((question, c.text, c.label, ev))
    return out                                             # every claim of every answer: an answer is never cut in the middle

def main():
    import labkit
    if len(sys.argv) > 1:
        verdicts = [v.strip().lower() for v in sys.argv[1].split(",")]
        n = len(claims())
        if len(verdicts) != n: sys.exit(f"The listing has {n} claims and you gave {len(verdicts)} verdicts. Give one letter for each claim, separated by commas.")
        r = labkit.use("cap5_review", "tally")(verdicts); r["reviewer"] = sys.argv[2] if len(sys.argv) > 2 else "the other pair"
        (LAB / "results").mkdir(exist_ok=True); (LAB / "results" / "grounding_review.json").write_text(json.dumps(r) + "\n", encoding="utf-8")
        print(f"Recorded: {r['supported']} of {r['reviewed']} claims supported, {r['partial']} partially, {r['unsupported']} unsupported, reviewed by {r['reviewer']}.")
        print("The scorecard now shows dimension 3: python cap4_heldout.py --show"); return
    listed = claims()
    print(f"{len(listed)} claims of this assistant, from seven open questions, each with the evidence it cites.\nReviewer: for each claim, is it supported by that evidence? Write s (supported), p (partially supported) or u (unsupported).\n")
    for i, (question, text, label, ev) in enumerate(listed, 1):
        print(f"{i:>2}. Question: {question}\n    Claim [{label}]: {text[:400]}\n    Evidence: {ev[:420]}\n")
    print(f'Then record the {len(listed)} verdicts, in order:  python cap5_review.py {",".join(["s"] * len(listed))} "names of the reviewers"')

if __name__ == "__main__":
    main()
