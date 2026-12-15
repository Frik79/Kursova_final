from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from app.models import (
    Candidate,
    ENGLISH_LEVEL_RANK,
    SKILL_LEVEL_RANK,
    SortingMode,
    to_base_usd,
)


@dataclass(frozen=True)
class RankingContext:
    target_skills: Optional[list[str]] = None
    target_budget_usd: Optional[float] = None


class RankingStrategy(ABC):
    """Інтерфейс шаблону Strategy для алгоритмів ранжування кандидатів."""

    @property
    @abstractmethod
    def mode(self) -> SortingMode:
        raise NotImplementedError

    @abstractmethod
    def calculate_score(self, candidate: Candidate, context: RankingContext) -> float:
        raise NotImplementedError


class SkillRelevanceRankingStrategy(RankingStrategy):
    @property
    def mode(self) -> SortingMode:
        return SortingMode.SKILL_RELEVANCE

    def calculate_score(self, candidate: Candidate, context: RankingContext) -> float:
        targets = [s.strip().lower() for s in (context.target_skills or []) if s.strip()]
        if not targets:
            avg_rank = sum(
                SKILL_LEVEL_RANK[s.level] for s in candidate.skills
            ) / max(1, len(candidate.skills))
            return round((avg_rank / 4.0) * 100, 2)

        points = 0.0
        for target in targets:
            found = next(
                (s for s in candidate.skills if s.skill_name.lower() == target),
                None,
            )
            if found:
                points += 0.6 + (SKILL_LEVEL_RANK[found.level] / 4.0) * 0.4

        return round((points / len(targets)) * 100, 2)


class ExperienceAndEnglishRankingStrategy(RankingStrategy):
    @property
    def mode(self) -> SortingMode:
        return SortingMode.EXPERIENCE_AND_ENGLISH

    def calculate_score(self, candidate: Candidate, context: RankingContext) -> float:
        exp_score = min(10, candidate.years_of_experience) / 10.0
        eng_score = ENGLISH_LEVEL_RANK[candidate.english_level] / 6.0
        return round((exp_score * 0.65 + eng_score * 0.35) * 100, 2)


class OptimalSalaryRankingStrategy(RankingStrategy):
    @property
    def mode(self) -> SortingMode:
        return SortingMode.OPTIMAL_SALARY

    def calculate_score(self, candidate: Candidate, context: RankingContext) -> float:
        budget = context.target_budget_usd if context.target_budget_usd is not None else 3500.0
        salary_usd = to_base_usd(
            candidate.expected_salary_amount,
            candidate.expected_salary_currency,
        )

        if salary_usd <= budget:
            saving_ratio = max(0.0, (budget - salary_usd) / max(1.0, budget))
            return round(70.0 + saving_ratio * 30.0, 2)

        over_ratio = (salary_usd - budget) / max(1.0, budget)
        return round(max(0.0, 70.0 - over_ratio * 70.0), 2)


class HybridWeightedRankingStrategy(RankingStrategy):
    """Контрольна стратегія для перевірки принципу Open/Closed (OCP)."""

    def __init__(self) -> None:
        self._skill_strategy = SkillRelevanceRankingStrategy()

    @property
    def mode(self) -> SortingMode:
        return SortingMode.HYBRID_WEIGHTED

    def calculate_score(self, candidate: Candidate, context: RankingContext) -> float:
        skill_part = self._skill_strategy.calculate_score(candidate, context)
        exp_norm = (min(10, candidate.years_of_experience) / 10.0) * 100.0
        eng_norm = (ENGLISH_LEVEL_RANK[candidate.english_level] / 6.0) * 100.0
        return round(skill_part * 0.5 + exp_norm * 0.3 + eng_norm * 0.2, 2)