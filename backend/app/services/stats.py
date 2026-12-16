"""Platform statistics for the public stats page, gathered across every item kind."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from app.models.catalog import UNCATEGORIZED, ItemKind, ModelFamily, Tool
from app.models.stats import (
    ActivityStats,
    CategoryStats,
    GrowthPoint,
    KindStats,
    ModelFamilyStats,
    NamedCount,
    PlatformStatsRead,
    ToolStats,
)
from app.repositories.items import CollectionStats, ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.catalog import category_display_name

TOP_CATEGORIES = 10
TOP_REPOSITORIES = 10
TOP_LANGUAGES = 10
# Windows of "updated on GitHub in the last N days", matching `ActivityStats`.
_ACTIVITY_DAYS = (7, 30, 90, 365)
# At most this many weeks of growth; anything older is counted in the first week shown.
MAX_GROWTH_WEEKS = 520
_WEEK = timedelta(weeks=1)
# A workflow that names no engine runs on GitHub Copilot.
_DEFAULT_ENGINE = "copilot"


def _ranked[K](counts: Counter[K]) -> list[tuple[K, int]]:
    """Largest count first; equal counts by key, so the order is stable."""
    return sorted(counts.items(), key=lambda pair: (-pair[1], str(pair[0])))


def _known[E: StrEnum](enum: type[E], counts: dict[str, int]) -> dict[E, int]:
    """Counts keyed by enum member; values the enum no longer defines are left out."""
    members = {member.value: member for member in enum}
    return {members[key]: count for key, count in counts.items() if key in members}


def week_start(moment: datetime) -> datetime:
    """Monday 00:00 UTC of the week `moment` falls in."""
    day = moment.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return day - timedelta(days=day.weekday())


def growth(added: dict[ItemKind | None, dict[datetime, int]], now: datetime) -> list[GrowthPoint]:
    """Cumulative weekly totals per kind (`None` = repositories), with no week left out."""
    weeks = {week for counts in added.values() for week in counts}
    if not weeks:
        return []
    last = week_start(now)
    first = max(min(weeks), last - MAX_GROWTH_WEEKS * _WEEK)
    totals: dict[ItemKind | None, int] = {
        key: sum(count for week, count in counts.items() if week < first)
        for key, counts in added.items()
    }
    points: list[GrowthPoint] = []
    week = first
    while week <= last:
        for key, counts in added.items():
            totals[key] += counts.get(week, 0)
        points.append(
            GrowthPoint(
                week_start=week,
                skills=totals.get(ItemKind.SKILL, 0),
                agents=totals.get(ItemKind.AGENT, 0),
                workflows=totals.get(ItemKind.WORKFLOW, 0),
                repositories=totals.get(None, 0),
            )
        )
        week += _WEEK
    return points


class StatsService:
    def __init__(
        self,
        items: dict[ItemKind, ItemRepository],
        repositories: SourceRepositoryRepository,
    ) -> None:
        self._items = items
        self._repositories = repositories

    async def get_stats(self, now: datetime | None = None) -> PlatformStatsRead:
        now = now or datetime.now(UTC)
        since = [now - timedelta(days=days) for days in _ACTIVITY_DAYS]
        by_kind: dict[ItemKind, CollectionStats] = {
            kind: await repository.stats(since) for kind, repository in self._items.items()
        }
        summary = await self._repositories.summary(limit=TOP_LANGUAGES)
        most_starred = await self._repositories.most_starred(TOP_REPOSITORIES)

        categories: Counter[str] = Counter()
        families: Counter[ModelFamily] = Counter()
        tools: Counter[Tool] = Counter()
        engines: Counter[str] = Counter()
        activity = [0] * len(_ACTIVITY_DAYS)
        for stats in by_kind.values():
            categories.update(stats.categories)
            families.update(_known(ModelFamily, stats.model_families))
            tools.update(_known(Tool, stats.tools))
            for engine, count in stats.engines.items():
                engines[(engine or _DEFAULT_ENGINE).lower()] += count
            # Both lists have one entry per window, so `strict` can never change the result.
            activity = [
                a + b
                for a, b in zip(activity, stats.updated_since, strict=True)  # pragma: no mutate
            ]
        categories.pop(UNCATEGORIZED, None)

        return PlatformStatsRead(
            items_total=sum(stats.total for stats in by_kind.values()),
            repositories_total=summary.total,
            owners_total=summary.owners,
            stars_total=summary.stars,
            kinds=[
                KindStats(
                    kind=kind,
                    count=stats.total,
                    categories=len(set(stats.categories) - {UNCATEGORIZED}),
                )
                for kind, stats in by_kind.items()
            ],
            top_categories=[
                CategoryStats(slug=slug, name=category_display_name(slug), count=count)
                for slug, count in _ranked(categories)[:TOP_CATEGORIES]
            ],
            model_families=[
                ModelFamilyStats(model_family=family, count=count)
                for family, count in _ranked(families)
            ],
            tools=[ToolStats(tool=tool, count=count) for tool, count in _ranked(tools)],
            workflow_engines=[
                NamedCount(name=name, count=count) for name, count in _ranked(engines)
            ],
            languages=[NamedCount(name=name, count=count) for name, count in summary.languages],
            growth=growth(
                {
                    **{kind: stats.added_by_week for kind, stats in by_kind.items()},
                    None: summary.added_by_week,
                },
                now,
            ),
            activity=ActivityStats(
                last_7_days=activity[0],
                last_30_days=activity[1],
                last_90_days=activity[2],
                last_365_days=activity[3],
            ),
            most_starred_repositories=most_starred,
            largest_repositories=summary.largest,
            generated_at=now,
        )
