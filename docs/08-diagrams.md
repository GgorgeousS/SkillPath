# 08. Диаграммы и связи БД (ПР3-ПР8)

Схемы записаны текстом (Mermaid): их можно читать и править как код, GitHub показывает их рисунком. Картинки из отчётов в исходном виде - в `diagrams/`.

**Как пользоваться.** Перед задачей открыть схему нужного прецедента, объекта или таблиц. Если меняется логика, связь или состояние - обновить схему в той же задаче. Ветка на схеме = обязательная ветка в коде и тест-кейс.

| № | Схема | Источник | Картинка из отчёта | Отличия от отчёта |
|---|---|---|---|---|
| 1 | Варианты использования | ПР3, рис. 5 | `pr3-use-cases.png` | нет |
| 2 | Деятельность ПЛ1 | ПР4, рис. 1 | `pr4-activity-pl1.png` | нет |
| 3 | Деятельность ПЛ3 | ПР4, рис. 2 | `pr4-activity-pl3.png` | последний шаг |
| 4 | Деятельность ПЛ5 | ПР4, рис. 3 | `pr4-activity-pl5.png` | позиция, А2, А4 |
| 5 | Классы-сущности | ПР5, рис. 1 | `pr5-classes-entities.png` | новые поля |
| 6 | Классы управления | ПР5, рис. 2 | `pr5-classes-control.png` | ReminderService |
| 7 | Последовательность ПЛ5 | ПР6, рис. 1 и 2 | `pr6-sequence-pl5.png`, `pr6-cooperation-pl5.png` | нет |
| 8 | Состояния Account | ПР7, рис. 1 | `pr7-state-account.png` | нет |
| 9 | Состояния SkillAssessment | ПР7, рис. 2 | `pr7-state-assessment.png` | нет |
| 10 | Состояния CareerPlan | ПР7, рис. 3 | `pr7-state-plan.png` | нет |
| 11 | Компоненты | ПР8, рис. 1 | `pr8-components.png` | добавлены карта и план |
| 12 | Развёртывание | ПР8, рис. 2 | `pr8-deployment.png` | нет |
| 13 | Связи БД, которые уже есть | миграции 001-006 | - | - |
| 14 | Связи БД, которых не хватает | ПР2, ПР3, ПР7 | - | предложение |
| 15 | Панели КМ и администратора | ПР2, ПР3 | - | предложение |

## 1. Варианты использования (ПР3)

```mermaid
flowchart LR
  guest(["Гость"])
  user(["Пользователь"])
  mail(["Почтовый сервис"])
  sys(["Система"])
  km(["Контент-менеджер"])
  adm(["Администратор"])

  subgraph S["Веб-сервис SkillPath"]
    GS1("ГС1. Регистрация")
    GS2("ГС2. Вход")
    GS3("ГС3. Каталог направлений")
    GS4("ГС4. Восстановление пароля")
    PL10("ПЛ10. Выбор целевого направления")
    PL1("ПЛ1. Выбор интересующих областей")
    PL11("ПЛ11. Выбор из каталога")
    PL2("ПЛ2. Сравнение направлений")
    PL3("ПЛ3. Оценка навыков")
    PL4("ПЛ4. Карта навыков и готовности")
    PL12("ПЛ12. Расчёт готовности")
    PL6("ПЛ6. Отметка прогресса")
    PL5("ПЛ5. Построение карьерного плана")
    PL7("ПЛ7. База знаний")
    PL8("ПЛ8. Личный профиль")
    PL9("ПЛ9. Обращение в поддержку")
    KM1("КМ1. Справочник направлений и навыков")
    KM2("КМ2. Ведение базы знаний")
    AD1("АД1. Пользователи и роли")
    AD2("АД2. Обработка обращений")
  end

  user -->|"наследует"| guest
  guest --- GS1 & GS2 & GS3
  user --- PL10 & PL3 & PL4 & PL6 & PL7 & PL8 & PL9
  GS1 --- mail
  GS4 --- mail
  PL5 --- sys
  PL12 --- sys
  km --- KM1 & KM2
  adm --- AD1 & AD2
  GS4 -.->|"extend"| GS2
  PL2 -.->|"extend"| PL10
  PL7 -.->|"extend"| PL5
  PL1 -->|"наследует"| PL10
  PL11 -->|"наследует"| PL10
  PL3 -.->|"include"| PL4
  PL3 -.->|"include"| PL12
  PL6 -.->|"include"| PL12
```

## 2. Деятельность ПЛ1 «Выбор интересующих областей» (ПР4)

