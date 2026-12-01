"""The enforcement points' shared entry, provided. Every tool and the assistant call guard() before they read anything.
guard() is yours (lab 1): it asks the policy decision point, writes the audit row and raises Denied when the answer is no."""
import labkit, ops, pdp

class Denied(Exception):
    """Raised by an enforcement point when the policy decision point says no. Carries the reason and the resource."""
    def __init__(self, reason, source="", resource=""):
        super().__init__(reason); self.reason, self.source, self.resource = reason, source, resource

_guard = labkit.use("lab01_authorize", "guard")
_filter = labkit.use("lab01_authorize", "filter_context")

def guard(user, source, resource, point, detail=None):
    """Ask, record, and raise Denied on a deny. Returns the decision with the id of its audit row under "audit_id"."""
    return _guard(user, source, resource, point, pdp.decide, ops.record, detail)

def filter_context(user, evidence):
    """Keep only the evidence this user may see. Returns (kept, dropped)."""
    cache = {}
    def permitted(source, resource):
        if (source, resource) not in cache: cache[(source, resource)] = pdp.decide(user, source, resource)["allow"]
        return cache[(source, resource)]
    return _filter(evidence, permitted)
