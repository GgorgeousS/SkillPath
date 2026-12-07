# Данные справочника (задача 1.2)

> **Экспертная оценка автора, демонстрационные данные MVP.** Значения назначены автором для показа работы системы и не основаны на исследовании рынка труда. В рабочем режиме их ведёт Контент-менеджер (КМ1, КМ2).

Источник - `backend/tools/build_directory_seed.py`, из него собраны этот документ и миграция `backend/migrations/003_seed_directory.sql`. Правки до применения к рабочей базе - в генераторе с пересборкой обоих файлов, после - новой миграцией.

Шкалы: порог входа и востребованность 1 - низкий, 2 - средний, 3 - высокий; вес навыка 1-3 (значимость для готовности, F3); трудоёмкость - часов на один уровень навыка; уровни навыка 0 - не знаком, 1 - базовые знания, 2 - применяю на практике, 3 - уверенно владею; сложность материала 1-3.

Правила, которые проверяют автотесты (`backend/tests/test_seed.py`):
- у каждого направления есть позиции «Джун» и «Мидл» и требования для каждого навыка направления;
- требуемый уровень мидла не ниже уровня джуна;
- обязательным может быть только навык с требуемым уровнем > 0; у каждой позиции есть обязательные навыки;
- навыки с требуемым уровнем 0 не входят в расчёт готовности (F3), но видны в чек-листе и могут попасть в план мидла;
- граф зависимостей без циклов; у каждого навыка есть хотя бы один опубликованный материал.

Вес и трудоёмкость - атрибуты навыка (`04-domain-model.md`), поэтому они одинаковы во всех направлениях, где навык встречается.

## 1. Направления
| Код | Направление | Порог входа | Востребованность | Навыков | Области интересов |
|---|---|---|---|---|---|
| `frontend` | Frontend-разработчик | 1 - низкий | 3 - высокий | 8 | Интерфейсы сайтов и приложений; Дизайн и визуальная эстетика |
| `backend` | Backend-разработчик | 2 - средний | 3 - высокий | 8 | Серверная логика и API; Данные и аналитика; Инфраструктура и автоматизация; Математика и логика |
| `qa` | Тестировщик (QA Manual) | 1 - низкий | 2 - средний | 8 | Качество и проверка продуктов; Исследования и работа с людьми |
| `uiux` | Веб-дизайнер (UI/UX) | 1 - низкий | 2 - средний | 7 | Интерфейсы сайтов и приложений; Дизайн и визуальная эстетика; Исследования и работа с людьми |
| `data-analyst` | Аналитик данных (Data Analyst) | 2 - средний | 3 - высокий | 8 | Данные и аналитика; Исследования и работа с людьми; Математика и логика |
| `devops` | DevOps-инженер | 3 - высокий | 3 - высокий | 8 | Качество и проверка продуктов; Инфраструктура и автоматизация; Информационная безопасность |
| `mobile` | Mobile-разработчик | 2 - средний | 2 - средний | 7 | Интерфейсы сайтов и приложений; Серверная логика и API; Мобильные приложения |
| `cybersecurity` | Специалист по кибербезопасности | 3 - высокий | 3 - высокий | 8 | Информационная безопасность; Математика и логика |

## 2. Области интересов
| Область | Пояснение | Направления |
|---|---|---|
| Интерфейсы сайтов и приложений | Как выглядят и работают экраны, с которыми работает пользователь | Frontend-разработчик, Веб-дизайнер (UI/UX), Mobile-разработчик |
| Серверная логика и API | Что происходит «под капотом»: обработка запросов, интеграции | Backend-разработчик, Mobile-разработчик |
| Данные и аналитика | Сбор, обработка и анализ данных, метрики | Аналитик данных (Data Analyst), Backend-разработчик |
| Дизайн и визуальная эстетика | Цвет, композиция, типографика, удобство | Веб-дизайнер (UI/UX), Frontend-разработчик |
| Качество и проверка продуктов | Поиск ошибок, проверка требований, надёжность | Тестировщик (QA Manual), DevOps-инженер |
| Инфраструктура и автоматизация | Серверы, сборка, доставка и автоматизация рутины | DevOps-инженер, Backend-разработчик |
| Мобильные приложения | Приложения для смартфонов и планшетов | Mobile-разработчик |
| Информационная безопасность | Защита систем и данных, поиск уязвимостей | Специалист по кибербезопасности, DevOps-инженер |
| Исследования и работа с людьми | Интервью, наблюдение, понимание потребностей пользователей | Веб-дизайнер (UI/UX), Тестировщик (QA Manual), Аналитик данных (Data Analyst) |
| Математика и логика | Формулы, алгоритмы, логические задачи | Аналитик данных (Data Analyst), Backend-разработчик, Специалист по кибербезопасности |

