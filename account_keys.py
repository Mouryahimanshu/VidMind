"""Server-side Google account key storage. No browser-supplied account IDs or URLs."""
import json
import re
import secrets
import time
from collections.abc import Mapping

import httpx
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DISCOVERY = "https://accounts.google.com/.well-known/openid-configuration"
SCOPE = "https://www.googleapis.com/auth/drive.appdata"
FILES = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"


class AccountError(Exception):
    """Messages are safe to display. Never forward HTTP bodies or credentials."""


class UnreadableKey(AccountError):
    """A record was found but decryption failed. Allow deletion after explicit action."""


def configuration(auth, vault):
    """An unconfigured install still supports guest study."""
    if not auth and not vault:
        return None
    if isinstance(auth, Mapping) and isinstance(vault, Mapping):
        key = vault.get("encryption_key", "")
        options = auth.get("client_kwargs", {})
        scopes = options.get("scope", "") if isinstance(options, Mapping) else ""
        if (auth.get("server_metadata_url") == DISCOVERY
                and all(isinstance(auth.get(k), str) and auth[k].strip()
                        for k in ("client_id", "client_secret", "redirect_uri", "cookie_secret"))
                and len(auth["cookie_secret"]) >= 32
                and auth["redirect_uri"].endswith("/oauth2callback")
                and "access" in (auth.get("expose_tokens") or [])
                and isinstance(scopes, str)
                and {"openid", "email", SCOPE} <= set(scopes.split())
                and isinstance(key, str) and re.fullmatch("[0-9a-fA-F]{64}", key)
                and key != auth["cookie_secret"]):
            return auth["client_id"], bytes.fromhex(key)
    raise AccountError("Google key storage is not configured correctly. Check GOOGLE_SETUP.md.")


def connect(config, user):
    """Only call with Streamlit's validated OIDC claims. Never accept a typed email."""
    if not config or user.get("is_logged_in") is not True:
        return None
    client, encryption_key = config
    sub, email, expiration = user.get("sub"), user.get("email"), user.get("exp")
    if (user.get("iss") not in ("https://accounts.google.com", "accounts.google.com")
            or user.get("aud") != client or user.get("email_verified") is not True
            or not isinstance(sub, str) or not sub or not isinstance(email, str) or not email):
        raise AccountError("Could not verify this Google account. Sign out and sign in again.")
    token = user.tokens.get("access")
    if not token or type(expiration) not in (int, float) or expiration <= time.time():
        raise AccountError("Google access expired or is missing. Sign out and sign in again.")
    return DriveKeys(sub, email, token, encryption_key)


class DriveKeys:
    """One encrypted file per provider in this user's appDataFolder."""

    def __init__(self, subject, email, token, encryption_key):
        self.subject = subject
        self.email = email
        self._token = token
        self._cipher = AESGCM(encryption_key)

    def _request(self, method, url, params=None, body=None, mime=None):
        headers = {"Authorization": "Bearer " + self._token}
        if mime:
            headers["Content-Type"] = mime
        try:
            res = httpx.request(method, url, headers=headers, params=params, content=body,
                                timeout=10, follow_redirects=False)
        except (httpx.HTTPError, ValueError):
            raise AccountError("Google Drive could not be reached. Check your connection and retry.") from None
        if res.status_code in (401, 403):
            raise AccountError("Google Drive access was denied. Sign in again and allow app data access.")
        if not res.is_success:
            raise AccountError("Google Drive could not complete the request. Retry before relying on this change.")
        return res

    @staticmethod
    def _json(response):
        try:
            data = response.json()
            if isinstance(data, dict):
                return data
        except ValueError:
            pass
        raise AccountError("Google Drive returned an invalid response.")

    @staticmethod
    def _id(item):
        value = item.get("id") if isinstance(item, dict) else None
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", value):
            raise AccountError("Google Drive returned an invalid record.")
        return value

    @staticmethod
    def _name(provider):
        if not re.fullmatch("[A-Za-z0-9]{1,32}", provider):
            raise AccountError("Invalid provider.")
        return f"vidmind-{provider.lower()}.v1"

    def _find(self, provider):
        params = {"spaces": "appDataFolder", "orderBy": "modifiedTime desc",
                  "q": f"name = '{self._name(provider)}' and trashed = false",
                  "fields": "nextPageToken,files(id)"}
        data = self._json(self._request("GET", FILES, params))
        if not isinstance(data.get("files"), list) or data.get("nextPageToken"):
            raise AccountError("Google Drive could not list all saved keys. Please retry.")
        return [self._id(item) for item in data["files"]]

    def _context(self, provider):
        return json.dumps(["VidMind", 1, self.subject, provider], separators=(",", ":")).encode()

    def _read(self, provider, file_id):
        blob = self._request("GET", f"{FILES}/{file_id}", {"alt": "media"}).content
        try:
            if len(blob) < 29 or len(blob) > 8192:
                raise ValueError()
            return self._cipher.decrypt(blob[:12], blob[12:], self._context(provider)).decode()
        except (InvalidTag, ValueError):
            raise UnreadableKey("The saved key cannot be decrypted. Check the original encryption key.") from None

    def load(self, provider):
        matches = self._find(provider)
        return self._read(provider, matches[0]) if matches else ""

    def save(self, provider, value):
        if not value.strip() or len(value.encode()) > 4096:
            raise AccountError("Enter a non-empty API key up to 4096 bytes.")
        matches = self._find(provider)
        nonce = secrets.token_bytes(12)
        blob = nonce + self._cipher.encrypt(nonce, value.encode(), self._context(provider))
        if matches:
            file_id = matches[0]
            self._request("PATCH", f"{UPLOAD}/{file_id}", {"uploadType": "media"}, blob,
                          "application/octet-stream")
        else:
            boundary = secrets.token_hex(20)
            metadata = json.dumps({"name": self._name(provider), "parents": ["appDataFolder"],
                                   "mimeType": "application/octet-stream"})
            body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
                    f"{metadata}\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n"
                    ).encode() + blob + f"\r\n--{boundary}--\r\n".encode()
            created = self._request("POST", UPLOAD, {"uploadType": "multipart", "fields": "id"},
                                    body, f"multipart/related; boundary={boundary}")
            file_id = self._id(self._json(created))
        if self._read(provider, file_id) != value:
            raise AccountError("Could not confirm the saved key. Please reload before trying again.")

    def remove(self, provider):
        # A concurrent first save in two tabs can leave duplicate records.
        for file_id in self._find(provider):
            self._request("DELETE", f"{FILES}/{file_id}")
