"""Pantry client facade: create_client (anon) / create_service_client (server key)."""

from .auth import AuthClient
from .http import HttpClient
from .query import QueryBuilder
from .realtime import RealtimeChannel
from .storage import StorageClient


class PantryClient:
    def __init__(self, http):
        self._http = http
        self.auth = AuthClient(http)
        self.storage = StorageClient(http)

    @property
    def http_client(self):
        return self._http

    def from_(self, table):
        return QueryBuilder(self._http, table)

    def sql(self, query):
        """Run one read-only SELECT (service key only; the anon client refuses locally)."""
        if not self._http.is_service_key():
            raise RuntimeError(
                "sql() requires a service (server) key: use create_service_client(...). Never embed it in a browser.")
        data = self._http.request("POST", self._http.project_url("database", "/sql/query"),
                                  body={"sql": query}) or {}
        return {"columns": data.get("columns") or [], "rows": data.get("rows") or []}

    def channel(self, name, client_id=None):
        return RealtimeChannel(self._http, name, client_id=client_id)


setattr(PantryClient, "from", PantryClient.from_)


def create_client(url, key=None, project_id=None, project_path=None,
                  access_token=None, on_token=None):
    """Client for browser/server apps with the publishable anon key."""
    return PantryClient(HttpClient(url, key=key, project_id=project_id, project_path=project_path,
                                   access_token=access_token, on_token=on_token))


def create_service_client(url, service_key, project_id=None, project_path=None,
                          access_token=None, on_token=None):
    """Privileged client (service key; never ship to a browser)."""
    return PantryClient(HttpClient(url, key=service_key, project_id=project_id, project_path=project_path,
                                   access_token=access_token, on_token=on_token, service_key=True))