## 3. Навыки
| Код | Навык | Раздел | Вес | Часов на уровень | Направления |
|---|---|---|---|---|---|
| `html` | HTML | Основы | 2 | 15 | Frontend-разработчик, Веб-дизайнер (UI/UX) |
| `css` | CSS | Основы | 2 | 20 | Frontend-разработчик |
| `api` | HTTP и REST API | Основы | 3 | 20 | Frontend-разработчик, Backend-разработчик, Тестировщик (QA Manual), Mobile-разработчик |
| `linux` | Linux | Основы | 2 | 20 | Backend-разработчик, DevOps-инженер, Специалист по кибербезопасности |
| `testing` | Основы тестирования | Основы | 3 | 20 | Тестировщик (QA Manual) |
| `ui` | UI-композиция | Основы | 3 | 30 | Веб-дизайнер (UI/UX) |
| `statistics` | Статистика | Основы | 3 | 35 | Аналитик данных (Data Analyst) |
| `networking` | Сети | Основы | 3 | 25 | DevOps-инженер, Специалист по кибербезопасности |
| `mobileui` | Интерфейсы мобильных приложений | Основы | 2 | 25 | Mobile-разработчик |
| `owasp` | OWASP и веб-уязвимости | Основы | 3 | 30 | Специалист по кибербезопасности |
| `crypto` | Основы криптографии | Основы | 2 | 25 | Специалист по кибербезопасности |
| `javascript` | JavaScript | Языки и технологии | 3 | 40 | Frontend-разработчик |
| `typescript` | TypeScript | Языки и технологии | 2 | 25 | Frontend-разработчик |
| `spa` | Vue / React | Языки и технологии | 3 | 40 | Frontend-разработчик |
| `python` | Python | Языки и технологии | 3 | 40 | Backend-разработчик, Аналитик данных (Data Analyst), Специалист по кибербезопасности |
| `node` | Node.js | Языки и технологии | 2 | 30 | Backend-разработчик |
| `sql` | SQL | Языки и технологии | 3 | 25 | Backend-разработчик, Тестировщик (QA Manual), Аналитик данных (Data Analyst) |
| `pandas` | Python: pandas | Языки и технологии | 2 | 30 | Аналитик данных (Data Analyst) |
| `kotlin` | Kotlin | Языки и технологии | 3 | 45 | Mobile-разработчик |
| `swift` | Swift | Языки и технологии | 2 | 45 | Mobile-разработчик |
| `flutter` | Flutter | Языки и технологии | 2 | 40 | Mobile-разработчик |
| `git` | Git | Инструменты | 2 | 10 | Frontend-разработчик, Backend-разработчик, Тестировщик (QA Manual), DevOps-инженер, Mobile-разработчик |
| `docker` | Docker | Инструменты | 2 | 20 | Backend-разработчик, DevOps-инженер |
| `devtools` | DevTools браузера | Инструменты | 1 | 10 | Тестировщик (QA Manual) |
| `figma` | Figma | Инструменты | 3 | 20 | Веб-дизайнер (UI/UX) |
| `excel` | Excel / Google Sheets | Инструменты | 2 | 15 | Аналитик данных (Data Analyst) |
| `bi` | BI-системы | Инструменты | 1 | 20 | Аналитик данных (Data Analyst) |
| `cloud` | Облачные платформы | Инструменты | 2 | 30 | DevOps-инженер |
| `kubernetes` | Kubernetes | Инструменты | 2 | 40 | DevOps-инженер |
| `sectools` | Инструменты безопасности | Инструменты | 2 | 30 | Специалист по кибербезопасности |
| `a11y` | Доступность интерфейсов | Практики | 1 | 15 | Frontend-разработчик |
| `autotests` | Автотесты | Практики | 2 | 30 | Backend-разработчик, Тестировщик (QA Manual) |
| `testcases` | Тест-кейсы | Практики | 3 | 15 | Тестировщик (QA Manual) |
| `bugreports` | Баг-репорты | Практики | 2 | 10 | Тестировщик (QA Manual) |
| `uxresearch` | UX-исследования | Практики | 3 | 25 | Веб-дизайнер (UI/UX) |
| `wireframes` | Вайрфреймы | Практики | 2 | 15 | Веб-дизайнер (UI/UX) |
| `prototyping` | Прототипирование | Практики | 2 | 20 | Веб-дизайнер (UI/UX) |
| `designsystems` | Дизайн-системы | Практики | 1 | 20 | Веб-дизайнер (UI/UX) |
| `dataviz` | Визуализация данных | Практики | 2 | 20 | Аналитик данных (Data Analyst) |
| `abtesting` | A/B-тесты и метрики | Практики | 2 | 25 | Аналитик данных (Data Analyst) |
| `cicd` | CI/CD | Практики | 3 | 25 | DevOps-инженер |
| `monitoring` | Мониторинг и логи | Практики | 2 | 20 | DevOps-инженер, Специалист по кибербезопасности |
| `mobiledata` | Хранение данных на устройстве | Практики | 1 | 15 | Mobile-разработчик |
| `threats` | Модели угроз | Практики | 2 | 20 | Специалист по кибербезопасности |

