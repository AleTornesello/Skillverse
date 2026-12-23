"""Name-based categories, checked against names taken from the production catalog."""

from datetime import UTC, datetime

import pytest

from app.models.catalog import UNCATEGORIZED, CatalogItemDocument, ItemKind, ModelFamily, Tool
from app.services.catalog import category_display_name
from app.services.categories import (
    CATEGORIES,
    CATEGORY_SLUGS,
    Category,
    _weight,
    _words,
    categorize,
    scores,
    tokenize,
)
from app.services.category_refresh import refresh_categories
from app.services.subcategories import subcategorize
from tests.fakes import FakeItemRepository

NOW = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("AWSSpecialist", ["aws", "specialist"]),
        ("Code Reviewer", ["code", "reviewer"]),
        ("gsd_code-fixer", ["gsd", "code", "fixer"]),
        ("AI/ML Engineer", ["ai", "ml", "engineer"]),
        ("grafik-tasar\u0131mc\u0131", ["graphic", "designer"]),
        ("analista-estético", ["analyst", "aesthetic"]),
    ],
)
def test_tokenize_splits_and_translates(name: str, words: list[str]) -> None:
    assert tokenize(name) == words


@pytest.mark.parametrize(
    ("name", "category"),
    [
        # Agents
        ("Code Reviewer", "code-quality"),
        ("security-auditor-agent", "security"),
        ("e2e-runner", "testing"),
        ("Test Engineer", "testing"),
        ("bug-fixer", "debugging"),
        ("kubernetes", "infrastructure"),
        ("GCP Specialist", "infrastructure"),
        ("frontend-developer", "frontend"),
        ("ui-ux-designer", "design"),
        ("backend-engineer", "backend"),
        ("database-optimizer", "data"),
        ("Prompt Engineer", "ai-engineering"),
        ("Ralph Loop Orchestrator", "agent-workflows"),
        ("merge-conflict-resolver", "version-control"),
        ("solution-architect", "architecture"),
        ("Technical Writer", "documentation"),
        ("Copywriter", "writing"),
        ("SEO Specialist", "marketing"),
        ("product-manager", "product-management"),
        ("fact-checker", "research"),
        ("CFO", "business"),
        ("ios-swift", "mobile"),
        ("powershell-expert", "developer-tools"),
        ("python-expert", "programming-languages"),
        ("performance-engineer", "performance"),
        ("game-programmer", "games"),
        ("pure-mathematics-expert", "science"),
        # Skills
        ("conventional-commit", "version-control"),
        ("k8s-deploy", "infrastructure"),
        ("jest-patterns", "testing"),
        ("gws-gmail-reply", "productivity"),
        ("remotion-best-practices", "media"),
        ("laravel-best-practices", "backend"),
        ("incident-response", "debugging"),
        # Names in other languages
        ("agente-finanzas", "business"),
        ("orchestratore-ricerca", "research"),
        ("arquiteto-software", "architecture"),
        ("bayi-arastirmaci", "research"),
        ("reklam-metin-yazari", "writing"),
        ("hedef-kitle-uzmani", "marketing"),
    ],
)
def test_categorize_real_names(name: str, category: str) -> None:
    assert categorize(name) == category


@pytest.mark.parametrize(
    ("name", "category"),
    [
        # An activity beats the technology it applies to.
        ("golang-testing", "testing"),
        ("golang-security", "security"),
        ("api-documenter", "documentation"),
        # A topic keyword beats a generic role word.
        ("Legal Reviewer", "business"),
        ("ai-video-creator", "media"),
    ],
)
def test_ties_and_generic_words(name: str, category: str) -> None:
    assert categorize(name) == category


@pytest.mark.parametrize(
    "name",
    [
        # No keyword at all.
        "Atlas",
        "quinn",
        "Implementer A",
        "",
        # Only generic words.
        "reviewer",
        "coder-alpha",
        "Build Engineer",
        # Two subjects, or two activities, with the same score.
        "Email Marketer",
        "Test Architect",
        "Vector DB Specialist",
    ],
)
def test_unclear_names_stay_uncategorized(name: str) -> None:
    assert categorize(name) == UNCATEGORIZED


def test_scores_explain_the_choice() -> None:
    assert scores("golang-testing") == {"testing": 2, "programming-languages": 2}


def test_long_names_are_capped() -> None:
    assert categorize("security " + "x" * 10_000) == "security"


def test_taxonomy_is_consistent() -> None:
    assert len(CATEGORY_SLUGS) == len(CATEGORIES)
    assert UNCATEGORIZED not in CATEGORY_SLUGS
    for category in CATEGORIES:
        assert category.strong, category.slug
        # A keyword cannot be both strong and weak in one category.
        assert not category.strong & category.weak, category.slug


@pytest.mark.parametrize(
    ("slug", "label"),
    [
        ("ai-engineering", "AI engineering"),
        ("code-quality", "Code quality"),
        ("version-control", "Version control"),
    ],
)
def test_category_slugs_have_readable_names(slug: str, label: str) -> None:
    assert category_display_name(slug) == label


def stored_skill(name: str, category: str) -> CatalogItemDocument:
    path = f"skills/{name}/SKILL.md"
    return CatalogItemDocument(
        name=name,
        description="",
        category=category,
        tags=[],
        tool=Tool.UNKNOWN,
        model_family=ModelFamily.UNKNOWN,
        model=None,
        frontmatter={},
        body=name,
        repo_full_name="acme/tools",
        path=path,
        commit_sha="sha1",
        html_url=f"https://github.com/acme/tools/blob/sha1/{path}",
        content_hash=name,
        indexed_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )


async def test_refresh_recategorizes_stored_items_by_name() -> None:
    repos = {kind: FakeItemRepository(kind) for kind in ItemKind}
    skills = repos[ItemKind.SKILL]
    await skills.upsert(stored_skill("pdf", "documents"))
    await skills.upsert(stored_skill("atlas", "qa"))
    await skills.upsert(stored_skill("tdd", "testing"))

    await refresh_categories(repos)

    by_name = {doc.name: (doc.category, doc.subcategory) for doc in skills.documents.values()}
    assert by_name == {
        "pdf": ("productivity", "pdfs-documents"),
        "atlas": (UNCATEGORIZED, None),
        # Already in the right category, but stored before sub-categories existed.
        "tdd": ("testing", "unit-tests-tdd"),
    }


def _category(slug: str) -> Category:
    return next(category for category in CATEGORIES if category.slug == slug)


@pytest.mark.parametrize(
    ("slug", "term"),
    [
        ("testing", "tests"),
        ("testing", "unit test"),
        ("backend", "buses"),
    ],
)
def test_plurals_count_like_their_singular(slug: str, term: str) -> None:
    assert _weight(_category(slug), term) > 0


def test_a_plural_only_matches_when_the_singular_is_a_keyword() -> None:
    assert _weight(_category("testing"), "x") == 0
    assert _weight(_category("testing"), "bu") == 0


def test_keywords_are_trimmed_and_split_on_commas() -> None:
    assert _words(" a, b ,, c ") == frozenset({"a", "b", "c"})


def test_the_turkish_capital_dotted_i_is_folded() -> None:
    assert tokenize("TESTİNG") == ["testing"]


def test_a_plural_subcategory_keyword_counts_like_its_singular() -> None:
    assert subcategorize("agent-workflows", "contexts") == "memory-context"
