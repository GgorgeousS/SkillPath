# 04. Модель предметной области (ПР5)

Классы-сущности хранят данные (таблицы БД, миграция `backend/migrations/002_domain_model.sql`), классы управления содержат логику ключевых прецедентов (сервисы на backend). Имена в нотации UML (`findGaps`, `minPace`); в коде Python те же имена в snake_case (`find_gaps`, `MIN_PACE`), классы - как здесь (решение 14.12). Видимость: `-` закрытый, `+` открытый. У каждой сущности есть `id`. У Direction и Skill есть технический ключ `code` (например, `frontend`, `git`) для seed и адресов API. Подклассы Account хранятся в одной таблице `accounts` с полем `role`.

## Классы-сущности
| Класс | Атрибуты | Операции |
|---|---|---|
| **Account** {abstract} | email, passwordHash, createdAt, pdConsentAt (дата согласия на обработку ПДн, задача 1.4) | login(email, pwd): bool, logout(), changePassword(newPwd), confirm() - подтверждение email по ссылке из письма: «Не подтверждена» → «Активна» (ПР7, ГС1; задача 6.3) |
| **User** : Account | name, studyPace (часов/нед, 2-40), remindersOn | selectAreas(areas), setTargetDirection(d), setTarget(p, pace), updateProfile(name), deleteAccount() |
| **ContentManager** : Account | - | editDirection(d), publishDirectory(), addMaterial(m) |
| **Administrator** : Account | - | blockAccount(a), unblockAccount(a) |
| **Direction** | title, description, typicalTasks, entryThreshold (порог входа, 1-3), demand (востребованность, 1-3), version | getSkills(), publish() |
| **InterestArea** | title, description | getDirections() |
| **Skill** | title, section, weight, hoursPerLevel (часов на один уровень), description (миграция 004) | getPrerequisites(), getMaterials() |
| **Position** | title (джун, мидл); позиция принадлежит направлению | requirements() |
| **SkillRequirement** | requiredLevel (0-3), mandatory (обязательный для позиции) | isMet(level): bool |
| **Material** | title, type (MaterialType: статья, курс, видео, документация), url, difficulty | archive() |
| **SkillAssessment** | date, directoryVersion, readiness (%) | saveAnswer(skill, level), complete(), getGaps(p): List<Skill> |
| **AssessmentAnswer** | level (0-3) | setLevel(level) |
| **CareerPlan** | pace, createdAt, targetDate, completedAt | activate(), archive(), recalculate(pace, order), getProgress(): выполнено шагов и процент, оставшиеся часы, прогноз даты, отставание, готовность |
| **PlanStep** | order, expectedResult, laborHours, dueDate, targetLevel, optional, done, doneAt | markDone(done) - отметить или снять отметку, пока план активен |
| **Status** | code, title, entityType | getTitle() |

## Правила расчёта (решения этапа 0.3, 07.12)
- **Обязательные навыки (ПЛ3 А3).** Навык обязателен, если для целевой позиции у его SkillRequirement `mandatory = true`. Шаг плана по необязательному навыку: `PlanStep.optional = not mandatory`.
- **Трудоёмкость шага.** `PlanStep.laborHours = Skill.hoursPerLevel × (targetLevel - currentLevel)`.
- **F3.** В расчёт входят только навыки, у которых `requiredLevel > 0` для целевой позиции. Уточнения (решения 11.12, задача 3.2):
  - целевая позиция - `User.targetPosition`, если она из целевого направления, иначе «Джун» (ПЛ5); позиция сохраняется в оценке;
  - навык без ответа считается с уровнем 0 (обязательные без ответа не допускаются, А3);
  - расчёт в рациональных числах, без двоичной арифметики с плавающей точкой; округление до целого, половина - вверх (62,5 → 63);
  - если у позиции нет навыков с `requiredLevel > 0`, оценка не завершается: отказ «Для позиции не заданы требования, обратитесь в поддержку», оценка остаётся «Заполняется».
- **Версия справочника.** `SkillAssessment.directoryVersion` = `Direction.version` целевого направления на момент оценки - при завершении, когда считается готовность (решение 11.12).
- **Текущий уровень навыка (ПЛ6).** Завершённая оценка не меняется. Текущий уровень = max(уровень из последней завершённой оценки, `targetLevel` шагов, выполненных после неё (`doneAt` позже `completedAt` оценки) в любых планах по направлению - активном, выполненном или архивном). Свежая оценка главная: шаги, отмеченные до неё, не учитываются, поэтому новой оценкой уровень можно честно понизить (решение 14.12). Готовность после отметки шага считается по текущим уровням.
- **Прогноз и отставание (ПЛ6).** График плана (сроки шагов и `targetDate`) при отметке не меняется. Прогноз даты цели = сегодня + часы невыполненных шагов / темп. «Отстаёт от плана» - срок самого раннего невыполненного шага прошёл больше `lagDays` = 14 дней назад; правило одно для экрана прогресса и напоминаний. `recalculate(pace, order)` меняет график: выполненные шаги остаются на своих местах, невыполненные переставляются по правилам ПЛ5 А4 и получают сроки от сегодняшнего дня (решение 14.12).
- **Зависимости навыков (Skill → Skill).** Общие для всех направлений: связь записывается, только если она верна везде. PlanBuilder учитывает зависимости между навыками целевого направления (решение 08.12, задача 1.2).
- **Карта навыков (ПЛ4, решение 11.12, задача 3.3).** Строится по последней завершённой оценке целевого направления и текущим уровням навыков; без завершённой оценки карты нет (предлагается пройти или продолжить оценку). Целевая позиция - как в F3. Статус навыка (l - текущий уровень, r - требуемый): r = 0 - «не требуется для позиции»; l ≥ r - «освоено»; l = 0 - «пробел»; иначе - «в процессе». Процент - F3 по текущим уровням. Приоритетные пробелы - навыки с l < r по убыванию вес × (r - l), при равенстве - обязательные, затем порядок справочника; показываются первые 5. Динамика - готовность завершённых оценок того же направления и позиции по датам.
- **Подбор направлений (ПЛ1, DirectionMatcher).** Повторяющиеся области убираются до проверки А1 (не меньше `minAreas` разных областей); неизвестная область - ошибка. Число совпадений - число отмеченных областей, связанных с направлением; учитываются только опубликованные направления, направления без совпадений не показываются. Порядок: по убыванию числа совпадений, при равенстве - ниже порог входа (`entryThreshold`), затем выше востребованность (`demand`), затем порядок справочника. Показываются первые `maxResults` (решение 09.12).

