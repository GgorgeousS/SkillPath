(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const R = 52;
  const C = 2 * Math.PI * R;

  // Кольцо процента (готовность, выполнение плана).
  const DashRing = {
    name: 'DashRing',
    props: {
      value: { type: Number, default: 0 },
      label: { type: String, default: '' },
      aria: { type: String, default: '' },
    },
    setup(props) {
      const pct = Vue.computed(() => Math.max(0, Math.min(100, Math.round(props.value || 0))));
      const dash = Vue.computed(() => (C * pct.value) / 100 + ' ' + C);
      return { pct, dash, R };
    },
    template: `
      <div class="ring" role="img" :aria-label="(aria || label) + ': ' + pct + '%'">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle class="ring__track" cx="60" cy="60" :r="R" />
          <circle v-if="pct > 0" class="ring__fill" cx="60" cy="60" :r="R" :stroke-dasharray="dash" transform="rotate(-90 60 60)" />
        </svg>
        <div class="ring__center" aria-hidden="true">
          <span class="ring__value">{{ pct }}<small>%</small></span>
          <span class="ring__label">{{ label }}</span>
        </div>
      </div>
    `,
  };

  // Кольцевая диаграмма: сегменты { key, label, value }, цвет - класс donut__seg--<key>; между сегментами зазор 2 px.
  const DashDonut = {
    name: 'DashDonut',
    props: {
      segments: { type: Array, required: true },
      caption: { type: String, default: '' },
    },
    setup(props) {
      const total = Vue.computed(() => props.segments.reduce((a, s) => a + s.value, 0));
      const arcs = Vue.computed(() => {
        const gap = props.segments.filter((s) => s.value > 0).length > 1 ? 2.5 : 0;
        let offset = 0;
        return props.segments
          .filter((s) => s.value > 0)
          .map((s) => {
            const len = total.value ? (C * s.value) / total.value : 0;
            const arc = { ...s, dash: Math.max(len - gap, 0.5) + ' ' + C, offset: -offset };
            offset += len;
            return arc;
          });
      });
      return { total, arcs, R };
    },
    template: `
      <div class="donut">
        <div class="donut__chart">
          <svg viewBox="0 0 120 120" role="img" :aria-label="caption + ': ' + segments.map(s => s.label + ' ' + s.value).join(', ')">
            <circle class="donut__track" cx="60" cy="60" :r="R" />
            <circle v-for="a in arcs" :key="a.key" class="donut__seg" :class="'donut__seg--' + a.key"
              cx="60" cy="60" :r="R" :stroke-dasharray="a.dash" :stroke-dashoffset="a.offset" transform="rotate(-90 60 60)">
              <title>{{ a.label }}: {{ a.value }}</title>
            </circle>
          </svg>
          <div class="donut__center" aria-hidden="true">
            <span class="donut__value">{{ total }}</span>
            <span class="donut__label">{{ caption }}</span>
          </div>
        </div>
        <ul class="donut__legend">
          <li v-for="s in segments" :key="s.key">
            <span class="dot" :class="'dot--' + s.key" aria-hidden="true"></span>
            <span class="donut__name">{{ s.label }}</span>
            <strong>{{ s.value }}</strong>
          </li>
        </ul>
      </div>
    `,
  };

  // Плитка показателя: иконка, значение, подпись, мини-полоса доли.
  const StatTile = {
    name: 'StatTile',
    components: { Icon: window.SkillPathIcons.Icon },
    props: {
      icon: { type: String, required: true },
      value: { type: [String, Number], required: true },
      label: { type: String, required: true },
      sub: { type: String, default: '' },
      tone: { type: String, default: '' },
      share: { type: Number, default: -1 },
    },
    template: `
      <article class="tile" :class="tone ? 'tile--' + tone : ''">
        <div class="tile__top">
          <span class="tile__icon"><Icon :name="icon" /></span>
          <slot name="badge"></slot>
        </div>
        <div class="tile__value">{{ value }}</div>
        <div class="tile__label">{{ label }}</div>
        <div class="tile__sub" v-if="sub">{{ sub }}</div>
        <div class="tile__bar" v-if="share >= 0" aria-hidden="true"><i :style="{ width: share + '%' }"></i></div>
      </article>
    `,
  };

  Object.assign(window.SkillPathComponents, { DashRing, DashDonut, StatTile });
})();
