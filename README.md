# pantry-sdk (Python)

Official Python client for Pantry projects (database, auth, storage, realtime).
Zero dependencies — Python 3.10+ standard library only.

## Project URL

URL project berbentuk:

```text
https://pantry.example.com/v1/projects/<projectID>
```

Nilai ini ada di halaman Connect project. Bisa juga memberi origin telanjang
dan `project_id="prj_…"` terpisah.

## Dua jenis client

- `create_client(url, anon_key)` untuk aplikasi publik/edge. Anon key boleh
  terekspos; policy tetap menentukan data apa yang boleh dibaca/ditulis.
- `create_service_client(url, service_key)` hanya untuk server tepercaya.
  Service key melewati policy dan membuka akses administratif (termasuk `sql()`).
  Jangan pernah dikirim ke browser, mobile publik, atau repo.

Token end-user (`access_token` dari sign-in) berbeda dari anon key dan dari
sesi console. Untuk client non-browser, simpan `refresh_token` lalu panggil
`auth.refresh(...)`, atau teruskan token via `access_token=`.

## Install

```bash
pip install pantry-sdk
# atau dari checkout:
pip install ./packages/pantry-python
```

## Quickstart

```python
from pantry_client import create_client

client = create_client("https://pantry.example.com/v1/projects/prj_…", ANON_KEY)

# Database
rows = client.from_("tasks").eq("done", False).order("title").limit(10).execute()
client.from_("tasks").insert({"title": "Ship SDK", "done": False}).execute()
client.from_("tasks").update({"done": True}).eq("title", "Ship SDK").execute()

# Auth
payload = client.auth.sign_in("a@example.com", "password-123")
user = client.auth.get_user()

# Storage
obj = client.storage.from_("assets").upload("img/logo.png", b"...", content_type="image/png")
data = client.storage.from_("assets").download("img/logo.png")
signed = client.storage.from_("assets").signed_url("img/logo.png", 3600)
```

## Database

`client.from_("tasks")` (alias `client.from("tasks")`) membuat query builder
untuk satu collection.

```python
# Baca
client.from_("tasks").eq("status", "active").limit(25).execute()
client.from_("tasks").order("title", ascending=False).execute()
client.from_("tasks").by_id("rec_…")

# Tulis
client.from_("tasks").insert({"title": "Baru", "done": False}).execute()
client.from_("tasks").update({"done": True}).eq("title", "Baru").execute()
client.from_("tasks").delete().eq("done", True).execute()
```

Filter yang tersedia: `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `like`, `ilike`,
`in_`/`in`, `is_`/`is`, `is_not` (karena `in`/`is` kata kunci Python).

Batasan:

- Nama collection dan field harus sudah ada di schema Pantry. Field tak dikenal
  menghasilkan 422.
- `_id`, `_created_at`, `_updated_at` read-only.
- `update`/`delete` ber-filter mengambil row yang cocok lalu PATCH/DELETE satu
  per satu — API tidak punya bulk mutation.
- Rows adalah `dict` biasa (collection schemaless di sisi client).

Policy server tetap berlaku: tanpa grant, anon/user tetap mendapat 401/403 dan
row filter ditegakkan di server.

## Schema & permissions (service client)

Method bertipe untuk schema dan grant collection (server menolak anon key):

```python
service.create_collection("notes", [{"name": "body", "type": "string", "required": True}])
service.add_field("notes", {"name": "pinned", "type": "boolean"})
collections = service.list_collections()
service.set_permissions("notes", "anon", actions=["read"])  # using/check opsional
service.delete_permissions("notes", "anon")  # subject_id tersimpan "*"
service.delete_collection("notes")
```

Filter builder menggabungkan semua kondisi dengan AND, atau OR setelah
`.or_()`. API hanya punya satu grup datar (tanpa AND/OR campuran).

## SQL read-only untuk service client

```python
from pantry_client import create_service_client

