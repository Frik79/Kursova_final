import math
from app.baseline_service import BaselineCandidateSearchService
from app.models import (
    ActiveStatusFilter,
    AndFilter,
    CertificationFilter,
    Currency,
    EnglishLevel,
    MaxSalaryFilter,
    MinEnglishFilter,
    MinExperienceFilter,
    NotFilter,
    OrFilter,
    SearchQuery,
    SkillLevel,
    SkillsFilter,
    SortingMode,
    WorkFormat,
    WorkFormatFilter,
)
from app.patterns.factories import RankingStrategyFactory, SpecificationFactory
from app.patterns.search_service import PatternCandidateSearchService
from app.repository import InMemoryCandidateRepository

SCENARIOS: list[tuple[str, SearchQuery]] = [
    (
        "Q1: Простий (1 навичка)",
        SearchQuery(
            filter=SkillsFilter(type="SKILLS", skills=["Python"], match_mode="ANY"),
            sort_by=SortingMode.SKILL_RELEVANCE,
            target_skills=["Python"],
            page=1,
            limit=20,
        ),
    ),
    (
        "Q2: Середній (AND: стек + досвід + бюджет)",
        SearchQuery(
            filter=AndFilter(
                type="AND",
                conditions=[
                    ActiveStatusFilter(type="ACTIVE_STATUS", is_active=True),
                    SkillsFilter(
                        type="SKILLS",
                        skills=["Python", "PostgreSQL"],
                        match_mode="ALL",
                        min_level=SkillLevel.MIDDLE,
                    ),
                    MinExperienceFilter(type="MIN_EXPERIENCE", min_years=3),
                    MaxSalaryFilter(type="MAX_SALARY", max_amount=4500, currency=Currency.USD),
                ],
            ),
            sort_by=SortingMode.OPTIMAL_SALARY,
            target_budget_usd=4000,
            page=1,
            limit=20,
        ),
    ),
    (
        "Q3: Складний (AND/OR/NOT + фільтр OCP)",
        SearchQuery(
            filter=AndFilter(
                type="AND",
                conditions=[
                    SkillsFilter(type="SKILLS", skills=["Python", "FastAPI"], match_mode="ALL"),
                    OrFilter(
                        type="OR",
                        conditions=[
                            MinExperienceFilter(type="MIN_EXPERIENCE", min_years=4),
                            MinEnglishFilter(type="MIN_ENGLISH", min_level=EnglishLevel.C1),
                        ],
                    ),
                    NotFilter(
                        type="NOT",
                        condition=WorkFormatFilter(type="WORK_FORMAT", format=WorkFormat.OFFICE),
                    ),
                    CertificationFilter(
                        type="CERTIFICATION",
                        required_certification="AWS Solutions Architect",
                    ),
                ],
            ),
            sort_by=SortingMode.HYBRID_WEIGHTED,
            target_skills=["Python", "FastAPI", "PostgreSQL"],
            page=1,
            limit=20,
        ),
    ),
]


def percentile_95(values: list[float]) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, math.ceil(len(ordered) * 0.95) - 1)
    return round(ordered[idx], 3)


def run_benchmark() -> None:
    repo = InMemoryCandidateRepository()
    baseline = BaselineCandidateSearchService(repo)
    patterns = PatternCandidateSearchService(
        repository=repo,
        specification_factory=SpecificationFactory(),
        strategy_factory=RankingStrategyFactory(),
    )

    dataset_sizes = [100, 1000, 10000]
    warmup_runs = 3
    measured_runs = 25

    header = (
        f"{'Вибірка':<9} | {'Сценарій':<40} | {'Знайдено':<8} | "
        f"{'Base Avg (мс)':<13} | {'Patt Avg (мс)':<13} | {'Patt P95 (мс)':<13} | {'Збіг':<5}"
    )
    print("\n=== РЕЗУЛЬТАТИ БЕНЧМАРКУ ПРОДУКТИВНОСТІ (IN-MEMORY) ===")
    print("-" * len(header))
    print(header)
    print("-" * len(header))

    for size in dataset_sizes:
        repo.seed(count=size, seed_value=42)

        for name, query in SCENARIOS:
            for _ in range(warmup_runs):
                baseline.search(query)
                patterns.search(query)

            base_times: list[float] = []
            patt_times: list[float] = []
            matched_total = 0
            equivalent = True

            for _ in range(measured_runs):
                b_res = baseline.search(query)
                p_res = patterns.search(query)

                base_times.append(b_res.execution_time_ms)
                patt_times.append(p_res.execution_time_ms)
                matched_total = p_res.total

                if b_res.total != p_res.total or [
                    x.candidate.id for x in b_res.items
                ] != [x.candidate.id for x in p_res.items]:
                    equivalent = False

            avg_base = round(sum(base_times) / len(base_times), 3)
            avg_patt = round(sum(patt_times) / len(patt_times), 3)
            p95_patt = percentile_95(patt_times)

            print(
                f"{size:<9} | {name:<40} | {matched_total:<8} | "
                f"{avg_base:<13} | {avg_patt:<13} | {p95_patt:<13} | "
                f"{'ТАК' if equivalent else 'НІ':<5}"
            )

    print("-" * len(header))


if __name__ == "__main__":
    run_benchmark()