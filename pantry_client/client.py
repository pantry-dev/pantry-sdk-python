"""Pantry client facade: create_client (anon) / create_service_client (server key)."""

import urllib.parse

from .auth import AuthClient
from .http import HttpClient, as_list
from .query import QueryBuilder
from .realtime import RealtimeChannel
from .storage import StorageClient

_WILDCARD_SUBJECTS = {"any", "anon", "authenticated"}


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

    # -- Schema (collections & fields; service key required by the API) ----

    def _collections_url(self, suffix=""):
        return self._http.project_url("database", "/collections" + suffix)

    def list_collections(self):
        """List the project's collections with their fields."""
        return as_list(self._http.request("GET", self._collections_url()))["items"]

    def get_collection(self, name):
        """Fetch one collection (with fields) by name."""
        return self._http.request(
            "GET", self._collections_url("/" + urllib.parse.quote(name, safe="")))

    def create_collection(self, name, fields):
        """Create a collection. `fields` is a list of dicts such as
        {"name": "title", "type": "string", "required": True}."""
        return self._http.request(
            "POST", self._collections_url(), body={"name": name, "fields": fields})

    def delete_collection(self, name):
        """Delete a collection and all of its rows."""
        self._http.request(
            "DELETE", self._collections_url("/" + urllib.parse.quote(name, safe="")))

    def add_field(self, collection, field):
        """Add one field dict to a collection; returns the updated collection."""
        return self._http.request(
            "POST",
            self._collections_url(
                "/" + urllib.parse.quote(collection, safe="") + "/fields"),
            body=field)

    # -- Row permissions (service key required by the API) -----------------

    def _permissions_url(self, collection):
        return self._collections_url(
            "/" + urllib.parse.quote(collection, safe="") + "/permissions")

    def list_permissions(self, collection):
        """List the grants (permissions) of one collection."""
        return as_list(self._http.request("GET", self._permissions_url(collection)))["items"]

    def set_permissions(self, collection, subject_type, subject_id="*",
                        actions=None, using=None, check=None):
        """Create or replace one subject's grant on a collection.
        `using`/`check` are row-filter dicts (or None for unrestricted)."""
        body = {"subject_type": subject_type, "subject_id": subject_id,
                "actions": list(actions or [])}
        if using is not None:
            body["using"] = using
        if check is not None:
            body["check"] = check
        return self._http.request("PUT", self._permissions_url(collection), body=body)

    def delete_permissions(self, collection, subject_type, subject_id="*"):
        """Remove every grant of one subject. For any/anon/authenticated
        role subjects the stored id is "*", which is the default."""
        if subject_type in _WILDCARD_SUBJECTS and subject_id == "":
            subject_id = "*"
        self._http.request("DELETE", self._permissions_url(collection), body={
            "subject_type": subject_type, "subject_id": subject_id})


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
