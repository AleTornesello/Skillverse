import io
import zipfile
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.api.dependencies import get_download_service
from app.core.config import Settings
from app.core.errors import DownloadTooLargeError, NotFoundError, SourceUnavailableError
from app.integrations.github.client import GitHubClient
from app.main import create_app
from app.models.catalog import CatalogItemDocument, CatalogItemRead, ItemKind, ModelFamily, Tool
from app.services.catalog import CatalogService
from app.services.downloads import (
    DownloadLimits,
    DownloadService,
    _relative_path,
    _safe_filename,
    _slug,
    skill_folder_name,
)
from tests.fakes import FakeItemRepository, FakeSourceRepositoryRepository

BASE = "https://api.github.test"
REPO = "acme/tools"
SHA = "c0ffee"
NOW = datetime(2026, 12, 1, tzinfo=UTC)
SKILL_PATH = ".claude/skills/pdf-tools/SKILL.md"
AGENT_PATH = ".claude/agents/reviewer.md"
FIRST_ID = f"{1:024x}"


def document(path: str, *, name: str, frontmatter_name: str | None = None) -> CatalogItemDocument:
    return CatalogItemDocument(
        name=name,
        description="",
        category="documents",
        tags=[],
        tool=Tool.CLAUDE_CODE,
        model_family=ModelFamily.CLAUDE,
        model=None,
        frontmatter={} if frontmatter_name is None else {"name": frontmatter_name},
        body="# body",
        repo_full_name=REPO,
        path=path,
        commit_sha=SHA,
        html_url=f"https://github.com/{REPO}/blob/{SHA}/{path}",
        content_hash=name,
        indexed_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )


def blob(path: str, size: int = 10, mode: str = "100644") -> dict[str, object]:
    return {"path": path, "type": "blob", "mode": mode, "sha": path, "size": size}


def mock_tree(*entries: dict[str, object]) -> respx.Route:
    return respx.get(f"{BASE}/repos/{REPO}/git/trees/{SHA}").mock(
        return_value=httpx.Response(200, json={"sha": SHA, "tree": list(entries)})
    )


def mock_file(path: str, content: bytes) -> respx.Route:
    return respx.get(f"{BASE}/repos/{REPO}/contents/{path}", params={"ref": SHA}).mock(
        return_value=httpx.Response(200, content=content)
    )


@pytest.fixture
def items() -> dict[ItemKind, FakeItemRepository]:
    return {kind: FakeItemRepository(kind) for kind in ItemKind}


@pytest.fixture
async def github() -> AsyncIterator[GitHubClient]:
    http = GitHubClient.create_http_client(BASE, None)
    yield GitHubClient(http, max_backoff_seconds=0)
    await http.aclose()


def make_service(
    items: dict[ItemKind, FakeItemRepository],
    github: GitHubClient,
    *,
    max_files: int = 10,
    max_bytes: int = 10_000,
) -> DownloadService:
    catalog = CatalogService(
        items=items,  # type: ignore[arg-type]
        repositories=FakeSourceRepositoryRepository(),  # type: ignore[arg-type]
    )
    return DownloadService(catalog, github, DownloadLimits(max_files, max_bytes))


@pytest.fixture
def service(items: dict[ItemKind, FakeItemRepository], github: GitHubClient) -> DownloadService:
    return make_service(items, github)


