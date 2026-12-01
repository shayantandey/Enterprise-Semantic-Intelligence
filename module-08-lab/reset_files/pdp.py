"""The client of the policy decision point, provided. The decision point is Open Policy Agent (OPA) in the container
esi8-opa. The policy is policy/authz.rego and the facts it reasons over are policy/data.json; load() sends both to OPA.

Every enforcement point in the lab asks decide(). None of them keeps a copy of the rules. When OPA cannot be reached the
answer is deny: the lab fails closed."""
import sys, json, os, re, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = os.environ.get("OPA_URL", "http://localhost:8188").rstrip("/")
_loaded = False

class PolicyError(Exception):
    """OPA rejected the policy file. The message is OPA's own, with the line number."""

_prev_hook = sys.excepthook
def _hook(kind, value, tb):
    """A policy that OPA rejects is the participant's most likely mistake in lab 1: print OPA's message without a traceback."""
    if issubclass(kind, PolicyError):
        print(f"\n{value}\n\nCorrect policy/authz.rego at the line OPA names and run the script again. solutions/authz.rego is the worked version.")
    else:
        _prev_hook(kind, value, tb)
sys.excepthook = _hook

def _call(method, path, body=None, ctype="application/json", url=None, timeout=5):
    req = urllib.request.Request((url or URL) + path, body, {"Content-Type": ctype}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode()

def policy_text():
    """policy/authz.rego, or the worked version while a TODO in it is still unwritten (with a note, so that later labs run)."""
    text = (HERE / "policy" / "authz.rego").read_text(encoding="utf-8")
    if re.search(r"^\s*false\s*#\s*TODO", text, re.M) and (HERE / "solutions" / "authz.rego").exists() and os.environ.get("STRICT_TODO") != "1":
        print("  NOTE: policy/authz.rego still has a TODO, using solutions/authz.rego")
        text = (HERE / "solutions" / "authz.rego").read_text(encoding="utf-8")
    return text

def load(data=None, text=None):
    """Send the policy and its data to OPA. Called once by the first decision of a script, and again after a change."""
    global _loaded
    try:
        _call("PUT", "/v1/policies/corvane", (text or policy_text()).encode(), "text/plain")
    except urllib.error.HTTPError as e:
        raise PolicyError("OPA rejected policy/authz.rego:\n" + "\n".join(f"  line {x.get('location', {}).get('row', '?')}: {x.get('message')}" for x in json.loads(e.read().decode()).get("errors", [])))
    except OSError as e:
        raise SystemExit(f"Cannot reach Open Policy Agent at {URL}.\nIs the container running? Try: docker compose up -d   then   docker compose ps\nLast error: {e}")
    _call("PUT", "/v1/data/corvane", json.dumps(data or current_data()).encode())
    _loaded = True

def current_data():
    return json.loads((HERE / "policy" / "data.json").read_text(encoding="utf-8"))

def _ask(rule, payload, url=None):
    if not _loaded and url is None: load()
    return json.loads(_call("POST", f"/v1/data/corvane/authz/{rule}", json.dumps({"input": payload}).encode(), url=url)).get("result")

def decide(user, source, resource, detail=None, url=None):
    """Ask the decision point whether a user may use a resource of a source. Returns {"allow", "role", "reason", "policy_version"}.
    detail may carry the metric name, which the policy needs for a withdrawn metric. Any failure to get an answer is a deny."""
    payload = {"user": user, "source": source, "resource": resource, "metric": (detail or {}).get("metric", "")}
    try:
        d = _ask("decision", payload, url)
        if not isinstance(d, dict) or "allow" not in d: raise ValueError("no decision in OPA's reply")
        return d
    except (OSError, ValueError) as e:
        return {"allow": False, "role": "unknown", "policy_version": "unavailable",
                "reason": f"The policy decision point gave no answer ({type(e).__name__}), so the request is denied."}

def conclusion(user, required, url=None):
    """deny-if-any-source-denies: may this user be shown a conclusion drawn from all of the required (source, resource) pairs?"""
    try:
        return _ask("conclusion", {"user": user, "required": [{"source": s, "resource": r} for s, r in required]}, url) is True
    except OSError:
        return False

def entitled(user, source):
    """The resources of one source that the user may use: named graph areas, document audiences, metric domains."""
    try:
        return sorted(_ask("entitled", {"user": user, "source": source}) or [])
    except OSError:
        return []

def users():
    return current_data()["users"]
