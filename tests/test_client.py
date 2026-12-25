import json
import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pantry_client import create_client, create_service_client, PantryError
from pantry_client.http import HttpClient


def make_transport(handler):
    calls = []

    def transport(method, url, headers, body):
        calls.append({"method": method, "url": url, "headers": headers, "body": body})
        return handler(method, url, headers, body)

    transport.calls = calls
    return transport


def envelope(data, status=200):
    return status, json.dumps({"request_id": "r1", "status": "success", "data": data}).encode()


class URLTests(unittest.TestCase):
    def test_derives_base_from_project_url(self):
        h = HttpClient("https://pantry.example.com/v1/projects/prj_1", key="k")
        self.assertEqual(h.base_url, "https://pantry.example.com")
        self.assertEqual(h.project_path, "/v1/projects/prj_1")

    def test_project_id_option(self):
        h = HttpClient("https://pantry.example.com", key="k", project_id="prj_9")
        self.assertEqual(h.project_path, "/v1/projects/prj_9")

    def test_missing_project_raises(self):
        with self.assertRaises(ValueError):
            HttpClient("https://pantry.example.com", key="k")


class QueryTests(unittest.TestCase):
    def test_select_url_and_filters(self):
        seen = {}

        def handler(method, url, headers, body):
            seen["url"] = url
            return envelope({"items": [{"_id": "rec_1", "title": "hi"}], "total": 1, "limit": 5, "offset": 0})

        transport = make_transport(handler)
        client = create_client("https://h/v1/projects/prj_1", "key_anon")
        client._http._transport = transport
        rows = client.from_("tasks").eq("done", False).gte("priority", 1).order("title", ascending=False).limit(5).execute()
        self.assertEqual(rows[0]["_id"], "rec_1")
        self.assertIn("limit=5", seen["url"])
        import urllib.parse
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(seen["url"]).query)
        filt = json.loads(qs["filter"][0])
        self.assertEqual(filt["conditions"][0], {"field": "done", "op": "eq", "value": False})

    def test_insert_uses_post(self):
        def handler(method, url, headers, body):
            self.assertEqual(method, "POST")
            return envelope({"_id": "rec_9", "title": "x"}, 201)

        transport = make_transport(handler)
        client = create_service_client("https://h/v1/projects/prj_1", "key_service")
        client._http._transport = transport
        rows = client.from_("tasks").insert({"title": "x"}).execute()
        self.assertEqual(rows[0]["_id"], "rec_9")

    def test_insert_list_posts_each_row(self):
        bodies = []

        def handler(method, url, headers, body):
            self.assertEqual(method, "POST")
            row = json.loads(body)
            bodies.append(row)
            return envelope({"_id": "rec_" + row["title"], "title": row["title"]}, 201)

        transport = make_transport(handler)
        client = create_service_client("https://h/v1/projects/prj_1", "key_service")
        client._http._transport = transport
        rows = client.from_("tasks").insert([{"title": "a"}, {"title": "b"}]).execute()
        self.assertEqual(bodies, [{"title": "a"}, {"title": "b"}])
        self.assertEqual([r["title"] for r in rows], ["a", "b"])

    def test_insert_empty_list_makes_no_request(self):
        transport = make_transport(lambda m, u, h, b: envelope({"_id": "rec_x"}, 201))
        client = create_service_client("https://h/v1/projects/prj_1", "key_service")
        client._http._transport = transport
        self.assertEqual(client.from_("tasks").insert([]).execute(), [])
        self.assertEqual(transport.calls, [])

    def test_count_returns_envelope_total(self):
        def handler(method, url, headers, body):
            return envelope({"items": [{"_id": "rec_1"}, {"_id": "rec_2"}], "total": 42, "limit": 2, "offset": 0})

        transport = make_transport(handler)
        client = create_client("https://h/v1/projects/prj_1", "key_anon")
        client._http._transport = transport
        self.assertEqual(client.from_("tasks").eq("done", False).limit(2).count(), 42)
        full = client.from_("tasks").limit(2).execute_list()
        self.assertEqual(full["total"], 42)
        self.assertEqual(len(full["items"]), 2)

    def test_no_upsert_alias(self):
        # The API has no upsert endpoint, so the builder must not fake one.
        client = create_client("https://h/v1/projects/prj_1", "key_anon")
        self.assertFalse(hasattr(client.from_("tasks"), "upsert"))

    def test_error_envelope(self):
        transport = make_transport(lambda m, u, h, b: (403, json.dumps(
            {"request_id": "r5", "status": "error", "error": {"code": "forbidden", "message": "no"}}).encode()))
        client = create_client("https://h/v1/projects/prj_1", "key_anon")
        client._http._transport = transport
        with self.assertRaises(PantryError) as ctx:
            client.from_("tasks").select().execute()
        self.assertEqual(ctx.exception.status, 403)
        self.assertEqual(ctx.exception.code, "forbidden")


