"""Unit tests of the page titles and descriptions; `test_pages` covers the rendered HTML."""

import pytest

from app.models.catalog import CatalogItemRead, ItemKind, RepositoryDocument
from app.services.catalog import CatalogService
from app.services.page_meta import PageMetaService, _join, _plain
from tests.fakes import FakeItemRepository, FakeSourceRepositoryRepository
from tests.test_catalog_api import NOW, item

REPO = "acme/tools"


class RecordingCatalog(CatalogService):
    """Records which item ids were looked up."""

    lookups: list[str]

    async def get_item(self, kind: ItemKind, item_id: str) -> CatalogItemRead:
        self.lookups.append(item_id)
        return await super().get_item(kind, item_id)


@pytest.fixture
def items() -> dict[ItemKind, FakeItemRepository]:
    return {kind: FakeItemRepository(kind) for kind in ItemKind}


@pytest.fixture
def repositories() -> FakeSourceRepositoryRepository:
    return FakeSourceRepositoryRepository()


@pytest.fixture
def catalog(
    items: dict[ItemKind, FakeItemRepository], repositories: FakeSourceRepositoryRepository
) -> RecordingCatalog:
    catalog = RecordingCatalog(
        items=items,  # type: ignore[arg-type]
        repositories=repositories,  # type: ignore[arg-type]
    )
    catalog.lookups = []
    return catalog


@pytest.fixture
def service(catalog: RecordingCatalog) -> PageMetaService:
    return PageMetaService(catalog)


async def add_repository(
    repositories: FakeSourceRepositoryRepository,
    *,
    description: str | None = None,
    agents: int = 0,
    skills: int = 0,
) -> None:
    await repositories.upsert(
        RepositoryDocument(
            full_name=REPO,
            owner="acme",
            name="tools",
            description=description,
            html_url=f"https://github.com/{REPO}",
            default_branch="main",
            stars=0,
            language=None,
            topics=[],
            commit_sha="sha1",
            skills_count=skills,
            agents_count=agents,
            workflows_count=0,
            indexed_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )


# --- Text helpers -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(" a\n\tb  c ", "a b c", id="whitespace collapsed"),
        pytest.param("a" * 160, "a" * 160, id="longest kept whole"),
        pytest.param("b " + "a" * 156 + " c" + "d" * 10, "b " + "a" * 156 + "…", id="cut at space"),
        pytest.param("b " + "a" * 157 + " c" + "d" * 10, "b…", id="cut inside a word"),
        pytest.param("b, " + "a" * 200, "b…", id="trailing punctuation dropped"),
        pytest.param(",b " + "a" * 200, ",b…", id="leading punctuation kept"),
        pytest.param("wordX " * 40, "wordX " * 25 + "wordX…", id="letters kept"),
    ],
)
def test_plain(text: str, expected: str) -> None:
    assert _plain(text) == expected


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        ([], ""),
        (["a"], "a"),
        (["a", "b"], "a and b"),
        (["a", "b", "c"], "a, b and c"),
    ],
)
def test_join(words: list[str], expected: str) -> None:
    assert _join(words) == expected


# --- Pages ------------------------------------------------------------------------------------


def test_home(service: PageMetaService) -> None:
    meta = service.home()

    assert (meta.title, meta.path) == ("Discover AI agents and skills from GitHub", "/")


def test_stats(service: PageMetaService) -> None:
    assert service.stats().description == (
        "How many AI agents, skills and agentic workflows Skillverse indexes from GitHub: top "
        "categories, models, tools, languages and the most starred repositories."
    )


def test_kind(service: PageMetaService) -> None:
    assert service.kind(ItemKind.SKILL).description == (
        "Browse open-source AI skills published on GitHub, grouped by category. Find the right "
        "skill for Claude Code, Copilot, Cursor and more."
    )


async def test_empty_category(service: PageMetaService) -> None:
    meta = await service.category(ItemKind.AGENT, "qa")

    assert meta.description == "Browse agents for QA published on GitHub, on Skillverse."


async def test_repository_without_items_or_description(
    service: PageMetaService, repositories: FakeSourceRepositoryRepository
) -> None:
    await add_repository(repositories)

    meta = await service.repository(REPO, None, None)

    assert meta.description == "AI agents and skills from acme/tools, on Skillverse."


async def test_repository_with_a_blank_description(
    service: PageMetaService, repositories: FakeSourceRepositoryRepository
) -> None:
    await add_repository(repositories, description="   ", agents=1, skills=2)

    meta = await service.repository(REPO, None, None)

    assert meta.description == "1 agent and 2 skills from acme/tools, on Skillverse."


async def test_item_without_description_gets_a_fallback(
    service: PageMetaService,
    items: dict[ItemKind, FakeItemRepository],
    repositories: FakeSourceRepositoryRepository,
) -> None:
    await add_repository(repositories)
    # Workflows are looked up last when the link does not say the kind.
    await items[ItemKind.WORKFLOW].upsert(item("triage").model_copy(update={"description": ""}))
    (workflow_id,) = items[ItemKind.WORKFLOW].documents

    meta = await service.repository(REPO, None, workflow_id)

    assert meta.title == "triage · agentic workflow in acme/tools"
    assert meta.description == "Agentic workflow triage from acme/tools, on Skillverse."


@pytest.mark.parametrize(("length", "looked_up"), [(64, True), (65, False)])
async def test_only_plausible_item_ids_are_looked_up(
    service: PageMetaService,
    catalog: RecordingCatalog,
    repositories: FakeSourceRepositoryRepository,
    length: int,
    looked_up: bool,
) -> None:
    await add_repository(repositories)
    item_id = "a" * length

    await service.repository(REPO, ItemKind.AGENT, item_id)

    assert catalog.lookups == ([item_id] if looked_up else [])
