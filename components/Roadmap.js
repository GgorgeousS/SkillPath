(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  // Граф порядка изучения: узлы - навыки направления, ребро [A, B] - «A изучается раньше B».
  function graphFor(direction) {
    const D = window.SkillPathDirections;
    const info = D.info(direction);
    if (!info) return { nodes: [], edges: [] };
    return {
      nodes: D.skillsOf(direction).map((s) => ({ id: s.key, label: s.label })),
      edges: info.prerequisites.map(([skill, pre]) => [pre, skill]),
    };
  }

  // Порядок изучения навыков направления используется и в плане (Plan.js).
  window.SkillPathRoadmapGraph = {
    graphFor,
  };

  window.SkillPathComponents.Roadmap = {
    name: 'Roadmap',
    components: { RoadmapTimeline: window.SkillPathComponents.RoadmapTimeline },
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;

      const direction = Vue.computed(() => SkillPathStore.currentDirection());
      const skillKeys = Vue.computed(() => D.info(direction.value).skills);
      const labelOf = D.skillLabel;

      const strengths = Vue.computed(() => skillKeys.value.filter((k) => state.skills[k] === 'yes').map(labelOf));
      const gaps = Vue.computed(() => skillKeys.value.filter((k) => state.skills[k] === 'no').map(labelOf));

      // Готовность к junior‑позиции: «Отлично знаю» = 1, «Уверенная база» = 0.5, «Не знаю» = 0.
      const readiness = Vue.computed(() => {
        const list = skillKeys.value;
        if (!list.length) return 0;
        const sum = list.reduce((acc, k) => {
          const v = state.skills[k];
          return acc + (v === 'yes' ? 1 : v === 'mid' ? 0.5 : 0);
        }, 0);
        return Math.round((sum / list.length) * 100);
      });

      const readinessText = Vue.computed(() => {
        const r = readiness.value;
        if (r >= 75) return 'Вы близки к junior‑уровню: закрепите слабые места и переходите к практике.';
        if (r >= 40) return 'Хорошая база: закройте пробелы, и уровень junior станет реальным.';
        return 'Пока рано подаваться на junior‑позиции: начните с базовых навыков из списка пробелов.';
      });

      // Roadmap строится под пользователя: направление, уровень навыков, темп и отметки в плане.
      const sections = Vue.computed(() => SkillPathPlan.buildRoadmapSections(state));
      const stats = Vue.computed(() => SkillPathPlan.planStats(SkillPathPlan.buildPlanModel(state)));

      Vue.watch(
        [strengths, gaps],
        () => {
          state.roadmap = state.roadmap || { strengths: [], gaps: [] };
          state.roadmap.strengths = strengths.value;
          state.roadmap.gaps = gaps.value;
        },
        { immediate: true }
      );

      function toPlan() {
        router.push('/plan');
      }

      return { title: Vue.computed(() => D.title(direction.value)), readiness, readinessText, sections, stats, toPlan };
    },
    template: `
      <main class="page" id="main">
        <div class="shell">
          <div class="phone">
            <div class="topbar">
              <button class="back" type="button" @click="$router.back()" aria-label="Назад">←</button>
              <div class="topbar-title">SkillPath</div>
              <div class="topbar-right" aria-hidden="true">
                <img class="logo-mini" src="./assets/logo-mark.png" alt="" />
              </div>
            </div>
            <p class="subtitle">Roadmap</p>

            <div class="content compact">
              <div class="hint" role="note">
                <strong>Шаг 2 из 4.</strong> Каждый раздел - навык вашего направления, внутри - темы для изучения. Проценты растут, когда вы отмечаете задания в карьерном плане.
              </div>

              <div class="panel">
                <div class="h2">Ваш roadmap: {{ title }}</div>

                <div class="progress-wrap" style="margin-top:12px">
                  <div class="progress-meta">
                    <span class="badge">Готовность к junior‑позиции</span>
                    <span class="badge">{{ readiness }}%</span>
                  </div>
                  <div class="progress-bar" role="progressbar" aria-label="Готовность к junior-позиции" :aria-valuenow="readiness" aria-valuemin="0" aria-valuemax="100">
                    <div class="progress-bar__fill" :style="{ width: readiness + '%' }"></div>
                  </div>
                  <p class="small">{{ readinessText }}</p>
                </div>

                <div class="progress-wrap" style="margin-top:12px">
                  <div class="progress-meta">
                    <span class="badge">Изучено по плану: {{ stats.done }} из {{ stats.total }} заданий</span>
                    <span class="badge">{{ stats.percent }}%</span>
                  </div>
                  <div class="progress-bar" role="progressbar" aria-label="Выполнение плана" :aria-valuenow="stats.percent" aria-valuemin="0" aria-valuemax="100">
                    <div class="progress-bar__fill" :style="{ width: stats.percent + '%' }"></div>
                  </div>
                </div>
              </div>

              <roadmap-timeline :sections="sections"></roadmap-timeline>
            </div>

            <div class="sticky-footer">
              <button class="btn btn-primary" @click="toPlan">Сформировать карьерный план</button>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
