import random
import time
from app.models import (
    Candidate,
    CandidateSkill,
    Currency,
    EnglishLevel,
    SkillLevel,
    WorkFormat,
)

FIRST_NAMES = [
    "Олександр", "Дмитро", "Максим", "Артем", "Іван",
    "Олена", "Анна", "Марія", "Катерина", "Ірина",
    "Богдан", "Тарас", "Ярослав", "Владислав", "Назар",
]

LAST_NAMES = [
    "Коваленко", "Бондаренко", "Ткаченко", "Шевченко", "Кравченко",
    "Олійник", "Шевчук", "Поліщук", "Бойко", "Мельник",
    "Савченко", "Руденко", "Мороз", "Лисенко", "Марченко",
]

CITIES = ["Kyiv", "Lviv", "Cherkasy", "Kharkiv", "Dnipro", "Odesa"]

TECH_SKILLS = [
    "Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "Docker",
    "TypeScript", "React", "AWS", "Redis", "Kubernetes", "GraphQL",
]

CERTIFICATIONS = [
    "AWS Solutions Architect",
    "Azure Developer Associate",
    "CKAD",
    "PSM I",
]


class InMemoryCandidateRepository:
    def __init__(self) -> None:
        self._candidates: list[Candidate] = []

    def get_all(self) -> list[Candidate]:
        return self._candidates

    def count(self) -> int:
        return len(self._candidates)

    def seed(self, count: int = 1000, seed_value: int = 42) -> dict:
        start = time.perf_counter()
        rng = random.Random(seed_value)
        generated: list[Candidate] = []

        currencies = [Currency.USD, Currency.USD, Currency.EUR, Currency.UAH]
        work_formats = list(WorkFormat)
        english_levels = list(EnglishLevel)

        for i in range(count):
            exp = rng.randint(0, 10)
            currency = rng.choice(currencies)
            base_usd = 600 + exp * 480 + rng.randint(0, 700)
            salary_amount = self._convert_from_usd(base_usd, currency)

            skill_count = rng.randint(2, 6)
            chosen_skills = rng.sample(TECH_SKILLS, skill_count)
            skills = [
                CandidateSkill(
                    skill_name=skill_name,
                    years_of_practice=(practice := max(1, min(exp + 1, rng.randint(1, 6)))),
                    level=self._resolve_skill_level(practice, rng),
                )
                for skill_name in chosen_skills
            ]

            certs = [rng.choice(CERTIFICATIONS)] if rng.random() >= 0.65 else []

            generated.append(
                Candidate(
                    id=f"cand-{i + 1:05d}",
                    full_name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                    email=f"candidate.{i + 1}@ats-bench.ua",
                    location=rng.choice(CITIES),
                    work_format=rng.choice(work_formats),
                    years_of_experience=exp,
                    english_level=rng.choice(english_levels),
                    expected_salary_amount=salary_amount,
                    expected_salary_currency=currency,
                    is_active=rng.random() > 0.12,
                    certifications=certs,
                    skills=skills,
                )
            )

        self._candidates = generated
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        return {"inserted": len(generated), "seed": seed_value, "duration_ms": duration_ms}

    @staticmethod
    def _resolve_skill_level(years: int, rng: random.Random) -> SkillLevel:
        if years <= 1:
            return SkillLevel.JUNIOR
        if years <= 3:
            return SkillLevel.MIDDLE if rng.random() > 0.3 else SkillLevel.JUNIOR
        if years <= 5:
            return SkillLevel.SENIOR if rng.random() > 0.35 else SkillLevel.MIDDLE
        return SkillLevel.EXPERT if rng.random() > 0.4 else SkillLevel.SENIOR

    @staticmethod
    def _convert_from_usd(usd: float, currency: Currency) -> float:
        if currency == Currency.EUR:
            return round(usd / 1.08, 2)
        if currency == Currency.UAH:
            return round((usd / 0.024) / 100) * 100
        return float(usd)