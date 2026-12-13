(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const NEXT_LIMIT = 4;

  // ПЛ6 (до 4.3 - просмотр): шаги и сроки активного плана из PlanBuilder, готовность по оценке, на которой построен план.
  window.SkillPathComponents.Progress = {
    name: 'Progress',
    components: {
      Icon: window.SkillPathIcons.Icon,
      DashRing: window.SkillPathComponents.DashRing,
      StatTile: window.SkillPathComponents.StatTile,
    },
    setup() {
      const router = VueRouter.useRouter();
      const V = window.SkillPathPlanView;
      const active = SkillPathStore.activePlan;
      const assessments = Vue.ref([]);

      Vue.onMounted(async () => {
        SkillPathStore.loadActivePlan();
        const res = await window.SkillPathAPI.getAssessments();
        if (!res.error) assessments.value = res.data.assessments;
      });

      const plan = Vue.computed(() => active.data);
      const steps = Vue.computed(() => (plan.value ? plan.value.steps : []));
      const done = Vue.computed(() => steps.value.filter((s) => s.done).length);
      const percent = Vue.computed(() => (steps.value.length ? Math.round((done.value / steps.value.length) * 100) : 0));
      const hoursLeft = Vue.computed(() => steps.value.filter((s) => !s.done).reduce((a, s) => a + s.labor_hours, 0));
      const nextSteps = Vue.computed(() => steps.value.filter((s) => !s.done).slice(0, NEXT_LIMIT));
      const nextStep = Vue.computed(() => nextSteps.value[0] || null);
      const readiness = Vue.computed(() => {
        const a = plan.value && assessments.value.find((x) => x.id === plan.value.assessment_id);
        return a ? a.readiness : null;
      });

      // Разделы плана: доля часов выполненных шагов.
      const sections = Vue.computed(() => {
        const by = new Map();
        steps.value.forEach((s) => {
          const sec = by.get(s.skill.section) || { title: s.skill.section, total: 0, done: 0 };
          sec.total += s.labor_hours;
          if (s.done) sec.done += s.labor_hours;
          by.set(s.skill.section, sec);
        });
        return [...by.values()].map((s) => {
          const pct = s.total ? Math.round((s.done / s.total) * 100) : 0;
          return { ...s, percent: pct, state: pct >= 100 ? 'done' : pct > 0 ? 'progress' : 'todo', hours: V.hoursText(s.total) };
        });
      });
      const sectionState = { done: 'Пройдено', progress: 'Идёт', todo: 'Впереди' };

      const recommendation = Vue.computed(() => {
        const p = plan.value;
        if (!p) return [];
        const lines = [];
        if (nextStep.value) {
          lines.push('Следующий шаг: ' + nextStep.value.skill.title + ' - до ' + V.fmtDate(nextStep.value.due_date) + '. ' + nextStep.value.expected_result + '.');
          if (!nextStep.value.materials.length) lines.push('Материалов к этому шагу пока нет - контент-менеджер уже получил запрос.');
        } else {
          lines.push('Все шаги плана выполнены - пройдите оценку заново, чтобы увидеть новый уровень готовности.');
        }
        lines.push('При темпе ' + p.pace + ' ч в неделю цель - ' + V.fmtDate(p.target_date) + '.');
        return lines;
      });

      return {
        active, plan, steps, done, percent, hoursLeft, nextSteps, nextStep, readiness, sections, sectionState, recommendation,
        fmtDate: V.fmtDate, fmtShort: V.fmtShort, hoursText: V.hoursText, TYPE_TEXT: V.TYPE_TEXT,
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
            <p class="dash__sub" v-if="plan">{{ plan.direction.title }} - позиция «{{ plan.position.title }}», план сохранён {{ fmtDate(plan.created_at) }}</p>
          </div>
          <div class="dash__actions">
            <button type="button" class="pill" @click="goKnowledge"><Icon name="book-open" />База знаний</button>
            <button type="button" class="pill pill--dark" @click="goPlan"><Icon name="arrow-up-right" />Открыть план</button>
          </div>
        </header>

        <div v-if="!active.loaded && active.loading" class="card dash-note" role="status"><p>Загружаем план…</p></div>
        <div v-else-if="active.error" class="card dash-note" role="alert">
          <p>Не удалось загрузить план: {{ active.error.message }}</p>
        </div>

        <section v-else-if="!plan" class="card dash-note" aria-labelledby="pr-empty-title">
          <h2 class="card__title" id="pr-empty-title">{{ active.legacy ? 'План нужно построить заново' : 'План ещё не сохранён' }}</h2>
          <p v-if="active.legacy">Ваш план был построен по старой схеме - по дням с готовыми заданиями. Теперь план строится по вашей оценке навыков, а срок считается по темпу в часах в неделю. Постройте новый план - отметки старого в него не переносятся.</p>
          <p v-else>Постройте карьерный план по оценке навыков и сохраните его - здесь появятся шаги, сроки и дата цели.</p>
          <div class="dash__actions"><button type="button" class="pill pill--dark" @click="goPlan"><Icon name="arrow-up-right" />Построить план</button></div>
        </section>

        <template v-else>
          <div class="dash-grid dash-grid--hero">
            <section class="card hero" aria-labelledby="pr-hero-title">
              <div class="hero__body">
                <span class="hero__chip"><i aria-hidden="true"></i>Карьерный план</span>
                <h2 class="hero__title" id="pr-hero-title">Выполнено {{ done }} из {{ steps.length }} шагов</h2>
                <p class="hero__text" v-if="nextStep">Дальше: {{ nextStep.skill.title }} - до {{ fmtDate(nextStep.due_date) }}.</p>
                <p class="hero__text" v-else>Все шаги выполнены - пора подтвердить уровень новой оценкой.</p>
                <dl class="hero__stats">
                  <div><dt>Дата цели</dt><dd>{{ fmtShort(plan.target_date) }}</dd></div>
                  <div><dt>Темп</dt><dd>{{ plan.pace }} ч/нед</dd></div>
                  <div><dt>Готовность</dt><dd>{{ readiness === null ? '-' : readiness + '%' }}</dd></div>
                </dl>
                <div class="hero__actions">
                  <button type="button" class="pill pill--light" @click="goPlan">Открыть план<Icon name="arrow-up-right" /></button>
                  <button type="button" class="pill pill--outline" @click="goMap">Карта навыков</button>
                </div>
              </div>
              <dash-ring class="hero__ring" :value="percent" label="плана" aria="Выполнение плана" />
            </section>

            <section class="card card--strong agenda" aria-labelledby="pr-next-title">
              <div class="card__head">
                <div>
                  <h2 class="card__title" id="pr-next-title">Ближайшие шаги</h2>
                  <p class="card__sub">По порядку плана, со сроками</p>
                </div>
                <span class="agenda__icon"><Icon name="list-checks" /></span>
              </div>
              <ul class="agenda__list" v-if="nextSteps.length">
                <li v-for="s in nextSteps" :key="s.order" class="agenda__item">
                  <span class="agenda__day">Шаг {{ s.order }}</span>
                  <span class="agenda__task">
                    <span>
                      <span class="agenda__text">{{ s.skill.title }}: уровень {{ s.level }} → {{ s.target_level }}</span>
                      <span class="agenda__meta">до {{ fmtDate(s.due_date) }} · {{ hoursText(s.labor_hours) }}<template v-if="s.optional"> · необязательный</template></span>
                    </span>
                  </span>
                </li>
              </ul>
              <div v-else class="trend__empty">
                <Icon name="flag" />
                <p>Все шаги выполнены.</p>
              </div>
              <button type="button" class="agenda__all" @click="goPlan">Весь план<Icon name="chevron-right" /></button>
            </section>
          </div>

          <div class="dash-grid dash-grid--tiles">
            <stat-tile icon="circle-check" tone="mastered" :value="done" label="Шагов выполнено" :sub="percent + '% плана'" :share="percent" />
            <stat-tile icon="list-checks" tone="in_progress" :value="steps.length - done" label="Шагов осталось" :sub="'всего ' + steps.length" :share="steps.length ? 100 - percent : 0" />
            <stat-tile icon="clock" tone="in_progress" :value="hoursLeft" label="Часов осталось" :sub="'из ' + plan.total_hours" :share="plan.total_hours ? Math.round(hoursLeft / plan.total_hours * 100) : 0" />
            <stat-tile icon="trending-up" tone="accent" :value="readiness === null ? '-' : readiness + '%'" label="Готовность к позиции" sub="по оценке, на которой построен план" :share="readiness === null ? -1 : readiness" />
          </div>

          <div class="dash-grid dash-grid--wide">
            <section class="card" aria-labelledby="pr-sections-title">
              <div class="card__head">
                <div>
                  <h2 class="card__title" id="pr-sections-title">Разделы плана</h2>
                  <p class="card__sub">Доля часов выполненных шагов по разделам</p>
                </div>
              </div>
              <ul class="hbars">
                <li v-for="s in sections" :key="s.title" :class="'is-' + s.state" :title="s.title + ': ' + s.hours">
                  <span class="hbars__name">{{ s.title }}</span>
                  <span class="hbars__track" role="progressbar" :aria-label="'Выполнено: ' + s.title" :aria-valuenow="s.percent" aria-valuemin="0" aria-valuemax="100">
                    <span class="hbars__fill" :style="{ width: s.percent + '%' }"></span>
                  </span>
                  <span class="hbars__val">{{ s.percent }}%</span>
                  <span class="hbars__state">{{ sectionState[s.state] }}</span>
                </li>
              </ul>
            </section>

            <section class="card recs" aria-labelledby="pr-recs-title">
              <div class="card__head">
                <div>
                  <h2 class="card__title" id="pr-recs-title">Рекомендации</h2>
                  <p class="card__sub">По плану</p>
                </div>
                <span class="agenda__icon"><Icon name="lightbulb" /></span>
              </div>
              <p class="recs__line" v-for="line in recommendation" :key="line">{{ line }}</p>
              <div class="recs__chips" v-if="nextStep && nextStep.materials.length">
                <span class="recs__label">Материалы к следующему шагу</span>
                <a v-for="m in nextStep.materials" :key="m.url" class="chip-link" :href="m.url" target="_blank" rel="noopener">{{ TYPE_TEXT[m.type] || m.type }}: {{ m.title }}</a>
              </div>
            </section>
          </div>
        </template>
      </main>
    `,
  };
})();