admin = create_service_client(PROJECT_URL, SERVICE_KEY)
result = admin.sql("SELECT _id, title FROM c_tasks LIMIT 10")
# result == {"columns": [...], "rows": [...]}
```

- Hanya satu statement `SELECT` / `WITH ... SELECT`, read-only.
- Client anon menolak `sql()` secara lokal (tanpa request) dengan pesan jelas.

## Auth

```python
client.auth.sign_up("a@example.com", "password-123", name="A", metadata={"plan": "free"})
payload = client.auth.sign_in("a@example.com", "password-123")
user = client.auth.get_user()          # PantryUser
client.auth.sign_out()
client.auth.refresh(payload.refresh_token)
client.auth.request_password_reset(email)
client.auth.reset_password(token, new_password)
client.auth.change_password(current_password, new_password)
client.auth.verify_email(token)
client.auth.resend_verification(email)
client.auth.request_magic_link(email)
client.auth.magic_link(token)
client.auth.providers()
client.auth.oauth_start_url("github")  # redirect browser ke sini
```

`on_token` callback (opsional saat membuat client) menerima dict
`{"accessToken", "refreshToken", "user"}` setelah sign-in/sign-up/refresh.

## Storage

```python
bucket = client.storage.from_("assets")
bucket.list("images/", limit=50, offset=0)
bucket.upload("images/2026/logo.png", b"...", content_type="image/png")
bucket.download("images/2026/logo.png")     # -> bytes
bucket.remove("images/2026/logo.png")
bucket.move("images/a.png", "images/b.png") # rename, tidak menimpa target
bucket.signed_url("images/2026/logo.png", 3600)
```

- Upload adalah file mentah ke path object, bukan JSON.
- Bucket `public` mengizinkan read publik; write/delete tetap butuh grant.
- `signed_url` mengembalikan `SignedUrlResult(signed_url, path, expires_at)`.

## Realtime

```python
channel = client.channel("tasks-live")
channel.on("postgres_changes", {"event": "INSERT", "table": "tasks"}, lambda p: print(p))
channel.subscribe()  # blocking; iterate channel.stream() untuk kontrol manual
channel.send("ping", {"ok": True})
channel.presence()
```

Realtime berbasis SSE, process-local, tanpa replay setelah reconnect. Ambil
ulang data via query bila koneksi putus.

## Errors

Semua kegagalan naik sebagai `PantryError` dengan atribut `.status`, `.code`,
`.request_id`, dan `.message`. Tangani berdasarkan status:

- `401` belum ada credential cukup; `403` policy/IP/scope menolak;
- `404` tidak ditemukan/sengaja disembunyikan; `409` konflik unik/nama;
- `422` body/query tidak valid; `429` rate limit.

## API notes

- `update`/`delete` ber-filter adalah list + PATCH/DELETE per row.
- `insert` dengan list membuat satu row per panggilan POST, berurutan; kegagalan
  di tengah melempar error dan row sebelumnya tetap tersimpan.
- `count()` adalah terminal: mengembalikan total server (`total` envelope)
  untuk filter saat ini. `execute_list()` mengembalikan envelope penuh.
- Tidak ada `upsert()`: API tidak menyediakan endpoint upsert.
- Transport bisa diinjeksi lewat `client.http_client._transport` untuk test.
- Jangan pakai service client di kode yang dikirim ke pengguna.

## Troubleshooting singkat

- **`sql() requires a service (server) key`** — Anda memakai anon client;
  gunakan `create_service_client` di server.
- **401 setelah login di tempat lain** — token tidak diteruskan/kedaluwarsa;
  kirim `access_token` atau `refresh_token` yang masih valid.
- **403 pada collection yang terlihat di dashboard** — dashboard memakai sesi
  owner via console bridge; aplikasi memakai anon/user credential dan policy.
  Atur grant untuk subjek yang benar.
- **Signed URL langsung 404/403** — buat URL baru, cek path dan expiry.

Kontrak perilaku lengkap ada di `packages/pantry-js/README.md`.
