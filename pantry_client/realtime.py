"""Realtime channel over SSE (mirrors the JS RealtimeChannel)."""

import json
import urllib.parse
import urllib.request

from .errors import PantryError


class RealtimeChannel:
    def __init__(self, http, name, client_id=None):
        self._http = http
        self.name = name
        self.client_id = client_id
        self._handlers = {}  # "table|event" -> [callbacks]

    def on(self, _type, filter, callback):
        key = f"{filter.get('table') or self.name}|{filter.get('event') or '*'}"
        self._handlers.setdefault(key, []).append(callback)
        return self

    def _dispatch(self, payload):
        for key, cbs in self._handlers.items():
            table, _, event = key.partition("|")
            if table and table != "*" and table != payload.get("table"):
                continue
            if event and event != "*" and event != payload.get("type"):
                continue
            for cb in cbs:
                cb(payload)

    def subscribe(self, blocking=False):
        """Block (default) and dispatch events until the stream closes, or
        return a generator when blocking=False is not used. For simple
        scripts subscribe() runs the loop; use .stream() for iteration."""
        for payload in self.stream():
            self._dispatch(payload)
        return self

    def stream(self):
        filter_key = next(iter(self._handlers), "*|*")
        table, _, event = filter_key.partition("|")
        params = {"table": table or self.name}
        if event and event != "*":
            params["event"] = event
        if self.client_id:
            params["client"] = self.client_id
        # Headers below are the primary credential transport; the query
        # fallback keeps behaviour identical to the JS SDK. The server only
        # honours a client key from the query string.
        if self._http.api_key:
            params["key"] = self._http.api_key
        token = self._http._token()
        if token:
            params["access_token"] = token
        url = self._http.project_url("realtime", "/subscribe") + "?" + urllib.parse.urlencode(params)
        if not hasattr(urllib.request, "urlopen"):
            raise PantryError("SSE unavailable", status=0)
        req = urllib.request.Request(url, method="GET")
        if self._http.api_key:
            req.add_header("X-Pantry-Key", self._http.api_key)
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req) as resp:
            event_kind = None
            for raw in resp:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith("event:"):
                    event_kind = line[6:].strip()
                elif line.startswith("data:"):
                    try:
                        payload = json.loads(line[5:].strip())
                    except ValueError:
                        continue
                    yield event_kind or payload
                    event_kind = None

    def send(self, event, payload=None):
        self._http.request("POST", self._http.project_url("realtime", "/broadcast"),
                           body={"channel": self.name, "event": event, "payload": payload or {}})

    def presence(self):
        data = self._http.request("GET", self._http.project_url(
            "realtime", f"/presence?channel={urllib.parse.quote(self.name, safe='')}"))
        return (data or {}).get("presence") or {}

    def unsubscribe(self):
        # subscribe()/stream() are blocking; closing is handled by the caller
        # breaking out of the iteration. Kept for API parity with the JS SDK.
        self._handlers.clear()