def zip_entries(content: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


@respx.mock
async def test_skill_download_zips_its_folder(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.SKILL].upsert(
        document(SKILL_PATH, name="PDF tools", frontmatter_name="pdf-tools")
    )
    mock_tree(
        blob("README.md"),
        blob(".claude/skills/other/SKILL.md"),
        blob(SKILL_PATH),
        blob(".claude/skills/pdf-tools/scripts/fill.py"),
        blob(".claude/skills/pdf-tools/.env"),
        blob(".claude/skills/pdf-tools/link", mode="120000"),
        {"path": ".claude/skills/pdf-tools/scripts", "type": "tree", "mode": "040000"},
    )
    mock_file(SKILL_PATH, b"---\nname: pdf-tools\n---\n")
    mock_file(".claude/skills/pdf-tools/scripts/fill.py", b"print('hi')\n")

    download = await service.download(ItemKind.SKILL, FIRST_ID)

    assert download.filename == "pdf-tools.zip"
    assert download.media_type == "application/zip"
    assert zip_entries(download.content) == {
        "pdf-tools/SKILL.md": b"---\nname: pdf-tools\n---\n",
        "pdf-tools/scripts/fill.py": b"print('hi')\n",
    }


@respx.mock
async def test_skill_folder_falls_back_to_a_slug_of_its_directory(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    path = "skills/My Skill/SKILL.md"
    await items[ItemKind.SKILL].upsert(
        document(path, name="My skill", frontmatter_name="Not a valid name")
    )
    mock_tree(blob(path))
    mock_file("skills/My%20Skill/SKILL.md", b"# skill")

    download = await service.download(ItemKind.SKILL, FIRST_ID)

    assert download.filename == "my-skill.zip"
    assert list(zip_entries(download.content)) == ["my-skill/SKILL.md"]


@respx.mock
async def test_skill_with_too_many_files_is_refused_before_fetching(
    items: dict[ItemKind, FakeItemRepository], github: GitHubClient
) -> None:
    await items[ItemKind.SKILL].upsert(document(SKILL_PATH, name="pdf-tools"))
    mock_tree(blob(SKILL_PATH), blob(".claude/skills/pdf-tools/a.txt"))
    service = make_service(items, github, max_files=1)

    with pytest.raises(DownloadTooLargeError):
        await service.download(ItemKind.SKILL, FIRST_ID)


@respx.mock
async def test_skill_too_large_is_refused_before_fetching(
    items: dict[ItemKind, FakeItemRepository], github: GitHubClient
) -> None:
    await items[ItemKind.SKILL].upsert(document(SKILL_PATH, name="pdf-tools"))
    mock_tree(blob(SKILL_PATH, size=600), blob(".claude/skills/pdf-tools/a.bin", size=600))
    service = make_service(items, github, max_bytes=1_000)

    with pytest.raises(DownloadTooLargeError):
        await service.download(ItemKind.SKILL, FIRST_ID)


@respx.mock
async def test_agent_download_is_its_file(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.AGENT].upsert(document(AGENT_PATH, name="reviewer"))
    mock_file(AGENT_PATH, b"---\nname: reviewer\n---\nReview code.")

    download = await service.download(ItemKind.AGENT, FIRST_ID)

    assert download.filename == "reviewer.md"
    assert download.media_type == "text/markdown; charset=utf-8"
    assert download.content == b"---\nname: reviewer\n---\nReview code."


@respx.mock
async def test_workflow_download_is_its_markdown_file(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    path = ".github/workflows/issue-triage.md"
    await items[ItemKind.WORKFLOW].upsert(document(path, name="Issue Triage"))
    mock_file(path, b"---\non: issues\n---\nTriage.")

    download = await service.download(ItemKind.WORKFLOW, FIRST_ID)

    assert download.filename == "issue-triage.md"
    assert download.media_type == "text/markdown; charset=utf-8"
    assert download.content == b"---\non: issues\n---\nTriage."


async def test_unknown_item_is_not_found(service: DownloadService) -> None:
    with pytest.raises(NotFoundError):
        await service.download(ItemKind.AGENT, FIRST_ID)


@respx.mock
async def test_file_gone_from_github_is_not_found(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.AGENT].upsert(document(AGENT_PATH, name="reviewer"))
    respx.get(f"{BASE}/repos/{REPO}/contents/{AGENT_PATH}").mock(return_value=httpx.Response(404))

    with pytest.raises(NotFoundError):
        await service.download(ItemKind.AGENT, FIRST_ID)


@respx.mock
async def test_rate_limited_github_fails_fast(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.AGENT].upsert(document(AGENT_PATH, name="reviewer"))
    route = respx.get(f"{BASE}/repos/{REPO}/contents/{AGENT_PATH}").mock(
        return_value=httpx.Response(429, headers={"Retry-After": "30"})
    )

    with pytest.raises(SourceUnavailableError):
        await service.download(ItemKind.AGENT, FIRST_ID)
    assert route.call_count == 1


# --- HTTP layer -------------------------------------------------------------------------------


@pytest.fixture
def api(settings: Settings, items: dict[ItemKind, FakeItemRepository]) -> Iterator[TestClient]:
    app = create_app(settings)

    async def download_service() -> AsyncIterator[DownloadService]:
        http = GitHubClient.create_http_client(BASE, None)
        yield make_service(items, GitHubClient(http, max_backoff_seconds=0), max_files=1)
        await http.aclose()

    app.dependency_overrides[get_download_service] = download_service
    with TestClient(app) as test_client:
        yield test_client


@respx.mock
async def test_download_endpoint_serves_an_attachment(
    api: TestClient, items: dict[ItemKind, FakeItemRepository]
) -> None:
    await items[ItemKind.AGENT].upsert(document(AGENT_PATH, name="reviewer"))
    mock_file(AGENT_PATH, b"Review code.")
    respx.route(host="testserver").pass_through()

    response = api.get(f"/api/v1/agents/{FIRST_ID}/download")

    assert response.status_code == 200
    assert response.content == b"Review code."
    assert response.headers["content-disposition"] == 'attachment; filename="reviewer.md"'
    assert response.headers["x-content-type-options"] == "nosniff"


def test_download_endpoint_not_found(api: TestClient) -> None:
    response = api.get(f"/api/v1/skills/{FIRST_ID}/download")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@respx.mock
async def test_download_endpoint_too_large(
    api: TestClient, items: dict[ItemKind, FakeItemRepository]
) -> None:
    await items[ItemKind.SKILL].upsert(document(SKILL_PATH, name="pdf-tools"))
    mock_tree(blob(SKILL_PATH), blob(".claude/skills/pdf-tools/a.txt"))
    respx.route(host="testserver").pass_through()

    response = api.get(f"/api/v1/skills/{FIRST_ID}/download")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "download_too_large"


def test_download_endpoint_is_in_the_openapi_schema(api: TestClient) -> None:
    paths = api.get("/api/v1/openapi.json").json()["paths"]

    content = paths["/api/v1/skills/{item_id}/download"]["get"]["responses"]["200"]["content"]
    assert list(content) == ["application/zip"]
    assert "/api/v1/agents/{item_id}/download" in paths
    workflow = paths["/api/v1/workflows/{item_id}/download"]["get"]
    assert "gh aw compile" in workflow["responses"]["200"]["description"]


# --- Naming and paths -------------------------------------------------------------------------


async def read_item(
    items: dict[ItemKind, FakeItemRepository], skill: CatalogItemDocument
) -> CatalogItemRead:
    await items[ItemKind.SKILL].upsert(skill)
    item = await items[ItemKind.SKILL].get(FIRST_ID)
    assert item is not None
    return item


@pytest.mark.parametrize(
    ("path", "name", "frontmatter_name", "expected"),
    [
        pytest.param("skills/folder/SKILL.md", "Name", "pdf-tools", "pdf-tools", id="declared"),
        pytest.param("skills/folder/SKILL.md", "Name", "a" * 64, "a" * 64, id="declared, longest"),
        pytest.param("skills/folder/SKILL.md", "Name", "a" * 65, "folder", id="declared, too long"),
        pytest.param("skills/My Folder/SKILL.md", "Name", None, "my-folder", id="no name"),
        pytest.param("SKILL.md", "PDF Tools", None, "pdf-tools", id="root, item name"),
        pytest.param("_/SKILL.md", "PDF Tools", None, "pdf-tools", id="folder without letters"),
        pytest.param("SKILL.md", "!!!", None, "skill", id="nothing usable"),
    ],
)
async def test_skill_folder_name(
    items: dict[ItemKind, FakeItemRepository],
    path: str,
    name: str,
    frontmatter_name: str | None,
    expected: str,
) -> None:
    item = await read_item(items, document(path, name=name, frontmatter_name=frontmatter_name))

    assert skill_folder_name(item) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("--My  Skill--", "my-skill"),
        ("-" + "a" * 64, "a" * 64),
        ("a" * 63 + "-b", "a" * 63),
    ],
)
def test_slug(value: str, expected: str) -> None:
    assert _slug(value) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("a b.md", "a-b.md"),
        ("@notes.md@", "notes.md"),
        ("Xa.mdX", "Xa.mdX"),
        ("...", "fallback.md"),
    ],
)
def test_safe_filename(name: str, expected: str) -> None:
    assert _safe_filename(name, "fallback.md") == expected


