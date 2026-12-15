from typing import Callable
from app.models import Candidate, FilterNode, SortingMode
from app.patterns.specifications import (
    ActiveStatusSpecification,
    AndSpecification,
    CertificationSpecification,
    LocationSpecification,
    MaxSalarySpecification,
    MinEnglishLevelSpecification,
    MinExperienceSpecification,
    NotSpecification,
    OrSpecification,
    SkillsSpecification,
    Specification,
    WorkFormatSpecification,
)
from app.patterns.strategies import (
    ExperienceAndEnglishRankingStrategy,
    HybridWeightedRankingStrategy,
    OptimalSalaryRankingStrategy,
    RankingStrategy,
    SkillRelevanceRankingStrategy,
)

SpecCreator = Callable[[FilterNode], Specification[Candidate]]


class SpecificationFactory:
    """Фабрика для рекурсивного конструювання дерева специфікацій із DTO."""

    def __init__(self) -> None:
        self._creators: dict[str, SpecCreator] = {}
        self.register("ACTIVE_STATUS", lambda n: ActiveStatusSpecification(n.is_active))
        self.register("MIN_EXPERIENCE", lambda n: MinExperienceSpecification(n.min_years))
        self.register("MIN_ENGLISH", lambda n: MinEnglishLevelSpecification(n.min_level))
        self.register("MAX_SALARY", lambda n: MaxSalarySpecification(n.max_amount, n.currency))
        self.register("LOCATION", lambda n: LocationSpecification(n.city))
        self.register("WORK_FORMAT", lambda n: WorkFormatSpecification(n.format))
        self.register(
            "SKILLS",
            lambda n: SkillsSpecification(n.skills, n.match_mode, n.min_level),
        )
        self.register(
            "CERTIFICATION",
            lambda n: CertificationSpecification(n.required_certification),
        )

    def register(self, filter_type: str, creator: SpecCreator) -> None:
        self._creators[filter_type] = creator

    def create(self, node: FilterNode) -> Specification[Candidate]:
        if node.type == "AND":
            return AndSpecification([self.create(child) for child in node.conditions])
        if node.type == "OR":
            return OrSpecification([self.create(child) for child in node.conditions])
        if node.type == "NOT":
            return NotSpecification(self.create(node.condition))

        creator = self._creators.get(node.type)
        if creator is None:
            raise ValueError(f"Непідтримуваний тип фільтра: {node.type}")
        return creator(node)


class RankingStrategyFactory:
    """Фабрика вибору стратегії ранжування кандидатів за SortingMode."""

    def __init__(self) -> None:
        self._strategies: dict[SortingMode, RankingStrategy] = {}
        self.register(SkillRelevanceRankingStrategy())
        self.register(ExperienceAndEnglishRankingStrategy())
        self.register(OptimalSalaryRankingStrategy())
        self.register(HybridWeightedRankingStrategy())

    def register(self, strategy: RankingStrategy) -> None:
        self._strategies[strategy.mode] = strategy

    def create(self, mode: SortingMode) -> RankingStrategy:
        strategy = self._strategies.get(mode)
        if strategy is None:
            raise ValueError(f"Непідтримуваний режим сортування: {mode}")
        return strategy