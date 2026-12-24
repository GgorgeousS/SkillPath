"""Справочник для миграций 003, 004, 006 и docs/DIRECTORY_DATA.md из одного источника.

Запуск из backend: python tools/build_directory_seed.py
Миграция, уже слитая в dev, не меняется: правки данных - новой миграцией.
Базовые данные (003, 004) - здесь, расширение (006) - в directory_extra.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from directory_extra import EXTRA_MATERIALS, EXTRA_PREREQUISITES, EXTRA_REQUIREMENTS, EXTRA_SKILLS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
# Здесь исходные данные первых миграций. Требования Сеньора добавлены отдельно в 019.
SQL_PATH = ROOT / "backend" / "migrations" / "003_seed_directory.sql"
SQL_004_PATH = ROOT / "backend" / "migrations" / "004_skill_description.sql"
SQL_006_PATH = ROOT / "backend" / "migrations" / "006_expand_directory.sql"
MD_PATH = ROOT / "docs" / "DIRECTORY_DATA.md"

# Описание навыка (Skill.description, миграция 004).
DESCRIPTIONS = {
    "html": "Язык разметки: структура и содержимое веб-страницы.",
    "css": "Оформление страниц: цвета, сетки, адаптивность.",
    "javascript": "Язык, который делает страницы интерактивными.",
    "typescript": "JavaScript со статической типизацией: меньше ошибок в больших проектах.",
    "spa": "Фреймворки для одностраничных приложений: компоненты, состояние, маршрутизация.",
    "git": "Система контроля версий: история изменений и работа в команде.",
    "api": "Обмен данными между приложениями по HTTP (REST, JSON).",
    "a11y": "Интерфейсы, которыми могут пользоваться все, в том числе с экранным диктором и с клавиатуры.",
    "python": "Универсальный язык для серверной логики, анализа данных и скриптов.",
    "node": "Среда выполнения JavaScript на сервере.",
    "sql": "Язык запросов к реляционным базам данных.",
    "linux": "Командная строка, права доступа, процессы и сервисы.",
    "docker": "Контейнеры: одинаковое окружение на любой машине.",
    "autotests": "Автоматические проверки кода и интерфейса: модульные, API и UI-тесты.",
    "testing": "Виды тестирования, жизненный цикл дефекта, тест-дизайн.",
    "testcases": "Пошаговые сценарии проверки с ожидаемым результатом.",
    "bugreports": "Чёткое описание ошибки: шаги, факт, ожидание, окружение.",
    "devtools": "Инструменты разработчика в браузере: элементы, консоль, сеть, производительность.",
    "figma": "Редактор макетов и прототипов для совместной работы.",
    "uxresearch": "Интервью, опросы и тесты, чтобы понять пользователя.",
    "wireframes": "Схематичные наброски экранов без детального оформления.",
    "prototyping": "Кликабельные макеты для проверки идей до разработки.",
    "ui": "Сетка, типографика, цвет и иерархия элементов интерфейса.",
    "designsystems": "Библиотеки компонентов и правил, по которым интерфейс собирается единообразно.",
    "excel": "Сводные таблицы, формулы и быстрая визуализация данных.",
    "statistics": "Среднее, медиана, распределения, проверка гипотез.",
    "dataviz": "Выбор графиков и дашбордов, которые доносят вывод.",
    "pandas": "Библиотека Python для загрузки, очистки и анализа табличных данных.",
    "bi": "Дашборды и отчёты в Power BI, DataLens и подобных системах.",
    "abtesting": "Эксперименты на пользователях и продуктовые метрики: как понять, что изменение помогло.",
    "networking": "IP, DNS, HTTP/HTTPS, маршрутизация и порты.",
    "cicd": "Автоматическая сборка, тесты и выкладка изменений.",
    "cloud": "Виртуальные машины, хранилища и управляемые сервисы.",
    "kubernetes": "Оркестрация контейнеров: развёртывание, масштабирование и восстановление сервисов.",
    "monitoring": "Метрики, логи и оповещения: как узнать о проблеме раньше пользователей.",
    "kotlin": "Основной язык для разработки под Android.",
    "swift": "Основной язык для разработки под iOS.",
    "flutter": "Кроссплатформенная разработка: один код для iOS и Android.",
    "mobileui": "Экраны, навигация и жесты по правилам Android и iOS.",
    "mobiledata": "Настройки, файлы и локальная база данных на устройстве.",
    "owasp": "Типовые уязвимости веб-приложений и способы защиты.",
    "threats": "Оценка того, что и от кого нужно защищать.",
    "sectools": "Сканеры, анализаторы трафика и средства мониторинга.",
    "crypto": "Шифрование, хеширование и подпись: на чём держится защита данных.",
}

SECTIONS = ["Основы", "Языки и технологии", "Инструменты", "Практики"]

# code: (title, section, weight 1-3, hours_per_level)
SKILLS = {
    "html": ("HTML", "Основы", 2, 15),
    "css": ("CSS", "Основы", 2, 20),
    "javascript": ("JavaScript", "Языки и технологии", 3, 40),
    "typescript": ("TypeScript", "Языки и технологии", 2, 25),
    "spa": ("Vue / React", "Языки и технологии", 3, 40),
    "git": ("Git", "Инструменты", 2, 10),
    "api": ("HTTP и REST API", "Основы", 3, 20),
    "a11y": ("Доступность интерфейсов", "Практики", 1, 15),
    "python": ("Python", "Языки и технологии", 3, 40),
    "node": ("Node.js", "Языки и технологии", 2, 30),
    "sql": ("SQL", "Языки и технологии", 3, 25),
    "linux": ("Linux", "Основы", 2, 20),
    "docker": ("Docker", "Инструменты", 2, 20),
    "autotests": ("Автотесты", "Практики", 2, 30),
    "testing": ("Основы тестирования", "Основы", 3, 20),
    "testcases": ("Тест-кейсы", "Практики", 3, 15),
    "bugreports": ("Баг-репорты", "Практики", 2, 10),
    "devtools": ("DevTools браузера", "Инструменты", 1, 10),
    "figma": ("Figma", "Инструменты", 3, 20),
    "uxresearch": ("UX-исследования", "Практики", 3, 25),
    "wireframes": ("Вайрфреймы", "Практики", 2, 15),
    "prototyping": ("Прототипирование", "Практики", 2, 20),
    "ui": ("UI-композиция", "Основы", 3, 30),
    "designsystems": ("Дизайн-системы", "Практики", 1, 20),
    "excel": ("Excel / Google Sheets", "Инструменты", 2, 15),
    "statistics": ("Статистика", "Основы", 3, 35),
    "dataviz": ("Визуализация данных", "Практики", 2, 20),
    "pandas": ("Python: pandas", "Языки и технологии", 2, 30),
    "bi": ("BI-системы", "Инструменты", 1, 20),
    "abtesting": ("A/B-тесты и метрики", "Практики", 2, 25),
    "networking": ("Сети", "Основы", 3, 25),
    "cicd": ("CI/CD", "Практики", 3, 25),
    "cloud": ("Облачные платформы", "Инструменты", 2, 30),
    "kubernetes": ("Kubernetes", "Инструменты", 2, 40),
    "monitoring": ("Мониторинг и логи", "Практики", 2, 20),
    "kotlin": ("Kotlin", "Языки и технологии", 3, 45),
    "swift": ("Swift", "Языки и технологии", 2, 45),
    "flutter": ("Flutter", "Языки и технологии", 2, 40),
    "mobileui": ("Интерфейсы мобильных приложений", "Основы", 2, 25),
    "mobiledata": ("Хранение данных на устройстве", "Практики", 1, 15),
    "owasp": ("OWASP и веб-уязвимости", "Основы", 3, 30),
    "threats": ("Модели угроз", "Практики", 2, 20),
    "sectools": ("Инструменты безопасности", "Инструменты", 2, 30),
    "crypto": ("Основы криптографии", "Основы", 2, 25),
}

# code: (title, entry_threshold, demand, description, typical_tasks)
DIRECTIONS = {
    "frontend": ("Frontend-разработчик", 1, 3,
                 "Создаёт то, что пользователь видит и с чем взаимодействует в браузере.",
                 ["Сверстать адаптивную страницу по макету", "Сделать форму с проверкой данных на JavaScript",
                  "Подключить интерфейс к API и вывести данные"]),
    "backend": ("Backend-разработчик", 2, 3,
                "Отвечает за серверную логику, базы данных и интеграции сервиса.",
                ["Спроектировать таблицы и написать SQL-запросы", "Реализовать REST API для списка задач",
                 "Настроить авторизацию и обработку ошибок"]),
    "qa": ("Тестировщик (QA Manual)", 1, 2,
           "Проверяет качество продукта до релиза и помогает находить ошибки раньше пользователей.",
           ["Составить тест-кейсы для формы регистрации", "Оформить баг-репорт с шагами воспроизведения",
            "Проверить API-запросы в Postman"]),
    "uiux": ("Веб-дизайнер (UI/UX)", 1, 2,
             "Проектирует удобные и понятные интерфейсы на основе потребностей пользователей.",
             ["Провести мини-интервью и описать сценарий пользователя", "Нарисовать вайрфреймы мобильного приложения",
              "Собрать кликабельный прототип в Figma"]),
    "data-analyst": ("Аналитик данных (Data Analyst)", 2, 3,
                     "Находит закономерности в данных и помогает принимать решения на основе метрик.",
                     ["Выгрузить данные SQL-запросом и посчитать метрики", "Построить сводную таблицу и график",
                      "Подготовить короткий отчёт с выводами"]),
    "devops": ("DevOps-инженер", 3, 3,
               "Автоматизирует сборку, доставку и работу сервисов, следит за их надёжностью.",
               ["Упаковать приложение в Docker-контейнер", "Настроить автоматическую сборку и тесты (CI/CD)",
                "Развернуть сервис на виртуальной машине"]),
    "mobile": ("Mobile-разработчик", 2, 2,
               "Создаёт приложения для смартфонов на Android и iOS.",
               ["Сделать экран со списком и переходом на карточку", "Получить данные с сервера и показать их в приложении",
                "Сохранить настройки пользователя на устройстве"]),
    "cybersecurity": ("Специалист по кибербезопасности", 3, 3,
                      "Защищает системы и данные, ищет уязвимости и оценивает риски.",
                      ["Разобрать типовые уязвимости из OWASP Top 10", "Составить модель угроз для веб-сервиса",
                       "Проанализировать сетевой трафик и найти аномалии"]),
}

# title: (description, directions)
INTEREST_AREAS = {
    "Интерфейсы сайтов и приложений": ("Как выглядят и работают экраны, с которыми работает пользователь", ["frontend", "uiux", "mobile"]),
    "Серверная логика и API": ("Что происходит «под капотом»: обработка запросов, интеграции", ["backend", "mobile", "devops"]),
    "Данные и аналитика": ("Сбор, обработка и анализ данных, метрики", ["data-analyst", "backend"]),
    "Дизайн и визуальная эстетика": ("Цвет, композиция, типографика, удобство", ["uiux", "frontend"]),
    "Качество и проверка продуктов": ("Поиск ошибок, проверка требований, надёжность", ["qa"]),
    "Инфраструктура и автоматизация": ("Серверы, сборка, доставка и автоматизация рутины", ["devops", "backend"]),
    "Мобильные приложения": ("Приложения для смартфонов и планшетов", ["mobile"]),
    "Информационная безопасность": ("Защита систем и данных, поиск уязвимостей", ["cybersecurity", "devops"]),
    "Исследования и работа с людьми": ("Интервью, наблюдение, понимание потребностей пользователей", ["uiux", "qa", "data-analyst"]),
    "Математика и логика": ("Формулы, алгоритмы, логические задачи", ["data-analyst", "backend", "cybersecurity"]),
}

# direction: {skill: (junior_level, junior_mandatory, middle_level, middle_mandatory)}
REQUIREMENTS = {
    "frontend": {
        "html": (2, True, 3, True), "css": (2, True, 3, True), "javascript": (2, True, 3, True),
        "git": (1, True, 2, True), "api": (1, False, 2, True), "spa": (2, True, 3, True),
        "typescript": (0, False, 2, False), "a11y": (0, False, 1, False),
    },
    "backend": {
        "python": (2, True, 3, True), "sql": (2, True, 3, True), "api": (2, True, 3, True),
        "git": (1, True, 2, True), "linux": (1, False, 2, True), "autotests": (1, False, 2, True),
        "docker": (0, False, 2, False), "node": (0, False, 1, False),
    },
    "qa": {
        "testing": (2, True, 3, True), "testcases": (2, True, 3, True), "bugreports": (2, True, 3, True),
        "api": (1, False, 2, True), "sql": (1, False, 2, True), "devtools": (1, False, 2, False),
        "git": (0, False, 1, False), "autotests": (0, False, 2, False),
    },
    "uiux": {
        "figma": (2, True, 3, True), "wireframes": (2, True, 3, True), "prototyping": (2, True, 3, True),
        "ui": (2, True, 3, True), "uxresearch": (1, True, 2, True),
        "designsystems": (0, False, 2, False), "html": (0, False, 1, False),
    },
    "data-analyst": {
        "sql": (2, True, 3, True), "excel": (2, True, 3, True), "statistics": (1, True, 2, True),
        "dataviz": (1, True, 2, True), "python": (1, False, 2, True), "bi": (1, False, 2, False),
        "pandas": (0, False, 2, False), "abtesting": (0, False, 2, False),
    },
    "devops": {
        "linux": (2, True, 3, True), "docker": (2, True, 3, True), "git": (2, True, 2, True),
        "networking": (1, True, 2, True), "cicd": (1, True, 2, True), "cloud": (1, False, 2, True),
        "monitoring": (1, False, 2, False), "kubernetes": (0, False, 2, False),
    },
    "mobile": {
        "kotlin": (2, True, 3, True), "api": (1, True, 2, True), "git": (1, True, 2, True),
        "mobileui": (1, False, 2, True), "mobiledata": (1, False, 2, False),
        "swift": (0, False, 1, False), "flutter": (0, False, 1, False),
    },
    "cybersecurity": {
        "networking": (2, True, 3, True), "linux": (2, True, 3, True), "owasp": (1, True, 2, True),
        "threats": (1, False, 2, True), "sectools": (1, False, 2, True), "crypto": (1, False, 2, False),
        "python": (0, False, 2, False), "monitoring": (0, False, 2, False),
    },
}

# (skill, prerequisite): навык skill изучается после prerequisite в любом направлении.
PREREQUISITES = [
    ("css", "html"), ("javascript", "html"), ("typescript", "javascript"), ("spa", "javascript"),
    ("spa", "css"), ("a11y", "html"), ("node", "javascript"), ("pandas", "python"),
    ("autotests", "testing"), ("testcases", "testing"), ("bugreports", "testing"),
    ("wireframes", "uxresearch"), ("prototyping", "wireframes"), ("prototyping", "figma"),
    ("designsystems", "ui"), ("designsystems", "figma"), ("dataviz", "statistics"),
    ("bi", "sql"), ("bi", "dataviz"), ("abtesting", "statistics"), ("docker", "linux"),
    ("cicd", "git"), ("cicd", "docker"), ("kubernetes", "docker"), ("cloud", "networking"),
    ("cloud", "linux"), ("monitoring", "linux"), ("sectools", "networking"), ("sectools", "linux"),
    ("owasp", "networking"), ("threats", "networking"),
]

# (title, type, difficulty 1-3, url, [skills])
MATERIALS = [
    ("MDN: HTML", "documentation", 1, "https://developer.mozilla.org/ru/docs/Web/HTML", ["html", "a11y"]),
    ("MDN: CSS", "documentation", 1, "https://developer.mozilla.org/ru/docs/Web/CSS", ["css"]),
    ("web.dev: Learn CSS", "course", 2, "https://web.dev/learn/css", ["css"]),
    ("Современный учебник JavaScript", "course", 1, "https://learn.javascript.ru/", ["javascript"]),
    ("MDN: JavaScript", "documentation", 2, "https://developer.mozilla.org/ru/docs/Web/JavaScript", ["javascript"]),
    ("TypeScript Handbook", "documentation", 2, "https://www.typescriptlang.org/docs/handbook/intro.html", ["typescript"]),
    ("Vue.js: введение", "documentation", 2, "https://vuejs.org/guide/introduction.html", ["spa"]),
    ("React: Learn", "course", 2, "https://react.dev/learn", ["spa"]),
    ("Книга Pro Git", "documentation", 1, "https://git-scm.com/book/ru/v2", ["git"]),
    ("Learn Git Branching", "course", 1, "https://learngitbranching.js.org/?locale=ru_RU", ["git"]),
    ("Git and GitHub for Beginners (freeCodeCamp)", "video", 1, "https://www.youtube.com/watch?v=RGOj5yH7evk", ["git"]),
    ("MDN: обзор протокола HTTP", "article", 1, "https://developer.mozilla.org/ru/docs/Web/HTTP/Overview", ["api", "owasp"]),
    ("Документация Postman", "documentation", 1, "https://learning.postman.com/docs/introduction/overview/", ["api"]),
    ("web.dev: Learn Accessibility", "course", 2, "https://web.dev/learn/accessibility", ["a11y"]),
    ("W3C: введение в доступность", "article", 1, "https://www.w3.org/WAI/fundamentals/accessibility-intro/", ["a11y"]),
    ("Официальный туториал Python", "documentation", 1, "https://docs.python.org/3/tutorial/", ["python"]),
    ("Learn Python - Full Course (freeCodeCamp)", "video", 1, "https://www.youtube.com/watch?v=rfscVS0vtbw", ["python"]),
    ("Node.js: введение", "documentation", 2, "https://nodejs.org/en/learn/getting-started/introduction-to-nodejs", ["node"]),
    ("SQL Tutorial", "course", 1, "https://www.sqltutorial.org/", ["sql"]),
    ("PostgreSQL: учебник", "documentation", 2, "https://www.postgresql.org/docs/current/tutorial.html", ["sql"]),
    ("SQL Tutorial - Full Database Course (freeCodeCamp)", "video", 1, "https://www.youtube.com/watch?v=HXV3zeQKqGY", ["sql"]),
    ("Ubuntu: командная строка для начинающих", "course", 1, "https://ubuntu.com/tutorials/command-line-for-beginners", ["linux"]),
    ("Docker: Get started", "documentation", 1, "https://docs.docker.com/get-started/", ["docker"]),
    ("Docker Tutorial for Beginners (TechWorld with Nana)", "video", 1, "https://www.youtube.com/watch?v=3c-iBn73dDE", ["docker"]),
    ("pytest: начало работы", "documentation", 2, "https://docs.pytest.org/en/stable/getting-started.html", ["autotests"]),
    ("Playwright: введение", "documentation", 2, "https://playwright.dev/docs/intro", ["autotests"]),
    ("roadmap.sh: QA", "article", 1, "https://roadmap.sh/qa", ["testing"]),
    ("Тест-кейс (Wikipedia)", "article", 1, "https://en.wikipedia.org/wiki/Test_case", ["testcases"]),
    ("Bugzilla: как писать баг-репорты", "article", 1, "https://bugzilla.mozilla.org/page.cgi?id=bug-writing.html", ["bugreports"]),
    ("Chrome DevTools", "documentation", 1, "https://developer.chrome.com/docs/devtools", ["devtools"]),
    ("Справка Figma", "documentation", 1, "https://help.figma.com/hc/en-us", ["figma"]),
    ("Figma: прототипирование", "documentation", 1, "https://help.figma.com/hc/en-us/articles/360040314193-Guide-to-prototyping-in-Figma", ["prototyping"]),
    ("NN/g: методы UX-исследований", "article", 2, "https://www.nngroup.com/articles/which-ux-research-methods/", ["uxresearch"]),
    ("Вайрфрейм (Wikipedia)", "article", 1, "https://en.wikipedia.org/wiki/Website_wireframe", ["wireframes"]),
    ("NN/g: 10 эвристик юзабилити", "article", 1, "https://www.nngroup.com/articles/ten-usability-heuristics/", ["ui"]),
    ("Material Design 3", "documentation", 2, "https://m3.material.io/", ["ui", "designsystems", "mobileui"]),
    ("Design Systems Handbook", "article", 2, "https://www.designsystems.com/", ["designsystems"]),
    ("Справка Microsoft Excel", "documentation", 1, "https://support.microsoft.com/ru-ru/excel", ["excel"]),
    ("Khan Academy: статистика и вероятность", "course", 1, "https://www.khanacademy.org/math/statistics-probability", ["statistics", "abtesting"]),
    ("Каталог визуализаций данных", "article", 1, "https://datavizcatalogue.com/", ["dataviz"]),
    ("pandas: Getting started", "documentation", 2, "https://pandas.pydata.org/docs/getting_started/index.html", ["pandas"]),
    ("Power BI: обзор", "documentation", 1, "https://learn.microsoft.com/ru-ru/power-bi/fundamentals/power-bi-overview", ["bi"]),
    ("A/B-тестирование (Wikipedia)", "article", 2, "https://en.wikipedia.org/wiki/A/B_testing", ["abtesting"]),
    ("MDN: как работает интернет", "article", 1, "https://developer.mozilla.org/ru/docs/Learn_web_development/Howto/Web_mechanics/How_does_the_Internet_work", ["networking"]),
    ("Стек протоколов TCP/IP (Wikipedia)", "article", 2, "https://en.wikipedia.org/wiki/Internet_protocol_suite", ["networking"]),
    ("GitHub Actions", "documentation", 2, "https://docs.github.com/en/actions", ["cicd"]),
    ("AWS: что такое облачные вычисления", "article", 1, "https://aws.amazon.com/what-is-cloud-computing/", ["cloud"]),
    ("Kubernetes Basics", "course", 2, "https://kubernetes.io/docs/tutorials/kubernetes-basics/", ["kubernetes"]),
    ("Prometheus: обзор", "documentation", 2, "https://prometheus.io/docs/introduction/overview/", ["monitoring"]),
    ("Kotlin: начало работы", "documentation", 1, "https://kotlinlang.org/docs/getting-started.html", ["kotlin"]),
    ("Android Developers: курсы", "course", 1, "https://developer.android.com/courses", ["kotlin", "mobileui"]),
    ("The Swift Programming Language", "documentation", 1, "https://docs.swift.org/swift-book/", ["swift"]),
    ("Flutter: Get started", "documentation", 1, "https://docs.flutter.dev/get-started", ["flutter"]),
    ("Apple Human Interface Guidelines", "documentation", 2, "https://developer.apple.com/design/human-interface-guidelines", ["mobileui"]),
    ("Android: хранение данных", "documentation", 2, "https://developer.android.com/training/data-storage", ["mobiledata"]),
    ("OWASP Top 10", "documentation", 2, "https://owasp.org/www-project-top-ten/", ["owasp"]),
    ("OWASP: моделирование угроз", "article", 2, "https://owasp.org/www-community/Threat_Modeling", ["threats"]),
    ("Wireshark: документация", "documentation", 2, "https://www.wireshark.org/docs/", ["sectools"]),
    ("MDN: криптография (глоссарий)", "article", 1, "https://developer.mozilla.org/en-US/docs/Glossary/Cryptography", ["crypto"]),
    ("Криптография (Wikipedia)", "article", 2, "https://en.wikipedia.org/wiki/Cryptography", ["crypto"]),
]

ALL_SKILLS = {**SKILLS, **{c: v[:4] for c, v in EXTRA_SKILLS.items()}}
ALL_DESCRIPTIONS = {**DESCRIPTIONS, **{c: v[4] for c, v in EXTRA_SKILLS.items()}}
ALL_REQUIREMENTS = {d: {**reqs, **EXTRA_REQUIREMENTS.get(d, {})} for d, reqs in REQUIREMENTS.items()}
ALL_PREREQUISITES = PREREQUISITES + EXTRA_PREREQUISITES
ALL_MATERIALS = MATERIALS + EXTRA_MATERIALS

TYPE_TITLES = {"article": "статья", "course": "курс", "video": "видео", "documentation": "документация"}
LEVEL_TITLES = {1: "низкий", 2: "средний", 3: "высокий"}


def q(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def status_sql(entity_type: str, code: str) -> str:
    return "(SELECT id FROM statuses WHERE entity_type = %s AND code = %s)" % (q(entity_type), q(code))


def build_sql() -> str:
    out = [
        "-- 003: справочник направлений, навыков, областей и материалов (демонстрационные данные MVP).",
        "-- Сгенерировано tools/build_directory_seed.py; значения - docs/DIRECTORY_DATA.md.",
        "",
        "INSERT INTO directions (code, title, description, typical_tasks, entry_threshold, demand, status_id) VALUES",
    ]
    out.append(",\n".join(
        "    (%s, %s, %s, %s, %d, %d, %s)" % (q(code), q(t), q(desc), q("\n".join(tasks)), entry, demand,
                                            status_sql("direction", "published"))
        for code, (t, entry, demand, desc, tasks) in DIRECTIONS.items()
    ) + ";\n")

    out.append("INSERT INTO positions (direction_id, code, title)")
    out.append("SELECT d.id, p.code, p.title FROM directions d")
    out.append("CROSS JOIN (VALUES ('junior', 'Джун'), ('middle', 'Мидл')) AS p (code, title);\n")

    out.append("INSERT INTO skills (code, title, section, weight, hours_per_level) VALUES")
    out.append(",\n".join(
        "    (%s, %s, %s, %d, %d)" % (q(code), q(t), q(section), weight, hours)
        for code, (t, section, weight, hours) in SKILLS.items()
    ) + ";\n")

    out.append("INSERT INTO direction_skill (direction_id, skill_id)")
    out.append("SELECT d.id, s.id FROM (VALUES")
    out.append(",\n".join("    (%s, %s)" % (q(d), q(s)) for d, reqs in REQUIREMENTS.items() for s in reqs))
    out.append(") AS v (direction, skill) JOIN directions d ON d.code = v.direction JOIN skills s ON s.code = v.skill;\n")

    out.append("INSERT INTO skill_requirements (position_id, skill_id, required_level, mandatory)")
    out.append("SELECT p.id, s.id, v.level, v.mandatory FROM (VALUES")
    rows = []
    for d, reqs in REQUIREMENTS.items():
        for s, (jl, jm, ml, mm) in reqs.items():
            rows.append("    (%s, 'junior', %s, %d, %s)" % (q(d), q(s), jl, str(jm).lower()))
            rows.append("    (%s, 'middle', %s, %d, %s)" % (q(d), q(s), ml, str(mm).lower()))
    out.append(",\n".join(rows))
    out.append(") AS v (direction, position, skill, level, mandatory)")
    out.append("JOIN directions d ON d.code = v.direction")
    out.append("JOIN positions p ON p.direction_id = d.id AND p.code = v.position")
    out.append("JOIN skills s ON s.code = v.skill;\n")

    out.append("INSERT INTO skill_prerequisite (skill_id, prerequisite_id)")
    out.append("SELECT s.id, p.id FROM (VALUES")
    out.append(",\n".join("    (%s, %s)" % (q(s), q(p)) for s, p in PREREQUISITES))
    out.append(") AS v (skill, prerequisite) JOIN skills s ON s.code = v.skill JOIN skills p ON p.code = v.prerequisite;\n")

    out.append("INSERT INTO interest_areas (title, description) VALUES")
    out.append(",\n".join("    (%s, %s)" % (q(t), q(desc)) for t, (desc, _) in INTEREST_AREAS.items()) + ";\n")

    out.append("INSERT INTO direction_interest_area (direction_id, interest_area_id)")
    out.append("SELECT d.id, a.id FROM (VALUES")
    out.append(",\n".join("    (%s, %s)" % (q(d), q(t)) for t, (_, dirs) in INTEREST_AREAS.items() for d in dirs))
    out.append(") AS v (direction, area) JOIN directions d ON d.code = v.direction JOIN interest_areas a ON a.title = v.area;\n")

    out.append("INSERT INTO materials (title, type, url, difficulty, status_id) VALUES")
    out.append(",\n".join(
        "    (%s, %s, %s, %d, %s)" % (q(t), q(kind), q(url), diff, status_sql("material", "published"))
        for t, kind, diff, url, _ in MATERIALS
    ) + ";\n")

    out.append("INSERT INTO skill_material (skill_id, material_id)")
    out.append("SELECT s.id, m.id FROM (VALUES")
    out.append(",\n".join("    (%s, %s)" % (q(s), q(url)) for _, _, _, url, skills in MATERIALS for s in skills))
    out.append(") AS v (skill, url) JOIN skills s ON s.code = v.skill JOIN materials m ON m.url = v.url;")
    return "\n".join(out) + "\n"


def build_sql_004() -> str:
    out = [
        "-- 004: описание навыка (Skill.description). Сгенерировано tools/build_directory_seed.py.",
        "",
        "ALTER TABLE skills ADD COLUMN description TEXT NOT NULL DEFAULT '';",
        "",
        "UPDATE skills SET description = v.description FROM (VALUES",
        ",\n".join("    (%s, %s)" % (q(code), q(text)) for code, text in DESCRIPTIONS.items()),
        ") AS v (code, description) WHERE skills.code = v.code;",
    ]
    return "\n".join(out) + "\n"


def check_extra() -> None:
    assert not set(EXTRA_SKILLS) & set(SKILLS), "новый навык совпал с базовым"
    assert set(EXTRA_REQUIREMENTS) <= set(REQUIREMENTS), "неизвестное направление"
    for d, reqs in EXTRA_REQUIREMENTS.items():
        assert not set(reqs) & set(REQUIREMENTS[d]), "пара направление-навык уже есть: " + d
        for s, (jl, jm, ml, mm) in reqs.items():
            assert s in ALL_SKILLS, s
            assert ml >= jl and (not jm or jl > 0) and (not mm or ml > 0), (d, s)
    assert {s for r in ALL_REQUIREMENTS.values() for s in r} == set(ALL_SKILLS), "навык без направления"
    assert {s["section"] if isinstance(s, dict) else s[1] for s in ALL_SKILLS.values()} <= set(SECTIONS), "раздел"
    for s, p in EXTRA_PREREQUISITES:
        assert s in ALL_SKILLS and p in ALL_SKILLS and s != p, (s, p)
    urls = [m[3] for m in ALL_MATERIALS]
    assert len(urls) == len(set(urls)), "дубликат ссылки материала"
    covered = {s for m in ALL_MATERIALS for s in m[4]}
    assert covered == set(ALL_SKILLS), "у навыка нет материала: %s" % (set(ALL_SKILLS) - covered)


def build_sql_006() -> str:
    out = [
        "-- 006: расширение справочника (задача 9.20): новые навыки, требования, зависимости и материалы.",
        "-- Сгенерировано tools/build_directory_seed.py из tools/directory_extra.py; значения - docs/DIRECTORY_DATA.md.",
        "",
        "INSERT INTO skills (code, title, section, weight, hours_per_level, description) VALUES",
        ",\n".join("    (%s, %s, %s, %d, %d, %s)" % (q(c), q(t), q(sec), w, h, q(desc))
                  for c, (t, sec, w, h, desc) in EXTRA_SKILLS.items()) + ";\n",
        "INSERT INTO direction_skill (direction_id, skill_id)",
        "SELECT d.id, s.id FROM (VALUES",
        ",\n".join("    (%s, %s)" % (q(d), q(s)) for d, reqs in EXTRA_REQUIREMENTS.items() for s in reqs),
        ") AS v (direction, skill) JOIN directions d ON d.code = v.direction JOIN skills s ON s.code = v.skill;\n",
        "INSERT INTO skill_requirements (position_id, skill_id, required_level, mandatory)",
        "SELECT p.id, s.id, v.level, v.mandatory FROM (VALUES",
    ]
    rows = []
    for d, reqs in EXTRA_REQUIREMENTS.items():
        for s, (jl, jm, ml, mm) in reqs.items():
            rows.append("    (%s, 'junior', %s, %d, %s)" % (q(d), q(s), jl, str(jm).lower()))
            rows.append("    (%s, 'middle', %s, %d, %s)" % (q(d), q(s), ml, str(mm).lower()))
    out += [
        ",\n".join(rows),
        ") AS v (direction, position, skill, level, mandatory)",
        "JOIN directions d ON d.code = v.direction",
        "JOIN positions p ON p.direction_id = d.id AND p.code = v.position",
        "JOIN skills s ON s.code = v.skill;\n",
        "INSERT INTO skill_prerequisite (skill_id, prerequisite_id)",
        "SELECT s.id, p.id FROM (VALUES",
        ",\n".join("    (%s, %s)" % (q(s), q(p)) for s, p in EXTRA_PREREQUISITES),
        ") AS v (skill, prerequisite) JOIN skills s ON s.code = v.skill JOIN skills p ON p.code = v.prerequisite;\n",
        "INSERT INTO materials (title, type, url, difficulty, status_id) VALUES",
        ",\n".join("    (%s, %s, %s, %d, %s)" % (q(t), q(kind), q(url), diff, status_sql("material", "published"))
                  for t, kind, diff, url, _ in EXTRA_MATERIALS) + ";\n",
        "INSERT INTO skill_material (skill_id, material_id)",
        "SELECT s.id, m.id FROM (VALUES",
        ",\n".join("    (%s, %s)" % (q(s), q(url)) for _, _, _, url, skills in EXTRA_MATERIALS for s in skills),
        ") AS v (skill, url) JOIN skills s ON s.code = v.skill JOIN materials m ON m.url = v.url;",
    ]
    return "\n".join(out) + "\n"


def mark(flag: bool) -> str:
    return "да" if flag else "-"


def build_md() -> str:
    dir_title = {code: v[0] for code, v in DIRECTIONS.items()}
    lines = [
        "# Данные справочника (задача 1.2)",
        "",
        "> **Экспертная оценка автора, демонстрационные данные MVP.** Значения назначены автором для показа работы системы и "
        "не основаны на исследовании рынка труда. В рабочем режиме их ведёт Контент-менеджер (КМ1, КМ2).",
        "",
        "Источник - `backend/tools/build_directory_seed.py`, из него собраны этот документ и миграции "
        "`backend/migrations/003_seed_directory.sql`, `004_skill_description.sql` (описание навыка) и `006_expand_directory.sql` (расширение справочника, задача 9.20; данные - `backend/tools/directory_extra.py`). Правки до применения к рабочей базе - в генераторе с пересборкой обоих файлов, "
        "после - новой миграцией.",
        "",
        "Шкалы: порог входа и востребованность 1 - низкий, 2 - средний, 3 - высокий; вес навыка 1-3 (значимость для готовности, F3); "
        "трудоёмкость - часов на один уровень навыка; уровни навыка 0 - не знаком, 1 - базовые знания, 2 - применяю на практике, "
        "3 - уверенно владею; сложность материала 1-3.",
        "",
        "Правила, которые проверяют автотесты (`backend/tests/test_seed.py`):",
        "- у каждого направления есть позиции «Джун» и «Мидл» и требования для каждого навыка направления;",
        "- требуемый уровень мидла не ниже уровня джуна;",
        "- обязательным может быть только навык с требуемым уровнем > 0; у каждой позиции есть обязательные навыки;",
        "- навыки с требуемым уровнем 0 не входят в расчёт готовности (F3), но видны в чек-листе и могут попасть в план мидла;",
        "- граф зависимостей без циклов; у каждого навыка есть хотя бы один опубликованный материал.",
        "",
        "Вес и трудоёмкость - атрибуты навыка (`04-domain-model.md`), поэтому они одинаковы во всех направлениях, где навык встречается.",
        "",
        "## 1. Направления",
        "| Код | Направление | Порог входа | Востребованность | Навыков | Области интересов |",
        "|---|---|---|---|---|---|",
    ]
    for code, (t, entry, demand, _, _) in DIRECTIONS.items():
        areas = [a for a, (_, dirs) in INTEREST_AREAS.items() if code in dirs]
        lines.append("| `%s` | %s | %d - %s | %d - %s | %d | %s |" % (
            code, t, entry, LEVEL_TITLES[entry], demand, LEVEL_TITLES[demand], len(ALL_REQUIREMENTS[code]), "; ".join(areas)))

    lines += ["", "## 2. Области интересов", "| Область | Пояснение | Направления |", "|---|---|---|"]
    for t, (desc, dirs) in INTEREST_AREAS.items():
        lines.append("| %s | %s | %s |" % (t, desc, ", ".join(dir_title[d] for d in dirs)))

    lines += ["", "## 3. Навыки", "| Код | Навык | Раздел | Вес | Часов на уровень | Направления | Описание |", "|---|---|---|---|---|---|---|"]
    for section in SECTIONS:
        for code, (t, sec, weight, hours) in ALL_SKILLS.items():
            if sec != section:
                continue
            dirs = [dir_title[d] for d, reqs in ALL_REQUIREMENTS.items() if code in reqs]
            lines.append("| `%s` | %s | %s | %d | %d | %s | %s |" % (
                code, t, sec, weight, hours, ", ".join(dirs), ALL_DESCRIPTIONS[code]))

    lines += ["", "## 4. Требуемые уровни и обязательность",
              "Для каждой позиции: требуемый уровень (0-3) и обязательность для ПЛ3 А3 (`mandatory`); шаг плана по необязательному "
              "навыку помечается `optional`."]
    for d, reqs in ALL_REQUIREMENTS.items():
        lines += ["", "### %s" % dir_title[d],
                  "| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |", "|---|---|---|---|---|"]
        for s, (jl, jm, ml, mm) in reqs.items():
            lines.append("| %s | %d | %s | %d | %s |" % (ALL_SKILLS[s][0], jl, mark(jm), ml, mark(mm)))

    lines += ["", "## 5. Зависимости навыков",
              "Общие для всех направлений (решение 08.12): связь записывается, только если она верна везде. При построении плана "
              "(F4) учитываются зависимости между навыками одного направления.",
              "", "| Навык | Изучается после |", "|---|---|"]
    for s, p in ALL_PREREQUISITES:
        lines.append("| %s | %s |" % (ALL_SKILLS[s][0], ALL_SKILLS[p][0]))

    lines += ["", "## 6. Материалы",
              "Все материалы опубликованы. Доступность ссылок проверена 08.12.2026 и 15.12.2026 (HTTP 200). Язык и длительность - в задаче 7.1.",
              "", "| Материал | Тип | Сложность | Навыки | Ссылка |", "|---|---|---|---|---|"]
    for t, kind, diff, url, skills in ALL_MATERIALS:
        lines.append("| %s | %s | %d | %s | %s |" % (t, TYPE_TITLES[kind], diff, ", ".join(ALL_SKILLS[s][0] for s in skills), url))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    assert set(DESCRIPTIONS) == set(SKILLS), "описание нужно каждому навыку"
    check_extra()
    for path, text in ((SQL_PATH, build_sql()), (SQL_004_PATH, build_sql_004()), (SQL_006_PATH, build_sql_006()),
                       (MD_PATH, build_md())):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("OK:", SQL_PATH.name, MD_PATH.name)
