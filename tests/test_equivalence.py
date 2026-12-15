import pytest
from app.baseline_service import BaselineCandidateSearchService
from app.models import (
    ActiveStatusFilter,
    AndFilter,
    CertificationFilter,
    Currency,
    EnglishLevel,
    LocationFilter,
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


@pytest.fixture(scope="module")
def services():
    repo = InMemoryCandidateRepository()
    repo.seed(count=300, seed_value=101)
    baseline = BaselineCandidateSearchService(repo)
    patterns = PatternCandidateSearchService(
        repository=repo,
        specification_factory=SpecificationFactory(),
        strategy_factory=RankingStrategyFactory(),
    )
    return baseline, patterns


TEST_CASES: list[tuple[str, SearchQuery]] = [
    (
        "1. Пошук без фільтрів + SKILL_RELEVANCE",
        SearchQuery(
            sort_by=SortingMode.SKILL_RELEVANCE,
            target_skills=["Python", "PostgreSQL"],
            page=1,
            limit=15,
        ),
    ),
    (
        "2. Фільтрація навичок ALL із рівнем MIDDLE",
        SearchQuery(
            filter=SkillsFilter(
                type="SKILLS",
                skills=["Python", "FastAPI"],
                match_mode="ALL",
                min_level=SkillLevel.MIDDLE,
            ),
            sort_by=SortingMode.SKILL_RELEVANCE,
            target_skills=["Python", "FastAPI"],
        ),
    ),
    (
        "3. Мультивалютна фільтрація зарплат (<= 3200 USD)",
        SearchQuery(
            filter=MaxSalaryFilter(type="MAX_SALARY", max_amount=3200, currency=Currency.USD),
            sort_by=SortingMode.OPTIMAL_SALARY,
            target_budget_usd=3200,
        ),
    ),
    (
        "4. Комбінація вкладених умов AND + OR + NOT",
        SearchQuery(
            filter=AndFilter(
                type="AND",
                conditions=[
                    ActiveStatusFilter(type="ACTIVE_STATUS", is_active=True),
                    OrFilter(
                        type="OR",
                        conditions=[
                            MinExperienceFilter(type="MIN_EXPERIENCE", min_years=6),
                            MinEnglishFilter(type="MIN_ENGLISH", min_level=EnglishLevel.C1),
                        ],
                    ),
                    NotFilter(
                        type="NOT",
                        condition=WorkFormatFilter(type="WORK_FORMAT", format=WorkFormat.OFFICE),
                    ),
                ],
            ),
            sort_by=SortingMode.EXPERIENCE_AND_ENGLISH,
        ),
    ),
    (
        "5. Розширення OCP (CERTIFICATION + HYBRID_WEIGHTED)",
        SearchQuery(
            filter=AndFilter(
                type="AND",
                conditions=[
                    CertificationFilter(
                        type="CERTIFICATION",
                        required_certification="AWS Solutions Architect",
                    ),
                    LocationFilter(type="LOCATION", city="Kyiv"),
                ],
            ),
            sort_by=SortingMode.HYBRID_WEIGHTED,
            target_skills=["AWS", "Docker", "Python"],
        ),
    ),
]


@pytest.mark.parametrize("title,query", TEST_CASES)
def test_baseline_and_patterns_are_equivalent(services, title: str, query: SearchQuery) -> None:
    baseline, patterns = services
    base_res = baseline.search(query)
    patt_res = patterns.search(query)

    assert patt_res.total == base_res.total
    assert len(patt_res.items) == len(base_res.items)

    for b_item, p_item in zip(base_res.items, patt_res.items):
        assert p_item.candidate.id == b_item.candidate.id
        assert p_item.relevance_score == b_item.relevance_score
        assert sorted(p_item.matched_criteria) == sorted(b_item.matched_criteria)