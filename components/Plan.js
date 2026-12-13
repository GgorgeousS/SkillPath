(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  // Темп - часы в неделю (ПЛ5 п. 2); срок плана считает PlanBuilder на сервере.
  const MIN_PACE = 2;
  const MAX_PACE = 40;
  const PACES = [
    { key: 'light', label: 'Спокойный', hours: 5 },
    { key: 'normal', label: 'Средний', hours: 10 },
    { key: 'intensive', label: 'Интенсивный', hours: 20 },
  ];
  // Темп шаблонного плана до 4.1 - как подсказка для первого построения.
  const LEGACY_PACE = { light: 5, normal: 10, intensive: 20 };
  const TYPE_TEXT = { article: 'Статья', course: 'Курс', video: 'Видео', documentation: 'Документация' };
  const LEVEL_TEXT = { 0: 'нет', 1: 'базовые знания', 2: 'применяю на практике', 3: 'уверенно владею' };

  function plural(n, one, few, many) {
    const m10 = n % 10;
    const m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }
  function fmtDate(iso) {
    if (!iso) return '-';
    return window.SkillPathTime.formatDate(iso, { day: 'numeric', month: 'long', year: 'numeric' })
      .replace(/\s*г\.$/, '');
  }
  function fmtShort(iso) {
    if (!iso) return '-';
    return window.SkillPathTime.formatDate(iso, {});
  }
  function weeksText(n) {
    return n + ' ' + plural(n, 'неделя', 'недели', 'недель');
  }
  function hoursText(n) {
    return n + ' ' + plural(n, 'час', 'часа', 'часов');
  }

  function parsePace(raw) {
    const s = String(raw).trim();
    if (!/^\d+$/.test(s)) return null;
    const n = Number(s);
    return n >= MIN_PACE && n <= MAX_PACE ? n : null;
  }
  // А4: соседние шаги можно поменять, если ни один не зависит от другого; окончательно порядок проверяет сервер.
  function moveBlock(steps, i, dir) {
    const s = steps[i];
    const j = i + dir;
    if (j < 0 || j >= steps.length) return dir < 0 ? 'Шаг и так первый' : 'Шаг и так последний';
    const n = steps[j];
    if (dir < 0 && s.prerequisites.includes(n.skill.code)) return 'Нельзя выше: сначала нужен «' + n.skill.title + '»';
    if (dir > 0 && n.prerequisites.includes(s.skill.code)) return 'Нельзя ниже: «' + n.skill.title + '» от него зависит';
    return '';
  }
  function moveLabel(steps, i, dir) {
    const why = moveBlock(steps, i, dir);
    const what = (dir < 0 ? 'Поднять' : 'Опустить') + ' шаг «' + steps[i].skill.title + '»';
    return why ? what + ' - ' + why.charAt(0).toLowerCase() + why.slice(1) : what;
  }
  function swapped(steps, i, dir) {
    const out = steps.slice();
    [out[i], out[i + dir]] = [out[i + dir], out[i]];
    return out;
  }

  window.SkillPathPlanView = {
    fmtDate, fmtShort, weeksText, hoursText, plural, TYPE_TEXT, LEVEL_TEXT,
    PACES, MIN_PACE, MAX_PACE, parsePace, moveBlock, moveLabel, swapped,
  };

  window.SkillPathComponents.Plan = {
    name: 'Plan',
    components: { Icon: window.SkillPathIcons.Icon, StatTile: window.SkillPathComponents.StatTile },
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const auth = SkillPathAuth.auth;
      const D = window.SkillPathDirections;
      const active = SkillPathStore.activePlan;

      const direction = Vue.computed(() => SkillPathStore.currentDirection());
      const positions = Vue.computed(() => ((D.info(direction.value) || {}).positions || []).map((p) => ({ code: p.code, title: p.title })));

      function initialPace() {
        if (active.data) return active.data.pace;
        if (auth.user && auth.user.study_pace) return auth.user.study_pace;
        if (state.plan && state.plan.saved_at && LEGACY_PACE[state.plan.pace]) return LEGACY_PACE[state.plan.pace];
        return 10;
      }
      const paceInput = Vue.ref(String(initialPace()));
      const position = Vue.ref((active.data && active.data.position.code) || (auth.user && auth.user.target_position) || 'junior');
      const paceValue = Vue.computed(() => parsePace(paceInput.value));
      const paceError = Vue.computed(() => (paceValue.value === null ? 'Темп - от ' + MIN_PACE + ' до ' + MAX_PACE + ' часов в неделю' : ''));
      const presetKey = Vue.computed(() => {
        const p = PACES.find((x) => x.hours === paceValue.value);
        return p ? p.key : 'custom';
      });

      const view = Vue.reactive({ loading: false, plan: null, ready: null, error: '', blocked: '', orderNote: '' });
      const order = Vue.ref(null); // А4: коды шагов в выбранном порядке; null - порядок F4
      const confirmReplace = Vue.ref(null);
      const saving = Vue.ref(false);
      const saveError = Vue.ref('');

      let previewRequest = 0;
      async function build() {
        confirmReplace.value = null;
        saveError.value = '';
        if (paceValue.value === null) return; // А1: поле подсвечено, запрос не отправляем
        const my = ++previewRequest;
        view.loading = true;
        const res = await window.SkillPathAPI.previewPlan({ pace: paceValue.value, position: position.value, order: order.value });
        if (my !== previewRequest) return;
        view.loading = false;
        view.error = '';
        view.blocked = '';
        if (res.error) {
          const d = res.error.detail;
          if (d && d.code === 'invalid_order') {
            order.value = null;
            view.orderNote = d.reason === 'steps_changed' ? d.message + ' - показан рекомендуемый порядок' : d.message;
            return build();
          }
          view.plan = null;
          view.ready = null;
          if (d && d.code === 'assessment_required') view.blocked = 'assessment';
          else if (res.error.status === 409) view.blocked = 'direction';
          else view.error = res.error.message;
          return;
        }
        view.ready = res.data.status === 'ready' ? res.data : null;
        view.plan = res.data.status === 'plan' ? res.data.plan : null;
      }

      let timer = null;
      Vue.watch([paceInput, position], () => {
        clearTimeout(timer);
        timer = setTimeout(build, 300);
      });
      Vue.watch(position, () => {
        order.value = null;
        view.orderNote = '';
      });
      Vue.onMounted(async () => {
        if (!active.loaded) await SkillPathStore.loadActivePlan();
        if (active.data) {
          paceInput.value = String(active.data.pace);
          position.value = active.data.position.code;
        }
        build();
      });
      Vue.onBeforeUnmount(() => clearTimeout(timer));

      function choosePreset(p) {
        paceInput.value = String(p.hours);
      }
      const stepBlock = (i, dir) => moveBlock(view.plan.steps, i, dir);
      const stepLabel = (i, dir) => moveLabel(view.plan.steps, i, dir);
      function move(i, dir) {
        if (!view.plan || stepBlock(i, dir)) return;
        const steps = swapped(view.plan.steps, i, dir);
        view.plan.steps = steps;
        order.value = steps.map((s) => s.skill.code);
        view.orderNote = '';
        clearTimeout(timer);
        build();
      }
      function resetOrder() {
        order.value = null;
        view.orderNote = '';
        build();
      }

      function acceptNext() {
        if (view.ready && view.ready.next_position) position.value = view.ready.next_position.code;
      }

      async function save(replace) {
        if (!view.plan || paceValue.value === null || saving.value) return;
        saving.value = true;
        saveError.value = '';
        const res = await window.SkillPathAPI.savePlan({ pace: paceValue.value, position: position.value, replace: !!replace, order: order.value });
        saving.value = false;
        if (res.error) {
          const d = res.error.detail;
          if (d && d.code === 'active_plan_exists') {
            confirmReplace.value = d.active_plan;
            return;
          }
          if (d && d.code === 'invalid_order') {
            order.value = null;
            view.orderNote = d.message + ' - показан рекомендуемый порядок, проверьте план и сохраните снова';
            build();
            return;
          }
          saveError.value = res.error.message;
          return;
        }
        confirmReplace.value = null;
        SkillPathStore.setActivePlan(res.data);
        SkillPathStore.logEvent('plan', 'Сохранён карьерный план: позиция «' + res.data.position.title + '», ' + res.data.pace + ' ч в неделю');
        if (auth.user) Object.assign(auth.user, { study_pace: res.data.pace, target_position: res.data.position.code });
        router.push('/progress');
      }

      const stats = Vue.computed(() => {
        const p = view.plan;
        if (!p) return null;
        const optional = p.steps.filter((s) => s.optional).length;
        return {
          weeks: weeksText(p.weeks),
          target: fmtShort(p.target_date),
          hours: p.total_hours,
          steps: p.steps.length,
          optional,
          noMaterials: p.steps.filter((s) => !s.materials.length).length,
        };
      });

      return {
        PACES, MIN_PACE, MAX_PACE, TYPE_TEXT, LEVEL_TEXT,
        positions, position, paceInput, paceValue, paceError, presetKey, choosePreset,
        view, stats, active, confirmReplace, saving, saveError,
        build, save, acceptNext, fmtDate, hoursText, stepBlock, stepLabel, move, resetOrder,
        cancelReplace: () => (confirmReplace.value = null),
        goSkills: () => router.push('/skills'),
        goMap: () => router.push('/roadmap'),
      };
    },
    template: `
      <main class="page dash" id="main">
        <header class="dash__head">
          <div class="dash__titles">
            <span class="dash__eyebrow">Шаг 3 из 4</span>
            <h1 class="dash__title">Карьерный план</h1>
            <p class="dash__sub">План строится по последней оценке навыков: сначала навыки, на которых держатся другие, затем самые важные пробелы. Срок зависит от темпа.</p>
          </div>
          <div class="dash__actions" v-if="view.plan">
            <button type="button" class="pill pill--dark" :disabled="saving || !!paceError" @click="save(false)"><Icon name="circle-check" />Сохранить план</button>
          </div>
        </header>

        <div v-if="view.blocked === 'assessment'" class="card dash-note" role="alert">
          <p><strong>Сначала пройдите оценку навыков.</strong> План строится по завершённой оценке: так мы узнаем, какие навыки уже есть.</p>
          <div class="dash__actions"><button type="button" class="pill pill--dark" @click="goSkills"><Icon name="clipboard-check" />Оценить навыки</button></div>
        </div>
        <div v-else-if="view.blocked === 'direction'" class="card dash-note" role="alert">
          <p><strong>Направление не выбрано.</strong> Выберите направление и оцените навыки - после этого можно построить план.</p>
          <div class="dash__actions"><router-link class="pill pill--dark" to="/survey">Выбрать направление</router-link></div>
        </div>

        <template v-else>
          <section class="card card--strong" aria-labelledby="plan-params-title">
            <div class="card__head">
              <div>
                <h2 class="card__title" id="plan-params-title">Цель и темп</h2>
                <p class="card__sub">Сколько часов в неделю вы готовы уделять учёбе - от {{ MIN_PACE }} до {{ MAX_PACE }}</p>
              </div>
            </div>

            <div class="plan-params">
              <div class="plan-params__group" v-if="positions.length > 1" role="radiogroup" aria-label="Целевая позиция">
                <span class="label">Позиция</span>
                <div class="choices choices--compact">
                  <label class="choice" v-for="p in positions" :key="p.code" :class="{ 'is-active': position === p.code }">
                    <input class="choice__input" type="radio" name="position" :value="p.code" v-model="position" />
                    <span class="choice__body"><span class="choice__title">{{ p.title }}</span></span>
                  </label>
                </div>
              </div>

              <div class="plan-params__group" role="radiogroup" aria-label="Темп обучения">
                <span class="label">Темп</span>
                <div class="choices">
                  <label class="choice" v-for="p in PACES" :key="p.key" :class="{ 'is-active': presetKey === p.key }">
                    <input class="choice__input" type="radio" name="pace" :checked="presetKey === p.key" @change="choosePreset(p)" />
                    <span class="choice__body">
                      <span class="choice__title">{{ p.label }}</span>
                      <span class="choice__desc">{{ p.hours }} ч в неделю</span>
                    </span>
                  </label>
                  <label class="choice choice--input" :class="{ 'is-active': presetKey === 'custom', 'is-invalid': paceError }">
                    <span class="choice__body">
                      <span class="choice__title">Свой темп</span>
                      <span class="pace-input">
                        <input class="input" type="number" inputmode="numeric" :min="MIN_PACE" :max="MAX_PACE" step="1"
                          v-model="paceInput" :aria-invalid="paceError ? 'true' : 'false'" aria-describedby="plan-pace-hint" aria-label="Часов в неделю" />
                        <span class="choice__desc">ч в неделю</span>
                      </span>
                    </span>
                  </label>
                </div>
                <p id="plan-pace-hint" class="field-error" role="alert" v-if="paceError">{{ paceError }}</p>
              </div>
            </div>
          </section>

          <div v-if="view.error" class="card dash-note" role="alert">
            <p>Не удалось построить план: {{ view.error }}</p>
            <div class="dash__actions"><button type="button" class="pill" @click="build">Повторить</button></div>
          </div>

          <section v-else-if="view.ready" class="card dash-note" role="status" aria-labelledby="plan-ready-title">
            <div class="dash-note--ok"><Icon name="circle-check" /><h2 class="card__title" id="plan-ready-title">Вы готовы к позиции «{{ view.ready.position.title }}»</h2></div>
            <p v-if="view.ready.next_position">Пробелов для этой позиции нет. Построить план к следующей позиции - «{{ view.ready.next_position.title }}»?</p>
            <p v-else>Пробелов нет - вы достигли самой высокой позиции направления. Закрепляйте навыки на проектах.</p>
            <div class="dash__actions">
              <button v-if="view.ready.next_position" type="button" class="pill pill--dark" @click="acceptNext">Построить план к позиции «{{ view.ready.next_position.title }}»</button>
              <button type="button" class="pill" @click="goMap">Не сейчас</button>
            </div>
          </section>

          <template v-else-if="view.plan">
            <div class="dash-grid dash-grid--tiles" aria-live="polite">
              <stat-tile icon="calendar" tone="in_progress" :value="stats.weeks" label="Срок плана" :sub="view.plan.pace + ' ч в неделю'" />
              <stat-tile icon="target" tone="accent" :value="stats.target" label="Дата цели" :sub="'позиция «' + view.plan.position.title + '»'" />
              <stat-tile icon="clock" tone="in_progress" :value="stats.hours" label="Часов всего" sub="сумма по шагам" />
              <stat-tile icon="list-checks" tone="mastered" :value="stats.steps" label="Шагов" :sub="stats.optional ? 'из них необязательных: ' + stats.optional : 'все обязательные'" />
            </div>

            <div v-if="active.data && active.data.status === 'active' && !confirmReplace" class="card dash-note" role="note">
              <p>У вас уже есть активный план от {{ fmtDate(active.data.created_at) }} (позиция «{{ active.data.position.title }}», {{ active.data.pace }} ч в неделю). При сохранении мы спросим, заменить ли его.</p>
            </div>

            <section class="card card--strong" aria-labelledby="plan-steps-title">
              <div class="card__head card__head--wrap">
                <div>
                  <h2 class="card__title" id="plan-steps-title">Шаги плана</h2>
                  <p class="card__sub">По порядку изучения. Срок - когда шаг будет пройден при выбранном темпе</p>
                </div>
                <button v-if="view.plan.custom_order" type="button" class="link-btn" @click="resetOrder"><Icon name="rotate-ccw" />Вернуть рекомендуемый порядок</button>
              </div>
              <p class="psteps__hint" v-if="stats.optional"><Icon name="info" />Необязательные шаги можно поднять или опустить - сроки шагов пересчитаются. Дата цели зависит только от темпа.</p>
              <p class="field-error" role="alert" v-if="view.orderNote">{{ view.orderNote }}</p>
              <ol class="psteps">
                <li v-for="(s, i) in view.plan.steps" :key="s.skill.code" class="pstep" :class="{ 'is-optional': s.optional }">
                  <span class="pstep__num" aria-hidden="true">{{ i + 1 }}</span>
                  <div class="pstep__body">
                    <div class="pstep__head">
                      <h3 class="pstep__title">{{ s.skill.title }}</h3>
                      <span class="status status--not_required" v-if="s.optional">необязательный</span>
                      <span class="pstep__due"><Icon name="calendar" />до {{ fmtDate(s.due_date) }}</span>
                      <span class="pstep__move" v-if="s.optional">
                        <button v-for="dir in [-1, 1]" :key="dir" type="button" class="icon-btn"
                          :aria-disabled="stepBlock(i, dir) ? 'true' : null" :aria-label="stepLabel(i, dir)"
                          :data-tip="stepBlock(i, dir) || null" @click="move(i, dir)">
                          <Icon :name="dir < 0 ? 'arrow-up' : 'arrow-down'" />
                        </button>
                      </span>
                    </div>
                    <p class="pstep__meta">Уровень {{ s.level }} → {{ s.target_level }} · {{ hoursText(s.labor_hours) }} · {{ s.skill.section }}</p>
                    <p class="pstep__result">{{ s.expected_result }}</p>
                    <div class="pstep__mats" v-if="s.materials.length">
                      <a v-for="m in s.materials" :key="m.url" class="chip-link" :href="m.url" target="_blank" rel="noopener">{{ TYPE_TEXT[m.type] || m.type }}: {{ m.title }}</a>
                    </div>
                    <p class="pstep__empty" v-else><Icon name="info" />Материалов пока нет - после сохранения плана мы попросим контент-менеджера их добавить.</p>
                  </div>
                </li>
              </ol>
            </section>

            <section v-if="confirmReplace" class="card dash-note" role="alertdialog" aria-labelledby="plan-replace-title">
              <h2 class="card__title" id="plan-replace-title">Заменить активный план?</h2>
              <p>Сейчас активен план от {{ fmtDate(confirmReplace.created_at) }} (позиция «{{ confirmReplace.position.title }}»). Он уйдёт в архив, а новый станет активным.</p>
              <div class="dash__actions">
                <button type="button" class="pill pill--dark" :disabled="saving" @click="save(true)">Заменить</button>
                <button type="button" class="pill" @click="cancelReplace">Отмена</button>
              </div>
            </section>

            <div class="dash__foot">
              <p class="field-error" v-if="saveError" role="alert">{{ saveError }}</p>
              <button type="button" class="pill pill--dark" :disabled="saving || !!paceError" @click="save(false)"><Icon name="circle-check" />{{ saving ? 'Сохраняем…' : 'Сохранить план' }}</button>
            </div>
          </template>

          <div v-else-if="view.loading" class="card dash-note" role="status"><p>Строим план…</p></div>
        </template>
      </main>
    `,
  };
})();
