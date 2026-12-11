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

  const STATUS_TEXT = { mastered: 'Освоено', in_progress: 'В процессе', gap: 'Пробел', not_required: 'Не требуется' };

  // ПЛ4: карта навыков и готовности по последней завершённой оценке (GET /api/skill-map).
  window.SkillPathComponents.Roadmap = {
    name: 'Roadmap',
    components: { RoadmapTimeline: window.SkillPathComponents.RoadmapTimeline },
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;
      const map = SkillPathStore.skillMap;
      Vue.onMounted(SkillPathStore.loadSkillMap);

      const data = Vue.computed(() => map.data);
      const noDirection = Vue.computed(() => !!(map.error && map.error.status === 409));
      const hasMap = Vue.computed(() => !!(data.value && data.value.assessment));
      const readiness = Vue.computed(() => (hasMap.value ? data.value.readiness : null));
      const positionTitle = Vue.computed(() => (data.value && data.value.position ? data.value.position.title : 'Джун'));
      const when = (iso) => new Date(iso).toLocaleDateString('ru-RU', { dateStyle: 'medium' });
      const assessedAt = Vue.computed(() => (hasMap.value ? when(data.value.assessment.completed_at) : ''));
      const history = Vue.computed(() => (hasMap.value ? data.value.history.map((h) => ({ ...h, when: when(h.completed_at) })) : []));

      const readinessText = Vue.computed(() => {
        const r = readiness.value;
        if (r === null) return '';
        if (r >= 75) return 'Вы близки к позиции: закрепите слабые места и переходите к практике.';
        if (r >= 40) return 'Хорошая база: закройте приоритетные пробелы, и позиция станет реальной.';
        return 'Начните с приоритетных пробелов из списка ниже.';
      });

      // Roadmap плана: разделы-навыки и отметки в карьерном плане (клиентский план до задачи 4.1).
      const sections = Vue.computed(() => SkillPathPlan.buildRoadmapSections(state));
      const stats = Vue.computed(() => SkillPathPlan.planStats(SkillPathPlan.buildPlanModel(state)));

      const materialsLink = (s) => ({ path: '/knowledge', query: { q: s.title } });

      return {
        STATUS_TEXT,
        title: Vue.computed(() => (data.value ? data.value.direction.title : D.title(SkillPathStore.currentDirection()))),
        map, data, noDirection, hasMap, readiness, readinessText, positionTitle, assessedAt, history,
        sections, stats, materialsLink,
        reload: SkillPathStore.loadSkillMap,
        toPlan: () => router.push('/plan'),
        toSkills: () => router.push('/skills'),
      };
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
                <strong>Шаг 2 из 4.</strong> Карта показывает сильные стороны и пробелы по последней оценке, процент готовности и приоритетные пробелы. Ниже - roadmap по разделам: проценты растут, когда вы отмечаете задания в карьерном плане.
              </div>

              <div v-if="map.loading && !data" class="note" role="status">Загружаем карту навыков…</div>

              <div v-else-if="noDirection" class="note" role="alert">
                <div><strong>Направление не выбрано.</strong> Карта навыков строится по оценке целевого направления.</div>
                <div class="actions" style="margin-top:10px">
                  <router-link class="btn-ghost" to="/survey">Выбрать направление</router-link>
                  <router-link class="btn-ghost" to="/compare">Каталог направлений</router-link>
                </div>
              </div>

              <div v-else-if="map.error" class="note error" role="alert">
                <div>Не удалось загрузить карту навыков: {{ map.error.message }}</div>
                <div class="actions" style="margin-top:10px"><button type="button" class="btn-ghost" @click="reload">Повторить</button></div>
              </div>

              <div v-else-if="data && !hasMap" class="note" role="status">
                <div><strong>Карта навыков строится по завершённой оценке.</strong>
                  {{ data.in_progress ? 'Оценка начата - завершите её, чтобы увидеть карту и процент готовности.' : 'Оцените навыки направления «' + title + '», чтобы увидеть сильные стороны и пробелы.' }}</div>
                <div class="actions" style="margin-top:10px">
                  <button type="button" class="btn btn-primary" @click="toSkills">{{ data.in_progress ? 'Продолжить оценку' : 'Пройти оценку навыков' }}</button>
                </div>
              </div>

              <template v-if="hasMap">
                <div class="panel">
                  <div class="h2">Карта навыков: {{ title }}</div>
                  <p class="small">По оценке от {{ assessedAt }}. <router-link to="/skills">Пройти оценку заново</router-link></p>

                  <div class="progress-wrap" style="margin-top:12px">
                    <div class="progress-meta">
                      <span class="badge">Готовность к позиции «{{ positionTitle }}»</span>
                      <span class="badge">{{ readiness === null ? '-' : readiness + '%' }}</span>
                    </div>
                    <div v-if="readiness !== null" class="progress-bar" role="progressbar" :aria-label="'Готовность к позиции ' + positionTitle" :aria-valuenow="readiness" aria-valuemin="0" aria-valuemax="100">
                      <div class="progress-bar__fill" :style="{ width: readiness + '%' }"></div>
                    </div>
                    <p class="small" v-if="readiness !== null">{{ readinessText }}</p>
                    <p class="small" v-else>Для позиции не заданы требования, обратитесь в поддержку.</p>
                  </div>

                  <div v-if="history.length > 1" class="map-history" style="margin-top:12px">
                    <div class="small"><strong>Динамика готовности</strong></div>
                    <ol class="map-history__list">
                      <li v-for="h in history" :key="h.id">
                        <span class="small map-history__date">{{ h.when }}</span>
                        <span class="map-history__bar" aria-hidden="true"><span :style="{ width: h.readiness + '%' }"></span></span>
                        <strong class="small">{{ h.readiness }} %</strong>
                      </li>
                    </ol>
                  </div>
                </div>

                <div class="panel" v-if="data.priority_gaps.length">
                  <div class="h2">Приоритетные пробелы</div>
                  <p class="small">Сначала навыки с большим весом и разрывом до требуемого уровня.</p>
                  <ol class="map-gaps">
                    <li v-for="g in data.priority_gaps" :key="g.code">
                      <span>{{ g.title }} <span v-if="g.mandatory" class="tag">обязательный</span></span>
                      <span class="small">уровень {{ g.level }} из {{ g.required_level }}</span>
                      <router-link class="small" :to="materialsLink(g)">Материалы</router-link>
                    </li>
                  </ol>
                </div>
                <div class="note success" v-else role="status">Пробелов нет: все навыки освоены до требуемого уровня.</div>

                <div class="panel">
                  <div class="map-legend small" aria-label="Обозначения">
                    <span class="rm__level rm__level--mastered">Освоено</span>
                    <span class="rm__level rm__level--in_progress">В процессе</span>
                    <span class="rm__level rm__level--gap">Пробел</span>
                    <span class="rm__level rm__level--not_required">Не требуется</span>
                  </div>
                  <section v-for="sec in data.sections" :key="sec.title" class="map-section">
                    <h2 class="h2">{{ sec.title }}</h2>
                    <ul class="map-skills">
                      <li v-for="s in sec.skills" :key="s.code" :class="'is-' + s.status">
                        <span>{{ s.title }}</span>
                        <span class="small" v-if="s.required_level">{{ s.level }} из {{ s.required_level }}</span>
                        <span class="rm__level" :class="'rm__level--' + s.status">{{ STATUS_TEXT[s.status] }}</span>
                        <router-link v-if="s.status !== 'mastered' && s.status !== 'not_required'" class="small" :to="materialsLink(s)">Материалы</router-link>
                      </li>
                    </ul>
                  </section>
                </div>

                <div class="panel">
                  <div class="h2">Roadmap по плану</div>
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
              </template>

              <roadmap-timeline v-if="hasMap" :sections="sections"></roadmap-timeline>
            </div>

            <div class="sticky-footer">
              <button class="btn btn-primary" :disabled="!hasMap" @click="toPlan">Сформировать карьерный план</button>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