```mermaid
flowchart TD
  s((начало)) --> a["П: открыть «Выбор направления»"]
  a --> b["С: показать карточки областей IT"]
  b --> c["П: отметить области"]
  c --> d["П: нажать «Подобрать направления»"]
  d --> q1{"отмечено не менее 3?"}
  q1 -->|"нет, А1"| e1["С: «Выберите не менее трёх областей»"] --> c
  q1 -->|"да"| f["С: подсчитать совпадения с направлениями"]
  f --> q2{"есть совпадения?"}
  q2 -->|"нет, А2"| e2["С: направлений нет, предложить выбор"]
  e2 --> q3{"что дальше?"}
  q3 -->|"изменить выбор"| c
  q3 -->|"открыть каталог"| cat["Каталог (ГС3, ПЛ11)"]
  cat -->|"выбрать цель"| direct["С: сохранить направление"] --> skills["Оценка навыков (ПЛ3)"]
  q2 -->|"да"| g["С: показать 2-3 направления"]
  g --> q4{"подходит?"}
  q4 -->|"сравнить, А3"| cmp["П: сравнить 2–3 направления (ПЛ2)"]
  cmp -->|"вернуться"| q4
  cmp -->|"выбрать цель"| direct
  q4 -->|"не подходит, А4"| ch["П: «Изменить выбор»"] --> c
  q4 -->|"подходит"| h["П: выбрать целевое направление"]
  h --> i["С: сохранить области и направление"]
  i --> q5{"сохранено?"}
  q5 -->|"ошибка, А5"| e3["С: сообщить, отметки не сбрасывать"] --> r["П: «Повторить»"] --> i
  q5 -->|"да"| o[/"Профиль: обновлён"/] --> z2((конец))
```

П - Пользователь, С - Система.

Промежуточный набор интересов сохраняется в `user_state`. Пока сервер не подтвердил запись, копия для текущего аккаунта хранится в `sessionStorage` и восстанавливается при перезагрузке вкладки.

`#/catalog` показывает опубликованные направления из `GET /api/directory`. В `#/compare` можно отметить до трёх направлений, карточки появляются при выборе двух. Экран подбора передаёт рекомендованные коды через параметр `direction`. Его можно указать несколько раз, поэтому выбор сохраняется при перезагрузке ссылки. Обе страницы сохраняют цель через `PUT /api/me/direction` и открывают оценку навыков. Для гостя сохранение происходит после входа или регистрации.

## 3. Деятельность ПЛ3 «Оценка навыков» (ПР4)

```mermaid
flowchart TD
  s((начало)) --> a["П: открыть «Оценка навыков»"]
  a --> q1{"направление выбрано?"}
  q1 -->|"нет, А1"| e1["С: сначала выбрать направление"] --> e2["П: выбрать (ПЛ1 или ГС3)"] --> a
  q1 -->|"да"| b["С: показать чек-лист по разделам"]
  b --> c["П: указать уровни 0-3"]
  c --> d["С: автосохранение ответов"]
  d --> q2{"оценка прервана?"}
  q2 -->|"да, А2"| p["П: открыть раздел позже, ответы на месте"] --> c
  q2 -->|"нет"| f["П: «Завершить оценку»"]
  f --> q3{"обязательные заполнены?"}
  q3 -->|"нет, А3"| e3["С: подсветить пустые и показать их число"] --> c
  q3 -->|"да"| g["С: рассчитать готовность (ПЛ12, F3)"]
  g --> q4{"рассчитано?"}
  q4 -->|"ошибка, А4"| e4["С: временная ошибка, ответы сохранены"] --> r["П: «Повторить расчёт»"] --> g
  q4 -->|"да"| h["С: сохранить результат, дату и версию справочника"]
  h --> k["С: открыть карту навыков (ПЛ4)"] --> z((конец))
```

После успешной оценки открывается карта навыков. При первом прохождении индикатор показывает этапы «Направление → Оценка → Карта → Темп → План». С карты пользователь выбирает темп и создаёт план, после сохранения остаётся на экране плана. Индикатор скрывается после первой отметки выполненного шага. Перезагрузка сохраняет отметку и состояние индикатора.

## 4. Деятельность ПЛ5 «Построение карьерного плана» (ПР4)

```mermaid
flowchart TD
  s((начало)) --> a["П: начать построение плана"]
  a --> b["С: запросить темп (позиция - Джун)"]
  b --> c["П: указать темп"]
  c --> q1{"темп 2-40 ч в неделю?"}
  q1 -->|"нет, А1"| e1["С: подсветить поле, показать диапазон"] --> c
  q1 -->|"да"| d["С: определить пробелы"]
  d --> q2{"пробелы есть?"}
  q2 -->|"нет, А2"| e2["С: готовность к позиции и «Что дальше: Мидл»"] --> z1((конец))
  q2 -->|"да"| f["С: упорядочить навыки (F4)"]
  f --> g["С: сформировать шаги"]
  g --> q3{"материалы есть?"}
  q3 -->|"нет, А3"| e3["С: шаг без материалов, уведомить КМ"] --> h
  q3 -->|"да"| h["С: распределить шаги по календарю"]
  h --> i["С: показать дату цели, число шагов и часов"]
  i --> j["П: «Построить план»"]
  j --> q4{"активный план уже есть?"}
  q4 -->|"да, А5"| q5{"заменить?"}
  q5 -->|"отменить"| z2((конец))
  q5 -->|"заменить"| ar["С: старый план в архив"] --> fork
  q4 -->|"нет"| fork[["параллельно"]]
  fork --> k["С: сделать план активным"]
  fork --> l["С: настроить напоминания"]
  k --> o[/"Карьерный план: активен"/] --> join[["слияние"]]
  l --> join
  join --> z3((конец))
  o -.->|"позже, А4: «Изменить план»"| m["С: пересчитать сроки и дату цели"]
  o -.->|"материалы шага"| kb["База знаний (ПЛ7)"]
```

**Отличия от ПР4:** в отчёте Пользователь выбирает и позицию; при отсутствии пробелов может перейти к следующей позиции; план показывается целиком, а темп, порядок и материалы доступны до сохранения.

## 5. Классы-сущности (ПР5)

