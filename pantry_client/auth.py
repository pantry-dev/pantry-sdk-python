"""End-user auth client (mirrors the JS AuthClient)."""

import urllib.parse

from .types import PantryUser, TokenPayload


class AuthClient:
    def __init__(self, http):
        self._http = http

    def _url(self, path):
        return self._http.project_url("auth", path)

    def _emit(self, payload: TokenPayload):
        if self._http.on_token:
            self._http.on_token({
                "accessToken": payload.access_token,
                "refreshToken": payload.refresh_token,
                "user": payload.user.raw if payload.user else None,
            })

    def _tokens(self, body):
        payload = TokenPayload.from_dict(self._http.request("POST", self._url(body[0]), body=body[1]))
        self._emit(payload)
        return payload

    def sign_up(self, email, password, name=None, metadata=None):
        body = {"email": email, "password": password}
        if name is not None:
            body["name"] = name
        if metadata is not None:
            body["metadata"] = metadata
        return self._tokens(("/signup", body))

    def sign_in(self, email, password):
        return self._tokens(("/login", {"email": email, "password": password}))

    def sign_out(self):
        self._http.request("POST", self._url("/logout"))

    def get_user(self):
        data = self._http.request("GET", self._url("/me"))
        return PantryUser.from_dict((data or {}).get("user", {}))

    def refresh(self, refresh_token):
        return self._tokens(("/refresh", {"refresh_token": refresh_token}))

    def request_password_reset(self, email):
        self._http.request("POST", self._url("/password-reset/request"), body={"email": email})

    def reset_password(self, token, new_password):
        self._http.request("POST", self._url("/password-reset"),
                           body={"token": token, "new_password": new_password})

    def change_password(self, current_password, new_password):
        self._http.request("POST", self._url("/password"),
                           body={"current_password": current_password, "new_password": new_password})

    def verify_email(self, token):
        data = self._http.request("POST", self._url("/verify-email"), body={"token": token})
        return PantryUser.from_dict((data or {}).get("user", {}))

    def resend_verification(self, email):
        self._http.request("POST", self._url("/verify-email/resend"), body={"email": email})

    def request_magic_link(self, email):
        self._http.request("POST", self._url("/magic-link/request"), body={"email": email})

    def magic_link(self, token):
        return self._tokens(("/magic-link", {"token": token}))

    def providers(self):
        data = self._http.request("GET", self._url("/oauth/providers"))
        return (data or {}).get("providers") or []

    def oauth_start_url(self, provider):
        return self._url(f"/oauth/{urllib.parse.quote(provider, safe='')}/start")
