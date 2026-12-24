# pantry-sdk (Python)

Official Python client for Pantry projects (database, auth, storage, realtime).
Zero dependencies — Python 3.10+ standard library only.

## Install

```bash
pip install pantry-sdk
# or, from a checkout:
pip install ./packages/pantry-python
```

## Quickstart

```python
from pantry_client import create_client, create_service_client

client = create_client("https://pantry.example.com/v1/projects/prj_…", ANON_KEY)

tasks = client.from_("tasks").eq("done", False).order("title").limit(10).execute()
client.from_("tasks").insert({"title": "Ship SDK", "done": False}).execute()

payload = client.auth.sign_in("a@example.com", "password-123")
obj = client.storage.from_("assets").upload("img/logo.png", b"...", content_type="image/png")

admin = create_service_client(PROJECT_URL, SERVICE_KEY)
admin.sql("SELECT _id, title FROM c_tasks LIMIT 10")
```

## Notes

- `from_` / `from` both work (`from` is a Python keyword, so `client.from_("tasks")`
  is the primary spelling; `in_`/`is_` likewise, with `in`/`is` set as aliases).
- Rows are plain `dict`s. Errors raise `PantryError` with `.status`, `.code`, `.request_id`.
- Two client kinds: anon (publishable) and service (server key, bypasses policies).
  `sql()` refuses locally on the anon client, matching the JS SDK.
- `update()`/`delete()` with filters resolve matching rows then PATCH/DELETE one by
  one — the API has no bulk mutation.

See the JS SDK README (`packages/pantry-js/README.md`) for the full behaviour contract.
