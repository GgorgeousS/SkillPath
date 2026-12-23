(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  // Темп - часы в неделю (ПЛ5 п. 2); срок плана считает PlanBuilder на сервере.
  const MIN_PACE = 2;
  const MAX_PACE = 40;
  const PACES = [
    { hours: 5, label: 'спокойно' },
    { hours: 10, label: 'средне' },
    { hours: 20, label: 'интенсивно' },
  ];
  // Темп шаблонного плана до 4.1 - как подсказка для первого построения.
  const LEGACY_PACE = { light: 5, normal: 10, intensive: 20 };
  const TYPE_TEXT = { article: 'Статья', course: 'Курс', video: 'Видео', documentation: 'Документация' };

  function plural(n, one, few, many) {
    const m10 = n % 10;
    const m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }
  const fmtDay = (iso) => (iso ? window.SkillPathTime.formatDate(iso, { day: 'numeric', month: 'long', year: 'numeric' }) : '-');
  const hoursText = (n) => n + ' ' + plural(n, 'час', 'часа', 'часов');
  const PACE_ERROR = 'Темп - от ' + MIN_PACE + ' до ' + MAX_PACE + ' часов в неделю';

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
  function swapped(steps, i, dir) {
    const out = steps.slice();
    [out[i], out[i + dir]] = [out[i + dir], out[i]];
    return out;
  }

  // Выбор темпа: три готовых значения и своё.
  const PacePicker = {
    name: 'PacePicker',
    props: { modelValue: { type: String, required: true } },
    emits: ['update:modelValue'],
    setup(props, { emit }) {
      const value = Vue.computed(() => parsePace(props.modelValue));
      const own = Vue.ref(!PACES.some(p => p.hours === value.value));
      const ownInput = Vue.ref(null);
      const name = 'pace-' + Vue.getCurrentInstance().uid;
      function setPreset(hours) {
        own.value = false;
        emit('update:modelValue', String(hours));
      }
      function selectOwn() {
        own.value = true;
        Vue.nextTick(() => { ownInput.value?.focus(); ownInput.value?.select(); });
      }
      return {
        PACES, MIN_PACE, MAX_PACE, PACE_ERROR, value, own, ownInput, name, setPreset, selectOwn,
        set: (v) => emit('update:modelValue', String(v)),
      };
    },
    template: `
      <div>
        <div class="paces" role="radiogroup" aria-label="Часов в неделю">
          <label v-for="p in PACES" :key="p.hours" class="pace" :class="{ 'is-on': !own && value === p.hours }">
            <input type="radio" :name="name" :checked="!own && value === p.hours" @change="setPreset(p.hours)" />
            <b>{{ p.hours }} ч</b><span>{{ p.label }}</span>
          </label>
          <label class="pace pace-own" :class="{ 'is-on': own }">
            <input type="radio" :name="name" :checked="own" @change="selectOwn" />
            <b>Своё</b><span>от 2 до 40 ч</span>
          </label>
        </div>
        <label v-if="own" class="pace-custom">Часов в неделю
          <input ref="ownInput" class="input" type="number" inputmode="numeric" :min="MIN_PACE" :max="MAX_PACE" step="1" :value="modelValue"
            :aria-invalid="value === null" aria-label="Своё число часов в неделю" @input="set($event.target.value)" />
        </label>
        <p class="form-error" role="alert" v-if="value === null">{{ PACE_ERROR }}</p>
      </div>
    `,
  };

  // Экран «Темп» (ПЛ5): темп, предварительный расчёт, сохранение плана.
  const PaceForm = {
    name: 'PaceForm',
    components: {
      PacePicker,
      FlowSteps: window.SkillPathComponents.FlowSteps,
      StateBlock: window.SkillPathComponents.StateBlock,
    },
    props: { legacy: { type: Boolean, default: false } },
    emits: ['saved'],
    setup(props, { emit }) {
      const state = SkillPathStore.state;
      const auth = SkillPathAuth.auth;
      const map = SkillPathStore.skillMap;
      // При повторном построении берём сохранённую цель. Для первого плана предлагаем Джуна.
      const position = Vue.ref(auth.user?.target_position || 'junior');
      const positions = Vue.computed(() => {
        const code = map.data?.direction?.code || state.selected_direction;
        const items = window.SkillPathDirections.info(code)?.positions || [];
        return items.length ? items : [{ code: 'junior', title: 'Джун' }];
      });

      function initialPace() {
        if (auth.user && auth.user.study_pace) return auth.user.study_pace;
        if (state.plan && state.plan.saved_at && LEGACY_PACE[state.plan.pace]) return LEGACY_PACE[state.plan.pace];
        return 10;
      }
      const paceInput = Vue.ref(String(initialPace()));
      const pace = Vue.computed(() => parsePace(paceInput.value));

      const view = Vue.reactive({ loading: true, done: false, plan: null, ready: null, error: '', blocked: '' });
      const confirmReplace = Vue.ref(null);
      const saving = Vue.ref(false);
      const saveError = Vue.ref('');

      let request = 0;
      let timer = null;
      async function build() {
        confirmReplace.value = null;
        saveError.value = '';
        if (pace.value === null) return; // А1: поле подсвечено, запрос не отправляем
        // Если темп или позиция изменились, ответ на предыдущий запрос уже не подходит.
        const my = ++request;
        view.loading = true;
        const res = await window.SkillPathAPI.previewPlan({ pace: pace.value, position: position.value, order: null });
        if (my !== request) return;
        Object.assign(view, { loading: false, done: true, plan: null, ready: null, error: '', blocked: '' });
        if (res.error) {
          const d = res.error.detail;
          if (d && d.code === 'assessment_required') view.blocked = 'assessment';
          else if (res.error.status === 409) view.blocked = 'direction';
          else view.error = res.error.message;
          return;
        }
        if (res.data.status === 'ready') view.ready = res.data;
        else view.plan = res.data.plan;
      }
      Vue.watch(position, () => {
        clearTimeout(timer);
        view.ready = null;
        view.plan = null;
        build();
      }, { flush: 'sync' });
      Vue.watch(paceInput, () => {
        clearTimeout(timer);
        timer = setTimeout(build, 300);
      });
      Vue.onMounted(() => {
        SkillPathStore.loadSkillMap();
        build();
      });
      Vue.onBeforeUnmount(() => clearTimeout(timer));

      const summary = Vue.computed(() => {
        const d = map.data;
        if (!d || !d.assessment) return '';
        if (d.position?.code !== position.value) return d.direction.title;
        const gaps = d.sections.flatMap((s) => s.skills).filter((s) => s.required_level > s.level).length;
        const ready = d.readiness === null ? '' : ' · готовность ' + d.readiness + '\u00a0%';
        return d.direction.title + ready + ' · ' + gaps + ' ' + plural(gaps, 'пробел', 'пробела', 'пробелов');
      });
      const stepsText = Vue.computed(() => {
        const p = view.plan;
        return p ? p.steps.length + ' ' + plural(p.steps.length, 'шаг', 'шага', 'шагов') + ', ' + hoursText(p.total_hours) : '';
      });

      // Замену подтверждаем отдельно, потому что действующий план уйдёт в архив.
      async function save(replace) {
        if (!view.plan || view.loading || pace.value === null || saving.value) return;
        saving.value = true;
        saveError.value = '';
        const res = await window.SkillPathAPI.savePlan({ pace: pace.value, position: position.value, replace: !!replace, order: null });
        saving.value = false;
        if (res.error) {
          const d = res.error.detail;
          if (d && d.code === 'active_plan_exists') confirmReplace.value = d.active_plan;
          else saveError.value = res.error.message;
          return;
        }
        SkillPathStore.setActivePlan(res.data);
        SkillPathStore.logEvent('plan', 'Сохранён карьерный план: позиция «' + res.data.position.title + '», ' + res.data.pace + ' ч в неделю');
        if (auth.user) Object.assign(auth.user, { study_pace: res.data.pace, target_position: res.data.position.code });
        emit('saved', res.data);
      }

      return { position, positions, paceInput, pace, view, summary, stepsText, confirmReplace, saving, saveError, build, save, fmtDay };
    },
    template: `
      <div class="shell view view--narrow">
        <flow-steps :current="3" />
        <div class="state__actions" v-if="view.done && !view.blocked">
          <label for="plan-position">Целевая позиция</label>
          <select class="select" id="plan-position" v-model="position" :disabled="saving">
            <option v-for="item in positions" :key="item.code" :value="item.code">{{ item.title }}</option>
          </select>
        </div>

        <state-block v-if="!view.done" icon="calendar-check" title="Загружаем план…" />
        <state-block v-else-if="view.blocked === 'assessment'" icon="clipboard-check" title="Сначала оцените навыки">
          <router-link class="btn btn-primary" to="/skills">Оценить навыки</router-link>
        </state-block>
        <state-block v-else-if="view.blocked === 'direction'" icon="compass" title="Направление не выбрано">
          <router-link class="btn btn-primary" to="/survey">Выбрать направление</router-link>
        </state-block>
        <state-block v-else-if="view.error" tone="error" icon="circle-alert" title="Не удалось построить план" :text="view.error">
          <button type="button" class="btn btn-primary" @click="build">Повторить</button>
        </state-block>

        <template v-else-if="view.ready">
          <state-block icon="circle-check" :title="'Вы готовы к позиции «' + view.ready.position.title + '»'" text="Пробелов для этой позиции нет. Закрепляйте навыки на проектах.">
            <router-link class="btn btn-primary" to="/roadmap">Открыть карту навыков</router-link>
            <div class="next-level" v-if="view.ready.next_position">
              <h3>Что дальше: {{ view.ready.next_position.title }}</h3>
              <p>Выберите следующую позицию выше, чтобы увидеть оставшиеся навыки и срок обучения.</p>
            </div>
          </state-block>
        </template>

        <template v-else>
          <section class="state">
            <h1 class="state__title">Сколько часов в неделю?</h1>
            <p class="state__text" v-if="summary">{{ summary }}</p>
            <p class="state__text" v-if="legacy">Прежний план был по дням с готовыми заданиями. Теперь он строится по вашей оценке навыков; отметки старого не переносятся.</p>
            <pace-picker v-model="paceInput" />
            <p class="state__text" aria-live="polite">
              <template v-if="view.plan && !view.loading">Цель - к <strong>{{ fmtDay(view.plan.daily_target_date || view.plan.target_date) }}</strong> · {{ stepsText }}</template>
              <template v-else-if="pace !== null">Считаем срок…</template>
            </p>
            <div class="alert" role="alertdialog" v-if="confirmReplace">
              <p>У вас уже есть активный план (позиция «{{ confirmReplace.position.title }}»). Он уйдёт в архив, а новый станет активным.</p>
              <div class="state__actions">
                <button type="button" class="btn btn-primary" :disabled="saving" @click="save(true)">Заменить</button>
                <button type="button" class="btn btn-quiet" @click="confirmReplace = null">Отмена</button>
              </div>
            </div>
            <p class="form-error" role="alert" v-if="saveError">{{ saveError }}</p>
            <div class="state__actions" v-if="!confirmReplace">
              <button type="button" class="btn btn-primary" :disabled="saving || !view.plan || view.loading || pace === null" @click="save(false)">{{ saving ? 'Сохраняем…' : 'Построить план' }}</button>
            </div>
          </section>
        </template>
      </div>
    `,
  };

  // ПЛ6: шаги плана, отметки выполнения, отставание; темп и порядок меняются по «Изменить план».
  const PlanSteps = {
    name: 'PlanSteps',
    components: {
      DailyPlan: window.SkillPathComponents.DailyPlan,
      FlowSteps: window.SkillPathComponents.FlowSteps,
      PacePicker,
      Icon: window.SkillPathIcons.Icon,
      StateBlock: window.SkillPathComponents.StateBlock,
    },
    props: { plan: { type: Object, required: true } },
    emits: ['rebuild'],
    setup(props, { emit }) {
      const route = VueRouter.useRoute();
      const auth = SkillPathAuth.auth;
      const isActive = Vue.computed(() => props.plan.status === 'active');
      const steps = Vue.computed(() => props.plan.steps);
      const progress = Vue.computed(() => props.plan.progress);
      const pending = Vue.computed(() => steps.value.filter((s) => !s.done));
      const otherDirection = Vue.computed(() => {
        const code = SkillPathStore.currentDirection();
        return props.plan.direction.code && code !== props.plan.direction.code ? window.SkillPathDirections.title(code) : '';
      });
      const overdue = (s) => !s.done && s.due_date && s.due_date < window.SkillPathTime.today();
      const lagText = Vue.computed(() => {
        const n = progress.value.lag_days;
        return n + ' ' + plural(n, 'день', 'дня', 'дней');
      });

      const busy = Vue.ref('');
      const markError = Vue.ref('');
      const confirmLast = Vue.ref(null);

      async function sendMark(s, done) {
        busy.value = s.skill.code;
        markError.value = '';
        const res = await window.SkillPathAPI.markStep(s.skill.code, done);
        busy.value = '';
        if (res.error) {
          markError.value = res.error.message;
          return;
        }
        SkillPathStore.setActivePlan(res.data);
        SkillPathStore.loadSkillMap();
        if (done) SkillPathStore.logEvent('plan', 'Выполнен шаг плана: ' + s.skill.title);
        if (res.data.status === 'completed') {
          SkillPathStore.logEvent('plan', 'Карьерный план выполнен: позиция «' + res.data.position.title + '»');
        }
      }
      function toggle(s, ev) {
        const done = ev.target.checked;
        ev.target.checked = s.done; // отметку показывает ответ сервера
        if (!isActive.value || busy.value) return;
        if (done && pending.value.length === 1) {
          confirmLast.value = s;
          return;
        }
        sendMark(s, done);
      }
      async function finishPlan() {
        const s = confirmLast.value;
        confirmLast.value = null;
        if (s) await sendMark(s, true);
      }

      // ---------- изменение темпа и порядка (PATCH /api/plans/active) ----------
      const edit = Vue.reactive({ open: false, pace: '', order: null, draft: null, error: '', saving: false });
      const editPace = Vue.computed(() => parsePace(edit.pace));
      const draftPending = Vue.computed(() => (edit.draft ? edit.draft.steps.filter((s) => !s.done) : []));

      let request = 0;
      let timer = null;
      async function loadDraft() {
        if (!edit.open || editPace.value === null) return;
        const my = ++request;
        const res = await window.SkillPathAPI.recalculatePlan({ pace: editPace.value, order: edit.order, dry_run: true });
        if (my !== request) return;
        if (res.error) {
          const d = res.error.detail;
          if (d && d.code === 'invalid_order') {
            edit.order = null;
            edit.error = d.message + ' - показан текущий порядок';
            return loadDraft();
          }
          edit.error = res.error.message;
          return;
        }
        edit.draft = res.data;
      }
      function openEdit() {
        Object.assign(edit, { open: true, pace: String(props.plan.pace), order: null, draft: null, error: '' });
        loadDraft();
        window.scrollTo(0, 0);
      }
      function closeEdit() {
        edit.open = false;
        request++;
      }
      Vue.watch(() => edit.pace, () => {
        if (!edit.open) return;
        clearTimeout(timer);
        timer = setTimeout(loadDraft, 300);
      });
      Vue.onBeforeUnmount(() => clearTimeout(timer));

      const block = (i, dir) => moveBlock(draftPending.value, i, dir);
      function moveTitle(i, dir) {
        const what = (dir < 0 ? 'Поднять' : 'Опустить') + ' шаг «' + draftPending.value[i].skill.title + '»';
        const why = block(i, dir);
        return why ? what + ' - ' + why.charAt(0).toLowerCase() + why.slice(1) : what;
      }
      function move(i, dir) {
        if (block(i, dir)) return;
        const moved = swapped(draftPending.value, i, dir);
        edit.order = moved.map((s) => s.skill.code);
        edit.error = '';
        edit.draft = { ...edit.draft, steps: edit.draft.steps.filter((s) => s.done).concat(moved) };
        clearTimeout(timer);
        loadDraft();
      }
      async function applyEdit() {
        if (editPace.value === null || edit.saving) return;
        edit.saving = true;
        edit.error = '';
        const res = await window.SkillPathAPI.recalculatePlan({ pace: editPace.value, order: edit.order });
        edit.saving = false;
        if (res.error) {
          const d = res.error.detail;
          if (d && d.code === 'invalid_order') {
            edit.order = null;
            edit.error = d.message + ' - показан текущий порядок, проверьте и сохраните снова';
            loadDraft();
            return;
          }
          edit.error = res.error.message;
          return;
        }
        SkillPathStore.setActivePlan(res.data);
        SkillPathStore.logEvent('plan', 'План пересчитан: ' + res.data.pace + ' ч в неделю, цель - ' + fmtDay(res.data.target_date));
        if (auth.user) auth.user.study_pace = res.data.pace;
        edit.open = false;
      }

      // Шаг, открытый с карты навыков (?step=код).
      const target = Vue.computed(() => String(route.query.step || ''));
      Vue.onMounted(() => {
        const el = target.value && document.getElementById('step-' + target.value);
        if (el) setTimeout(() => el.scrollIntoView({ block: 'center' }), 60);
      });

      return {
        isActive, steps, progress, otherDirection, overdue, lagText, target,
        busy, markError, confirmLast, toggle, finishPlan,
        edit, editPace, draftPending, openEdit, closeEdit, block, moveTitle, move, applyEdit,
        fmtDay, hoursText, TYPE_TEXT, rebuild: () => emit('rebuild'),
      };
    },
    template: `
      <div class="shell view view--narrow">
        <flow-steps :current="4" />
        <template v-if="!isActive">
          <state-block icon="circle-check"
            :title="progress.readiness === 100 ? 'Вы готовы к позиции «' + plan.position.title + '»' : 'План выполнен'"
            :text="'Все шаги отмечены. ' + (progress.readiness === 100 ? 'Закрепляйте навыки на проектах.' : 'Оцените навыки заново, чтобы увидеть, что осталось.')">
            <router-link class="btn btn-primary" to="/skills">Оценить заново</router-link>
            <button type="button" class="btn btn-quiet" @click="rebuild">Построить новый план</button>
            <div class="next-level" v-if="['junior', 'middle'].includes(plan.position.code)">
              <h3>Что дальше: {{ plan.position.code === 'junior' ? 'Мидл' : 'Сеньор' }}</h3>
              <p>Оцените навыки заново и выберите следующую позицию при построении плана.</p>
            </div>
          </state-block>
          <daily-plan v-if="plan.daily_tasks" :plan="plan" />
        </template>

        <template v-else>
          <header class="view__head">
            <div>
              <h1 class="view__title">{{ edit.open ? 'Изменить план' : 'План' }}</h1>
              <p class="view__sub">{{ plan.direction.title }} · {{ plan.position.title }} · {{ plan.pace }} ч/нед · цель {{ fmtDay(plan.daily_target_date || plan.target_date) }}<template v-if="!edit.open"> · освоено {{ progress.steps_done }} из {{ progress.steps_total }} навыков</template></p>
            </div>
            <div class="view__actions" v-if="!edit.open">
              <button type="button" class="btn btn-quiet" @click="openEdit">Изменить план</button>
            </div>
          </header>

          <div class="alert" v-if="otherDirection">
            <p>Этот план построен для направления «{{ plan.direction.title }}», а сейчас выбрано «{{ otherDirection }}».</p>
            <button type="button" class="btn btn-primary" @click="rebuild">Построить план заново</button>
          </div>

          <template v-if="edit.open">
            <div class="sheet">
              <h2 class="sheet__title">Часов в неделю</h2>
              <pace-picker v-model="edit.pace" />
              <p class="view__sub" v-if="edit.draft" aria-live="polite">Новая дата цели - <strong>{{ fmtDay(edit.draft.daily_target_date || edit.draft.target_date) }}</strong>. Выполненные задания сохранятся.</p>
            </div>
            <div class="sheet" v-if="edit.draft">
              <h2 class="sheet__title">Порядок шагов</h2>
              <p class="step__meta">Переставлять можно только необязательные шаги.</p>
              <ol class="steps">
                <li v-for="(s, i) in draftPending" :key="s.skill.code" class="step">
                  <span class="step__mark" aria-hidden="true">{{ s.order }}</span>
                  <div>
                    <div class="step__head"><h3 class="step__title">{{ s.skill.title }}</h3><span class="step__due">до {{ fmtDay(s.due_date) }}</span></div>
                    <span class="step__move" v-if="s.optional">
                      <button v-for="dir in [-1, 1]" :key="dir" type="button" class="icon-btn"
                        :aria-disabled="block(i, dir) ? 'true' : null" :aria-label="moveTitle(i, dir)" :data-tip="block(i, dir) || null" @click="move(i, dir)">
                        <Icon :name="dir < 0 ? 'arrow-up' : 'arrow-down'" />
                      </button>
                    </span>
                  </div>
                </li>
              </ol>
            </div>
            <p class="form-error" role="alert" v-if="edit.error">{{ edit.error }}</p>
            <div class="view__actions">
              <button type="button" class="btn btn-primary" :disabled="edit.saving || editPace === null || !edit.draft" @click="applyEdit">{{ edit.saving ? 'Сохраняем…' : 'Сохранить' }}</button>
              <button type="button" class="btn btn-quiet" @click="closeEdit">Отмена</button>
            </div>
          </template>

          <template v-else>
            <div class="alert" role="status" v-if="progress.lagging">
              <p><strong>Вы отстаёте от плана на {{ lagText }}.</strong> Измените темп или сроки - выполненные шаги останутся.</p>
              <button type="button" class="btn btn-quiet" @click="openEdit">Изменить план</button>
            </div>
            <div class="alert" role="alertdialog" aria-labelledby="last-title" v-if="confirmLast">
              <p id="last-title"><strong>Отметить последний шаг?</strong> «{{ confirmLast.skill.title }}» - последний. После этого план будет выполнен и отметки нельзя изменить.</p>
              <div class="view__actions">
                <button type="button" class="btn btn-primary" @click="finishPlan">Завершить план</button>
                <button type="button" class="btn btn-quiet" @click="confirmLast = null">Отмена</button>
              </div>
            </div>
            <p class="form-error" role="alert" v-if="markError">{{ markError }}</p>

            <daily-plan v-if="plan.daily_tasks" :plan="plan" />
            <details class="sheet" :open="!!target">
              <summary>Навыки плана</summary>
              <h2 class="sr-only">Шаги плана</h2>
              <ol class="steps">
                <li v-for="s in steps" :key="s.skill.code" :id="'step-' + s.skill.code" class="step" :class="{ 'is-done': s.done, 'is-target': target === s.skill.code }">
                  <span class="step__mark">
                    <span v-if="plan.daily_tasks">{{ s.done ? '✓' : s.order }}</span>
                    <input v-else type="checkbox" class="step__check" :checked="s.done" :disabled="busy === s.skill.code" :aria-label="'Выполнен: ' + s.skill.title" @change="toggle(s, $event)" />
                  </span>
                  <div>
                    <div class="step__head">
                      <h3 class="step__title">{{ s.skill.title }}</h3>
                      <span class="step__due" v-if="s.done">выполнен {{ fmtDay(s.done_at) }}</span>
                      <span class="step__due" :class="{ 'is-late': overdue(s) }" v-else>{{ overdue(s) ? 'срок прошёл ' : 'до ' }}{{ fmtDay(s.due_date) }}</span>
                    </div>
                    <p class="step__meta">Уровень {{ s.level }} → {{ s.target_level }} · {{ hoursText(s.labor_hours) }}<template v-if="s.optional"> · необязательный</template></p>
                    <p class="step__result" v-if="!s.done">{{ s.expected_result }}</p>
                    <router-link :to="{ path: '/knowledge', query: { direction: plan.direction.code, skill: s.skill.code } }">Материалы в базе знаний</router-link>
                    <details v-if="s.materials && s.materials.length" :open="target === s.skill.code">
                      <summary>Материалы: {{ s.materials.length }}</summary>
                      <ul>
                        <li v-for="m in s.materials" :key="m.url"><a :href="m.url" target="_blank" rel="noopener">{{ TYPE_TEXT[m.type] || m.type }}: {{ m.title }}</a></li>
                      </ul>
                    </details>
                    <p class="step__meta" v-else-if="!s.done">Материалов пока нет.</p>
                  </div>
                </li>
              </ol>
            </details>
          </template>
        </template>
      </div>
    `,
  };

  window.SkillPathComponents.Plan = {
    name: 'Plan',
    components: { PaceForm, PlanSteps, StateBlock: window.SkillPathComponents.StateBlock },
    setup() {
      const active = SkillPathStore.activePlan;
      const creating = Vue.ref(false);
      Vue.onMounted(SkillPathStore.loadActivePlan);

      function saved() {
        creating.value = false;
      }
      return { active, creating, saved, reload: SkillPathStore.loadActivePlan };
    },
    template: `
      <main class="page" id="main">
        <plan-steps v-if="active.data && !creating" :plan="active.data" @rebuild="creating = true" />
        <pace-form v-else-if="active.loaded && !active.error" :legacy="active.legacy" @saved="saved" />
        <div class="shell view" v-else>
          <state-block v-if="active.error" tone="error" icon="circle-alert" title="Не удалось загрузить план" :text="active.error.message">
            <button type="button" class="btn btn-primary" @click="reload">Повторить</button>
          </state-block>
          <state-block v-else icon="calendar-check" title="Загружаем план…" />
        </div>
      </main>
    `,
  };
})();
