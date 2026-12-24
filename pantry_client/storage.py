"""Storage client (mirrors the JS StorageClient / BucketClient)."""

import urllib.parse

from .http import encode_query, storage_path
from .types import Bucket, BucketView, SignedUrlResult, StorageObject


class StorageClient:
    def __init__(self, http):
        self._http = http

    def from_(self, bucket):
        return BucketClient(self._http, bucket)

    def list_buckets(self):
        data = self._http.request("GET", self._http.project_url("storage", "/buckets"))
        return [Bucket.from_dict(b) for b in (data or {}).get("items") or []]

    def create_bucket(self, name, max_file_mb=None, public=None, allowed_mimes=None):
        body = {"name": name}
        if max_file_mb is not None:
            body["max_file_mb"] = max_file_mb
        if public is not None:
            body["public"] = public
        if allowed_mimes is not None:
            body["allowed_mimes"] = allowed_mimes
        return Bucket.from_dict(self._http.request("POST", self._http.project_url("storage", "/buckets"), body=body))

    def update_bucket(self, name, new_name=None, max_file_mb=None, public=None, allowed_mimes=None):
        body = {}
        if new_name is not None:
            body["name"] = new_name
        if max_file_mb is not None:
            body["max_file_mb"] = max_file_mb
        if public is not None:
            body["public"] = public
        if allowed_mimes is not None:
            body["allowed_mimes"] = allowed_mimes
        return Bucket.from_dict(self._http.request(
            "PATCH", self._http.project_url("storage", f"/buckets/{urllib.parse.quote(name, safe='')}"), body=body))


class BucketClient:
    def __init__(self, http, bucket):
        self._http = http
        self.bucket = bucket

    def _url(self, path):
        return self._http.project_url("storage", path)

    def _object_url(self, path):
        return self._url(storage_path(self.bucket, path))

    def list(self, prefix="", limit=None, offset=None):
        data = self._http.request("GET", self._url(storage_path(self.bucket)) + encode_query(
            {"prefix": prefix or None, "limit": limit, "offset": offset})) or {}
        view = BucketView(total=data.get("total", 0), limit=data.get("limit", 0),
                          offset=data.get("offset", 0), raw=data)
        meta = {k: data.get(k) for k in ("id", "name", "max_file_mb", "public", "created_at", "updated_at")}
        view.bucket = Bucket.from_dict(meta)
        view.objects = [StorageObject.from_dict(o) for o in data.get("objects") or []]
        return view

    def upload(self, path, data, content_type=None):
        headers = {"Content-Type": content_type} if content_type else None
        return StorageObject.from_dict(self._http.request("PUT", self._object_url(path), body=data, headers=headers))

    def download(self, path):
        return self._http.blob("GET", self._object_url(path))

    def remove(self, path):
        self._http.request("DELETE", self._object_url(path))

    def move(self, from_path, to_path):
        return StorageObject.from_dict(self._http.request("PATCH", self._object_url(from_path), body={"path": to_path}))

    def signed_url(self, path, expires_in=3600):
        data = self._http.request("POST", self._url(f"/buckets/{urllib.parse.quote(self.bucket, safe='')}/signed-url"),
                                  body={"path": path, "expires_in": expires_in}) or {}
        signed = data.get("signed_url") or data.get("url") or ""
        if signed and not signed.startswith("http"):
            signed = self._http.base_url + signed
        exp = data.get("expires_at")
        try:
            exp_i = int(exp) if exp is not None else 0
        except (TypeError, ValueError):
            exp_i = 0
        return SignedUrlResult(signed_url=signed, path=data.get("path") or path, expires_at=exp_i)


setattr(StorageClient, "from", StorageClient.from_)