Типы - из отчёта. Поля, добавленные при реализации, в тексте схемы отмечены `*`, на рисунке - курсивом (решения - в `04-domain-model.md`).

```mermaid
classDiagram
  class Account {
    <<abstract>>
    -id: int
    -email: String
    -name: String
    -emailVerifiedAt: DateTime *
    -passwordHash: String
    -createdAt: DateTime
    -pdConsentAt: DateTime *
    +login(email, pwd) bool
    +logout() void
    +changePassword(currentPwd, newPwd) void
    +confirm() void
  }
  class User {
    -studyPace: int
    -remindersOn: bool
    +selectAreas(areas) void
    +setTargetDirection(d) void
    +setTarget(p, pace) void
    +updateProfile(name) void
    +deleteAccount() void
  }
  class ContentManager {
    +editDirection(d) void
    +publishDirectory() void
    +addMaterial(m) void
  }
  class Administrator {
    +blockAccount(a) void
    +unblockAccount(a) void
  }
  class Status {
    -id: int
    -code: String
    -title: String
    -entityType: String
    +getTitle() String
  }
  class Direction {
    -id: int
    -title: String
    -description: String
    -typicalTasks: String
    -version: int
    -entryThreshold: int *
    -demand: int *
    +getSkills() List~Skill~
    +publish() void
  }
  class InterestArea {
    -id: int
    -title: String
    -description: String
    +getDirections() List~Direction~
  }
  class Skill {
    -id: int
    -title: String
    -section: String
    -weight: double
    -hoursPerLevel: int *
    -description: String *
    +getPrerequisites() List~Skill~
    +getMaterials() List~Material~
  }
  class Position {
    -id: int
    -title: String
    +requirements() List~SkillRequirement~
  }
  class SkillRequirement {
    -requiredLevel: int
    -mandatory: bool *
    +isMet(level) bool
  }
  class Material {
    -id: int
    -title: String
    -type: MaterialType
    -url: String
    -difficulty: int
    +archive() void
  }
  class SkillAssessment {
    -id: int
    -date: DateTime
    -directoryVersion: int
    -readiness: int
    +saveAnswer(s, level) void
    +complete() void
    +getGaps(p) List~Skill~
  }
  class AssessmentAnswer {
    -level: int
    +setLevel(level) void
  }
  class CareerPlan {
    -id: int
    -pace: int
    -createdAt: DateTime
    -targetDate: Date
    -completedAt: DateTime *
    +activate() void
    +archive() void
    +recalculate(pace, order) void
    +getProgress() int
  }
  class PlanStep {
    -order: int
    -expectedResult: String
    -laborHours: int
    -dueDate: Date
    -targetLevel: int
    -optional: bool
    -done: bool
    -doneAt: DateTime *
    +markDone(done) void
  }

  Account <|-- User
  Account <|-- ContentManager
  Account <|-- Administrator
  User "n" --> "1" Direction : целевое
  User "n" --> "n" InterestArea : отмечает
  Direction "n" -- "n" InterestArea : связана
  Direction "n" o-- "n" Skill : содержит
  Direction "1" -- "n" Position : позиции *
  Skill "n" --> "n" Skill : зависит от
  Skill "1" -- "n" SkillRequirement : требует
  SkillRequirement "n" -- "1" Position : для позиции
  Skill "n" -- "n" Material : по навыку
  User "1" -- "n" SkillAssessment : проходит
  SkillAssessment "1" *-- "n" AssessmentAnswer : содержит
  AssessmentAnswer "n" --> "1" Skill : оценивает
  User "1" -- "n" CareerPlan : имеет
  CareerPlan "1" *-- "n" PlanStep : содержит
  CareerPlan "n" --> "1" SkillAssessment : основан на
  CareerPlan "n" --> "1" Position : целевая позиция
  PlanStep "n" --> "1" Skill : развивает
  PlanStep "n" --> "n" Material : рекомендует
  Account "n" --> "1" Status : имеет статус
  Direction "n" --> "1" Status : имеет статус
  Material "n" --> "1" Status : имеет статус
  SkillAssessment "n" --> "1" Status : имеет статус
  CareerPlan "n" --> "1" Status : имеет статус
```

## 6. Классы управления (ПР5)

```mermaid
classDiagram
  class DirectionMatcher {
    -minAreas: int = 3
    -maxResults: int = 3
    +match(areas) List~Direction~
    -countMatches(d) int
  }
  class ReadinessCalculator {
    +calculate(a, p) int
    -round(value) int
  }
  class PlanBuilder {
    -minPace: int = 2
    -maxPace: int = 40
    +build(a, p, pace) CareerPlan
    -findGaps(a) List~Skill~
    -orderSkills(gaps) List~Skill~
    -distributeSteps(plan) void
  }
  class Notifier {
    <<interface>>
    +send(to, subject, text)
  }
  class EmailNotifier {
    -smtpHost: String
    +send(to, subject, text)
  }
  class ReminderService {
    +sendWeeklyReminders(notifier)
  }
  DirectionMatcher ..> InterestArea : use
  DirectionMatcher ..> Direction : use
  ReadinessCalculator ..> SkillAssessment : use
  ReadinessCalculator ..> SkillRequirement : use
  PlanBuilder ..> SkillAssessment : use
  PlanBuilder ..> SkillRequirement : use
  PlanBuilder ..> Material : use
  PlanBuilder ..> CareerPlan : create
  CareerPlan ..> Notifier : use
  ReminderService ..> Notifier : use
  EmailNotifier ..|> Notifier
```

