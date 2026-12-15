import time
from app.models import (
    RankedCandidate,
    SearchQuery,
    SearchResponse,
)
from app.patterns.factories import RankingStrategyFactory, SpecificationFactory
from app.patterns.strategies import RankingContext
from app.repository import InMemoryCandidateRepository


class PatternCandidateSearchService:
    implementation_name = "PATTERNS"

    def __init__(
        self,
        repository: InMemoryCandidateRepository,
        specification_factory: SpecificationFactory,
        strategy_factory: RankingStrategyFactory,
    ) -> None:
        self._repository = repository
        self._specification_factory = specification_factory
        self._strategy_factory = strategy_factory

    def search(self, query: SearchQuery) -> SearchResponse:
        start = time.perf_counter()
        candidates = self._repository.get_all()

        spec = (
            self._specification_factory.create(query.filter)
            if query.filter is not None
            else None
        )
        strategy = self._strategy_factory.create(query.sort_by)
        context = RankingContext(
            target_skills=query.target_skills,
            target_budget_usd=query.target_budget_usd,
        )

        filtered = [
            c for c in candidates
            if spec is None or spec.is_satisfied_by(c)
        ]

        ranked = [
            RankedCandidate(
                candidate=c,
                relevance_score=strategy.calculate_score(c, context),
                matched_criteria=(
                    list(dict.fromkeys(spec.get_matched_labels(c)))
                    if spec is not None
                    else []
                ),
            )
            for c in filtered
        ]

        ranked.sort(key=lambda item: (-item.relevance_score, item.candidate.id))

        total = len(ranked)
        offset = (query.page - 1) * query.limit
        paginated = ranked[offset : offset + query.limit]
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        return SearchResponse(
            implementation="PATTERNS",
            total=total,
            page=query.page,
            limit=query.limit,
            execution_time_ms=duration_ms,
            items=paginated,
        )