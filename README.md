# Підсистема пошуку та ранжування кандидатів (ATS Candidate Search API)

*Дослідження застосування шаблонів проєктування у підсистемі пошуку кандидатів*  
**Стек технологій:** Python 3.11+, FastAPI, Pydantic v2, Uvicorn, Pytest, Radon

## 1. Суть роботи програми

Програма являє собою бекенд-прототип (REST API) підсистеми пошуку, багатопараметричної фільтрації та ранжування кандидатів у системі управління вакансіями (Applicant Tracking System — ATS).

Головна інженерна мета проєкту — **експериментально порівняти два підходи до реалізації однієї й тієї самої бізнес-логіки** за однаковим зовнішнім контрактом:

1. **Конфігурація А — `BASELINE` (`app/baseline_service.py`):**  
   Монолітна реалізація без шаблонів проєктування. Уся логіка перевірки фільтрів (`AND / OR / NOT`, навички, досвід, англійська, мультивалютна зарплата, місто, формат роботи, сертифікації) та формули оцінювання релевантності зосереджені в одному класі `BaselineCandidateSearchService` із розгалуженими конструкціями `if / elif`.
2. **Конфігурація Б — `PATTERNS` (`app/patterns/`):**  
   Модульна об'єктно-орієнтована архітектура на основі трьох шаблонів проєктування:
   - **Specification (+ Composite)** (`specifications.py`): кожне правило відбору винесено в окремий клас (`SkillsSpecification`, `MinExperienceSpecification`, `MaxSalarySpecification` тощо), а складні логічні умови будуються через перевантажені оператори `&` (`AND`), `|` (`OR`) та `~` (`NOT`).
   - **Strategy** (`strategies.py`): кожен алгоритм сортування інкапсульовано у взаємозамінний клас (`SkillRelevanceRankingStrategy`, `ExperienceAndEnglishRankingStrategy`, `OptimalSalaryRankingStrategy`, `HybridWeightedRankingStrategy`).
   - **Factory Method** (`factories.py`): фабрики `SpecificationFactory` та `RankingStrategyFactory` перетворюють вхідний JSON-запит на дерево специфікацій і стратегію ранжування без прив'язки сервісу до конкретних класів.