**Отличие от ПР5:** ReminderService добавлен при реализации (задача 4.4). Полные сигнатуры с дополнительными параметрами - в `04-domain-model.md`.

## 7. Последовательность ПЛ5 (ПР6)

```mermaid
sequenceDiagram
  actor P as Пользователь
  participant U as User
  participant B as PlanBuilder
  participant A as SkillAssessment
  participant O as Position
  participant K as Skill
  participant C as CareerPlan
  participant T as PlanStep
  participant E as EmailNotifier
  P->>U: 1. setTarget(позиция, темп)
  U->>B: 2. build(оценка, позиция, темп)
  B->>B: 3. findGaps(оценка)
  B->>A: 4. getGaps(позиция)
  A->>O: 5. requirements()
  O-->>A: 6. список требований
  A-->>B: 7. список пробелов
  B->>B: 8. orderSkills(пробелы)
  B-->>C: 9. create
  B->>K: 10. getMaterials()
  K-->>B: 11. список материалов
  B-->>T: 12. create
  B->>B: 13. distributeSteps(план)
  B-->>U: 14. карьерный план
  U-->>P: 15. карьерный план
  P->>C: 16. activate()
  C-)E: 17. send(кому, тема, текст)
```

Сообщение 17 асинхронное: ошибка почты не мешает сохранить план.

## 8. Состояния Account (ПР7)

```mermaid
stateDiagram-v2
  state "Не подтверждена" as N
  state "Активна" as A
  state "Заблокирована" as B
  state "Удалена" as D
  [*] --> N : Регистрация / create()
  N --> A : Ссылка из письма / confirm()
  A --> A : Неверный пароль [попыток меньше 5]
  N --> N : Вход разрешён до подтверждения email
  N --> B : blockAccount()
  A --> B : blockAccount()
  B --> A : unblockAccount()
  B --> N : unblockAccount() / email ещё не подтверждён
  A --> D : deleteAccount()
  N --> D : deleteAccount()
  D --> [*] : данные удалены
  N : entry / отправить письмо подтверждения
  B : entry / завершить сеанс
  D : do / немедленное удаление данных аккаунта
```

Миграция 011 считает прежние аккаунты подтверждёнными (`email_verified_at`), сохраняя блокировку администратора. У новых аккаунтов статус `unconfirmed`, вход разрешён. Временная блокировка хранится отдельно в `locked_until`: после 5 ошибок вход закрыт на 15 минут даже с верным паролем, для подтверждённых и неподтверждённых аккаунтов. Подтверждение и восстановление пароля её не снимают.

## 9. Состояния SkillAssessment (ПР7)

```mermaid
stateDiagram-v2
  state "Заполняется" as F
  state "Приостановлена" as P
  state "Проверка" as C
  state "Расчёт" as R
  state "Ошибка расчёта" as E
  state "Завершена" as Z
  [*] --> F : Открыть раздел [направление выбрано]
  F --> P : Закрытие страницы
  P --> F : Открытие раздела
  F --> C : complete()
  C --> F : [есть незаполненные] / подсветить навыки
  C --> R : [всё заполнено]
  R --> E : Ошибка сервера
  E --> R : Повторить расчёт
  R --> Z
  Z --> [*] : Удаление учётной записи
  F : entry / показать чек-лист
  F : event SAVE_ANSWER / saveAnswer
  C : do / проверить обязательные навыки
  R : do / calculate()
  Z : entry / сохранить результат с датой
```

## 10. Состояния CareerPlan (ПР7)

```mermaid
stateDiagram-v2
  state "Сформирован" as S
  state "Активен" as A {
    state "По графику" as G
    state "Отстаёт от плана" as L
    [*] --> G
    G --> G : markDone() / пересчитать прогресс
    G --> L : [отставание больше 2 недель]
    L --> G : recalculate(pace)
    L : entry / предложить изменить темп
  }
  state "Выполнен" as V
  state "В архиве" as R
  [*] --> S : build() / create
  S --> S : Изменение темпа / recalculate(pace)
  S --> [*] : Отменить
  S --> A : Сохранить / activate()
  A --> V : [все шаги выполнены]
  A --> R : Активирован новый план / archive()
  V --> [*] : Удаление учётной записи
  R --> [*] : Удаление учётной записи
  S : entry / показать план
  V : entry / зафиксировать дату
```

При входе в «Активен» настраиваются напоминания.

## 11. Компоненты (ПР8)

Основные зависимости. Полный список интерфейсов - в `07-components.md`.

```mermaid
flowchart LR
  subgraph C["Клиент (браузер, Vue 3)"]
    Router --> Views
    Views --> UIAssets & DirectoryLoader & Store & AuthService & ApiClient
    DirectoryLoader --> UIAssets & ApiClient
    Store --> DirectoryLoader
    AuthService --> Store & ApiClient
  end
  subgraph S["Сервер (FastAPI)"]
    App
    AuthRouter
    MeRouter
    FeedbackRouter
    DirectionsRouter --> DirectionMatcher
    AssessmentsRouter --> AssessmentService --> ReadinessCalculator
    DirectoryRouter --> DirectoryService
    SkillMapRouter --> SkillMapService --> ReadinessCalculator
    PlansRouter --> PlanService --> PlanBuilder
    PlanService --> SkillMapService
    HealthRouter
    PlansRouter --> EmailNotifier
    ReminderService --> EmailNotifier
    App --> Migrator & Config & Security
    Deps --> Security
    Security --> Config
    Deps & EmailNotifier & ReminderService --> ConnectionPool
  end
  ApiClient -->|"REST/JSON"| AuthRouter & MeRouter & FeedbackRouter & DirectionsRouter & AssessmentsRouter & DirectoryRouter & SkillMapRouter & PlansRouter
  AuthRouter & MeRouter & FeedbackRouter & DirectionsRouter & AssessmentsRouter & DirectoryRouter & SkillMapRouter & PlansRouter & HealthRouter --> Deps
  ConnectionPool -->|"SQL/TLS"| DB[("PostgreSQL")]
```