## 4. Требуемые уровни и обязательность
Для каждой позиции: требуемый уровень (0-3) и обязательность для ПЛ3 А3 (`mandatory`); шаг плана по необязательному навыку помечается `optional`.

### Frontend-разработчик
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| HTML | 2 | да | 3 | да |
| CSS | 2 | да | 3 | да |
| JavaScript | 2 | да | 3 | да |
| Git | 1 | да | 2 | да |
| HTTP и REST API | 1 | - | 2 | да |
| Vue / React | 1 | - | 2 | да |
| TypeScript | 0 | - | 2 | - |
| Доступность интерфейсов | 0 | - | 1 | - |

### Backend-разработчик
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| Python | 2 | да | 3 | да |
| SQL | 2 | да | 3 | да |
| HTTP и REST API | 2 | да | 3 | да |
| Git | 1 | да | 2 | да |
| Linux | 1 | - | 2 | да |
| Автотесты | 1 | - | 2 | да |
| Docker | 0 | - | 2 | - |
| Node.js | 0 | - | 1 | - |

### Тестировщик (QA Manual)
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| Основы тестирования | 2 | да | 3 | да |
| Тест-кейсы | 2 | да | 3 | да |
| Баг-репорты | 2 | да | 3 | да |
| HTTP и REST API | 1 | - | 2 | да |
| SQL | 1 | - | 2 | да |
| DevTools браузера | 1 | - | 2 | - |
| Git | 0 | - | 1 | - |
| Автотесты | 0 | - | 2 | - |

### Веб-дизайнер (UI/UX)
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| Figma | 2 | да | 3 | да |
| Вайрфреймы | 2 | да | 3 | да |
| Прототипирование | 2 | да | 3 | да |
| UI-композиция | 2 | да | 3 | да |
| UX-исследования | 1 | да | 2 | да |
| Дизайн-системы | 0 | - | 2 | - |
| HTML | 0 | - | 1 | - |

### Аналитик данных (Data Analyst)
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| SQL | 2 | да | 3 | да |
| Excel / Google Sheets | 2 | да | 3 | да |
| Статистика | 1 | да | 2 | да |
| Визуализация данных | 1 | да | 2 | да |
| Python | 1 | - | 2 | да |
| BI-системы | 1 | - | 2 | - |
| Python: pandas | 0 | - | 2 | - |
| A/B-тесты и метрики | 0 | - | 2 | - |

### DevOps-инженер
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| Linux | 2 | да | 3 | да |
| Docker | 2 | да | 3 | да |
| Git | 2 | да | 2 | да |
| Сети | 1 | да | 2 | да |
| CI/CD | 1 | да | 2 | да |
| Облачные платформы | 1 | - | 2 | да |
| Мониторинг и логи | 1 | - | 2 | - |
| Kubernetes | 0 | - | 2 | - |

### Mobile-разработчик
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| Kotlin | 2 | да | 3 | да |
| HTTP и REST API | 1 | да | 2 | да |
| Git | 1 | да | 2 | да |
| Интерфейсы мобильных приложений | 1 | - | 2 | да |
| Хранение данных на устройстве | 1 | - | 2 | - |
| Swift | 0 | - | 1 | - |
| Flutter | 0 | - | 1 | - |

### Специалист по кибербезопасности
| Навык | Джун: уровень | Джун: обязательный | Мидл: уровень | Мидл: обязательный |
|---|---|---|---|---|
| Сети | 2 | да | 3 | да |
| Linux | 2 | да | 3 | да |
| OWASP и веб-уязвимости | 1 | да | 2 | да |
| Модели угроз | 1 | - | 2 | да |
| Инструменты безопасности | 1 | - | 2 | да |
| Основы криптографии | 1 | - | 2 | - |
| Python | 0 | - | 2 | - |
| Мониторинг и логи | 0 | - | 2 | - |

## 5. Зависимости навыков
Общие для всех направлений (решение 08.12): связь записывается, только если она верна везде. При построении плана (F4) учитываются зависимости между навыками одного направления.

