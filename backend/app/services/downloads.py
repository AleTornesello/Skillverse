"""Downloads of skills, agents and workflows, built from their files on GitHub at the indexed
commit.

Nothing is stored: each download reads the files again from GitHub, at the commit the item was
indexed from, so it matches what the catalog shows. Repository content is untrusted: it is only
copied into the archive, never parsed or executed, and the file count and total size are capped.

- An agent or an agentic workflow is one file, served as is. A workflow's compiled `.lock.yml`
  is left out: `gh aw compile` makes it again for the repository it is added to.
- A skill is the folder holding its `SKILL.md`, zipped with the folder at the archive's root (the
  layout Claude's "Upload skill" expects). Symbolic links, submodules and hidden files are left
  out.
"""

import asyncio
import io
import logging
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

from app.core.errors import DownloadTooLargeError, NotFoundError, SourceUnavailableError
from app.integrations.github.client import GitHubClient, GitHubError, GitHubNotFoundError
from app.integrations.github.models import GitHubTreeEntry
from app.models.catalog import CatalogItemRead, ItemKind
from app.services.catalog import CatalogService

logger = logging.getLogger(__name__)

# Agent Skills names: lowercase letters, digits and single hyphens, at most 64 characters.
_SKILL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_MAX_SKILL_NAME = 64
_UNSAFE_FILENAME = re.compile(r"[^A-Za-z0-9._-]+")
_SKIPPED_MODES = frozenset({"120000", "160000"})  # symbolic link, submodule
_CONCURRENT_FETCHES = 4

_MEDIA_TYPES = {".md": "text/markdown; charset=utf-8", ".toml": "application/toml"}


@dataclass(frozen=True)
class DownloadLimits:
    max_files: int
    max_bytes: int


@dataclass(frozen=True)
class ItemDownload:
    filename: str
    media_type: str
    content: bytes


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:_MAX_SKILL_NAME].strip("-")


def skill_folder_name(item: CatalogItemRead) -> str:
    """The archive's top folder: the skill's own name when it is valid, as Claude requires the
    folder to match it; otherwise a slug of its folder or display name."""
    declared = item.frontmatter.get("name", "").strip()
    if len(declared) <= _MAX_SKILL_NAME and _SKILL_NAME.match(declared):
        return declared
    folder = PurePosixPath(item.path).parent.name
    return _slug(folder) or _slug(item.name) or "skill"


def _safe_filename(name: str, fallback: str) -> str:
    cleaned = _UNSAFE_FILENAME.sub("-", name).strip("-.")
    return cleaned or fallback


def _relative_path(entry_path: str, folder: str) -> str | None:
    """`entry_path` relative to `folder`, or `None` when it is outside it or hidden."""
    if folder:
        if not entry_path.startswith(f"{folder}/"):
            return None
        relative = entry_path[len(folder) + 1 :]
    else:
        relative = entry_path
    parts = relative.split("/")
    if any(not part or part.startswith(".") or part == ".." for part in parts):
        return None
    return relative


class DownloadService:
    def __init__(
        self, catalog: CatalogService, github: GitHubClient, limits: DownloadLimits
    ) -> None:
        self._catalog = catalog
        self._github = github
        self._limits = limits

    async def download(self, kind: ItemKind, item_id: str) -> ItemDownload:
        item = await self._catalog.get_item(kind, item_id)
        try:
            if kind is ItemKind.SKILL:
                return await self._skill_archive(item)
            return await self._single_file(item)
        except GitHubNotFoundError as exc:
            raise NotFoundError(
                f"The files of '{item.name}' are no longer on GitHub at the indexed commit"
            ) from exc
        except GitHubError as exc:
            logger.warning(
                "download failed on github",
                extra={"kind": kind.value, "github_status": exc.status_code},
            )
            raise SourceUnavailableError(
                "GitHub could not serve the files right now; try again in a few minutes"
            ) from exc

    async def _single_file(self, item: CatalogItemRead) -> ItemDownload:
        content = await self._github.get_file_bytes(item.repo_full_name, item.path, item.commit_sha)
        self._check_size(len(content))
        name = PurePosixPath(item.path).name
        media_type = _MEDIA_TYPES.get(PurePosixPath(name).suffix.lower(), "text/plain")
        return ItemDownload(
            filename=_safe_filename(name, f"{item.kind.value}.md"),
            media_type=media_type,
            content=content,
        )

    async def _skill_archive(self, item: CatalogItemRead) -> ItemDownload:
        folder = str(PurePosixPath(item.path).parent)
        folder = "" if folder == "." else folder
        files = await self._skill_files(item, folder)

        semaphore = asyncio.Semaphore(_CONCURRENT_FETCHES)

        async def fetch(path: str) -> bytes:
            async with semaphore:
                return await self._github.get_file_bytes(item.repo_full_name, path, item.commit_sha)

        contents = await asyncio.gather(*(fetch(path) for path, _ in files))
        self._check_size(sum(len(content) for content in contents))

        top = skill_folder_name(item)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for (_, relative), content in zip(files, contents, strict=True):
                archive.writestr(f"{top}/{relative}", content)
        return ItemDownload(
            filename=f"{top}.zip", media_type="application/zip", content=buffer.getvalue()
        )

    async def _skill_files(self, item: CatalogItemRead, folder: str) -> list[tuple[str, str]]:
        """`(repository path, path inside the skill folder)` of every file to archive."""
        tree = await self._github.get_tree(item.repo_full_name, item.commit_sha)
        entries: list[tuple[GitHubTreeEntry, str]] = []
        for entry in tree.tree:
            if entry.type != "blob" or entry.mode in _SKIPPED_MODES:
                continue
            relative = _relative_path(entry.path, folder)
            if relative is not None:
                entries.append((entry, relative))

        if len(entries) > self._limits.max_files:
            raise DownloadTooLargeError(
                f"This skill has {len(entries)} files; downloads are limited to "
                f"{self._limits.max_files}. Get it from GitHub instead."
            )
        self._check_size(sum(entry.size or 0 for entry, _ in entries))

        files = [(entry.path, relative) for entry, relative in entries]
        # A truncated tree (very large repository) may miss the definition itself.
        if not any(path == item.path for path, _ in files):
            files.insert(0, (item.path, PurePosixPath(item.path).name))
        return sorted(files, key=lambda file: file[1])

    def _check_size(self, total: int) -> None:
        if total > self._limits.max_bytes:
            raise DownloadTooLargeError(
                f"This download would be {total // 1024} KB; downloads are limited to "
                f"{self._limits.max_bytes // 1024} KB. Get it from GitHub instead."
            )
