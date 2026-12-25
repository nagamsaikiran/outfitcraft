"""Serves the website that was built from the web folder, next to the API."""

import os
from pathlib import Path
from stat import S_ISDIR

from starlette.responses import Response
from starlette.staticfiles import StaticFiles

DEFAULT_FOLDER = Path(__file__).parents[2] / "web" / "out"


def website_folder() -> Path:
    return Path(os.environ.get("WEBSITE_FOLDER", DEFAULT_FOLDER))


class Website(StaticFiles):
    def __init__(self, folder: Path) -> None:
        super().__init__(directory=folder, html=True)

    def lookup_path(self, path: str) -> tuple[str, os.stat_result | None]:
        """Find the page for an address: /demo is in demo.html."""
        full_path, found = super().lookup_path(path)
        if path != "." and (found is None or S_ISDIR(found.st_mode)):
            page_path, page = super().lookup_path(f"{path}.html")
            if page:
                return page_path, page
        return full_path, found

    async def get_response(self, path: str, scope: dict) -> Response:
        response = await super().get_response(path, scope)
        # The names of these files change with their content.
        never_changes = path.startswith("_next/static/") and response.status_code == 200
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if never_changes else "no-cache"
        )
        return response
