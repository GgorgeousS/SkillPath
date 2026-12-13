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
  const STATUS_ORDER = ['mastered', 'in_progress', 'gap', 'not_required'];
  const STATUS_ICON = { mastered: 'circle-check', in_progress: 'circle-dot', gap: 'circle-alert', not_required: 'circle-minus' };
  const when = (iso, opts) => new Date(iso).toLocaleDateString('ru-RU', opts || { dateStyle: 'medium' });

  // ПЛ4: карта навыков и готовности по последней завершённой оценке (GET /api/skill-map).
  window.SkillPathComponents.Roadmap = {
    name: 'Roadmap',
    components: {
      Icon: window.SkillPathIcons.Icon,
      DashRing: window.SkillPathComponents.DashRing,
      DashDonut: window.SkillPathComponents.DashDonut,
      StatTile: window.SkillPathComponents.StatTile,
    },
    setup() {
      const router = VueRouter.useRouter();
      const D = window.SkillPathDirections;
      const map = SkillPathStore.skillMap;
      Vue.onMounted(SkillPathStore.loadSkillMap);

      const data = Vue.computed(() => map.data);
      const noDirection = Vue.computed(() => !!(map.error && map.error.status === 409));
      const hasMap = Vue.computed(() => !!(data.value && data.value.assessment));
      const readiness = Vue.computed(() => (hasMap.value ? data.value.readiness : null));
      const positionTitle = Vue.computed(() => (data.value && data.value.position ? data.value.position.title : 'Джун'));
      const assessedAt = Vue.computed(() => (hasMap.value ? when(data.value.assessment.completed_at) : ''));

      const skills = Vue.computed(() => (hasMap.value ? data.value.sections.flatMap((s) => s.skills) : []));
      const required = Vue.computed(() => skills.value.filter((s) => s.required_level > 0));
      const count = (st) => skills.value.filter((s) => s.status === st).length;
      const counts = Vue.computed(() => Object.fromEntries(STATUS_ORDER.map((st) => [st, count(st)])));
      const share = (n) => (required.value.length ? Math.round((n / required.value.length) * 100) : 0);
      const mandatoryGaps = Vue.computed(() => required.value.filter((s) => s.mandatory && s.level < s.required_level).length);
      const donut = Vue.computed(() => STATUS_ORDER.map((k) => ({ key: k, label: STATUS_TEXT[k], value: counts.value[k] })));

      const history = Vue.computed(() =>
        hasMap.value ? data.value.history.slice(-6).map((h) => ({ ...h, when: when(h.completed_at, { day: 'numeric', month: 'short' }) })) : []
      );
      const delta = Vue.computed(() => {
        const h = data.value && hasMap.value ? data.value.history : [];
        return h.length > 1 ? h[h.length - 1].readiness - h[h.length - 2].readiness : null;
      });

      const readinessText = Vue.computed(() => {
        const r = readiness.value;
        if (r === null) return 'Для позиции не заданы требования, обратитесь в поддержку.';
        if (r >= 75) return 'Вы близки к позиции: закрепите слабые места и переходите к практике.';
        if (r >= 40) return 'Хорошая база: закройте приоритетные пробелы, и позиция станет реальной.';
        return 'Начните с приоритетных пробелов - они дают больше всего к готовности.';
      });

      const headline = Vue.computed(() => {
        const r = readiness.value;
        const pos = '«' + positionTitle.value + '»';
        if (r === null) return 'Готовность к позиции ' + pos;
        if (r >= 75) return 'Вы близки к позиции ' + pos;
        if (r >= 40) return 'Хорошая база для позиции ' + pos;
        return 'Начало пути к позиции ' + pos;
      });

      const materialsLink = (s) => ({ path: '/knowledge', query: { q: s.title } });
      const levelCells = (s) => [1, 2, 3].map((i) => ({ on: i <= s.level, req: i <= s.required_level }));
      const skillHint = (s) => s.title + ': уровень ' + s.level + (s.required_level ? ' из ' + s.required_level : '') + ', ' + STATUS_TEXT[s.status].toLowerCase();

      return {
        STATUS_TEXT, STATUS_ORDER, STATUS_ICON,
        title: Vue.computed(() => (data.value ? data.value.direction.title : D.title(SkillPathStore.currentDirection()))),
        map, data, noDirection, hasMap, readiness, readinessText, headline, positionTitle, assessedAt,
        skills, required, counts, share, mandatoryGaps, donut, history, delta,
        materialsLink, levelCells, skillHint,
        reload: SkillPathStore.loadSkillMap,
        toPlan: () => router.push('/plan'),
        toSkills: () => router.push('/skills'),
      };
    },
    template: `
      <main class="page dash" id="main">
        <header class="dash__head">
          <div class="dash__titles">
            <span class="dash__eyebrow">Шаг 2 из 4</span>
            <h1 class="dash__title">Карта навыков</h1>
            <p class="dash__sub" v-if="hasMap">{{ title }} - оценка от {{ assessedAt }} - позиция «{{ positionTitle }}»</p>
            <p class="dash__sub" v-else>Сильные стороны, пробелы и процент готовности по последней оценке</p>
          </div>
          <div class="dash__actions" v-if="hasMap">
            <button type="button" class="pill" @click="toSkills"><Icon name="rotate-ccw" />Оценить заново</button>
            <router-link class="pill pill--dark" to="/knowledge"><Icon name="book-open" />База знаний</router-link>
          </div>
        </header>

        <div v-if="map.loading && !data" class="card dash-note" role="status">Загружаем карту навыков…</div>

        <div v-else-if="noDirection" class="card dash-note" role="alert">
          <p><strong>Направление не выбрано.</strong> Карта навыков строится по оценке целевого направления.</p>
          <div class="dash__actions">
            <router-link class="pill pill--dark" to="/survey">Выбрать направление</router-link>
            <router-link class="pill" to="/compare">Каталог направлений</router-link>
          </div>
        </div>

        <div v-else-if="map.error" class="card dash-note" role="alert">
          <p>Не удалось загрузить карту навыков: {{ map.error.message }}</p>
          <div class="dash__actions"><button type="button" class="pill" @click="reload">Повторить</button></div>
        </div>

        <div v-else-if="data && !hasMap" class="card dash-note" role="status">
          <p><strong>Карта навыков строится по завершённой оценке.</strong>
            {{ data.in_progress ? 'Оценка начата - завершите её, чтобы увидеть карту и процент готовности.' : 'Оцените навыки направления «' + title + '», чтобы увидеть сильные стороны и пробелы.' }}</p>
          <div class="dash__actions">
            <button type="button" class="pill pill--dark" @click="toSkills">{{ data.in_progress ? 'Продолжить оценку' : 'Пройти оценку навыков' }}</button>
          </div>
        </div>

        <template v-if="hasMap">
          <div class="dash-grid dash-grid--hero">
            <section class="card hero" aria-labelledby="map-hero-title">
              <div class="hero__body">
                <span class="hero__chip"><i aria-hidden="true"></i>{{ title }}</span>
                <h2 class="hero__title" id="map-hero-title">
{{ headline }}
                </h2>
                <p class="hero__text">{{ readinessText }}</p>
                <dl class="hero__stats">
                  <div><dt>Навыков в направлении</dt><dd>{{ skills.length }}</dd></div>
                  <div><dt>Нужны для позиции</dt><dd>{{ required.length }}</dd></div>
                  <div><dt>Обязательных пробелов</dt><dd>{{ mandatoryGaps }}</dd></div>
                </dl>
                <div class="hero__actions">
                  <button type="button" class="pill pill--light" @click="toPlan">Сформировать план<Icon name="arrow-up-right" /></button>
                  <router-link v-if="data.priority_gaps.length" class="pill pill--outline" :to="materialsLink(data.priority_gaps[0])">Материалы: {{ data.priority_gaps[0].title }}</router-link>
                </div>
              </div>
              <dash-ring v-if="readiness !== null" class="hero__ring" :value="readiness" label="готовность" :aria="'Готовность к позиции ' + positionTitle" />
            </section>

            <section class="card trend" aria-labelledby="map-trend-title">
              <div class="card__head">
                <div>
                  <h2 class="card__title" id="map-trend-title">Динамика готовности</h2>
                  <p class="card__sub">По завершённым оценкам направления</p>
                </div>
                <span v-if="delta !== null" class="delta" :class="delta >= 0 ? 'delta--up' : 'delta--down'">
                  <Icon name="trending-up" />{{ delta > 0 ? '+' : '' }}{{ delta }} п.п.
                </span>
              </div>
              <ol class="cols" v-if="history.length > 1" aria-label="Готовность по датам оценок">
                <li v-for="(h, i) in history" :key="h.id" :class="{ 'is-last': i === history.length - 1 }" :title="h.when + ': ' + h.readiness + '%'">
                  <span class="cols__val">{{ h.readiness }}%</span>
                  <span class="cols__track"><span class="cols__bar" :style="{ height: Math.max(h.readiness, 2) + '%' }"></span></span>
                  <span class="cols__date">{{ h.when }}</span>
                </li>
              </ol>
              <div v-else class="trend__empty">
                <Icon name="trending-up" />
                <p>Пройдите оценку ещё раз после обучения - здесь появится рост готовности.</p>
              </div>
            </section>
          </div>

          <div class="dash-grid dash-grid--tiles">
            <stat-tile v-for="st in STATUS_ORDER" :key="st" :icon="STATUS_ICON[st]" :tone="st"
              :value="counts[st]" :label="STATUS_TEXT[st]"
              :sub="st === 'not_required' ? 'для позиции «' + positionTitle + '»' : 'из ' + required.length + ' нужных навыков'"
              :share="st === 'not_required' ? -1 : share(counts[st])" />
          </div>

          <div class="dash-grid dash-grid--wide">
            <section class="card" aria-labelledby="map-skills-title">
              <div class="card__head">
                <div>
                  <h2 class="card__title" id="map-skills-title">Навыки по разделам</h2>
                  <p class="card__sub">Закрашено - ваш уровень, рамка - требуемый (уровни 1-3)</p>
                </div>
              </div>
              <div class="legend" aria-label="Обозначения">
                <span v-for="st in STATUS_ORDER" :key="st"><span class="dot" :class="'dot--' + st" aria-hidden="true"></span>{{ STATUS_TEXT[st] }}</span>
              </div>
              <section v-for="sec in data.sections" :key="sec.title" class="skills">
                <h3 class="skills__section">{{ sec.title }}</h3>
                <ul>
                  <li v-for="s in sec.skills" :key="s.code" class="skill" :class="'is-' + s.status" :title="skillHint(s)">
                    <span class="skill__name">{{ s.title }}<span v-if="s.mandatory && s.required_level" class="skill__req" title="Обязательный для позиции">обяз.</span></span>
                    <span class="lvlbar" role="img" :aria-label="skillHint(s)">
                      <i v-for="(c, i) in levelCells(s)" :key="i" :class="{ 'is-on': c.on, 'is-req': c.req }"></i>
                    </span>
                    <span class="skill__lvl">{{ s.level }}<template v-if="s.required_level"> / {{ s.required_level }}</template></span>
                    <span class="status" :class="'status--' + s.status"><Icon :name="STATUS_ICON[s.status]" />{{ STATUS_TEXT[s.status] }}</span>
                  </li>
                </ul>
              </section>
            </section>

            <section class="card" aria-labelledby="map-share-title">
              <div class="card__head">
                <div>
                  <h2 class="card__title" id="map-share-title">Статусы навыков</h2>
                  <p class="card__sub">Все навыки направления</p>
                </div>
              </div>
              <dash-donut :segments="donut" caption="навыков" />
            </section>
          </div>

          <section class="dash-block" aria-labelledby="map-gaps-title">
            <div class="dash-block__head">
              <h2 class="card__title" id="map-gaps-title">Приоритетные пробелы</h2>
              <p class="card__sub">Сначала навыки с большим весом и разрывом до требуемого уровня</p>
            </div>
            <div v-if="data.priority_gaps.length" class="dash-grid dash-grid--cards">
              <article v-for="(g, i) in data.priority_gaps" :key="g.code" class="card gap">
                <div class="gap__top">
                  <span class="gap__rank" :class="'gap__rank--' + (g.level ? 'in_progress' : 'gap')">{{ i + 1 }}</span>
                  <span v-if="g.mandatory" class="gap__tag">Обязательный</span>
                </div>
                <h3 class="gap__title">{{ g.title }}</h3>
                <p class="gap__sub">{{ g.level ? 'Есть база, нужно подтянуть' : 'Навык ещё не изучен' }}</p>
                <div class="gap__foot">
                  <span class="gap__lvl">Уровень <strong>{{ g.level }} → {{ g.required_level }}</strong></span>
                  <router-link class="gap__link" :to="materialsLink(g)">Материалы<Icon name="chevron-right" /></router-link>
                </div>
              </article>
            </div>
            <div v-else class="card dash-note dash-note--ok" role="status"><Icon name="circle-check" />Пробелов нет: все навыки освоены до требуемого уровня.</div>
          </section>
        </template>
      </main>
    `,
  };
})();
