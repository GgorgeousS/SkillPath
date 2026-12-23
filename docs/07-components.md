# 07. Компоненты и развёртывание (ПР8)

Физическое представление системы: из каких модулей кода состоит SkillPath, через какие интерфейсы они связаны и на каких узлах работают. Компонент - модуль исходного кода (JS-файл клиента или Python-модуль сервера). Имена компонентов - по ролям модулей; классы управления из `04-domain-model.md` стали серверными компонентами-сервисами с теми же именами.

Вид компонента: **независимый** - предоставляет интерфейс и не требует чужих; **зависимый** - только использует интерфейсы других; **оба** - предоставляет одни и использует другие.

## Компоненты клиента (браузер)
| Компонент | Файл | Назначение | Вид |
|---|---|---|---|
| Router | `js/app.js` | Приложение Vue и маршруты; при запуске загружает справочник и проверяет вход | зависимый |
| Views | `components/*.js` | Экраны: области интересов, результат подбора, сравнение, чек-лист, карта, план с отметками шагов, база знаний, профиль, поддержка | зависимый |
| AuthService | `js/auth.js` | Регистрация, вход, выход, удаление аккаунта, синхронизация состояния с сервером | оба |
| Store | `js/store.js` | Состояние пользователя на клиенте | оба |
| DirectoryLoader | `js/directions.js` | Справочник из `GET /api/directory`, копия в `localStorage` | оба |
| UIAssets | `js/ui-assets.js` | Обложки и иконки | независимый |
| TimeFormat | `js/time.js` | Даты и время для пользователя в поясе сервиса (Asia/Krasnoyarsk) | независимый |
| ApiClient | `js/api.js` | Запросы к REST API, хранение токена сессии | оба |

## Компоненты сервера (FastAPI)
| Компонент | Файл | Назначение | Вид |
|---|---|---|---|
| App | `backend/main.py`, `app/factory.py` | `create_app()`: пул соединений, миграции при запуске, CORS, ограничитель частоты, подключение роутеров | зависимый |
| AuthRouter | `app/routers/auth.py` | Регистрация, вход, выход | оба |
| MeRouter | `app/routers/me.py` | Данные пользователя, целевое направление и области, состояние, удаление аккаунта | оба |
| FeedbackRouter | `app/routers/feedback.py` | Приём обращений, вход необязателен | оба |
| DirectionsRouter | `app/routers/directions.py` | Подбор направлений (ПЛ1) | оба |
| AssessmentsRouter | `app/routers/assessments.py` | Текущая оценка, ответы, завершение, история (ПЛ3) | оба |
| DirectoryRouter | `app/routers/directory.py` | Выдача справочника | оба |
| HealthRouter | `app/routers/health.py` | Проверка доступности API и базы | оба |
| SkillMapRouter | `app/routers/skill_map.py` | Карта навыков и готовности (ПЛ4) | оба |
| PlansRouter | `app/routers/plans.py` | Показ, сохранение и активный карьерный план (ПЛ5) | оба |
| Deps | `app/deps.py` | Общие зависимости маршрутов: пул БД, текущий пользователь | оба |
| Security | `app/security.py` | Хеш пароля (Argon2id, старые PBKDF2 проверяются), правило пароля, хеш токена, ограничитель частоты | оба |
| Config | `app/config.py` | Настройки из переменных окружения; часовой пояс сервиса `TIME_ZONE` и «сегодня» по нему | независимый |
| Migrator | `app/migrate.py` | SQL-миграции, таблица `schema_migrations` | независимый |
| ManageRouter | app/routers/manage.py | Каталог КМ, черновики, публикация, история версий. Доступ только content_manager | оба |
| DirectoryManage | app/services/directory_manage.py, directory_models.py | Проверка данных и циклов, конфликты правок, публикация, снимки и аудит | оба |
| DirectoryService | `app/services/directory.py` | Чтение опубликованного справочника | независимый |
| DirectionMatcher | `app/services/direction_matcher.py` | Подбор 2-3 направлений по числу совпадений (ПЛ1) | независимый |
| AssessmentService | `app/services/assessments.py` | Создание оценки, ответы, проверка обязательных, завершение (ПЛ3) | оба |
| ReadinessCalculator | `app/services/readiness.py` | Готовность по F3 в точных дробях (ПЛ12) | независимый |
| SkillMapService | `app/services/skill_map.py` | Карта навыков: текущие уровни, статусы, процент, динамика, приоритетные пробелы (ПЛ4) | оба |
| ReminderService | `app/services/reminders.py` | Еженедельные напоминания: кому и что отправить (F5) | оба |
| EmailNotifier | `app/services/notifier.py` | Журнал `email_outbox` и состояние отправки | оба |
| ResendSender | `app/services/resend.py` | Подтверждение email и сброс пароля через HTTPS API | сервер |
| ConnectionPool | библиотека `psycopg_pool` | Пул соединений с PostgreSQL | оба |
| PlanBuilder | `app/services/plan_builder.py` | Построение карьерного плана по F4 без БД: пробелы, порядок, шаги, сроки (ПЛ5) | независимый |
| PlanService | `app/services/plans.py` | Данные для PlanBuilder из БД, сохранение плана (А5), письма А3 и об активации, активный план (ПЛ5) | оба |
| DB | PostgreSQL (Neon), база SkillPath | Учётные записи, сессии, справочник, оценки, планы, обращения, журнал писем | независимый |

