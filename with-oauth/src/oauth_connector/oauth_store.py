from __future__ import annotations

import asyncio
import hashlib
from urllib.parse import quote

import google.auth
from google.auth.transport.requests import AuthorizedSession
from key_value.aio._utils.managed_entry import ManagedEntry
from key_value.aio.stores.base import BaseStore


class GCSKeyValueStore(BaseStore):
    """Persistent GCS-backed store for FastMCP OAuth client_storage on Cloud Run."""

    def __init__(self, bucket: str, prefix: str = "mcp-oauth") -> None:
        super().__init__(stable_api=True)
        self._bucket = bucket
        self._prefix = prefix.strip("/")
        self._session: AuthorizedSession | None = None

    def _get_session(self) -> AuthorizedSession:
        if self._session is None:
            creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            if hasattr(creds, "with_quota_project"):
                creds = creds.with_quota_project(None)
            self._session = AuthorizedSession(creds)
        return self._session

    def _obj(self, collection: str, key: str) -> str:
        safe_col = "".join(c if c.isalnum() or c in "-_." else "_" for c in collection)
        key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return f"{self._prefix}/{safe_col}/{key_hash}.json"

    def _sync_get(self, obj: str) -> ManagedEntry | None:
        url = f"https://storage.googleapis.com/storage/v1/b/{self._bucket}/o/{quote(obj, safe='')}?alt=media"
        resp = self._get_session().get(url, timeout=10)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return self._serialization_adapter.load_json(json_str=resp.text)

    def _sync_put(self, obj: str, entry: ManagedEntry) -> None:
        url = f"https://storage.googleapis.com/upload/storage/v1/b/{self._bucket}/o?uploadType=media&name={quote(obj, safe='')}"
        payload = self._serialization_adapter.dump_json(entry=entry)
        resp = self._get_session().post(
            url,
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        resp.raise_for_status()

    def _sync_delete(self, obj: str) -> bool:
        url = f"https://storage.googleapis.com/storage/v1/b/{self._bucket}/o/{quote(obj, safe='')}"
        resp = self._get_session().delete(url, timeout=10)
        if resp.status_code == 404:
            return False
        resp.raise_for_status()
        return True

    async def _get_managed_entry(self, *, collection: str, key: str) -> ManagedEntry | None:
        return await asyncio.to_thread(self._sync_get, self._obj(collection, key))

    async def _put_managed_entry(self, *, collection: str, key: str, managed_entry: ManagedEntry) -> None:
        await asyncio.to_thread(self._sync_put, self._obj(collection, key), managed_entry)

    async def _delete_managed_entry(self, *, key: str, collection: str) -> bool:
        return await asyncio.to_thread(self._sync_delete, self._obj(collection, key))