@pytest.mark.parametrize(
    ("entry", "folder", "expected"),
    [
        ("a/b.md", "", "a/b.md"),
        ("a/.env", "", None),
        ("skill/a/b.md", "skill", "a/b.md"),
        ("skills/b.md", "skill", None),
        ("skill//b.md", "skill", None),
    ],
)
def test_relative_path(entry: str, folder: str, expected: str | None) -> None:
    assert _relative_path(entry, folder) == expected


# --- Archive contents and limits --------------------------------------------------------------


@respx.mock
async def test_skill_at_the_repository_root_zips_the_repository(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.SKILL].upsert(document("SKILL.md", name="x", frontmatter_name="root"))
    mock_tree(
        {"path": "scripts", "type": "tree", "mode": "040000"},
        blob("SKILL.md"),
        blob("scripts/a.py"),
    )
    mock_file("SKILL.md", b"skill")
    mock_file("scripts/a.py", b"code")

    download = await service.download(ItemKind.SKILL, FIRST_ID)

    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.namelist() == ["root/SKILL.md", "root/scripts/a.py"]
        assert {info.compress_type for info in archive.infolist()} == {zipfile.ZIP_DEFLATED}


@respx.mock
async def test_skill_definition_missing_from_a_truncated_tree_is_still_included(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.SKILL].upsert(document(SKILL_PATH, name="pdf-tools"))
    mock_tree(blob(".claude/skills/pdf-tools/a.txt"))
    mock_file(SKILL_PATH, b"skill")
    mock_file(".claude/skills/pdf-tools/a.txt", b"text")

    download = await service.download(ItemKind.SKILL, FIRST_ID)

    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.namelist() == ["pdf-tools/SKILL.md", "pdf-tools/a.txt"]


