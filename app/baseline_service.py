import time
from typing import Optional
from app.models import (
    Candidate,
    ENGLISH_LEVEL_RANK,
    FilterNode,
    RankedCandidate,
    SKILL_LEVEL_RANK,
    SearchQuery,
    SearchResponse,
    SortingMode,
    to_base_usd,
)
from app.repository import InMemoryCandidateRepository


class BaselineCandidateSearchService:
    implementation_name = "BASELINE"

    def __init__(self, repository: InMemoryCandidateRepository) -> None:
        self._repository = repository

    def search(self, query: SearchQuery) -> SearchResponse:
        start = time.perf_counter()
        candidates = self._repository.get_all()

        filtered = [
            c for c in candidates
            if query.filter is None or self._matches_filter(c, query.filter)
        ]

        ranked = [
            RankedCandidate(
                candidate=c,
                relevance_score=self._calculate_score(c, query.sort_by, query),
                matched_criteria=self._collect_labels(c, query.filter),
            )
            for c in filtered
        ]

        ranked.sort(key=lambda item: (-item.relevance_score, item.candidate.id))

        total = len(ranked)
        offset = (query.page - 1) * query.limit
        paginated = ranked[offset : offset + query.limit]
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        return SearchResponse(
            implementation="BASELINE",
            total=total,
            page=query.page,
            limit=query.limit,
            execution_time_ms=duration_ms,
            items=paginated,
        )

    def _matches_filter(self, candidate: Candidate, node: FilterNode) -> bool:
        if node.type == "AND":
            return all(self._matches_filter(candidate, child) for child in node.conditions)
        elif node.type == "OR":
            return any(self._matches_filter(candidate, child) for child in node.conditions)
        elif node.type == "NOT":
            return not self._matches_filter(candidate, node.condition)
        elif node.type == "ACTIVE_STATUS":
            return candidate.is_active == node.is_active
        elif node.type == "MIN_EXPERIENCE":
            return candidate.years_of_experience >= node.min_years
        elif node.type == "MIN_ENGLISH":
            return ENGLISH_LEVEL_RANK[candidate.english_level] >= ENGLISH_LEVEL_RANK[node.min_level]
        elif node.type == "MAX_SALARY":
            cand_usd = to_base_usd(
                candidate.expected_salary_amount,
                candidate.expected_salary_currency,
            )
            max_usd = to_base_usd(node.max_amount, node.currency)
            return cand_usd <= max_usd
        elif node.type == "LOCATION":
            return candidate.location.strip().lower() == node.city.strip().lower()
        elif node.type == "WORK_FORMAT":
            return candidate.work_format == node.format
        elif node.type == "SKILLS":
            req_skills = list(dict.fromkeys(s.strip().lower() for s in node.skills if s.strip()))
            if not req_skills:
                return True
            min_rank = SKILL_LEVEL_RANK[node.min_level] if node.min_level else 0

            def has_skill(req: str) -> bool:
                return any(
                    s.skill_name.lower() == req
                    and (min_rank == 0 or SKILL_LEVEL_RANK[s.level] >= min_rank)
                    for s in candidate.skills
                )

            if node.match_mode == "ANY":
                return any(has_skill(r) for r in req_skills)
            return all(has_skill(r) for r in req_skills)
        elif node.type == "CERTIFICATION":
            target = node.required_certification.strip().lower()
            return any(c.lower() == target for c in candidate.certifications)
        return False

    def _calculate_score(
        self,
        candidate: Candidate,
        sort_by: SortingMode,
        query: SearchQuery,
    ) -> float:
        if sort_by == SortingMode.SKILL_RELEVANCE:
            targets = [s.strip().lower() for s in (query.target_skills or []) if s.strip()]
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

        elif sort_by == SortingMode.EXPERIENCE_AND_ENGLISH:
            exp_score = min(10, candidate.years_of_experience) / 10.0
            eng_score = ENGLISH_LEVEL_RANK[candidate.english_level] / 6.0
            return round((exp_score * 0.65 + eng_score * 0.35) * 100, 2)

        elif sort_by == SortingMode.OPTIMAL_SALARY:
            budget = query.target_budget_usd if query.target_budget_usd is not None else 3500.0
            sal_usd = to_base_usd(
                candidate.expected_salary_amount,
                candidate.expected_salary_currency,
            )
            if sal_usd <= budget:
                saving_ratio = max(0.0, (budget - sal_usd) / max(1.0, budget))
                return round(70.0 + saving_ratio * 30.0, 2)
            over_ratio = (sal_usd - budget) / max(1.0, budget)
            return round(max(0.0, 70.0 - over_ratio * 70.0), 2)

        elif sort_by == SortingMode.HYBRID_WEIGHTED:
            skill_part = self._calculate_score(candidate, SortingMode.SKILL_RELEVANCE, query)
            exp_norm = (min(10, candidate.years_of_experience) / 10.0) * 100.0
            eng_norm = (ENGLISH_LEVEL_RANK[candidate.english_level] / 6.0) * 100.0
            return round(skill_part * 0.5 + exp_norm * 0.3 + eng_norm * 0.2, 2)

        return 0.0

    def _collect_labels(
        self,
        candidate: Candidate,
        node: Optional[FilterNode],
    ) -> list[str]:
        if node is None:
            return []
        labels: list[str] = []
        self._collect_recursive(candidate, node, labels)
        return list(dict.fromkeys(labels))

    def _collect_recursive(
        self,
        candidate: Candidate,
        node: FilterNode,
        labels: list[str],
    ) -> None:
        if node.type in ("AND", "OR"):
            for child in node.conditions:
                self._collect_recursive(candidate, child, labels)
        elif node.type == "NOT":
            return
        elif node.type == "SKILLS":
            req_set = {r.strip().lower() for r in node.skills}
            matched = [s.skill_name for s in candidate.skills if s.skill_name.lower() in req_set]
            if matched:
                labels.append(f"Skills: {', '.join(matched)}")
        elif node.type == "MIN_EXPERIENCE" and candidate.years_of_experience >= node.min_years:
            labels.append(f"Experience >= {node.min_years}y")
        elif (
            node.type == "MIN_ENGLISH"
            and ENGLISH_LEVEL_RANK[candidate.english_level] >= ENGLISH_LEVEL_RANK[node.min_level]
        ):
            labels.append(f"English >= {node.min_level.value}")
        elif node.type == "MAX_SALARY":
            cand_usd = to_base_usd(
                candidate.expected_salary_amount,
                candidate.expected_salary_currency,
            )
            if cand_usd <= to_base_usd(node.max_amount, node.currency):
                labels.append(f"Salary <= {node.max_amount} {node.currency.value}")
        elif (
            node.type == "LOCATION"
            and candidate.location.strip().lower() == node.city.strip().lower()
        ):
            labels.append(f"Location: {node.city}")
        elif node.type == "WORK_FORMAT" and candidate.work_format == node.format:
            labels.append(f"Format: {node.format.value}")
        elif node.type == "ACTIVE_STATUS" and candidate.is_active == node.is_active:
            labels.append(f"Active: {node.is_active}")
        elif node.type == "CERTIFICATION":
            target = node.required_certification.strip().lower()
            if any(c.lower() == target for c in candidate.certifications):
                labels.append(f"Cert: {node.required_certification}")


                