from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, Optional, Union
from pydantic import BaseModel, Field


class Currency(str, Enum):
    UAH = "UAH"
    USD = "USD"
    EUR = "EUR"


CURRENCY_TO_USD_RATE: dict[Currency, float] = {
    Currency.USD: 1.0,
    Currency.EUR: 1.08,
    Currency.UAH: 0.024,
}


def to_base_usd(amount: float, currency: Currency) -> float:
    return round(amount * CURRENCY_TO_USD_RATE[currency], 2)


class EnglishLevel(str, Enum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"


ENGLISH_LEVEL_RANK: dict[EnglishLevel, int] = {
    EnglishLevel.A1: 1,
    EnglishLevel.A2: 2,
    EnglishLevel.B1: 3,
    EnglishLevel.B2: 4,
    EnglishLevel.C1: 5,
    EnglishLevel.C2: 6,
}


class SkillLevel(str, Enum):
    JUNIOR = "JUNIOR"
    MIDDLE = "MIDDLE"
    SENIOR = "SENIOR"
    EXPERT = "EXPERT"


SKILL_LEVEL_RANK: dict[SkillLevel, int] = {
    SkillLevel.JUNIOR: 1,
    SkillLevel.MIDDLE: 2,
    SkillLevel.SENIOR: 3,
    SkillLevel.EXPERT: 4,
}


class WorkFormat(str, Enum):
    REMOTE = "REMOTE"
    HYBRID = "HYBRID"
    OFFICE = "OFFICE"


class SortingMode(str, Enum):
    SKILL_RELEVANCE = "SKILL_RELEVANCE"
    EXPERIENCE_AND_ENGLISH = "EXPERIENCE_AND_ENGLISH"
    OPTIMAL_SALARY = "OPTIMAL_SALARY"
    # Контрольне розширення для перевірки принципу Open/Closed (OCP)
    HYBRID_WEIGHTED = "HYBRID_WEIGHTED"


class CandidateSkill(BaseModel):
    skill_name: str
    level: SkillLevel
    years_of_practice: int = Field(ge=0)


class Candidate(BaseModel):
    id: str
    full_name: str
    email: str
    location: str
    work_format: WorkFormat
    years_of_experience: int = Field(ge=0)
    english_level: EnglishLevel
    expected_salary_amount: float = Field(ge=0)
    expected_salary_currency: Currency
    is_active: bool = True
    certifications: list[str] = Field(default_factory=list)
    skills: list[CandidateSkill] = Field(default_factory=list)


# --- Вузли дерева фільтрів (Composite + атомарні критерії) ---

class ActiveStatusFilter(BaseModel):
    type: Literal["ACTIVE_STATUS"]
    is_active: bool


class SkillsFilter(BaseModel):
    type: Literal["SKILLS"]
    skills: list[str]
    match_mode: Literal["ALL", "ANY"] = "ALL"
    min_level: Optional[SkillLevel] = None


class MinExperienceFilter(BaseModel):
    type: Literal["MIN_EXPERIENCE"]
    min_years: int = Field(ge=0)


class MinEnglishFilter(BaseModel):
    type: Literal["MIN_ENGLISH"]
    min_level: EnglishLevel


class MaxSalaryFilter(BaseModel):
    type: Literal["MAX_SALARY"]
    max_amount: float = Field(ge=0)
    currency: Currency = Currency.USD


class LocationFilter(BaseModel):
    type: Literal["LOCATION"]
    city: str


class WorkFormatFilter(BaseModel):
    type: Literal["WORK_FORMAT"]
    format: WorkFormat


class CertificationFilter(BaseModel):
    """Контрольний фільтр для експерименту з розширюваності (принцип OCP)."""
    type: Literal["CERTIFICATION"]
    required_certification: str


class AndFilter(BaseModel):
    type: Literal["AND"]
    conditions: list[FilterNode]


class OrFilter(BaseModel):
    type: Literal["OR"]
    conditions: list[FilterNode]


class NotFilter(BaseModel):
    type: Literal["NOT"]
    condition: FilterNode


FilterNode = Annotated[
    Union[
        AndFilter,
        OrFilter,
        NotFilter,
        ActiveStatusFilter,
        SkillsFilter,
        MinExperienceFilter,
        MinEnglishFilter,
        MaxSalaryFilter,
        LocationFilter,
        WorkFormatFilter,
        CertificationFilter,
    ],
    Field(discriminator="type"),
]

AndFilter.model_rebuild()
OrFilter.model_rebuild()
NotFilter.model_rebuild()


class SeedRequest(BaseModel):
    count: int = Field(default=1000, ge=10, le=50000)
    seed: int = Field(default=42)


class SearchQuery(BaseModel):
    filter: Optional[FilterNode] = None
    sort_by: SortingMode = SortingMode.SKILL_RELEVANCE
    target_skills: Optional[list[str]] = None
    target_budget_usd: Optional[float] = Field(default=None, ge=0)
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)


class RankedCandidate(BaseModel):
    candidate: Candidate
    relevance_score: float
    matched_criteria: list[str]


class SearchResponse(BaseModel):
    implementation: Literal["BASELINE", "PATTERNS"]
    total: int
    page: int
    limit: int
    execution_time_ms: float
    items: list[RankedCandidate]