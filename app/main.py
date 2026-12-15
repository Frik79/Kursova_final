from fastapi import FastAPI, HTTPException
from app.baseline_service import BaselineCandidateSearchService
from app.models import SearchQuery, SearchResponse, SeedRequest
from app.patterns.factories import RankingStrategyFactory, SpecificationFactory
from app.patterns.search_service import PatternCandidateSearchService
from app.repository import InMemoryCandidateRepository

app = FastAPI(
    title="ATS Candidate Search API",
    description="Порівняння монолітної реалізації (Baseline) та шаблонів проєктування (Specification, Strategy, Factory Method).",
    version="1.0.0",
)

repository = InMemoryCandidateRepository()
repository.seed(count=1000, seed_value=42)

baseline_service = BaselineCandidateSearchService(repository)
pattern_service = PatternCandidateSearchService(
    repository=repository,
    specification_factory=SpecificationFactory(),
    strategy_factory=RankingStrategyFactory(),
)


@app.post("/api/candidates/seed")
def seed_candidates(request: SeedRequest) -> dict:
    return repository.seed(count=request.count, seed_value=request.seed)


@app.post("/api/candidates/search/baseline", response_model=SearchResponse)
def search_baseline(query: SearchQuery) -> SearchResponse:
    return baseline_service.search(query)


@app.post("/api/candidates/search/patterns", response_model=SearchResponse)
def search_patterns(query: SearchQuery) -> SearchResponse:
    try:
        return pattern_service.search(query)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/candidates/search/compare")
def compare_implementations(query: SearchQuery) -> dict:
    try:
        baseline_res = baseline_service.search(query)
        pattern_res = pattern_service.search(query)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    differences: list[str] = []

    if baseline_res.total != pattern_res.total:
        differences.append(
            f"Розбіжність total: baseline={baseline_res.total}, patterns={pattern_res.total}"
        )

    if len(baseline_res.items) != len(pattern_res.items):
        differences.append(
            f"Розбіжність кількості елементів: baseline={len(baseline_res.items)}, patterns={len(pattern_res.items)}"
        )
    else:
        for idx, (b_item, p_item) in enumerate(zip(baseline_res.items, pattern_res.items)):
            if b_item.candidate.id != p_item.candidate.id:
                differences.append(
                    f"Позиція [{idx}]: різні кандидати ({b_item.candidate.id} vs {p_item.candidate.id})"
                )
            if b_item.relevance_score != p_item.relevance_score:
                differences.append(
                    f"Позиція [{idx}]: різний score ({b_item.relevance_score} vs {p_item.relevance_score})"
                )

    return {
        "is_equivalent": len(differences) == 0,
        "differences": differences,
        "comparison": {
            "total_matched": pattern_res.total,
            "baseline_execution_time_ms": baseline_res.execution_time_ms,
            "patterns_execution_time_ms": pattern_res.execution_time_ms,
            "delta_ms": round(
                pattern_res.execution_time_ms - baseline_res.execution_time_ms, 2
            ),
        },
        "items": pattern_res.items,
    }