Итого 33 компонента (в ПР8 - 27: SkillMapRouter и SkillMapService добавлены в задаче 3.3, PlansRouter, PlanBuilder, PlanService и TimeFormat - в задаче 4.1).

Часовой пояс сервиса - Asia/Krasnoyarsk (UTC+7, решение 14.12): по нему считаются «сегодня» для плана и напоминаний (`config.today()`) и выводятся даты на клиенте (`js/time.js`). В БД время хранится в UTC. Пояс на сервере меняется переменной `TIME_ZONE`, на клиенте - константой в `js/time.js`.

## Интерфейсы
| Интерфейс | Предоставляет | Использует | Операции |
|---|---|---|---|
| SkillPathAPI | ApiClient | AuthService, DirectoryLoader, Views | register, login, logout, me, getState, putState, deleteAccount, sendFeedback, getDirectory, matchDirections, setDirection, getCurrentAssessment, saveAnswer, completeAssessment, getAssessments, getSkillMap, previewPlan, savePlan, getActivePlan |
| SkillPathAuth | AuthService | Router, Views | init, register, login, logout, deleteAccount, saveDirection, setPendingDirection, consumePendingDirection, auth (текущий пользователь) |
| SkillPathStore | Store | AuthService, Views | state, reset, replaceState, logEvent, currentDirection, skillMap, loadSkillMap, skillStatus, activePlan, loadActivePlan, setActivePlan |
| SkillPathDirections | DirectoryLoader | Router, Store, Views | load, ALL, AREAS, info, title, skillLabel, skillsOf, materialsOf |
| SkillPathUI | UIAssets | DirectoryLoader, Views | coverOf, iconOf |
| SkillPathTime | TimeFormat | Views | TIME_ZONE, formatDate, formatDateTime, today |
| IAuthApi | AuthRouter | ApiClient | `POST /api/auth/register`, `/login`, `/logout` |
| IProfileApi | MeRouter | ApiClient | `GET /api/me`, `DELETE /api/me`, `PUT /api/me/direction`, `GET` и `PUT /api/me/state` |
| IFeedbackApi | FeedbackRouter | ApiClient | `POST /api/feedback` |
| IDirectionsApi | DirectionsRouter | ApiClient | `POST /api/directions/match` |
| IAssessmentsApi | AssessmentsRouter | ApiClient | `GET /api/assessments/current`, `PUT /api/assessments/current/answers/{skill}`, `POST /api/assessments/current/complete`, `GET /api/assessments`, `GET /api/assessments/{id}` |
| IDirectoryApi | DirectoryRouter | ApiClient | `GET /api/directory` |
| IHealthApi | HealthRouter | платформа Render | `GET /health` |
| ISkillMapApi | SkillMapRouter | ApiClient | `GET /api/skill-map` |
| IPlansApi | PlansRouter | ApiClient | `POST /api/plans/preview`, `POST /api/plans`, `GET /api/plans/active` (активный или последний выполненный), `PUT /api/plans/active/steps/{skill}`, `PATCH /api/plans/active` |
| IDeps | Deps | все роутеры | get_pool, require_user, user_by_token, db_error |
| ISecurity | Security | App, AuthRouter, Deps, FeedbackRouter | hash_password, verify_password, password_problem, token_hash, bearer_token, RateLimiter |
| ISettings | Config | App, Security, Migrator, роутеры | database_url, allowed_origins, today, TIME_ZONE, MIGRATIONS_DIR, ARGON2_MEMORY_KIB, HASH_CONCURRENCY, SESSION_TTL_SECONDS, MAX_FAILED_ATTEMPTS, LOCK_MINUTES |
| IMigrations | Migrator | App | apply_migrations(conn) |
| IDirectoryService | DirectoryService | DirectoryRouter | load_directory(conn) |
| IManageApi | ManageRouter | ApiClient | GET /api/manage/catalogue, PUT /api/manage/drafts, POST /api/manage/drafts/{id}/publish, DELETE /api/manage/drafts/{id}, GET /api/manage/directions/{id}/versions |
| IDirectoryManage | DirectoryManage | ManageRouter | catalogue, save_draft, publish, impacted, validate_references |
| IDirectionMatcher | DirectionMatcher | DirectionsRouter | match(area_ids), count_matches(direction) |
| IAssessmentService | AssessmentService | AssessmentsRouter | get_current, save_answer, complete, list_completed, get_assessment |
| IReadiness | ReadinessCalculator | AssessmentService, SkillMapService | calculate(levels, requirements), round() |
| ISkillMapService | SkillMapService | SkillMapRouter, PlanService | build, current_levels, merge_levels, readiness_for, skill_status, priority_gaps |
| IPlanBuilder | PlanBuilder | PlanService | check_pace(pace), build(assessment, position, pace, today, order), find_gaps, order_skills, check_order(recommended, order), distribute_steps(plan, today), recalculate(steps, pace, today, order), due_dates, forecast_date, lag_days, is_lagging |
| IPlanService | PlanService | PlansRouter | preview, save, letters, send_letters, get_active, get_current, mark_step, recalculate, active_or_legacy |
| IReminderService | ReminderService | панель администратора (задача 8.2) | send_weekly_reminders(notifier) |
| «interface» Notifier | EmailNotifier | ReminderService, PlansRouter | send(to, subject, text, kind, dedup_key) |
| IPool | ConnectionPool | Deps, ReminderService, EmailNotifier (пул создаёт App) | connection() |
| SQL/TLS | DB | ConnectionPool | SQL-запросы по защищённому соединению |

