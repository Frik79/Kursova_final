from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, Literal, Optional, TypeVar
from app.models import (
    Candidate,
    Currency,
    ENGLISH_LEVEL_RANK,
    EnglishLevel,
    SKILL_LEVEL_RANK,
    SkillLevel,
    WorkFormat,
    to_base_usd,
)

T = TypeVar("T")


class Specification(ABC, Generic[T]):
    """Базовий абстрактний клас шаблону Specification із підтримкою композиції."""

    def __init__(self, label: Optional[str] = None) -> None:
        self.label = label

    @abstractmethod
    def is_satisfied_by(self, item: T) -> bool:
        raise NotImplementedError

    def get_matched_labels(self, item: T) -> list[str]:
        if self.label and self.is_satisfied_by(item):
            return [self.label]
        return []

    def __and__(self, other: Specification[T]) -> AndSpecification[T]:
        return AndSpecification([self, other])

    def __or__(self, other: Specification[T]) -> OrSpecification[T]:
        return OrSpecification([self, other])

    def __invert__(self) -> NotSpecification[T]:
        return NotSpecification(self)


class AndSpecification(Specification[T]):
    def __init__(self, specifications: list[Specification[T]]) -> None:
        super().__init__()
        self._specifications = specifications

    def is_satisfied_by(self, item: T) -> bool:
        return all(spec.is_satisfied_by(item) for spec in self._specifications)

    def get_matched_labels(self, item: T) -> list[str]:
        labels: list[str] = []
        for spec in self._specifications:
            labels.extend(spec.get_matched_labels(item))
        return labels


class OrSpecification(Specification[T]):
    def __init__(self, specifications: list[Specification[T]]) -> None:
        super().__init__()
        self._specifications = specifications

    def is_satisfied_by(self, item: T) -> bool:
        return any(spec.is_satisfied_by(item) for spec in self._specifications)

    def get_matched_labels(self, item: T) -> list[str]:
        labels: list[str] = []
        for spec in self._specifications:
            labels.extend(spec.get_matched_labels(item))
        return labels


class NotSpecification(Specification[T]):
    def __init__(self, specification: Specification[T]) -> None:
        super().__init__()
        self._specification = specification

    def is_satisfied_by(self, item: T) -> bool:
        return not self._specification.is_satisfied_by(item)

    def get_matched_labels(self, item: T) -> list[str]:
        return []


# --- Конкретні специфікації для предметної області пошуку кандидатів ---

class ActiveStatusSpecification(Specification[Candidate]):
    def __init__(self, is_active: bool) -> None:
        super().__init__(label=f"Active: {is_active}")
        self._is_active = is_active

    def is_satisfied_by(self, item: Candidate) -> bool:
        return item.is_active == self._is_active


class MinExperienceSpecification(Specification[Candidate]):
    def __init__(self, min_years: int) -> None:
        super().__init__(label=f"Experience >= {min_years}y")
        self._min_years = min_years

    def is_satisfied_by(self, item: Candidate) -> bool:
        return item.years_of_experience >= self._min_years


class MinEnglishLevelSpecification(Specification[Candidate]):
    def __init__(self, min_level: EnglishLevel) -> None:
        super().__init__(label=f"English >= {min_level.value}")
        self._min_rank = ENGLISH_LEVEL_RANK[min_level]

    def is_satisfied_by(self, item: Candidate) -> bool:
        return ENGLISH_LEVEL_RANK[item.english_level] >= self._min_rank


class MaxSalarySpecification(Specification[Candidate]):
    def __init__(self, max_amount: float, currency: Currency) -> None:
        super().__init__(label=f"Salary <= {max_amount} {currency.value}")
        self._max_usd = to_base_usd(max_amount, currency)

    def is_satisfied_by(self, item: Candidate) -> bool:
        candidate_usd = to_base_usd(
            item.expected_salary_amount,
            item.expected_salary_currency,
        )
        return candidate_usd <= self._max_usd


class LocationSpecification(Specification[Candidate]):
    def __init__(self, city: str) -> None:
        super().__init__(label=f"Location: {city}")
        self._city = city.strip().lower()

    def is_satisfied_by(self, item: Candidate) -> bool:
        return item.location.strip().lower() == self._city


class WorkFormatSpecification(Specification[Candidate]):
    def __init__(self, work_format: WorkFormat) -> None:
        super().__init__(label=f"Format: {work_format.value}")
        self._format = work_format

    def is_satisfied_by(self, item: Candidate) -> bool:
        return item.work_format == self._format


class SkillsSpecification(Specification[Candidate]):
    def __init__(
        self,
        skills: list[str],
        match_mode: Literal["ALL", "ANY"] = "ALL",
        min_level: Optional[SkillLevel] = None,
    ) -> None:
        super().__init__()
        self._raw_skills = skills
        self._normalized_skills = list(
            dict.fromkeys(s.strip().lower() for s in skills if s.strip())
        )
        self._match_mode = match_mode
        self._min_rank = SKILL_LEVEL_RANK[min_level] if min_level else 0

    def is_satisfied_by(self, item: Candidate) -> bool:
        if not self._normalized_skills:
            return True

        def has_skill(required: str) -> bool:
            return any(
                s.skill_name.lower() == required
                and (self._min_rank == 0 or SKILL_LEVEL_RANK[s.level] >= self._min_rank)
                for s in item.skills
            )

        if self._match_mode == "ANY":
            return any(has_skill(req) for req in self._normalized_skills)
        return all(has_skill(req) for req in self._normalized_skills)

    def get_matched_labels(self, item: Candidate) -> list[str]:
        req_set = {r.strip().lower() for r in self._raw_skills}
        matched = [s.skill_name for s in item.skills if s.skill_name.lower() in req_set]
        return [f"Skills: {', '.join(matched)}"] if matched else []


class CertificationSpecification(Specification[Candidate]):
    """Контрольна специфікація для перевірки принципу Open/Closed (OCP)."""

    def __init__(self, required_certification: str) -> None:
        super().__init__(label=f"Cert: {required_certification}")
        self._target = required_certification.strip().lower()

    def is_satisfied_by(self, item: Candidate) -> bool:
        return any(cert.lower() == self._target for cert in item.certifications)