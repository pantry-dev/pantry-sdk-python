"""Supabase-style query builder for one collection (table)."""

import json
import urllib.parse

from .http import as_list, encode_query

_OP_MAP = {
    "eq": "eq", "neq": "ne", "ne": "ne", "gt": "gt", "gte": "gte", "lt": "lt",
    "lte": "lte", "like": "like", "ilike": "like", "in": "in", "nin": "nin",
    "is": "eq", "isnot": "ne",
}


class QueryBuilder:
    def __init__(self, http, table):
        self._http = http
        self._table = table
        self._conditions = []
        self._group_op = "and"
        self._sorts = []
        self._range_from = None
        self._range_count = None
        self._single_id = None
        self._mode = "select"
        self._payload = None

    # -- filters ---------------------------------------------------------
    def _add(self, field, op, value=None, values=None):
        mapped = _OP_MAP.get(op, op)
        if mapped in ("in", "nin"):
            vals = values if values is not None else (value if isinstance(value, list) else [value])
            self._conditions.append({"field": field, "op": mapped, "values": list(vals)})
        elif op in ("is", "isnot"):
            self._conditions.append({"field": field, "op": mapped, "value": value})
        else:
            self._conditions.append({"field": field, "op": mapped, "value": value})
        return self

    def eq(self, field, value): return self._add(field, "eq", value)
    def neq(self, field, value): return self._add(field, "neq", value)
    def gt(self, field, value): return self._add(field, "gt", value)
    def gte(self, field, value): return self._add(field, "gte", value)
    def lt(self, field, value): return self._add(field, "lt", value)
    def lte(self, field, value): return self._add(field, "lte", value)
    def like(self, field, pattern): return self._add(field, "like", pattern)
    def ilike(self, field, pattern): return self._add(field, "like", pattern)
    def in_(self, field, values): return self._add(field, "in", values=values)
    # `in` is a keyword in Python; the JS name is kept as an alias.
    def is_(self, field, value): return self._add(field, "is", value)
    def is_not(self, field, value): return self._add(field, "isnot", value)

    def or_(self):
        """Combine every condition with OR instead of AND (flat group; the
        API filter has no mixed AND/OR nesting)."""
        self._group_op = "or"
        return self

    # -- shaping ---------------------------------------------------------
    def order(self, field, ascending=True):
        self._sorts.append({"field": field, "desc": not ascending})
        return self
    def limit(self, count):
        self._range_count = count
        return self
    def range(self, frm, to=None):
        self._range_from = frm
        if to is not None:
            self._range_count = to - frm + 1
        return self
    def select(self, columns=None):
        return self

    # -- mutations -------------------------------------------------------
    def insert(self, values):
        self._mode = "insert"
        self._payload = values
        return self
    def update(self, values):
        self._mode = "update"
        self._payload = values
        return self
    def delete(self):
        self._mode = "delete"
        return self

    # -- execution -------------------------------------------------------
    def _rows_path(self, suffix=""):
        return self._http.project_url(
            "database", f"/collections/{urllib.parse.quote(self._table, safe='')}/rows{suffix}")

    def _query_string(self):
        params = {}
        if self._conditions:
            params["filter"] = json.dumps({"op": self._group_op, "conditions": self._conditions})
        if self._sorts:
            params["sort"] = ",".join(("-" if s["desc"] else "") + s["field"] for s in self._sorts)
        if self._range_count is not None:
            params["limit"] = self._range_count
        if self._range_from is not None:
            params["offset"] = self._range_from
        return encode_query(params)

    def by_id(self, row_id):
        data = self._http.request("GET", self._rows_path("/" + urllib.parse.quote(str(row_id), safe="")))
        return data

    def execute(self):
        if self._mode == "insert":
            # The API creates one row per POST; a list payload is inserted row
            # by row in order. A failure midway raises and leaves earlier rows
            # in place (no transaction to roll back).
            values = self._payload if isinstance(self._payload, list) else [self._payload]
            return [self._http.request("POST", self._rows_path(), body=value) for value in values]
        if self._mode == "update":
            if self._single_id:
                data = self._http.request("PATCH", self._rows_path("/" + urllib.parse.quote(str(self._single_id), safe="")), body=self._payload)
                return [data]
            updated = []
            for row in self._list_for_update():
                rid = str(row.get("_id"))
                updated.append(self._http.request("PATCH", self._rows_path("/" + urllib.parse.quote(rid, safe="")), body=self._payload))
            return updated
        if self._mode == "delete":
            if self._single_id:
                self._http.request("DELETE", self._rows_path("/" + urllib.parse.quote(str(self._single_id), safe="")))
                return []
            for row in self._list_for_update():
                rid = str(row.get("_id"))
                self._http.request("DELETE", self._rows_path("/" + urllib.parse.quote(rid, safe="")))
            return []
        data = self._http.request("GET", self._rows_path() + self._query_string())
        return as_list(data)["items"]

    def execute_list(self):
        """Run a select and return the full list envelope (items/total/limit/offset)."""
        data = self._http.request("GET", self._rows_path() + self._query_string())
        return as_list(data)

    def count(self):
        """Return the server-side total of rows matching the current filters.

        The list endpoint always computes `total` over the filtered set
        (limit/offset do not affect it), so this is one GET whose `total` is
        returned; the page of rows in the same response is discarded.
        """
        return self.execute_list()["total"]

    # fetch* aliases (snake_case, Pythonic entry points)
    def fetch(self): return self.execute()

    def _list_for_update(self):
        data = self._http.request("GET", self._rows_path() + self._query_string())
        return as_list(data)["items"]


# `in()` cannot be a method name in Python; expose it via setattr for parity.
setattr(QueryBuilder, "in", QueryBuilder.in_)
setattr(QueryBuilder, "is", QueryBuilder.is_)
setattr(QueryBuilder, "or", QueryBuilder.or_)
