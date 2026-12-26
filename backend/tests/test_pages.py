import json
import re
import struct
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from app.api.dependencies import get_catalog_service
from app.api.pages import OG_IMAGE_HEIGHT, OG_IMAGE_WIDTH, SEO_END, SEO_START
from app.core.config import Settings
from app.main import create_app
from app.models.catalog import ItemKind, RepositoryDocument
from app.services.catalog import CatalogService
from app.services.page_meta import PageMeta, _plain
from tests.fakes import FakeItemRepository, FakeSourceRepositoryRepository
from tests.test_catalog_api import NOW, item

Data = tuple[dict[ItemKind, FakeItemRepository], FakeSourceRepositoryRepository]
SITE = "https://skillverse.example"


@pytest.fixture
async def data() -> Data:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for doc in [
        item("zeta-tester"),
        item("alpha-tester"),
        item("bug-hunter", category="bug-hunting"),
    ]:
        await items[ItemKind.AGENT].upsert(doc)
    await items[ItemKind.AGENT].upsert(item("other-repo-qa", repo="other/repo"))
    await items[ItemKind.SKILL].upsert(item("pdf", category="documents"))
    await items[ItemKind.WORKFLOW].upsert(item("daily-triage", category="issue-triage"))
    repositories = FakeSourceRepositoryRepository()
    await repositories.upsert(
        RepositoryDocument(
            full_name="acme/tools",
            owner="acme",
            name="tools",
            description="Tools",
            html_url="https://github.com/acme/tools",
            default_branch="main",
            stars=3,
            language=None,
            topics=[],
            commit_sha="sha1",
            skills_count=1,
            agents_count=3,
            workflows_count=1,
            indexed_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    return items, repositories


def _client(settings: Settings, data: Data) -> TestClient:
    items, repositories = data
    app = create_app(settings)
    app.dependency_overrides[get_catalog_service] = lambda: CatalogService(
        items=items,  # type: ignore[arg-type]
        repositories=repositories,  # type: ignore[arg-type]
    )
    return TestClient(app)


@pytest.fixture
def pages(settings: Settings, data: Data) -> Iterator[TestClient]:
    with _client(settings.model_copy(update={"public_site_url": f"{SITE}/"}), data) as client:
        yield client


def meta(html: str, key: str) -> str:
    match = re.search(rf'<meta (?:property|name)="{re.escape(key)}" content="([^"]*)"', html)
    assert match, f"{key} missing"
    return match.group(1)


def item_id(data: Data, name: str) -> str:
    items, _ = data
    found = [doc_id for doc_id, doc in items[ItemKind.AGENT].documents.items() if doc.name == name]
    return found[0]


def test_repository_page_has_preview_tags(pages: TestClient) -> None:
    response = pages.get("/repositories/acme/tools", headers={"User-Agent": "WhatsApp/2.23.20 A"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    assert "<title>acme/tools | Skillverse</title>" in html
    assert meta(html, "og:title") == "acme/tools"
    assert (
        meta(html, "og:description")
        == "Tools · 3 agents, 1 skill and 1 agentic workflow from acme/tools, on Skillverse."
    )
    assert meta(html, "og:url") == f"{SITE}/repositories/acme/tools"
    assert meta(html, "og:image") == f"{SITE}/og-image.png"
    assert meta(html, "og:image:width") == "1200"
    assert meta(html, "og:image:height") == "630"
    assert meta(html, "twitter:card") == "summary_large_image"
    assert f'<link rel="canonical" href="{SITE}/repositories/acme/tools" />' in html


def test_whatsapp_finds_the_tags_early_in_the_page(pages: TestClient) -> None:
    html = pages.get("/repositories/acme/tools").text
    head = html[: html.index("</head>")]

    # WhatsApp only reads the first 300 KB; Telegram and WhatsApp need these four.
    assert len(head.encode()) < 300 * 1024
    for key in ("og:title", "og:description", "og:url", "og:image"):
        assert meta(head, key)


def test_shared_item_link_previews_the_item(pages: TestClient, data: Data) -> None:
    agent_id = item_id(data, "bug-hunter")

    html = pages.get("/repositories/acme/tools", params={"kind": "agent", "item": agent_id}).text

    assert meta(html, "og:title") == "bug-hunter · agent in acme/tools"
    assert meta(html, "og:description") == "bug-hunter description"
    assert meta(html, "og:type") == "article"
    assert meta(html, "og:url") == (
        f"{SITE}/repositories/acme/tools?kind=agent&amp;item={agent_id}"
    )


def test_item_of_another_project_is_not_previewed(pages: TestClient, data: Data) -> None:
    other_id = item_id(data, "other-repo-qa")

    html = pages.get("/repositories/acme/tools", params={"item": other_id, "kind": "nope"}).text

    assert meta(html, "og:title") == "acme/tools"


def test_unknown_repository_is_not_found(pages: TestClient) -> None:
    response = pages.get("/repositories/acme/missing")

    assert response.status_code == 404
    assert meta(response.text, "og:title") == "Discover AI agents and skills from GitHub"


def test_category_page(pages: TestClient) -> None:
    html = pages.get("/agents/categories/qa").text

    assert meta(html, "og:title") == "QA agents"
    assert meta(html, "description") == "Browse 3 agents for QA published on GitHub, on Skillverse."
    assert meta(html, "og:url") == f"{SITE}/agents/categories/qa"


def test_kind_page(pages: TestClient) -> None:
    html = pages.get("/skills").text

    assert meta(html, "og:title") == "AI skills by category"
    assert meta(html, "og:url") == f"{SITE}/skills"


def test_stats_page(pages: TestClient) -> None:
    html = pages.get("/stats").text

    assert meta(html, "og:title") == "Platform stats"
    assert "most starred repositories" in meta(html, "description")
    assert meta(html, "og:url") == f"{SITE}/stats"


def test_workflow_pages(pages: TestClient, data: Data) -> None:
    items, _ = data
    workflow_id = next(iter(items[ItemKind.WORKFLOW].documents))

    kind_html = pages.get("/workflows").text
    category_html = pages.get("/workflows/categories/issue-triage").text
    item_html = pages.get(
        "/repositories/acme/tools", params={"kind": "workflow", "item": workflow_id}
    ).text

    assert meta(kind_html, "og:title") == "AI agentic workflows by category"
    assert "GitHub Actions" in meta(kind_html, "description")
    assert meta(category_html, "og:title") == "Issue triage agentic workflows"
    assert meta(item_html, "og:title") == "daily-triage · agentic workflow in acme/tools"


async def test_tags_are_escaped(pages: TestClient, data: Data) -> None:
    _, repositories = data
    tools = repositories.documents["acme/tools"]
    await repositories.upsert(
        tools.model_copy(update={"description": '"><script>alert(1)</script>'})
    )

    html = pages.get("/repositories/acme/tools").text

    assert "<script>alert(1)" not in html
    assert "&quot;&gt;&lt;script&gt;" in html


def test_robots_points_to_sitemap(pages: TestClient) -> None:
    response = pages.get("/robots.txt")

    assert response.status_code == 200
    assert f"Sitemap: {SITE}/sitemap.xml" in response.text
    assert "Disallow: /api/" in response.text


def test_sitemap_lists_pages(pages: TestClient) -> None:
    response = pages.get("/sitemap.xml")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    locs = re.findall(r"<loc>([^<]*)</loc>", response.text)
    assert locs == [
        f"{SITE}/",
        f"{SITE}/agents",
        f"{SITE}/agents/categories/bug-hunting",
        f"{SITE}/agents/categories/qa",
        f"{SITE}/skills",
        f"{SITE}/skills/categories/documents",
        f"{SITE}/workflows",
        f"{SITE}/workflows/categories/issue-triage",
        f"{SITE}/stats",
        f"{SITE}/repositories/acme/tools",
    ]


def test_site_url_falls_back_to_vercel_then_request(settings: Settings, data: Data) -> None:
    vercel = settings.model_copy(update={"vercel_project_production_url": "app.vercel.app"})
    with _client(vercel, data) as client:
        assert "Sitemap: https://app.vercel.app/sitemap.xml" in client.get("/robots.txt").text
    with _client(settings, data) as client:
        assert "Sitemap: http://testserver/sitemap.xml" in client.get("/robots.txt").text


def test_served_web_app_gets_the_page_tags(settings: Settings, data: Data, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text(
        f"<html><head>{SEO_START}<title>Skillverse</title>{SEO_END}"
        '<script src="/app.js"></script></head><body><div id="root"></div></body></html>'
    )
    with _client(settings.model_copy(update={"web_dist_dir": dist}), data) as client:
        html = client.get("/repositories/acme/tools").text

    assert "<title>acme/tools | Skillverse</title>" in html
    assert "<title>Skillverse</title>" not in html
    assert '<div id="root"></div>' in html
    assert '<script src="/app.js"></script>' in html


def test_long_descriptions_are_cut_at_a_word() -> None:
    text = _plain("word " * 60)

    assert len(text) <= 160
    assert text.endswith("word…")
    assert PageMeta(title="t", description=text, path="/").og_type == "website"


def _crawler_pattern() -> re.Pattern[str]:
    config = json.loads((Path(__file__).parents[2] / "vercel.json").read_text())
    values = {
        condition["value"]
        for rewrite in config["rewrites"]
        for condition in rewrite.get("has", [])
        if condition.get("key") == "user-agent"
    }
    assert len(values) == 1, "every crawler rewrite should use the same user-agent pattern"
    return re.compile(values.pop())


@pytest.mark.parametrize(
    "user_agent",
    [
        "WhatsApp/2.23.20.0 A",
        "WhatsApp/2.2348.50 i",
        "TelegramBot (like TwitterBot)",
        "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "Twitterbot/1.0",
        "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
        "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)",
        "LinkedInBot/1.0 (compatible; Mozilla/5.0; Apache-HttpClient +http://www.linkedin.com)",
    ],
)
def test_vercel_sends_link_preview_crawlers_to_the_api(user_agent: str) -> None:
    assert _crawler_pattern().fullmatch(user_agent)


@pytest.mark.parametrize(
    "path", ["/workflows", "/workflows/categories/issue-triage", "/agents", "/skills"]
)
def test_vercel_sends_crawlers_of_every_kind_page_to_the_api(path: str) -> None:
    config = json.loads((Path(__file__).parents[2] / "vercel.json").read_text())
    sources = [
        rewrite["source"]
        for rewrite in config["rewrites"]
        if rewrite.get("has") and rewrite["destination"] == {"service": "api"}
    ]
    patterns = [re.compile("^" + re.sub(r":\w+", "[^/]+", source) + "$") for source in sources]
    assert any(pattern.match(path) for pattern in patterns)


@pytest.mark.parametrize(
    "user_agent",
    [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148",
        "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    ],
)
def test_vercel_serves_people_and_search_engines_the_web_app(user_agent: str) -> None:
    assert not _crawler_pattern().fullmatch(user_agent)


def test_preview_image_fits_whatsapp_and_telegram() -> None:
    image = Path(__file__).parents[2] / "frontend" / "public" / "og-image.png"
    data = image.read_bytes()
    width, height = struct.unpack(">II", data[16:24])

    # WhatsApp: under 600 KB (300 KB for older clients), at least 300 px wide, at most 4:1.
    assert len(data) < 300 * 1024
    assert (width, height) == (OG_IMAGE_WIDTH, OG_IMAGE_HEIGHT)
    assert width >= 300 and width / height <= 4


class BrokenCatalog(CatalogService):
    """MongoDB is down: every lookup fails."""

    async def list_items(self, *_: object, **__: object) -> Any:
        raise PyMongoError("down")

    async def get_repository(self, *_: object, **__: object) -> Any:
        raise PyMongoError("down")


def test_pages_fall_back_when_the_database_is_down(settings: Settings, data: Data) -> None:
    items, repositories = data
    app = create_app(settings)
    app.dependency_overrides[get_catalog_service] = lambda: BrokenCatalog(
        items=items,  # type: ignore[arg-type]
        repositories=repositories,  # type: ignore[arg-type]
    )
    client = TestClient(app)

    category = client.get("/agents/categories/qa")
    repository = client.get("/repositories/acme/tools")

    assert meta(category.text, "og:title") == "AI agents by category"
    assert meta(repository.text, "og:title") == "Discover AI agents and skills from GitHub"