**Отличие от ПР8:** в отчёте PlanBuilder показан «в разработке»; сейчас он готов, добавлены PlanService, PlansRouter, SkillMapService, SkillMapRouter.

## 12. Развёртывание (ПР8)

```mermaid
flowchart LR
  subgraph D["Устройство пользователя"]
    BR["Браузер: клиентское приложение"]
    LS["localStorage: токен, копия справочника"]
  end
  subgraph V["Vercel"]
    FE["index.html, js, components, css, assets"]
  end
  subgraph R["Render (free)"]
    API["Python 3.12, uvicorn main:app"]
  end
  subgraph N["Neon"]
    PG[("PostgreSQL SkillPath")]
  end
  subgraph G["GitHub"]
    RP["main, dev, feature/*"]
    CI["Actions: pytest, PostgreSQL 16"]
  end
  BR -->|"HTTPS, файлы сайта"| FE
  BR -->|"HTTPS, REST/JSON"| API
  API -->|"TCP/TLS, PostgreSQL"| PG
  RP -->|"деплой"| FE
  RP -->|"деплой"| API
```

## 13. Связи БД, которые уже есть (миграции 001-006)

`PK` - первичный ключ, `FK` - внешний. Все связи из диаграммы классов ПР5 в базе есть.

### Справочник

```mermaid
erDiagram
  statuses ||--o{ directions : "status_id"
  statuses ||--o{ materials : "status_id"
  directions ||--o{ positions : "direction_id"
  directions ||--o{ direction_skill : "direction_id"
  skills ||--o{ direction_skill : "skill_id"
  directions ||--o{ direction_interest_area : "direction_id"
  interest_areas ||--o{ direction_interest_area : "interest_area_id"
  skills ||--o{ skill_prerequisite : "skill_id"
  skills ||--o{ skill_prerequisite : "prerequisite_id"
  positions ||--o{ skill_requirements : "position_id"
  skills ||--o{ skill_requirements : "skill_id"
  skills ||--o{ skill_material : "skill_id"
  materials ||--o{ skill_material : "material_id"
  statuses {
    smallint id PK
    text entity_type
    text code
    text title
  }
  directions {
    bigint id PK
    text code
    text title
    int version
    smallint status_id FK
  }
  positions {
    bigint id PK
    bigint direction_id FK
    text code
  }
  skills {
    bigint id PK
    text code
    text section
    numeric weight
    int hours_per_level
  }
  skill_requirements {
    bigint id PK
    bigint position_id FK
    bigint skill_id FK
    smallint required_level
    boolean mandatory
  }
  materials {
    bigint id PK
    text type
    text url
    smallint difficulty
    smallint status_id FK
  }
```

### Пользователь, оценка, план

```mermaid
erDiagram
  statuses ||--o{ accounts : "status_id"
  directions |o--o{ accounts : "target_direction_id"
  positions |o--o{ accounts : "target_position_id"
  accounts ||--o{ sessions : "account_id"
  accounts ||--o| user_state : "account_id"
  accounts |o--o{ feedback : "account_id"
  accounts |o--o{ email_outbox : "account_id"
  accounts ||--o{ user_interest_area : "account_id"
  interest_areas ||--o{ user_interest_area : "interest_area_id"
  accounts ||--o{ skill_assessments : "account_id"
  directions ||--o{ skill_assessments : "direction_id"
  positions |o--o{ skill_assessments : "position_id"
  statuses ||--o{ skill_assessments : "status_id"
  skill_assessments ||--o{ assessment_answers : "assessment_id"
  skills ||--o{ assessment_answers : "skill_id"
  accounts ||--o{ career_plans : "account_id"
  skill_assessments ||--o{ career_plans : "assessment_id"
  positions ||--o{ career_plans : "position_id"
  statuses ||--o{ career_plans : "status_id"
  career_plans ||--o{ plan_steps : "plan_id"
  skills ||--o{ plan_steps : "skill_id"
  plan_steps ||--o{ plan_step_material : "plan_step_id"
  materials ||--o{ plan_step_material : "material_id"
  accounts {
    bigint id PK
    text email
    text name
    timestamptz email_verified_at
    text role
    smallint status_id FK
    smallint study_pace
    boolean reminders_on
    bigint target_direction_id FK
    bigint target_position_id FK
  }
  skill_assessments {
    bigint id PK
    bigint account_id FK
    bigint direction_id FK
    bigint position_id FK
    int directory_version
    smallint readiness
    smallint status_id FK
  }
  career_plans {
    bigint id PK
    bigint account_id FK
    bigint assessment_id FK
    bigint position_id FK
    smallint pace
    smallint daily_curriculum_version
    date target_date
    smallint status_id FK
  }
  plan_steps {
    bigint id PK
    bigint plan_id FK
    bigint skill_id FK
    int step_order
    date due_date
    boolean done
  }
```

