"""Serves the built React web app (single-page application) from `WEB_DIST_DIR`.

Existing files (e.g. hashed assets) are served as-is; any other path falls back to
`index.html` so client-side routing works. Paths under the API prefix are never handled here.
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.api.router import API_PREFIX


def create_web_router(dist_dir: Path) -> APIRouter:
    root = dist_dir.resolve()
    index_file = root / "index.html"
    if not index_file.is_file():
        raise RuntimeError(f"Web app build not found: {index_file} does not exist")

    router = APIRouter(include_in_schema=False)

    @router.get("/{full_path:path}")
    async def serve_web_app(full_path: str) -> FileResponse:
        if f"/{full_path}".startswith(API_PREFIX):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_relative_to(root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})

    return router