class SchemaTests(unittest.TestCase):
    def test_or_flips_filter_group(self):
        seen = {}

        def handler(method, url, headers, body):
            seen["url"] = url
            return envelope({"items": [], "total": 0, "limit": 25, "offset": 0})

        transport = make_transport(handler)
        client = create_client("https://h/v1/projects/prj_1", "key_anon")
        client._http._transport = transport
        client.from_("tasks").eq("done", False).eq("title", "x").or_().execute()
        import urllib.parse
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(seen["url"]).query)
        filt = json.loads(qs["filter"][0])
        self.assertEqual(filt["op"], "or")
        self.assertEqual(len(filt["conditions"]), 2)

    def test_collection_and_permission_methods(self):
        calls = []

        def handler(method, url, headers, body):
            calls.append((method, url, json.loads(body) if body else None))
            if method == "GET" and url.endswith("/collections"):
                return envelope({"items": [{"id": "col_1", "name": "tasks", "fields": []}], "total": 1, "limit": 1, "offset": 0})
            if method == "GET" and url.endswith("/permissions"):
                return envelope({"items": [{"subject_type": "anon", "subject_id": "*", "actions": ["read"]}], "total": 1, "limit": 1, "offset": 0})
            return envelope({"id": "col_1", "name": "tasks", "fields": [{"name": "title", "type": "string"}]})

        transport = make_transport(handler)
        client = create_service_client("https://h/v1/projects/prj_1", "key_service")
        client._http._transport = transport

        self.assertEqual(client.list_collections()[0]["name"], "tasks")
        client.create_collection("tasks", [{"name": "title", "type": "string", "required": True}])
        self.assertEqual(calls[1][0], "POST")
        self.assertEqual(calls[1][2], {"name": "tasks", "fields": [{"name": "title", "type": "string", "required": True}]})
        client.add_field("tasks", {"name": "done", "type": "boolean"})
        self.assertIn("/collections/tasks/fields", calls[2][1])
        client.delete_collection("tasks")
        self.assertEqual(calls[3][0], "DELETE")

        self.assertEqual(client.list_permissions("tasks")[0]["subject_type"], "anon")
        client.set_permissions("tasks", "anon", actions=["read"])
        self.assertEqual(calls[5][0], "PUT")
        self.assertEqual(calls[5][2], {"subject_type": "anon", "subject_id": "*", "actions": ["read"]})
        client.delete_permissions("tasks", "anon")
        self.assertEqual(calls[6][0], "DELETE")
        self.assertEqual(calls[6][2], {"subject_type": "anon", "subject_id": "*"})


class AuthTests(unittest.TestCase):
    def test_sign_in_emits_token(self):
        seen = {}

        def handler(method, url, headers, body):
            seen["body"] = json.loads(body)
            return envelope({"user": {"id": "eu_1"}, "access_token": "tok", "refresh_token": "ref"})

        tokens = []
        transport = make_transport(handler)
        client = create_client("https://h/v1/projects/prj_1", "key_anon", on_token=tokens.append)
        client._http._transport = transport
        payload = client.auth.sign_in("a@example.com", "password-123")
        self.assertEqual(payload.access_token, "tok")
        self.assertEqual(tokens[0]["accessToken"], "tok")
        self.assertEqual(seen["body"]["email"], "a@example.com")


class SqlTests(unittest.TestCase):
    def test_service_sql_and_anon_refusal(self):
        transport = make_transport(lambda m, u, h, b: envelope(
            {"columns": ["_id"], "rows": [{"_id": "rec_1"}], "total": 1}))
        svc = create_service_client("https://h/v1/projects/prj_1", "key_service")
        svc._http._transport = transport
        result = svc.sql("SELECT _id FROM c_tasks")
        self.assertEqual(result["columns"], ["_id"])

        calls = {"n": 0}

        def counting(m, u, h, b):
            calls["n"] += 1
            return envelope({})

        anon = create_client("https://h/v1/projects/prj_1", "key_anon")
        anon._http._transport = counting
        with self.assertRaises(RuntimeError):
            anon.sql("SELECT 1 AS ok")
        self.assertEqual(calls["n"], 0)


class StorageTests(unittest.TestCase):
    def test_upload_path(self):
        seen = {}

        def handler(method, url, headers, body):
            seen["url"] = url
            return envelope({"bucket": "assets", "path": "img/logo.png"}, 201)

        transport = make_transport(handler)
        client = create_client("https://h/v1/projects/prj_1", "key_anon")
        client._http._transport = transport
        client.storage.from_("assets").upload("img/logo.png", b"bytes", content_type="image/png")
        self.assertIn("/storage/buckets/assets/objects/img/logo.png", seen["url"])


if __name__ == "__main__":
    unittest.main()
