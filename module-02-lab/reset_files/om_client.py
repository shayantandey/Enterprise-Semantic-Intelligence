"""A small client for the OpenMetadata REST API, used by exercise 6. Python standard library only.

OpenMetadata runs on this laptop at http://localhost:8585 (see openmetadata/README.md). The client logs in with the
default administrator account of a fresh installation. If you changed that password in the OpenMetadata screens,
set the environment variable OM_PASSWORD in your terminal before you run a script; nothing is stored in a file.
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("OM_URL", "http://localhost:8585/api/v1")
USER = os.environ.get("OM_USER", "admin@open-metadata.org")


class OMError(Exception):
    pass


class Client:
    def __init__(self):
        self.token = None
        password = os.environ.get("OM_PASSWORD", "admin")
        body = {"email": USER, "password": base64.b64encode(password.encode()).decode()}
        self.token = self._call("POST", "/users/login", body)["accessToken"]

    def _call(self, method, path, body=None, content_type="application/json"):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(BASE + path, data=data, method=method)
        req.add_header("Content-Type", content_type)
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8")
                return json.loads(text) if text else {}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            detail = e.read().decode("utf-8", "replace")[:300]
            if e.code == 401 and path == "/users/login":
                raise OMError("OpenMetadata refused the login. If you changed the admin password, set OM_PASSWORD in this terminal.")
            raise OMError(f"OpenMetadata answered {e.code} to {method} {path}: {detail}")
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            raise OMError("OpenMetadata is not answering at http://localhost:8585. Start it in the folder openmetadata with "
                          "docker compose up -d, wait until docker compose ps shows openmetadata_server as healthy, "
                          "and run this script again.")

    def get(self, path, **params):
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        return self._call("GET", path + q)

    def post(self, path, body):
        return self._call("POST", path, body)

    def put(self, path, body):
        return self._call("PUT", path, body)

    def patch(self, path, ops):
        return self._call("PATCH", path, ops, content_type="application/json-patch+json")

    def table(self, fqn, fields="tags,columns"):
        return self.get("/tables/name/" + urllib.parse.quote(fqn, safe=""), fields=fields)


def version():
    """The server version, without logging in, or None if nothing answers."""
    try:
        with urllib.request.urlopen(BASE + "/system/version", timeout=10) as r:
            return json.loads(r.read().decode("utf-8")).get("version")
    except Exception:
        return None