| Навык | Изучается после |
|---|---|
| CSS | HTML |
| JavaScript | HTML |
| TypeScript | JavaScript |
| Vue / React | JavaScript |
| Vue / React | CSS |
| Доступность интерфейсов | HTML |
| Node.js | JavaScript |
| Python: pandas | Python |
| Автотесты | Основы тестирования |
| Тест-кейсы | Основы тестирования |
| Баг-репорты | Основы тестирования |
| Вайрфреймы | UX-исследования |
| Прототипирование | Вайрфреймы |
| Прототипирование | Figma |
| Дизайн-системы | UI-композиция |
| Дизайн-системы | Figma |
| Визуализация данных | Статистика |
| BI-системы | SQL |
| BI-системы | Визуализация данных |
| A/B-тесты и метрики | Статистика |
| Docker | Linux |
| CI/CD | Git |
| CI/CD | Docker |
| Kubernetes | Docker |
| Облачные платформы | Сети |
| Облачные платформы | Linux |
| Мониторинг и логи | Linux |
| Инструменты безопасности | Сети |
| Инструменты безопасности | Linux |
| OWASP и веб-уязвимости | Сети |
| Модели угроз | Сети |

## 6. Материалы
Все материалы опубликованы. Доступность ссылок проверена 08.12.2026 (HTTP 200). Язык и длительность - в задаче 7.1.

