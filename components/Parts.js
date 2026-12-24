(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const STEPS = ['Направление', 'Оценка', 'Карта', 'Темп', 'План'];

  // Первое прохождение завершается отметкой первого шага плана.
  const FlowSteps = {
    name: 'FlowSteps',
    props: { current: { type: Number, required: true } },
    setup(props) {
      const active = window.SkillPathStore.activePlan;
      Vue.onMounted(() => {
        if (!active.loaded) window.SkillPathStore.loadActivePlan();
      });
      return {
        STEPS,
        visible: Vue.computed(() => active.loaded && (!active.data ||
          (props.current === 4 && (active.data.daily_progress?.done ?? active.data.progress.steps_done) === 0))),
      };
    },
    template: `
      <ol class="flow" v-if="visible" aria-label="Шаги первого прохода">
        <li v-for="(s, i) in STEPS" :key="s" :class="{ 'is-done': i < current, 'is-current': i === current }" :aria-current="i === current ? 'step' : null">{{ s }}</li>
      </ol>
    `,
  };

  // Состояние по центру без рамки: пусто, готово, ошибка.
  const StateBlock = {
    name: 'StateBlock',
    components: { Icon: window.SkillPathIcons.Icon },
    props: {
      icon: { type: String, required: true },
      title: { type: String, required: true },
      text: { type: String, default: '' },
      tone: { type: String, default: '' },
    },
    template: `
      <section class="state" :class="tone ? 'state--' + tone : ''" :role="tone === 'error' ? 'alert' : 'status'">
        <span class="state__icon" :class="'state__icon--' + icon" aria-hidden="true"><Icon :name="icon" /></span>
        <h2 class="state__title">{{ title }}</h2>
        <p class="state__text" v-if="text">{{ text }}</p>
        <div class="state__actions" v-if="$slots.default"><slot></slot></div>
      </section>
    `,
  };

  const R = 52;
  const C = 2 * Math.PI * R;

  const Gauge = {
    name: 'Gauge',
    props: { value: { type: Number, default: null }, label: { type: String, required: true } },
    setup(props) {
      // Для кругового индикатора округляем значение и ограничиваем его диапазоном от 0 до 100.
      const pct = Vue.computed(() => (props.value === null ? 0 : Math.max(0, Math.min(100, Math.round(props.value)))));
      return { pct, R, dash: Vue.computed(() => (C * pct.value) / 100 + ' ' + C) };
    },
    template: `
      <div class="gauge" role="img" :aria-label="label + ': ' + (value === null ? 'нет данных' : pct + '%')">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle class="gauge__track" cx="60" cy="60" :r="R" />
          <circle v-if="pct > 0" class="gauge__fill" cx="60" cy="60" :r="R" :stroke-dasharray="dash" transform="rotate(-90 60 60)" />
        </svg>
        <span class="gauge__value" aria-hidden="true">{{ value === null ? '-' : pct + '%' }}</span>
      </div>
    `,
  };

  const STATE_TEXT = { mastered: 'освоено', in_progress: 'в процессе', gap: 'пробел', not_required: 'не требуется' };
  const ROW = 124;

  // ПЛ4: карта навыков - извилистая дорога с узлами; на узком экране идёт сверху вниз.
  const SkillRoad = {
    name: 'SkillRoad',
    props: { nodes: { type: Array, required: true } },
    setup(props) {
      const query = window.matchMedia('(max-width: 899px)');
      const narrow = Vue.ref(query.matches);
      const onChange = (e) => { narrow.value = e.matches; };
      Vue.onMounted(() => query.addEventListener('change', onChange));
      Vue.onBeforeUnmount(() => query.removeEventListener('change', onChange));

      const layout = Vue.computed(() => {
        const n = props.nodes.length;
        const cols = narrow.value ? 1 : 4;
        const rows = Math.max(1, Math.ceil(n / cols));
        const height = rows * (narrow.value ? 84 : ROW);
        const points = props.nodes.map((node, i) => {
          const row = Math.floor(i / cols);
          const col = i % cols;
          const x = narrow.value ? (i % 2 ? 34 : 10) : ((row % 2 ? cols - 1 - col : col) + 0.5) * (100 / cols);
          const wave = narrow.value ? 0 : col % 2 ? -5 : 5;
          return { ...node, row, x, y: ((row + 0.5) * (100 / rows)) + wave / rows };
        });
        let path = '';
        points.forEach((p, i) => {
          if (!i) { path = 'M' + p.x + ' ' + p.y; return; }
          const q = points[i - 1];
          if (narrow.value) {
            const mid = (q.y + p.y) / 2;
            path += ' C' + q.x + ' ' + mid + ' ' + p.x + ' ' + mid + ' ' + p.x + ' ' + p.y;
          } else if (p.row === q.row) {
            const mid = (q.x + p.x) / 2;
            path += ' C' + mid + ' ' + q.y + ' ' + mid + ' ' + p.y + ' ' + p.x + ' ' + p.y;
          } else {
            const out = q.x > 50 ? q.x + 14 : q.x - 14;
            path += ' C' + out + ' ' + q.y + ' ' + out + ' ' + p.y + ' ' + p.x + ' ' + p.y;
          }
        });
        return { points, path, height };
      });
      return { layout, narrow, STATE_TEXT };
    },
    template: `
      <div class="road" :class="{ 'road--tall': narrow }" :style="{ height: layout.height + 'px' }">
        <svg class="road__line" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path :d="layout.path" /></svg>
        <ol class="road__nodes">
          <li v-for="p in layout.points" :key="p.code" :class="'is-' + p.status" :style="{ left: p.x + '%', top: p.y + '%' }">
            <router-link class="road__node" :to="p.to" :aria-label="p.title + ': ' + STATE_TEXT[p.status] + ', уровень ' + p.level + (p.required ? ' из ' + p.required : '')">
              <i aria-hidden="true"></i>
              <span><b>{{ p.title }}</b><small>{{ STATE_TEXT[p.status] }}</small></span>
            </router-link>
          </li>
        </ol>
      </div>
    `,
  };

  Object.assign(window.SkillPathComponents, { FlowSteps, StateBlock, Gauge, SkillRoad });
})();