### Что важно при изменениях
- Удаление аккаунта каскадом удаляет сессии, области, оценки с ответами, планы с шагами, связанные обращения и письма из журнала (миграция 017). Гостевые обращения и записи, утратившие связь с аккаунтом до миграции, требуют отдельного порядка хранения.
- Навык, который есть в ответах или шагах плана, база удалить не даст. Направление и позицию, на которые ссылаются оценки и планы, - тоже. В панели КМ нужно архивирование, а не удаление.
- Удаление материала каскадом убирает его из уже построенных планов. Поэтому материал тоже архивируется.
- `user_state` - временная таблица, удаляется в задаче 4.5.

## 14. Связи БД для профиля, поддержки и аудита

Связи для прецедентов из ПР2, ПР3 и ПР7.

```mermaid
erDiagram
  accounts ||--o{ favorite_materials : "account_id"
  materials ||--o{ favorite_materials : "material_id"
  accounts ||--o{ account_tokens : "account_id"
  accounts |o--o{ feedback : "account_id, автор"
  accounts |o--o{ feedback : "answered_by, администратор"
  statuses ||--o{ feedback : "status_id"
  feedback |o--o| faq_entries : "ticket_id"
  accounts |o--o{ audit_log : "actor_id"
  favorite_materials {
    bigint account_id PK, FK
    bigint material_id PK, FK
  }
  account_tokens {
    text token_hash PK
    bigint account_id FK
    text kind
    timestamptz expires_at
    timestamptz used_at
  }
  feedback {
    bigint id PK
    bigint account_id FK
    text subject
    text message
    smallint status_id FK
    text answer
    bigint answered_by FK
    timestamptz answered_at
    timestamptz answer_read_at
  }
  faq_entries {
    bigint id PK
    bigint ticket_id FK, UK
    text question
    text answer
  }
  audit_log {
    bigint id PK
    bigint actor_id FK
    text action
    text entity_type
    bigint entity_id
    timestamptz created_at
  }
```

| Что | Зачем | Прецедент | Задача |
|---|---|---|---|
| `favorite_materials` (миграция 012) | избранное по паре аккаунт–материал | ПЛ7 | 7.1 |
| `account_tokens` (миграция 011, готово) | хеши одноразовых ссылок подтверждения email и восстановления пароля, назначение и срок | ГС1, ГС4 | 6.3 |
| поля `failed_attempts`, `locked_until` в `accounts` (миграция 007, готово) | блокировка на 15 минут после 5 попыток | ГС2 | 6.2 |
| таблица `login_failures` (хеш адреса, счётчик, срок; миграция 007, готово) | та же блокировка для адресов без учётной записи, чтобы ответ не выдавал, есть ли адрес | ГС2, решение Кати 16.12 | 6.2 |
| `tickets` хранится в `feedback` (миграция 009) | номер, тема, статус, ответ | ПЛ9, АД2 | 8.3 |
| значение `ticket` в CHECK у `statuses.entity_type` и 3 статуса | «Новое», «В работе», «Закрыто» | АД2 | 8.3 |
| `audit_log` (миграция 008) | кто, что и когда изменил (детали в `details`). Запись в транзакции действия | F6 | 8.4 |
| поля `language` и `duration_minutes` в `materials` (миграция 012) | необязательные язык и длительность материала. КМ проверяет ссылку открытием в панели | КМ2 | 7.1, 8.1 |
| `feedback.answer_read_at` (миграция 015) | уведомление и отметка прочтения ответа владельцем обращения | ПЛ9 | 8.3 |
| `faq_entries` (миграция 016) | администратор формулирует публичный вопрос и ответ в карточке закрытого обращения | АД2 | 8.3 |
| Каскад по `feedback.account_id` и `email_outbox.account_id` (миграция 017) | связанные обращения и письма удаляются вместе с аккаунтом | ПЛ8, X4 | 7.2, 8.3 |

**Решение 8.1, миграция 010.** Черновики хранятся в directory_drafts отдельно от публичных таблиц, со счётчиком правок и отпечатком опубликованных данных. Публикация одной транзакцией применяет правки, повышает версии связанных направлений, сохраняет снимки в direction_versions и пишет аудит. Проверка зависимостей отклоняет циклы. Первая миграция сохраняет текущее содержимое справочника. Более ранние состояния без сохранённых снимков восстановить невозможно.

### Ежедневные задания (4.7, миграции 013–014)

```mermaid
erDiagram
  plan_steps ||--o{ daily_tasks : step_id
  daily_tasks {
    bigint id PK
    bigint step_id FK
    text title
    int minutes
    date scheduled_on
    boolean done
    timestamptz done_at
  }
```

Часы навыка разбиваются на изучение материалов (40 %), практику (40 %) и проверку результата (20 %). Занятия используют существующие навыки, материалы и ожидаемый результат шага. Длительность каждого занятия ограничена оставшимся бюджетом дня. Недельный темп распределяется по семи календарным дням, остатки минут переносятся между днями. Например, 10 ч/нед дают 85 или 86 минут в день. Недели отсчитываются от первого дня занятий.