@respx.mock
async def test_skill_definition_is_archived_once(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.SKILL].upsert(document(SKILL_PATH, name="pdf-tools"))
    mock_tree(blob(SKILL_PATH))
    mock_file(SKILL_PATH, b"skill")

    download = await service.download(ItemKind.SKILL, FIRST_ID)

    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.namelist() == ["pdf-tools/SKILL.md"]


@respx.mock
async def test_skill_at_the_limits_is_served(
    items: dict[ItemKind, FakeItemRepository], github: GitHubClient
) -> None:
    await items[ItemKind.SKILL].upsert(document(SKILL_PATH, name="pdf-tools"))
    mock_tree(
        blob(SKILL_PATH, size=10),
        {**blob(".claude/skills/pdf-tools/a.txt"), "size": None},
    )
    mock_file(SKILL_PATH, b"0123456789")
    mock_file(".claude/skills/pdf-tools/a.txt", b"")
    service = make_service(items, github, max_files=2, max_bytes=10)

    download = await service.download(ItemKind.SKILL, FIRST_ID)

    assert len(zip_entries(download.content)) == 2


@respx.mock
async def test_too_large_download_says_both_sizes(
    items: dict[ItemKind, FakeItemRepository], github: GitHubClient
) -> None:
    await items[ItemKind.AGENT].upsert(document(AGENT_PATH, name="reviewer"))
    mock_file(AGENT_PATH, b"x" * 2048)
    service = make_service(items, github, max_bytes=1024)

    with pytest.raises(DownloadTooLargeError) as error:
        await service.download(ItemKind.AGENT, FIRST_ID)

    assert error.value.message == (
        "This download would be 2 KB; downloads are limited to 1 KB. Get it from GitHub instead."
    )


@respx.mock
async def test_single_file_of_another_type_is_plain_text_with_a_safe_name(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    path = ".claude/agents/..."
    await items[ItemKind.AGENT].upsert(document(path, name="reviewer"))
    mock_file(path, b"text")

    download = await service.download(ItemKind.AGENT, FIRST_ID)

    assert download.filename == "agent.md"
    assert download.media_type == "text/plain"


@respx.mock
async def test_github_errors_explain_what_happened(
    items: dict[ItemKind, FakeItemRepository], service: DownloadService
) -> None:
    await items[ItemKind.AGENT].upsert(document(AGENT_PATH, name="reviewer"))
    route = respx.get(f"{BASE}/repos/{REPO}/contents/{AGENT_PATH}")

    route.mock(return_value=httpx.Response(404))
    with pytest.raises(NotFoundError) as missing:
        await service.download(ItemKind.AGENT, FIRST_ID)
    route.mock(return_value=httpx.Response(429, headers={"Retry-After": "30"}))
    with pytest.raises(SourceUnavailableError) as unavailable:
        await service.download(ItemKind.AGENT, FIRST_ID)

    assert missing.value.message == (
        "The files of 'reviewer' are no longer on GitHub at the indexed commit"
    )
    assert unavailable.value.message == (
        "GitHub could not serve the files right now; try again in a few minutes"
    )
