"""Shared result types. Rows are plain dicts (collections are schemaless at the client)."""

from dataclasses import dataclass, field
from typing import Any

Row = dict[str, Any]


@dataclass
class PantryUser:
    id: str = ""
    email: str = ""
    name: str = ""
    status: str = ""
    email_verified: bool = False
    metadata: dict | None = None
    created_at: str = ""
    updated_at: str = ""
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(
            id=d.get("id", ""), email=d.get("email", ""), name=d.get("name", ""),
            status=d.get("status", ""), email_verified=bool(d.get("email_verified", False)),
            metadata=d.get("metadata"), created_at=d.get("created_at", ""),
            updated_at=d.get("updated_at", ""), raw=d,
        )


@dataclass
class PantrySession:
    id: str = ""
    user_id: str = ""
    expires_at: str = ""
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(id=d.get("id", ""), user_id=d.get("user_id", ""),
                   expires_at=d.get("expires_at", ""), raw=d)


@dataclass
class TokenPayload:
    user: PantryUser | None = None
    session: PantrySession | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_at: str | None = None
    refresh_expires_at: str | None = None
    verification_required: bool = False
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(
            user=PantryUser.from_dict(d["user"]) if d.get("user") else None,
            session=PantrySession.from_dict(d["session"]) if d.get("session") else None,
            access_token=d.get("access_token"), refresh_token=d.get("refresh_token"),
            token_type=d.get("token_type"), expires_at=d.get("expires_at"),
            refresh_expires_at=d.get("refresh_expires_at"),
            verification_required=bool(d.get("verification_required", False)), raw=d,
        )


@dataclass
class ListResult:
    items: list = field(default_factory=list)
    total: int = 0
    limit: int = 0
    offset: int = 0


@dataclass
class Bucket:
    id: str = ""
    name: str = ""
    max_file_mb: int | None = None
    public: bool = False
    created_at: str = ""
    updated_at: str = ""
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(id=d.get("id", ""), name=d.get("name", ""),
                   max_file_mb=d.get("max_file_mb"), public=bool(d.get("public", False)),
                   created_at=d.get("created_at", ""), updated_at=d.get("updated_at", ""), raw=d)


@dataclass
class StorageObject:
    bucket: str = ""
    path: str = ""
    size_bytes: int = 0
    content_type: str = ""
    created_at: str = ""
    updated_at: str = ""
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(bucket=d.get("bucket", ""), path=d.get("path", ""),
                   size_bytes=d.get("size_bytes", 0), content_type=d.get("content_type", ""),
                   created_at=d.get("created_at", ""), updated_at=d.get("updated_at", ""), raw=d)


@dataclass
class BucketView:
    bucket: Bucket = field(default_factory=Bucket)
    objects: list = field(default_factory=list)
    total: int = 0
    limit: int = 0
    offset: int = 0
    raw: dict = field(default_factory=dict, repr=False)


@dataclass
class SignedUrlResult:
    signed_url: str = ""
    path: str = ""
    expires_at: int = 0