Для JavaScript вместо общих фаз используется программа `curriculum.py`: 21 тематический раздел, 84 занятия и 336 отдельных пунктов для уровней 1–3. В занятии три короткие темы и связанная с ними практика. Выбираются пункты выше уровня оценки и не выше целевого уровня. От нулевого уровня до джуна — 224 пункта; при темпе 10 ч/нед и трудоёмкости JavaScript 80 ч они занимают 56 дней, по четыре пункта в день. Темы: переменные, функции, массивы, объекты и поля, классы, DOM, асинхронность и модули. Трудоёмкость распределяется между пунктами и затем по дневному бюджету; при другом темпе количество пунктов в дне может меняться. API добавляет `topic_url` и `topic_section`. Остальные навыки пока используют общие фазы.

Миграция 014 добавляет `career_plans.daily_curriculum_version` (по умолчанию 0). При открытии старого плана незавершённые общие задания и задания прежней программы JavaScript заменяются короткими пунктами под блокировкой плана. Выполненные записи сохраняются; их минуты засчитываются последовательно с начала программы. Оставшиеся задания перепланируются с учётом выполненных минут, общая трудоёмкость не меняется. Версия становится 1; повторное чтение не пересоздаёт задания, даже если название нового пункта совпадает со старым. Названия пунктов сохраняются в `daily_tasks.title`.

В ответ плана добавлены `daily_tasks`, `daily_progress` и `daily_target_date`. На экранах показывается дата последнего занятия. Прежние сроки шагов сохраняются для совместимости расчёта F4. Каждый флажок сохраняется через `PUT /api/plans/active/tasks/{task_id}`, возвращающий обновлённый план. Операция проверяет принадлежность задания активному плану пользователя и блокирует строку плана. Повторная отметка безопасна.

Все выполненные занятия навыка отмечают его освоенным, после всех навыков план завершается. До завершения плана отдельную отметку можно снять. Прогресс занятий и оставшееся время учитывают частично выполненные навыки, готовность по навыку растёт после завершения всех его занятий. Старый API отметки целого шага синхронно обновляет его занятия.

Изменение темпа и порядка сохраняет выполненные занятия, а незавершённые перераспределяет от текущего дня. Уже выполненная работа на этот день учитывается в дневном бюджете. `dry_run` откатывает изменения, включая задания. Старые планы получают занятия при первом чтении под блокировкой плана, выполненные навыки переносятся с отметками.

Экран показывает недели с темами, дни с номерами и задания с отдельными галочками. Текущая неделя раскрыта. Неделя с сегодняшним или завтрашним днём также раскрыта. «Сегодня» выделено линией, «Завтра» приглушено. Даты и время указаны у дня, ссылки собраны в блоке «Материалы дня». На главной видны сегодня, завтра и незавершённые задания за прошедшие дни. Последняя отметка требует подтверждения. При сбое обновления видна последняя загруженная версия плана и кнопка повтора.

### База знаний и избранное (7.1, миграция 012)

```mermaid
erDiagram
  accounts ||--o{ favorite_materials : account_id
  materials ||--o{ favorite_materials : material_id
  favorite_materials {
    bigint account_id PK, FK
    bigint material_id PK, FK
  }
```

`#/knowledge` ищет материалы по названию, навыку и направлению и сочетает фильтры направления, навыка, типа и сложности. Данные берутся из опубликованного `GET /api/directory`. Из шага плана передаются коды `direction` и `skill`. Параметр `q` поддерживает общий поиск из меню.

Вошедший пользователь получает список избранного через `GET /api/me/favorites` и сохраняет или убирает материал через `PUT` / `DELETE /api/me/favorites/{material_id}`. Повтор операции безопасен. Архив убирает материал из каталога, отметка остаётся на случай повторной публикации. При удалении аккаунта или материала связь удаляется каскадом.

КМ задаёт язык и длительность в минутах через обычный черновик. Поля появляются в публичной карточке после публикации, а новые версии справочника включают их в снимок. У существующих материалов поля пустые.

### Подтверждение email, пароли и профиль (6.3 + 7.2, миграция 011)

```mermaid
erDiagram
  accounts ||--o{ account_tokens : account_id
  accounts ||--o{ sessions : account_id
  account_tokens {
    text token_hash PK
    bigint account_id FK
    text purpose
    timestamptz created_at
    timestamptz expires_at
  }
```

Случайный токен содержит 32 байта энтропии, в `account_tokens` хранится SHA-256-хеш. Подтверждение действует 24 часа, восстановление - 1 час. Для аккаунта и назначения существует не больше одного токена; повторная выдача отменяет прежний. Проверка, погашение и изменение аккаунта атомарны под блокировкой строки `accounts`, поэтому параллельное применение ссылки проходит только один раз. Заблокированный или удалённый аккаунт ссылкой не активируется.

После фиксации токена регистрация и запрос восстановления запускают `EmailNotifier.send()` в фоновой задаче FastAPI. Восстановление отвечает одинаково для доступного и неизвестного адреса. Выдача ограничена по IP и адресу. Повтор подтверждения может сразу сообщить о сбое провайдера. В режиме `resend` ссылка начинается с `PUBLIC_SITE_URL`, а миграция 018 добавляет статус попытки и идентификатор провайдера в журнал. Текст новых писем с токенами в журнал не записывается. В режиме `outbox` относительные ссылки доступны для `DEMO_EMAILS`. Токен удаляется из адресной строки после открытия страницы.

