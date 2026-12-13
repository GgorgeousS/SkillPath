(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const NEXT_LIMIT = 4;

  // ПЛ6 (частично, до 4.3): выполнение клиентского плана, ближайшие задания с отметкой, разделы плана.
  window.SkillPathComponents.Progress = {
    name: 'Progress',
    components: {
      Icon: window.SkillPathIcons.Icon,
      DashRing: window.SkillPathComponents.DashRing,
      StatTile: window.SkillPathComponents.StatTile,
    },
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;
      const P = window.SkillPathPlan;
      const direction = Vue.computed(() => SkillPathStore.currentDirection());
      const directionTitle = Vue.computed(() => D.title(direction.value));
      const trackedSkills = Vue.computed(() => D.skillsOf(direction.value));

      // Статус «освоено» из /api/skill-map временно, до PlanBuilder (задача 4.1).
      Vue.onMounted(SkillPathStore.loadSkillMap);
      const map = SkillPathStore.skillMap;
      const mastered = Vue.computed(() => trackedSkills.value.filter((s) => SkillPathStore.skillStatus(s.key) === 'mastered'));
      const remaining = Vue.computed(() =>
        trackedSkills.value.filter((s) => !['mastered', 'not_required'].includes(SkillPathStore.skillStatus(s.key)))
      );
      const readiness = Vue.computed(() => (map.data && map.data.assessment ? map.data.readiness : null));

      const model = Vue.computed(() => P.buildPlanModel(state));
      const stats = Vue.computed(() => P.planStats(model.value));
      const sections = Vue.computed(() => P.buildRoadmapSections(state));
      const hasSavedPlan = Vue.computed(() => !!(state.plan && state.plan.saved_at));
      const savedAt = Vue.computed(() =>
        hasSavedPlan.value ? new Date(state.plan.saved_at).toLocaleDateString('ru-RU', { dateStyle: 'medium' }) : ''
      );
      const days = Vue.computed(() => (model.value.weeks || []).flatMap((w) => w.days || []));
      const daysDone = Vue.computed(() => days.value.filter((d) => (d.tasks || []).length && d.tasks.every((t) => t.done)).length);

      // Ближайшие невыполненные задания по порядку плана.
      const nextTasks = Vue.computed(() => {
        const out = [];
        days.value.some((d) =>
          (d.tasks || []).some((t, idx) => {
            if (!t.done) out.push({ key: d.day + ':' + idx, day: d.day, idx, text: t.text, header: d.header, skill: d.skillLabel, kind: d.kind });
            return out.length >= NEXT_LIMIT;
          })
        );
        return out;
      });
      const nextStep = Vue.computed(() => nextTasks.value[0] || null);

      const recommendation = Vue.computed(() => {
        const lines = [];
        if (!hasSavedPlan.value) {
          lines.push('Сформируйте и сохраните карьерный план - так вы сможете отмечать шаги и видеть динамику.');
        } else if (nextStep.value) {
          lines.push('Следующий шаг: ' + nextStep.value.header + (nextStep.value.skill ? ' - ' + nextStep.value.skill : '') + '.');
        } else {
          lines.push('Все задания плана выполнены. Соберите портфолио и переходите к откликам на вакансии.');
        }
        const rest = remaining.value.slice(0, 3).map((s) => s.label);
        if (rest.length) lines.push('Приоритетные навыки: ' + rest.join(', ') + '. Закрепляйте их практикой и мини-проектами.');
        else lines.push('Навыки направления освоены - закрепляйте знания через проекты и повторение.');
        return lines;
      });

      const sectionState = { done: 'Пройдено', progress: 'Идёт', todo: 'Впереди' };

      return {
        directionTitle, stats, sections, sectionState, hasSavedPlan, savedAt, days, daysDone,
        nextTasks, nextStep, recommendation, mastered, remaining, trackedSkills, readiness,
        setTaskDone: (t, checked) => P.setTaskDone(state, t.day, t.idx, checked),
        goPlan: () => router.push('/plan'),
        goMap: () => router.push('/roadmap'),
        goKnowledge: () => router.push('/knowledge'),
      };
    },
    template: `
      <main class="page dash" id="main">
        <header class="dash__head">
          <div class="dash__titles">
            <span class="dash__eyebrow">Шаг 4 из 4</span>
            <h1 class="dash__title">Прогресс</h1>
            <p class="dash__sub">{{ directionTitle }}<template v-if="hasSavedPlan"> - план сохранён {{ savedAt }}</template></p>
          </div>
          <div class="dash__actions">
            <button type="button" class="pill" @click="goKnowledge"><Icon name="book-open" />База знаний</button>
            <button type="button" class="pill pill--dark" @click="goPlan"><Icon name="arrow-up-right" />Открыть план</button>
          </div>
        </header>

        <div class="dash-grid dash-grid--hero">
          <section class="card hero" aria-labelledby="pr-hero-title">
            <div class="hero__body">
              <span class="hero__chip"><i aria-hidden="true"></i>Карьерный план</span>
              <h2 class="hero__title" id="pr-hero-title">
                <template v-if="stats.total">Выполнено {{ stats.done }} из {{ stats.total }} заданий</template>
                <template v-else>План ещё не сформирован</template>
              </h2>
              <p class="hero__text" v-if="!hasSavedPlan">План не сохранён - откройте его и нажмите «Сохранить план», чтобы отмечать шаги.</p>
              <p class="hero__text" v-else-if="nextStep">Дальше: {{ nextStep.header }}<template v-if="nextStep.skill"> - {{ nextStep.skill }}</template>.</p>
              <p class="hero__text" v-else>Все задания выполнены - пора собирать портфолио.</p>
              <dl class="hero__stats">
                <div><dt>Дней пройдено</dt><dd>{{ daysDone }} / {{ days.length }}</dd></div>
                <div><dt>Навыков освоено</dt><dd>{{ mastered.length }} / {{ trackedSkills.length }}</dd></div>
                <div><dt>Готовность</dt><dd>{{ readiness === null ? '-' : readiness + '%' }}</dd></div>
              </dl>
              <div class="hero__actions">
                <button type="button" class="pill pill--light" @click="goPlan">{{ hasSavedPlan ? 'Продолжить план' : 'Открыть план' }}<Icon name="arrow-up-right" /></button>
                <button type="button" class="pill pill--outline" @click="goMap">Карта навыков</button>
              </div>
            </div>
            <dash-ring class="hero__ring" :value="stats.percent" label="плана" aria="Выполнение плана" />
          </section>

          <section class="card card--strong agenda" aria-labelledby="pr-next-title">
            <div class="card__head">
              <div>
                <h2 class="card__title" id="pr-next-title">Ближайшие задания</h2>
                <p class="card__sub">Отметьте выполненное - прогресс обновится сам</p>
              </div>
              <span class="agenda__icon"><Icon name="list-checks" /></span>
            </div>
            <ul class="agenda__list" v-if="nextTasks.length">
              <li v-for="t in nextTasks" :key="t.key" class="agenda__item" :class="t.kind === 'project' ? 'is-project' : ''">
                <span class="agenda__day">День {{ t.day }}</span>
                <label class="agenda__task">
                  <input type="checkbox" class="agenda__check" @change="setTaskDone(t, $event.target.checked)" />
                  <span>
                    <span class="agenda__text">{{ t.text }}</span>
                    <span class="agenda__meta">{{ t.skill || t.header }}</span>
                  </span>
                </label>
              </li>
            </ul>
            <div v-else class="trend__empty">
              <Icon name="flag" />
              <p>{{ stats.total ? 'Все задания выполнены.' : 'Задания появятся, когда вы сформируете план.' }}</p>
            </div>
            <button type="button" class="agenda__all" @click="goPlan">Весь план<Icon name="chevron-right" /></button>
          </section>
        </div>

        <div class="dash-grid dash-grid--tiles">
          <stat-tile icon="circle-check" tone="mastered" :value="stats.done" label="Заданий выполнено" :sub="stats.percent + '% плана'" :share="stats.percent" />
          <stat-tile icon="list-checks" tone="in_progress" :value="stats.total - stats.done" label="Заданий осталось" :sub="'всего ' + stats.total" :share="stats.total ? 100 - stats.percent : 0" />
          <stat-tile icon="target" tone="in_progress" :value="mastered.length" label="Навыков освоено" :sub="'осталось ' + remaining.length" :share="trackedSkills.length ? Math.round(mastered.length / trackedSkills.length * 100) : 0" />
          <stat-tile icon="trending-up" tone="accent" :value="readiness === null ? '-' : readiness + '%'" label="Готовность к позиции" sub="по последней оценке" :share="readiness === null ? -1 : readiness" />
        </div>

        <div class="dash-grid dash-grid--wide">
          <section class="card" aria-labelledby="pr-sections-title">
            <div class="card__head">
              <div>
                <h2 class="card__title" id="pr-sections-title">Разделы плана</h2>
                <p class="card__sub">Доля выполненных заданий по каждому навыку</p>
              </div>
            </div>
            <ul class="hbars" v-if="sections.length">
              <li v-for="s in sections" :key="s.id" :class="'is-' + s.state" :title="s.title + ': ' + s.percent + '%'">
                <span class="hbars__name">{{ s.title }}</span>
                <span class="hbars__track" role="progressbar" :aria-label="'Изучено: ' + s.title" :aria-valuenow="s.percent" aria-valuemin="0" aria-valuemax="100">
                  <span class="hbars__fill" :style="{ width: s.percent + '%' }"></span>
                </span>
                <span class="hbars__val">{{ s.percent }}%</span>
                <span class="hbars__state">{{ sectionState[s.state] }}</span>
              </li>
            </ul>
            <p v-else class="card__sub">Разделы появятся после выбора направления.</p>
          </section>

          <section class="card recs" aria-labelledby="pr-recs-title">
            <div class="card__head">
              <div>
                <h2 class="card__title" id="pr-recs-title">Рекомендации</h2>
                <p class="card__sub">По плану и карте навыков</p>
              </div>
              <span class="agenda__icon"><Icon name="lightbulb" /></span>
            </div>
            <p class="recs__line" v-for="line in recommendation" :key="line">{{ line }}</p>
            <div class="recs__chips" v-if="remaining.length">
              <span class="recs__label">Осталось освоить</span>
              <router-link v-for="s in remaining" :key="s.key" class="chip-link" :to="{ path: '/knowledge', query: { q: s.label } }">{{ s.label }}</router-link>
            </div>
          </section>
        </div>
      </main>
    `,
  };
})();
