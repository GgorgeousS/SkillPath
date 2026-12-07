# 05. Взаимодействие при построении плана (ПР6)

Прецедент ПЛ5, основной поток. Сообщения - методы классов из `04-domain-model.md`. Код построения плана должен следовать этому порядку.

| № | От → К | Сообщение | Тип | Шаг ПЛ5 |
|---|---|---|---|---|
| 1 | Пользователь → User | setTarget(p, pace) - задать цель (позиция, темп) | вызов | 1-3 |
| 2 | User → PlanBuilder | build(a, p, pace) - построить план | вызов | 4 |
| 3 | PlanBuilder → себе | findGaps(a) - найти пробелы | вызов себя | 4 |
| 4 | PlanBuilder → SkillAssessment | getGaps(p) | вызов | 4 |
| 5 | SkillAssessment → Position | requirements() | вызов | 4 |
| 6 | Position → SkillAssessment | List<SkillRequirement> | возврат | 4 |
| 7 | SkillAssessment → PlanBuilder | List<Skill> (пробелы) | возврат | 4 |
| 8 | PlanBuilder → себе | orderSkills(gaps) - упорядочить (F4) | вызов себя | 5 |
| 9 | PlanBuilder → CareerPlan | «create» | создание | 6 |
| 10 | PlanBuilder → Skill | getMaterials() | вызов | 6 |
| 11 | Skill → PlanBuilder | List<Material> | возврат | 6 |
| 12 | PlanBuilder → PlanStep | «create» (для каждого навыка) | создание | 6 |
| 13 | PlanBuilder → себе | distributeSteps(plan) - календарь и дата цели | вызов себя | 7 |
| 14 | PlanBuilder → User | CareerPlan | возврат | 8 |
| 15 | User → Пользователь | CareerPlan (показ) | возврат | 8 |
| 16 | Пользователь → CareerPlan | activate() - сохранить и активировать | вызов | 9 |
| 17 | CareerPlan → EmailNotifier | send(to, subject, text) - напоминание | **асинхронное** | 9 |

Важно для реализации:
- Сообщение 17 асинхронное: активация плана не ждёт отправки письма; ошибка почты не должна ломать сохранение (F5).
- PlanBuilder - центральный исполнитель; логика F4 живёт в нём, а не во фронтенде.
