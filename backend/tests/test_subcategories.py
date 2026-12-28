"""Name-based sub-categories, checked against names taken from the production catalog."""

import pytest

from app.models.catalog import UNCATEGORIZED
from app.services.categories import CATEGORY_SLUGS, categorize
from app.services.subcategories import (
    GENERAL,
    SUBCATEGORIES,
    Subcategory,
    _sub,
    subcategorize,
    subcategory_display_name,
)


@pytest.mark.parametrize(
    ("name", "category", "subcategory"),
    [
        ("e2e-runner", "testing", "end-to-end-browser"),
        ("run-tests", "testing", GENERAL),
        ("kubernetes-patterns", "infrastructure", "containers"),
        ("accessibility-scanner", "design", "accessibility"),
        ("database-optimizer", "data", "databases-sql"),
        ("laravel-patterns", "backend", "laravel-php"),
        ("SEO Specialist", "marketing", "seo"),
        ("CFO", "business", "leadership-strategy"),
        ("merge-conflict-resolver", "version-control", "pull-requests"),
        ("prd", "product-management", "requirements-specs"),
        # Translated like the category's own words.
        ("agente-finanzas", "business", "finance-billing"),
        # Two sub-categories match: the one listed first wins.
        ("skill-orchestrator", "agent-workflows", "skill-building"),
        # A plural counts like its singular.
        ("commits", "version-control", "commits-changelogs"),
    ],
)
def test_subcategorize_real_names(name: str, category: str, subcategory: str) -> None:
    assert categorize(name) == category
    assert subcategorize(category, name) == subcategory


@pytest.mark.parametrize("category", ["games", "performance", UNCATEGORIZED, "not-a-category"])
def test_undivided_categories_have_no_subcategory(category: str) -> None:
    assert subcategorize(category, "react-e2e-docker") is None


def test_taxonomy_is_consistent() -> None:
    assert set(SUBCATEGORIES) <= CATEGORY_SLUGS
    for category, subcategories in SUBCATEGORIES.items():
        slugs = [subcategory.slug for subcategory in subcategories]
        assert len(slugs) == len(set(slugs)) >= 2, category
        assert GENERAL not in slugs, category
        for subcategory in subcategories:
            assert subcategory.keywords, (category, subcategory.slug)


@pytest.mark.parametrize(
    ("category", "slug", "label"),
    [
        ("infrastructure", "ci-cd", "CI/CD"),
        ("frontend", "react-nextjs", "React & Next.js"),
        ("testing", GENERAL, "General"),
        ("testing", "gone", "gone"),
    ],
)
def test_subcategory_display_name(category: str, slug: str, label: str) -> None:
    assert subcategory_display_name(category, slug) == label


def test_sub_splits_its_keywords_on_whitespace() -> None:
    sub = _sub("loops", "Loops", "loop  loops\nautonomous")

    assert sub == Subcategory("loops", "Loops", frozenset({"loop", "loops", "autonomous"}))
