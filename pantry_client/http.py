"""HTTP plumbing: project-URL parsing, the {request_id,status,data|error}
envelope, and a small injectable transport (tests pass a fake)."""

import json
import re
import urllib.parse
import urllib.request

from .errors import PantryError

_PROJECT_PATH_RE = re.compile(r"^(/v1/projects/[^/]+)/?$")
_PROJECT_SEGMENT_RE = re.compile(r"/projects/([^/]+)")


def storage_path(bucket: str, object_path: str | None = None) -> str:
    base = f"/buckets/{urllib.parse.quote(bucket, safe='')}"
    if not object_path:
        return base
    return base + "/objects/" + "/".join(
        urllib.parse.quote(seg, safe="") for seg in object_path.split("/")
    )


def encode_query(params: dict) -> str:
    pairs = [(k, str(v)) for k, v in params.items() if v is not None]
    if not pairs:
        return ""
    return "?" + urllib.parse.urlencode(pairs)


def _urllib_transport(method, url, headers, body):
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class HttpClient:
    def __init__(self, url, key=None, project_id=None, project_path=None,
                 access_token=None, on_token=None, service_key=False,
                 transport=None, timeout=30):
        trimmed = (url or "").rstrip("/")
        m = re.match(r"^(.*?)(\/v1\/projects\/[^/]+)\/?$", trimmed)
        if m:
            self.base_url = m.group(1)
            self.project_path = m.group(2)
        else:
            self.base_url = trimmed
            pid = project_id or self._extract_project_id(trimmed)
            self.project_path = project_path or f"/v1/projects/{pid}"
        if project_path:
            self.project_path = project_path.rstrip("/")
        self.api_key = key
        self.access_token = access_token  # str or callable
        self.on_token = on_token
        self.service_key_flag = bool(service_key)
        self._transport = transport or _urllib_transport
        self.timeout = timeout

    @staticmethod
    def _extract_project_id(url):
        m = _PROJECT_SEGMENT_RE.search(url)
        if m:
            return m.group(1)
        raise ValueError(
            "PantryClient: pass a project URL like `https://host/v1/projects/<projectID>` or set project_id"
        )

    def is_service_key(self):
        return self.service_key_flag

    def url_for(self, path):
        return self.base_url + (path if path.startswith("/") else "/" + path)

    def project_url(self, module, suffix=""):
        return self.url_for(f"{self.project_path}/{module}{suffix}")

    def _token(self):
        return self.access_token() if callable(self.access_token) else self.access_token

    def request(self, method, url, body=None, headers=None, raw=False):
        hdrs = dict(headers or {})
        if self.api_key and "X-Pantry-Key" not in hdrs:
            hdrs["X-Pantry-Key"] = self.api_key
        token = self._token()
        if token and "Authorization" not in hdrs:
            hdrs["Authorization"] = f"Bearer {token}"
        data = None
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                data = bytes(body)
            elif isinstance(body, str):
                data = body.encode()
            else:
                hdrs.setdefault("Content-Type", "application/json")
                data = json.dumps(body).encode()
        status, payload = self._transport(method, url, hdrs, data)
        if raw:
            if not (200 <= status < 300):
                raise PantryError(f"request failed ({status})", status=status)
            return payload
        text = payload.decode("utf-8", "replace") if payload else ""
        parsed = None
        if text.strip():
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
        if not (200 <= status < 300) or (isinstance(parsed, dict) and parsed.get("status") == "error"):
            err = (parsed or {}).get("error", {}) if isinstance(parsed, dict) else {}
            raise PantryError(
                err.get("message") or f"request failed ({status})",
                status=status, code=err.get("code"),
                request_id=(parsed or {}).get("request_id") if isinstance(parsed, dict) else None,
            )
        if isinstance(parsed, dict):
            return parsed.get("data")
        return None

    def blob(self, method, url):
        return self.request(method, url, raw=True)


def as_list(data):
    """Normalize a list payload (array or envelope object) to a ListResult-shaped dict."""
    if isinstance(data, list):
        return {"items": data, "total": len(data), "limit": len(data), "offset": 0}
    if isinstance(data, dict) and "items" in data:
        return data
    return {"items": [], "total": 0, "limit": 0, "offset": 0}
