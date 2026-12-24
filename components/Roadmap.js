(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  // ПЛ4: карта навыков и готовности по последней завершённой оценке (GET /api/skill-map).
  window.SkillPathComponents.Roadmap = {
    name: 'Roadmap',
    components: {
      FlowSteps: window.SkillPathComponents.FlowSteps,
      StateBlock: window.SkillPathComponents.StateBlock,
      SkillRoad: window.SkillPathComponents.SkillRoad,
    },
    setup() {
      const map = SkillPathStore.skillMap;
      const active = SkillPathStore.activePlan;
      Vue.onMounted(() => {
        SkillPathStore.loadSkillMap();
        SkillPathStore.loadActivePlan();
      });

      const data = Vue.computed(() => map.data);
      const noDirection = Vue.computed(() => !!(map.error && map.error.status === 409));
      const hasMap = Vue.computed(() => !!(data.value && data.value.assessment));

      const planSteps = Vue.computed(() => {
        const plan = active.data;
        return new Set(plan && plan.direction.code === data.value?.direction?.code
          ? plan.steps.map((step) => step.skill.code)
          : []);
      });
      // Узел ведёт к шагу плана, а если шага нет - к материалам в базе знаний.
      const linkTo = (s) => (planSteps.value.has(s.code)
        ? { path: '/plan', query: { step: s.code } }
        : { path: '/knowledge', query: { skill: s.code } });

      // Собираем узлы карты из разделов последней оценки, чтобы сохранить порядок навыков.
      const nodes = Vue.computed(() => (hasMap.value
        ? data.value.sections.flatMap((s) => s.skills)
          .filter((s) => s.required_level > 0)
          .map((s) => ({ code: s.code, title: s.title, status: s.status, level: s.level, required: s.required_level, to: linkTo(s) }))
        : []));
      const gaps = Vue.computed(() => (hasMap.value ? data.value.priority_gaps.map((g) => ({ ...g, to: linkTo(g) })) : []));
      const summary = Vue.computed(() => {
        const d = data.value;
        if (!hasMap.value) return '';
        return [d.direction.title, d.position.title, d.readiness === null ? '' : 'готовность ' + d.readiness + '\u00a0%'].filter(Boolean).join(' · ');
      });

      return { map, active, data, noDirection, hasMap, nodes, gaps, summary, reload: SkillPathStore.loadSkillMap };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <state-block v-if="noDirection" icon="compass" title="Направление не выбрано">
            <router-link class="btn btn-primary" to="/survey">Выбрать направление</router-link>
          </state-block>
          <state-block v-else-if="map.error" tone="error" icon="circle-alert" title="Не удалось загрузить карту" :text="map.error.message">
            <button type="button" class="btn btn-primary" @click="reload">Повторить</button>
          </state-block>
          <state-block v-else-if="!data" icon="map" title="Загружаем карту…" />
          <template v-else-if="!hasMap">
            <flow-steps :current="1" />
            <state-block icon="map" title="Карта появится после оценки навыков">
              <router-link class="btn btn-primary" to="/skills">{{ data.in_progress ? 'Продолжить оценку' : 'Оценить навыки' }}</router-link>
            </state-block>
          </template>

          <template v-else>
            <flow-steps :current="2" />
            <header class="view__head">
              <div>
                <h1 class="view__title">Карта навыков</h1>
                <p class="view__sub">{{ summary }}</p>
              </div>
              <div class="view__actions">
                <router-link class="btn btn-quiet" to="/survey">Изменить направление</router-link>
                <router-link class="btn btn-quiet" to="/skills">Оценить заново</router-link>
              </div>
            </header>

            <div class="sheet">
              <skill-road :nodes="nodes" />
            </div>

            <p class="view__sub" v-if="gaps.length">
              Приоритетные пробелы:
              <template v-for="(g, i) in gaps" :key="g.code"><router-link class="text-link" :to="g.to">{{ g.title }}</router-link>{{ i < gaps.length - 1 ? ', ' : '' }}</template>
            </p>
            <p class="view__sub" v-else>Пробелов нет: все нужные навыки освоены.</p>

            <div class="view__actions">
              <router-link class="btn btn-primary" to="/plan">{{ active.data || data.readiness === 100 ? 'Открыть план' : 'Выбрать темп' }}</router-link>
            </div>
          </template>
        </div>
      </main>
    `,
  };
})();