| Материал | Тип | Сложность | Навыки | Ссылка |
|---|---|---|---|---|
| MDN: HTML | документация | 1 | HTML, Доступность интерфейсов | https://developer.mozilla.org/ru/docs/Web/HTML |
| MDN: CSS | документация | 1 | CSS | https://developer.mozilla.org/ru/docs/Web/CSS |
| web.dev: Learn CSS | курс | 2 | CSS | https://web.dev/learn/css |
| Современный учебник JavaScript | курс | 1 | JavaScript | https://learn.javascript.ru/ |
| MDN: JavaScript | документация | 2 | JavaScript | https://developer.mozilla.org/ru/docs/Web/JavaScript |
| TypeScript Handbook | документация | 2 | TypeScript | https://www.typescriptlang.org/docs/handbook/intro.html |
| Vue.js: введение | документация | 2 | Vue / React | https://vuejs.org/guide/introduction.html |
| React: Learn | курс | 2 | Vue / React | https://react.dev/learn |
| Книга Pro Git | документация | 1 | Git | https://git-scm.com/book/ru/v2 |
| Learn Git Branching | курс | 1 | Git | https://learngitbranching.js.org/?locale=ru_RU |
| Git and GitHub for Beginners (freeCodeCamp) | видео | 1 | Git | https://www.youtube.com/watch?v=RGOj5yH7evk |
| MDN: обзор протокола HTTP | статья | 1 | HTTP и REST API, OWASP и веб-уязвимости | https://developer.mozilla.org/ru/docs/Web/HTTP/Overview |
| Документация Postman | документация | 1 | HTTP и REST API | https://learning.postman.com/docs/introduction/overview/ |
| web.dev: Learn Accessibility | курс | 2 | Доступность интерфейсов | https://web.dev/learn/accessibility |
| W3C: введение в доступность | статья | 1 | Доступность интерфейсов | https://www.w3.org/WAI/fundamentals/accessibility-intro/ |
| Официальный туториал Python | документация | 1 | Python | https://docs.python.org/3/tutorial/ |
| Learn Python - Full Course (freeCodeCamp) | видео | 1 | Python | https://www.youtube.com/watch?v=rfscVS0vtbw |
| Node.js: введение | документация | 2 | Node.js | https://nodejs.org/en/learn/getting-started/introduction-to-nodejs |
| SQL Tutorial | курс | 1 | SQL | https://www.sqltutorial.org/ |
| PostgreSQL: учебник | документация | 2 | SQL | https://www.postgresql.org/docs/current/tutorial.html |
| SQL Tutorial - Full Database Course (freeCodeCamp) | видео | 1 | SQL | https://www.youtube.com/watch?v=HXV3zeQKqGY |
| Ubuntu: командная строка для начинающих | курс | 1 | Linux | https://ubuntu.com/tutorials/command-line-for-beginners |
| Docker: Get started | документация | 1 | Docker | https://docs.docker.com/get-started/ |
| Docker Tutorial for Beginners (TechWorld with Nana) | видео | 1 | Docker | https://www.youtube.com/watch?v=3c-iBn73dDE |
| pytest: начало работы | документация | 2 | Автотесты | https://docs.pytest.org/en/stable/getting-started.html |
| Playwright: введение | документация | 2 | Автотесты | https://playwright.dev/docs/intro |
| roadmap.sh: QA | статья | 1 | Основы тестирования | https://roadmap.sh/qa |
| Тест-кейс (Wikipedia) | статья | 1 | Тест-кейсы | https://en.wikipedia.org/wiki/Test_case |
| Bugzilla: как писать баг-репорты | статья | 1 | Баг-репорты | https://bugzilla.mozilla.org/page.cgi?id=bug-writing.html |
| Chrome DevTools | документация | 1 | DevTools браузера | https://developer.chrome.com/docs/devtools |
| Справка Figma | документация | 1 | Figma | https://help.figma.com/hc/en-us |
| Figma: прототипирование | документация | 1 | Прототипирование | https://help.figma.com/hc/en-us/articles/360040314193-Guide-to-prototyping-in-Figma |
| NN/g: методы UX-исследований | статья | 2 | UX-исследования | https://www.nngroup.com/articles/which-ux-research-methods/ |
| Вайрфрейм (Wikipedia) | статья | 1 | Вайрфреймы | https://en.wikipedia.org/wiki/Website_wireframe |
| NN/g: 10 эвристик юзабилити | статья | 1 | UI-композиция | https://www.nngroup.com/articles/ten-usability-heuristics/ |
| Material Design 3 | документация | 2 | UI-композиция, Дизайн-системы, Интерфейсы мобильных приложений | https://m3.material.io/ |
| Design Systems Handbook | статья | 2 | Дизайн-системы | https://www.designsystems.com/ |
| Справка Microsoft Excel | документация | 1 | Excel / Google Sheets | https://support.microsoft.com/ru-ru/excel |
| Khan Academy: статистика и вероятность | курс | 1 | Статистика, A/B-тесты и метрики | https://www.khanacademy.org/math/statistics-probability |
| Каталог визуализаций данных | статья | 1 | Визуализация данных | https://datavizcatalogue.com/ |
| pandas: Getting started | документация | 2 | Python: pandas | https://pandas.pydata.org/docs/getting_started/index.html |
| Power BI: обзор | документация | 1 | BI-системы | https://learn.microsoft.com/ru-ru/power-bi/fundamentals/power-bi-overview |
| A/B-тестирование (Wikipedia) | статья | 2 | A/B-тесты и метрики | https://en.wikipedia.org/wiki/A/B_testing |
| MDN: как работает интернет | статья | 1 | Сети | https://developer.mozilla.org/ru/docs/Learn_web_development/Howto/Web_mechanics/How_does_the_Internet_work |
| Стек протоколов TCP/IP (Wikipedia) | статья | 2 | Сети | https://en.wikipedia.org/wiki/Internet_protocol_suite |
| GitHub Actions | документация | 2 | CI/CD | https://docs.github.com/en/actions |
| AWS: что такое облачные вычисления | статья | 1 | Облачные платформы | https://aws.amazon.com/what-is-cloud-computing/ |
| Kubernetes Basics | курс | 2 | Kubernetes | https://kubernetes.io/docs/tutorials/kubernetes-basics/ |
| Prometheus: обзор | документация | 2 | Мониторинг и логи | https://prometheus.io/docs/introduction/overview/ |
| Kotlin: начало работы | документация | 1 | Kotlin | https://kotlinlang.org/docs/getting-started.html |
| Android Developers: курсы | курс | 1 | Kotlin, Интерфейсы мобильных приложений | https://developer.android.com/courses |
| The Swift Programming Language | документация | 1 | Swift | https://docs.swift.org/swift-book/ |
| Flutter: Get started | документация | 1 | Flutter | https://docs.flutter.dev/get-started |
| Apple Human Interface Guidelines | документация | 2 | Интерфейсы мобильных приложений | https://developer.apple.com/design/human-interface-guidelines |
| Android: хранение данных | документация | 2 | Хранение данных на устройстве | https://developer.android.com/training/data-storage |
| OWASP Top 10 | документация | 2 | OWASP и веб-уязвимости | https://owasp.org/www-project-top-ten/ |
| OWASP: моделирование угроз | статья | 2 | Модели угроз | https://owasp.org/www-community/Threat_Modeling |
| Wireshark: документация | документация | 2 | Инструменты безопасности | https://www.wireshark.org/docs/ |
| MDN: криптография (глоссарий) | статья | 1 | Основы криптографии | https://developer.mozilla.org/en-US/docs/Glossary/Cryptography |
| Криптография (Wikipedia) | статья | 2 | Основы криптографии | https://en.wikipedia.org/wiki/Cryptography |