Девять REST-интерфейсов роутеров (IAuthApi - IPlansApi) вместе образуют REST API. Клиент обращается к данным только через них (X3), поэтому клиент и сервер разрабатываются и развёртываются отдельно. Модули клиента подключаются тегами `script` и публикуют интерфейсы глобальными объектами `window.SkillPathAPI`, `window.SkillPathAuth` и т. д. На сервере интерфейс модуля - набор его функций.

Цепочка вызова: Views → ApiClient → роутер → сервис → ConnectionPool → DB. Роутер получает пул и пользователя через IDeps и передаёт соединение сервису: DirectionsRouter - DirectionMatcher, AssessmentsRouter - AssessmentService (при завершении оценки она вызывает ReadinessCalculator), DirectoryRouter - DirectoryService, SkillMapRouter - SkillMapService (она берёт текущие уровни и считает процент через ReadinessCalculator), PlansRouter - PlanService (она загружает оценку, позицию и справочник и вызывает PlanBuilder; письма отправляются после сохранения в фоне). Правило рассылки «кому и когда» - в ReminderService, канал доставки - за интерфейсом Notifier: канал (почта, Telegram) заменяется без изменения остального кода.

## Узлы развёртывания
| Узел | Размещено | Связи |
|---|---|---|
| Устройство пользователя (браузер) | Клиентские компоненты; `localStorage`: токен сессии, копия справочника | HTTPS с Vercel (файлы клиента), HTTPS REST/JSON с Render |
| Vercel | Артефакт фронтенда: `index.html`, `js`, `components`, `css`, `assets` | HTTPS с браузером; деплой из GitHub (ветка `main`) |
| Render (план free) | Python 3.12, `uvicorn main:app`: App, 8 роутеров, Deps, Security, Config, Migrator, ConnectionPool и сервисы | REST/JSON с браузером; PostgreSQL по TLS с Neon; деплой из GitHub (ветка `main`) |
| Neon | PostgreSQL, база SkillPath: таблицы миграций 001-004, `schema_migrations`, `email_outbox` | PostgreSQL по TLS с Render |
| GitHub | Репозиторий (`main`, `dev`, `feature/*`), GitHub Actions: pytest с PostgreSQL 16 | Деплой на Vercel и Render |

Миграции применяются при запуске сервера, поэтому схема базы соответствует коду. Новые компоненты (PlanBuilder и др.) размещаются на узле Render.

## Почта
Сервер отправляет письма подтверждения и восстановления через HTTPS API Resend. Клиент создаётся на время работы приложения. В режиме `outbox` ссылки остаются в локальном журнале для демо. В режиме `resend` журнал хранит статус приёма провайдером и его идентификатор письма. Текст письма с одноразовой ссылкой в БД не записывается.

## Связь с другими моделями
- Классы-сущности (`04-domain-model.md`, ПР5) хранятся в базе SkillPath; классы управления - серверные сервисы.
- Сообщения диаграмм последовательности (`05-interactions.md`, ПР6) проходят по цепочке Views - ApiClient - роутер - сервис - ConnectionPool - DB.
- Смена состояний учётной записи, оценки и плана (`06-states.md`, ПР7) выполняется в сервисах и роутерах и сохраняется в базе.
- При добавлении модуля, роутера или узла эта таблица обновляется в той же задаче.