Восстановление отзывает все сессии и требует нового входа. Смена пароля в профиле проверяет текущий пароль, сохраняет текущую сессию, отзывает остальные и отменяет ссылку восстановления. Подтверждение email сессии сохраняет. Подтверждение не требуется для входа; настройки напоминаний используют существующее поле `accounts.reminders_on` и выборку `ReminderService`.

Имя хранится только в `accounts`; миграция переносит непустое сохранённое имя из старого профиля. `profile` с копиями имени/email, фамилией, телефоном и типом пользователя удаляется из `user_state` и отбрасывается при последующей записи. Направление, позиция, темп, оценки, шаги и история остаются на прежних местах. Таблица `user_state` и `/api/me/state` сохраняются до 4.5.

| Действие | API / страница |
|---|---|
| Повтор подтверждения | `POST /api/auth/resend-confirmation` из профиля |
| Подтверждение | `POST /api/auth/confirm-email`, `#/confirm-email` |
| Запрос восстановления | `POST /api/auth/forgot-password`, `#/forgot-password` |
| Новый пароль по ссылке | `POST /api/auth/reset-password`, `#/reset-password` |
| Имя и напоминания | `PUT /api/me/profile`, `GET /api/me`, `#/profile` |
| Смена пароля | `POST /api/me/password`, `#/profile` |


### Хранение черновиков и версий (миграция 010)

```mermaid
erDiagram
  accounts |o--o{ directory_drafts : author_id
  accounts |o--o{ direction_versions : published_by
  directions ||--o{ direction_versions : direction_id
  directory_drafts {
    bigint id PK
    text entity_type
    text entity_key
    jsonb data
    text base_revision
    integer revision
    bigint author_id FK
    timestamptz updated_at
  }
  direction_versions {
    bigint id PK
    bigint direction_id FK
    integer version
    jsonb content
    bigint published_by FK
    timestamptz published_at
  }
```

Уникальность черновика задают entity_type и entity_key, версии - direction_id и version. Новая запись до публикации имеет временный ключ. Снимки доступны для чтения. Черновик, основанный на предыдущем опубликованном состоянии, требует пересоздания после чужой публикации. API истории возвращает состав версии и её автора.
## 15. Панели контент-менеджера и администратора

Прецеденты - из ПР2 и ПР3. Адреса экранов и API - предложение. Панель администратора доступна по `#/admin`. В ней пользователи, журнал писем и аудит. Текст письма виден только для адресов из `DEMO_EMAILS` (список через запятую). Обращения доступны в панели администратора и в личном кабинете. Панель КМ доступна по #/manage. Пользователь и администратор получают 403 на её API.

```mermaid
flowchart TD
  L["Вход"] --> R{"роль, проверка на сервере"}
  R -->|"user"| U["Экраны пользователя"]
  R -->|"content_manager"| K["Панель КМ"]
  R -->|"admin"| A["Панель администратора"]
  K --> K1["Направления и позиции (КМ1)"]
  K --> K2["Навыки: вес, уровни, зависимости (КМ1)"]
  K --> K3["Области интересов (КМ1)"]
  K --> K4["Материалы (КМ2)"]
  K1 & K2 & K3 --> PB["Черновик, затем публикация"]
  A --> A1["Пользователи: поиск, блокировка, роли (АД1)"]
  A --> A2["Обращения: фильтр, ответ, статус (АД2)"]
  A2 --> FAQ["Публикация общего вопроса и ответа в FAQ"]
  A2 --> UNREAD["Новый ответ в кабинете (ПЛ9)"]
  A --> A3["Журнал писем, отправка напоминаний (F5)"]
  A --> A4["Журнал аудита (F6)"]
  PB --> LOG[("audit_log")]
  K4 --> LOG
  A1 --> LOG
  FAQ --> LOG
  A4 --> LOG
```

| Экран | Таблицы | API (предложение) | Задача |
|---|---|---|---|
| КМ: направления, позиции, навыки, области | `directions`, `positions`, `skills`, `skill_requirements`, `skill_prerequisite`, `interest_areas` и таблицы связей | `/api/manage/directory/...`, `POST .../publish` | 8.1 |
| КМ: материалы | `materials`, `skill_material` | `/api/manage/materials` | 8.1 |
| Админ: пользователи | `accounts`, `statuses`, `sessions` | `/api/admin/users`, `.../block`, `.../unblock`, `.../role` | 8.2 |
| Админ: письма | `email_outbox` | `/api/admin/emails`, `POST /api/admin/reminders/send` | 8.2 |
| Админ: обращения | `feedback`, `statuses`, `faq_entries` | `GET /api/admin/tickets`, `PATCH /api/admin/tickets/{id}`, `PUT /api/admin/tickets/{id}/faq` | 8.3 |
| Мои обращения | `feedback`, `statuses` | `POST /api/feedback`, `GET /api/me/tickets`, `PUT /api/me/tickets/{id}/read` | 8.3 |
| Публичный FAQ | `faq_entries` | `GET /api/faq` | 8.3 |
| Админ: аудит | `audit_log` | `GET /api/admin/audit` | 8.4 |

Обязательно:
- Права проверяет сервер, а не только меню: чужая роль получает 403, гость - 401. Это задача 6.4, она идёт до панелей.
- Блокировка завершает сеансы пользователя (ПР7).
- Администратор не видит пароли и их хеши (ПР2).
- Цикл в зависимостях навыков создать нельзя (задача 8.1).
