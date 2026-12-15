import pytest
from app.models import (
    ActiveStatusFilter,
    AndFilter,
    Candidate,
    CandidateSkill,
    CertificationFilter,
    Currency,
    EnglishLevel,
    SkillLevel,
    SortingMode,
    WorkFormat,
    to_base_usd,
)
from app.patterns.factories import RankingStrategyFactory, SpecificationFactory
from app.patterns.specifications import (
    ActiveStatusSpecification,
    CertificationSpecification,
    LocationSpecification,
    MaxSalarySpecification,
    MinEnglishLevelSpecification,
    MinExperienceSpecification,
    SkillsSpecification,
    WorkFormatSpecification,
)
from app.patterns.strategies import (
    ExperienceAndEnglishRankingStrategy,
    HybridWeightedRankingStrategy,
    OptimalSalaryRankingStrategy,
    RankingContext,
    SkillRelevanceRankingStrategy,
)


def make_candidate(**overrides) -> Candidate:
    data = {
        "id": "cand-001",
        "full_name": "Олександр Коваленко",
        "email": "alex@test.ua",
        "location": "Kyiv",
        "work_format": WorkFormat.REMOTE,
        "years_of_experience": 5,
        "english_level": EnglishLevel.B2,
        "expected_salary_amount": 3500.0,
        "expected_salary_currency": Currency.USD,
        "is_active": True,
        "certifications": ["AWS Solutions Architect"],
        "skills": [
            CandidateSkill(skill_name="Python", level=SkillLevel.SENIOR, years_of_practice=4),
            CandidateSkill(skill_name="FastAPI", level=SkillLevel.MIDDLE, years_of_practice=3),
            CandidateSkill(skill_name="PostgreSQL", level=SkillLevel.SENIOR, years_of_practice=4),
        ],
    }
    data.update(overrides)
    return Candidate(**data)


def test_currency_normalization() -> None:
    assert to_base_usd(3000, Currency.EUR) == 3240.0
    assert to_base_usd(100000, Currency.UAH) == 2400.0
    assert to_base_usd(2500, Currency.USD) == 2500.0


def test_atomic_specifications() -> None:
    cand = make_candidate()

    assert ActiveStatusSpecification(True).is_satisfied_by(cand) is True
    assert MinExperienceSpecification(5).is_satisfied_by(cand) is True
    assert MinExperienceSpecification(6).is_satisfied_by(cand) is False
    assert MinEnglishLevelSpecification(EnglishLevel.B2).is_satisfied_by(cand) is True
    assert MinEnglishLevelSpecification(EnglishLevel.C1).is_satisfied_by(cand) is False
    assert MaxSalarySpecification(3500, Currency.USD).is_satisfied_by(cand) is True
    assert LocationSpecification("kyiv").is_satisfied_by(cand) is True
    assert WorkFormatSpecification(WorkFormat.REMOTE).is_satisfied_by(cand) is True
    assert CertificationSpecification("aws solutions architect").is_satisfied_by(cand) is True


def test_skills_specification_modes() -> None:
    cand = make_candidate()

    all_middle = SkillsSpecification(["Python", "FastAPI"], match_mode="ALL", min_level=SkillLevel.MIDDLE)
    all_senior = SkillsSpecification(["Python", "FastAPI"], match_mode="ALL", min_level=SkillLevel.SENIOR)
    any_senior = SkillsSpecification(["Docker", "PostgreSQL"], match_mode="ANY", min_level=SkillLevel.SENIOR)

    assert all_middle.is_satisfied_by(cand) is True
    assert all_senior.is_satisfied_by(cand) is False
    assert any_senior.is_satisfied_by(cand) is True


def test_composite_operators_and_or_not() -> None:
    cand = make_candidate()

    spec = (
        SkillsSpecification(["Python"], match_mode="ALL")
        & (MinExperienceSpecification(6) | MinEnglishLevelSpecification(EnglishLevel.B2))
        & ~WorkFormatSpecification(WorkFormat.OFFICE)
    )

    assert spec.is_satisfied_by(cand) is True
    labels = spec.get_matched_labels(cand)
    assert "Skills: Python" in labels
    assert "English >= B2" in labels


def test_ranking_strategies() -> None:
    cand = make_candidate(
        years_of_experience=8,
        english_level=EnglishLevel.C1,
        expected_salary_amount=2800.0,
    )

    skill_score = SkillRelevanceRankingStrategy().calculate_score(
        cand, RankingContext(target_skills=["Python", "FastAPI", "Docker"])
    )
    assert 50.0 < skill_score < 100.0

    exp_eng_score = ExperienceAndEnglishRankingStrategy().calculate_score(cand, RankingContext())
    assert exp_eng_score == 81.17

    salary_score = OptimalSalaryRankingStrategy().calculate_score(
        cand, RankingContext(target_budget_usd=3500.0)
    )
    assert salary_score == 76.0

    hybrid_score = HybridWeightedRankingStrategy().calculate_score(
        cand, RankingContext(target_skills=["Python", "FastAPI"])
    )
    assert hybrid_score > 80.0


def test_factories() -> None:
    cand = make_candidate()
    spec_factory = SpecificationFactory()
    strategy_factory = RankingStrategyFactory()

    spec = spec_factory.create(
        AndFilter(
            type="AND",
            conditions=[
                ActiveStatusFilter(type="ACTIVE_STATUS", is_active=True),
                CertificationFilter(
                    type="CERTIFICATION",
                    required_certification="AWS Solutions Architect",
                ),
            ],
        )
    )
    assert spec.is_satisfied_by(cand) is True
    assert strategy_factory.create(SortingMode.HYBRID_WEIGHTED).mode == SortingMode.HYBRID_WEIGHTED

    with pytest.raises(ValueError):
        strategy_factory.create("INVALID" )  # type: ignore[arg-type]