### Як працює цикл обробки пошукового запиту
1. **Генерація даних (`InMemoryCandidateRepository`):** при запуску сервер автоматично генерує детерміновану вибірку з **1 000 кандидатів** (`seed=42`). Одне й те саме зерно (`seed`) завжди створює ідентичний набір профілів для відтворюваності експериментів.
2. **Валідація запиту (`SearchQuery`):** FastAPI та Pydantic перевіряють структуру вхідного JSON (включно з рекурсивними деревами фільтрів).
3. **Фільтрація:** кандидати проходять перевірку за заданими критеріями (у Baseline — через рекурсивний метод `_matches_filter`, у Patterns — через дерево об'єктів `Specification`).
4. **Скоринг та сортування:** для кожного відібраного кандидата обчислюється бал релевантності `relevance_score` (від `0` до `100`) та список спрацьованих критеріїв `matched_criteria`. Сортування виконується за спаданням балу (при рівності — за `id` кандидата для детермінованості).
5. **Пагінація та відповідь:** повертається потрібна сторінка результатів разом із загальною кількістю збігів (`total`) та часом виконання (`execution_time_ms`).

---

## 2. Структура проєкту

```text
candidate-search-fastapi/
├── requirements.txt                  # Залежності проєкту
├── benchmark.py                      # Консольний бенчмарк швидкодії (100 / 1 000 / 10 000 записів)
├── app/
│   ├── main.py                       # FastAPI-застосунок та REST-ендпоінти
│   ├── models.py                     # Pydantic-моделі даних, фільтрів, запитів і відповідей
│   ├── repository.py                 # Сховище в пам'яті та детермінований генератор даних
│   ├── baseline_service.py           # Конфігурація А: монолітна реалізація без патернів
│   └── patterns/                     # Конфігурація Б: реалізація на шаблонах проєктування
│       ├── specifications.py         # Specification + Composite (&, |, ~) + правила відбору
│       ├── strategies.py             # Strategy: 4 алгоритми ранжування кандидатів
│       ├── factories.py              # Factory Method: побудова специфікацій і стратегій з DTO
│       └── search_service.py         # Сервіс-оркестратор пошуку
└── tests/
    ├── test_unit_patterns.py         # Ізольовані модульні тести патернів
    └── test_equivalence.py           # Контрактні тести 100% збігу Baseline та Patterns
```

---

## 3. Інструкція із запуску проєкту (Windows `cmd.exe`)

### Крок 1. Активація віртуального середовища та встановлення залежностей
Відкрийте командний рядок (`cmd.exe`) у кореневій папці проєкту `candidate-search-fastapi`:

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
```
*(Якщо `.venv` уже створено раніше, достатньо виконати лише `.venv\Scripts\activate.bat`.)*

### Крок 2. Запуск вебсервера FastAPI
```cmd
uvicorn app.main:app --reload
```
Після запуску сервер доступний за адресою `http://127.0.0.1:8000`:
- **Інтерактивна документація Swagger UI (тестування прямо у браузері):** `http://127.0.0.1:8000/docs`
- **Альтернативна документація ReDoc:** `http://127.0.0.1:8000/redoc`

---

## 4. Запуск тестів та зняття метрик для звіту

Усі команди виконуються з кореня проєкту при активованому віртуальному середовищі `.venv`.

### 4.1. Модульні та контрактні тести (`pytest`)
Запуск усіх тестів із детальним виведенням кожного кейсу:
```cmd
pytest -v
```

Запуск тестів із підрахунком **покриття коду (Code Coverage)** у відсотках по кожному файлу (для Розділу 6 звіту):
```cmd
pytest --cov=app --cov-report=term-missing -v
```

### 4.2. Статичний аналіз складності коду (`radon`)
Вимірювання **цикломатичної складності (Cyclomatic Complexity)** методів і класів (для Розділу 5 звіту):
```cmd
radon cc app -s -a
```
*(Оцінки Radon: `A` (1–5) — низька складність, `B` (6–10) — помірна, `C` (11–20) — підвищена, `D` (21–30) — висока складність моноліту.)*

Вимірювання **індексу підтримуваності (Maintainability Index)**:
```cmd
radon mi app -s
```

### 4.3. Консольний бенчмарк продуктивності (`benchmark.py`)
Замір середнього (`Avg`) та 95-го перцентиля (`P95`) часу пошуку на вибірках **100**, **1 000** та **10 000** кандидатів із перевіркою еквівалентності результатів:
```cmd
python benchmark.py
```

---

## 5. Довідник REST API ендпоінтів (для Postman та Swagger)

Базовий URL: `http://127.0.0.1:8000`

### 5.1. `POST /api/candidates/seed` — Генерація тестової вибірки
Перезаписує сховище в пам'яті детермінованим набором кандидатів.

**Тіло запиту (JSON):**
```json
{
  "count": 1000,
  "seed": 42
}
```
- `count` *(int, за замовчуванням `1000`, межі `10..50000`)* — кількість кандидатів.
- `seed` *(int, за замовчуванням `42`)* — зерно генератора випадкових чисел.

**Приклад відповіді (`200 OK`):**
```json
{
  "inserted": 1000,
  "seed": 42,
  "duration_ms": 14.32
}
```

---

### 5.2. `POST /api/candidates/search/baseline` — Пошук без патернів (Конфігурація А)
Виконує пошук і ранжування монолітним сервісом `BaselineCandidateSearchService`. Приймає модель `SearchQuery` (див. п. 5.5).

### 5.3. `POST /api/candidates/search/patterns` — Пошук із патернами (Конфігурація Б)
Виконує пошук і ранжування через `PatternCandidateSearchService` (`Specification` + `Strategy` + `Factory Method`). Приймає ту саму модель `SearchQuery`.

---

### 5.4. `POST /api/candidates/search/compare` — Порівняльний запуск обох підходів
Головний ендпоінт для демонстрації на захисті: виконує один і той самий запит обома реалізаціями, звіряє склад і порядок знайдених кандидатів та повертає різницю у часі виконання.

**Приклад тіла запиту (складний запит `AND / OR / NOT` + фільтр і стратегія OCP):**
```json
{
  "filter": {
    "type": "AND",
    "conditions": [
      { "type": "ACTIVE_STATUS", "is_active": true },
      {
        "type": "SKILLS",
        "skills": ["Python", "FastAPI"],
        "match_mode": "ALL",
        "min_level": "MIDDLE"
      },
      {
        "type": "OR",
        "conditions": [
          { "type": "MIN_EXPERIENCE", "min_years": 4 },
          { "type": "MIN_ENGLISH", "min_level": "C1" }
        ]
      },
      {
        "type": "NOT",
        "condition": { "type": "WORK_FORMAT", "format": "OFFICE" }
      }
    ]
  },
  "sort_by": "HYBRID_WEIGHTED",
  "target_skills": ["Python", "FastAPI", "PostgreSQL"],
  "page": 1,
  "limit": 5
}
```

**Приклад відповіді (`200 OK`):**
```json
{
  "is_equivalent": true,
  "differences": [],
  "comparison": {
    "total_matched": 38,
    "baseline_execution_time_ms": 1.42,
    "patterns_execution_time_ms": 1.65,
    "delta_ms": 0.23
  },
  "items": [
    {
      "candidate": {
        "id": "cand-00142",
        "full_name": "Олександр Коваленко",
        "location": "Kyiv",
        "work_format": "REMOTE",
        "years_of_experience": 7,
        "english_level": "C1",
        "expected_salary_amount": 3800,
        "expected_salary_currency": "USD"
      },
      "relevance_score": 84.33,
      "matched_criteria": [
        "Active: True",
        "Skills: Python, FastAPI",
        "Experience >= 4y",
        "English >= C1"
      ]
    }
  ]
}
```

---

### 5.5. Довідник параметрів запиту `SearchQuery`

| Поле | Тип | За замовчуванням | Опис |
| :--- | :--- | :--- | :--- |
| `filter` | `FilterNode \| null` | `null` | Дерево умов фільтрації. Якщо `null` — повертаються всі кандидати. |
| `sort_by` | `SortingMode` | `"SKILL_RELEVANCE"` | Алгоритм ранжування: `SKILL_RELEVANCE`, `EXPERIENCE_AND_ENGLISH`, `OPTIMAL_SALARY`, `HYBRID_WEIGHTED`. |
| `target_skills` | `string[] \| null` | `null` | Список цільових технологій для обчислення релевантності навичок. |
| `target_budget_usd` | `number \| null` | `3500.0` | Цільовий бюджет у USD для стратегії `OPTIMAL_SALARY`. |
| `page` | `number` | `1` | Номер сторінки пагінації (`>= 1`). |
| `limit` | `number` | `20` | Кількість записів на сторінці (`1..100`). |

#### Підтримувані вузли фільтрів (`FilterNode`)
- **Логічні комбінатори:**
  - `{"type": "AND", "conditions": [...]}` — виконуються всі вкладені умови.
  - `{"type": "OR", "conditions": [...]}` — виконується хоча б одна вкладена умова.
  - `{"type": "NOT", "condition": {...}}` — заперечення вкладеної умови.
- **Атомарні правила:**
  - `{"type": "ACTIVE_STATUS", "is_active": true}` — чи шукає кандидат роботу.
  - `{"type": "SKILLS", "skills": ["Python", "Docker"], "match_mode": "ALL" | "ANY", "min_level": "JUNIOR" | "MIDDLE" | "SENIOR" | "EXPERT"}` — перевірка навичок.
  - `{"type": "MIN_EXPERIENCE", "min_years": 3}` — мінімальний досвід у роках.
  - `{"type": "MIN_ENGLISH", "min_level": "B2"}` — рівень англійської не нижче вказаного (`A1`..`C2`).
  - `{"type": "MAX_SALARY", "max_amount": 3500, "currency": "USD" | "EUR" | "UAH"}` — верхня межа зарплатних очікувань із нормалізацією валют у USD (`EUR = 1.08 USD`, `UAH = 0.024 USD`).
  - `{"type": "LOCATION", "city": "Kyiv"}` — місто проживання (регістронезалежно).
  - `{"type": "WORK_FORMAT", "format": "REMOTE" | "HYBRID" | "OFFICE"}` — формат роботи.
  - `{"type": "CERTIFICATION", "required_certification": "AWS Solutions Architect"}` — наявність сертифіката (контрольне розширення для перевірки принципу Open/Closed).