## Справочник статусов (Status)
Статусы вынесены в один справочник; каждый объект ссылается на одну строку (n - 1). Новый статус добавляется записью, без изменения кода (S3).

| entityType | Значения |
|---|---|
| Учётная запись | не подтверждена, активна, заблокирована, удалена |
| Направление, Материал | черновик, опубликовано, в архиве |
| Оценка | в процессе, завершена |
| План | активен, в архиве (+ «выполнен», см. `06-states.md`) |

## Связи (1 - один, n - много)
| Связь | Тип | Кратность | Смысл |
|---|---|---|---|
| User, ContentManager, Administrator → Account | обобщение | - | общие данные и вход |
| User → Direction | ассоциация | n - 1 | целевое направление |
| User → InterestArea | ассоциация | n - n | отмеченные области |
| Direction - InterestArea | ассоциация | n - n | по связи подбираются направления |
| Direction ◇ Skill | агрегация | n - n | навык может входить в несколько направлений |
| Skill → Skill | ассоциация | n | «зависит от» (предварительные навыки) |
| Direction - Position | ассоциация | 1 - n | позиции (джун, мидл) задаются в каждом направлении (решение 07.12, задача 1.1) |
| Skill - SkillRequirement - Position | ассоциация | 1 - n - 1 | требуемый уровень для пары навык-позиция |
| Skill - Material | ассоциация | n - n | материалы по навыку |
| User - SkillAssessment | ассоциация | 1 - n | история оценок |
| SkillAssessment ◆ AssessmentAnswer | композиция | 1 - n | ответы удаляются вместе с оценкой |
| AssessmentAnswer → Skill | ассоциация | n - 1 | ответ про один навык |
| User - CareerPlan | ассоциация | 1 - n | активный и архивные планы |
| CareerPlan ◆ PlanStep | композиция | 1 - n | шаги только внутри плана |
| CareerPlan → SkillAssessment | ассоциация | n - 1 | план основан на оценке |
| CareerPlan → Position | ассоциация | n - 1 | целевая позиция |
| PlanStep → Skill | ассоциация | n - 1 | шаг развивает навык |
| PlanStep → Material | ассоциация | n - n | рекомендованные материалы |
| Account, Direction, Material, SkillAssessment, CareerPlan → Status | ассоциация | n - 1 | текущий статус |

## Классы управления (сервисы)
| Класс | Атрибуты | Операции | Прецедент |
|---|---|---|---|
| **DirectionMatcher** | minAreas = 3, maxResults = 3 | match(areas): List<Direction>, countMatches(d) | ПЛ1 |
| **ReadinessCalculator** | - | calculate(a: SkillAssessment, p: Position): int (формула F3), round() | ПЛ3, ПЛ6, ПЛ12 |
| **PlanBuilder** | minPace = 2, maxPace = 40 | checkPace(pace), build(a, p, pace, today, order = null): CareerPlan, findGaps(a, p), orderSkills(gaps), checkOrder(gaps, order), distributeSteps(plan, today) (F4); today - параметр, чтобы сроки не зависели от дня запуска; order - порядок шагов, выбранный пользователем (ПЛ5 А4): двигаются только необязательные шаги, каждый шаг после своих предварительных навыков, иначе ошибка | ПЛ5 |
| **«interface» Notifier** | - | send(to: Account, subject, text, kind, dedupKey = null): bool - kind: тип письма (напоминание, подтверждение email, восстановление пароля, ответ на обращение, нет материалов, план активирован); dedupKey - ключ неповторяемого письма: второе письмо с тем же ключом тому же получателю не отправляется (ПЛ5 А3); ошибка доставки не пробрасывается | F5 |
| **EmailNotifier** : Notifier | smtpHost | send(...) - в MVP заглушка: письмо записывается в журнал писем (таблица) и в лог, без реальной отправки | F5 |
| **ReminderService** | repeatDays = 6, lagDays = 14 | sendWeeklyReminders(notifier: Notifier): отправлено / пропущено / ошибок - письмо пользователям с включёнными напоминаниями, активной учётной записью и активным планом с невыполненными шагами; не чаще раза в repeatDays дней; при отставании > lagDays - совет изменить темп | F5, ПЛ6 |

Зависимости: DirectionMatcher использует InterestArea и Direction; ReadinessCalculator - SkillAssessment и SkillRequirement; PlanBuilder использует SkillAssessment, SkillRequirement, Material и **создаёт** CareerPlan; ReminderService использует Notifier, CareerPlan и PlanStep для еженедельных напоминаний: правило «кому и когда» - в ReminderService, канал доставки - в Notifier. Уведомления через интерфейс, чтобы канал (почта, Telegram) можно было заменить без изменения остального кода.
