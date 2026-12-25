"""Where photos live: a private Cloudflare R2 bucket, or a folder on your computer.

Browsers never get an address in the bucket. They ask this app for a photo, and
it checks who is asking first.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from typing import Annotated, Literal, Protocol, get_args

import httpx2
from fastapi import Depends

from app.s3_signature import sign
from app.storage import data_dir

PhotoKind = Literal["original", "cutout", "redrawn"]

BUCKET = "outfitcraft-photos"
TIMEOUT_SECONDS = 30
DELETES_AT_ONCE = 8


class PhotosUnavailable(Exception):
    pass


class PhotoStore(Protocol):
    def read(self, item_id: str, kind: PhotoKind) -> bytes: ...

    def save(self, item_id: str, kind: PhotoKind, content: bytes) -> None: ...

    def delete(self, item_ids: list[str]) -> None:
        """Delete every photo of these items. Missing ones are fine."""


class FolderPhotos:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def read(self, item_id: str, kind: PhotoKind) -> bytes:
        try:
            return self._path(item_id, kind).read_bytes()
        except FileNotFoundError as error:
            raise PhotosUnavailable from error

    def save(self, item_id: str, kind: PhotoKind, content: bytes) -> None:
        path = self._path(item_id, kind)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def delete(self, item_ids: list[str]) -> None:
        for item_id in item_ids:
            for kind in get_args(PhotoKind):
                self._path(item_id, kind).unlink(missing_ok=True)
            folder = self.folder / item_id
            if folder.exists():
                folder.rmdir()

    def _path(self, item_id: str, kind: PhotoKind) -> Path:
        return self.folder / item_id / f"{kind}.webp"


class R2Photos:
    def __init__(self, account_id: str, key_id: str, secret_key: str) -> None:
        self.address = f"https://{account_id}.r2.cloudflarestorage.com/{BUCKET}"
        self.keys = key_id, secret_key
        # One client keeps its connections open, which saves time on each photo.
        self.client = httpx2.Client(timeout=TIMEOUT_SECONDS)

    def read(self, item_id: str, kind: PhotoKind) -> bytes:
        return self._send("GET", item_id, kind)

    def save(self, item_id: str, kind: PhotoKind, content: bytes) -> None:
        self._send("PUT", item_id, kind, content)

    def delete(self, item_ids: list[str]) -> None:
        photos = [(id, kind) for id in item_ids for kind in get_args(PhotoKind)]
        with ThreadPoolExecutor(DELETES_AT_ONCE) as pool:
            # Going through the answers raises any error.
            list(pool.map(lambda photo: self._send("DELETE", *photo), photos))

    def _send(
        self, method: str, item_id: str, kind: PhotoKind, content: bytes = b""
    ) -> bytes:
        url = f"{self.address}/{item_id}/{kind}.webp"
        headers = sign(method, url, content, *self.keys)
        try:
            answer = self.client.request(method, url, content=content, headers=headers)
            answer.raise_for_status()
        except httpx2.HTTPError as error:
            raise PhotosUnavailable from error
        return answer.content


@cache
def photo_store() -> PhotoStore:
    if not os.environ.get("DATABASE_URL"):
        return FolderPhotos(data_dir() / "photos")
    # Hosts delete an app's own files at every restart, so there is no way back
    # to the folder when these are missing.
    try:
        return R2Photos(
            os.environ["CLOUDFLARE_ACCOUNT_ID"],
            os.environ["R2_ACCESS_KEY_ID"],
            os.environ["R2_SECRET_ACCESS_KEY"],
        )
    except KeyError as error:
        raise PhotosUnavailable from error


Photos = Annotated[PhotoStore, Depends(photo_store)]
