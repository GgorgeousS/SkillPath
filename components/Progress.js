(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const NEXT_LIMIT = 4;

  // ПЛ6: отметка шагов, готовность по текущим уровням, прогноз и отставание; пересчёт активного плана (recalculate).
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
      const auth = SkillPathAuth.auth;

      Vue.onMounted(SkillPathStore.loadActivePlan);

      const plan = Vue.computed(() => active.data);
      const isActive = Vue.computed(() => !!plan.value && plan.value.status === 'active');
      const progress = Vue.computed(() => (plan.value ? plan.value.progress : null));
      const steps = Vue.computed(() => (plan.value ? plan.value.steps : []));
      const pending = Vue.computed(() => steps.value.filter((s) => !s.done));
      const nextSteps = Vue.computed(() => pending.value.slice(0, NEXT_LIMIT));
      const nextStep = Vue.computed(() => pending.value[0] || null);
      const readiness = Vue.computed(() => (progress.value ? progress.value.readiness : null));
      const overdue = (s) => !s.done && s.due_date && s.due_date < window.SkillPathTime.today();
      const doneTitle = Vue.computed(() => {
        const n = progress.value ? progress.value.steps_total : 0;
        return 'Все ' + n + ' ' + V.plural(n, 'шаг выполнен', 'шага выполнены', 'шагов выполнены');
      });
      const lagText = Vue.computed(() => {
        const n = progress.value ? progress.value.lag_days : 0;
        return n + ' ' + V.plural(n, 'день', 'дня', 'дней');
      });

      // ---------- отметка шагов ----------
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
          Vue.nextTick(() => {
            const b = document.getElementById('pr-last-ok');
            if (b) b.focus();
          });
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
      const editPace = Vue.computed(() => V.parsePace(edit.pace));
      const editPaceError = Vue.computed(() => (editPace.value === null ? 'Темп - от ' + V.MIN_PACE + ' до ' + V.MAX_PACE + ' часов в неделю' : ''));
      const editPreset = Vue.computed(() => {
        const p = V.PACES.find((x) => x.hours === editPace.value);
        return p ? p.key : 'custom';
      });
      const draftPending = Vue.computed(() => (edit.draft ? edit.draft.steps.filter((s) => !s.done) : []));

      let draftRequest = 0;
      let timer = null;
      async function loadDraft() {
        if (!edit.open || editPace.value === null) return;
        const my = ++draftRequest;
        const res = await window.SkillPathAPI.recalculatePlan({ pace: editPace.value, order: edit.order, dry_run: true });
        if (my !== draftRequest) return;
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
        if (!isActive.value) return;
        Object.assign(edit, { open: true, pace: String(plan.value.pace), order: null, draft: null, error: '' });
        loadDraft();
        Vue.nextTick(() => {
          const el = document.getElementById('pr-edit');
          if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
      }
      function closeEdit() {
        edit.open = false;
        draftRequest++;
      }
      Vue.watch(() => edit.pace, () => {
        if (!edit.open) return;
        clearTimeout(timer);
        timer = setTimeout(loadDraft, 300);
      });
      Vue.onBeforeUnmount(() => clearTimeout(timer));

      const draftBlock = (i, dir) => V.moveBlock(draftPending.value, i, dir);
      const draftLabel = (i, dir) => V.moveLabel(draftPending.value, i, dir);
      function draftMove(i, dir) {
        if (draftBlock(i, dir)) return;
        const moved = V.swapped(draftPending.value, i, dir);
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
            edit.error = d.message + ' - показан текущий порядок, проверьте и пересчитайте снова';
            loadDraft();
            return;
          }
          edit.error = res.error.message;
          return;
        }
        SkillPathStore.setActivePlan(res.data);
        SkillPathStore.logEvent('plan', 'План пересчитан: ' + res.data.pace + ' ч в неделю, цель - ' + V.fmtDate(res.data.target_date));
        if (auth.user) auth.user.study_pace = res.data.pace;
        edit.open = false;
      }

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
        if (!isActive.value) {
          return ['План выполнен. Пройдите оценку заново - она подтвердит или уточнит уровни, отмеченные в плане.'];
        }
        const lines = [];
        if (nextStep.value) {
          lines.push('Следующий шаг: ' + nextStep.value.skill.title + ' - до ' + V.fmtDate(nextStep.value.due_date) + '. ' + nextStep.value.expected_result + '.');
          if (!nextStep.value.materials.length) lines.push('Материалов к этому шагу пока нет - контент-менеджер уже получил запрос.');
        }
        lines.push('При темпе ' + p.pace + ' ч в неделю цель по плану - ' + V.fmtDate(p.target_date) + ', прогноз - ' + V.fmtDate(p.progress.forecast_date) + '.');
        return lines;
      });

      return {
        active, plan, isActive, progress, steps, pending, nextSteps, nextStep, readiness, overdue, lagText, doneTitle,
        busy, markError, confirmLast, toggle, finishPlan, cancelLast: () => (confirmLast.value = null),
        edit, editPaceError, editPreset, draftPending, openEdit, closeEdit, draftBlock, draftLabel, draftMove, applyEdit,
        PACES: V.PACES, MIN_PACE: V.MIN_PACE, MAX_PACE: V.MAX_PACE,
        sections, sectionState, recommendation,
        fmtDate: V.fmtDate, fmtShort: V.fmtShort, hoursText: V.hoursText, TYPE_TEXT: V.TYPE_TEXT,
        dateOf: (iso) => window.SkillPathTime.formatDate(iso, { day: 'numeric', month: 'long' }),
        toSteps: () => document.getElementById('pr-steps').scrollIntoView({ behavior: 'smooth', block: 'start' }),
        goPlan: () => router.push('/plan'),
        goMap: () => router.push('/roadmap'),
        goSkills: () => router.push('/skills'),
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
                <span class="hero__chip"><i aria-hidden="true"></i>{{ isActive ? 'Карьерный план' : 'План выполнен' }}</span>
                <template v-if="isActive">
                  <h2 class="hero__title" id="pr-hero-title">Выполнено {{ progress.steps_done }} из {{ progress.steps_total }} шагов</h2>
                  <p class="hero__text" v-if="nextStep">Дальше: {{ nextStep.skill.title }} - до {{ fmtDate(nextStep.due_date) }}.</p>
                  <dl class="hero__stats">
                    <div><dt>По плану</dt><dd>{{ fmtShort(plan.target_date) }}</dd></div>
                    <div><dt>Прогноз</dt><dd>{{ fmtShort(progress.forecast_date) }}</dd></div>
                    <div><dt>Темп</dt><dd>{{ plan.pace }} ч/нед</dd></div>
                  </dl>
                  <div class="hero__actions">
                    <button type="button" class="pill pill--light" @click="openEdit"><Icon name="clock" />Изменить темп</button>
                    <button type="button" class="pill pill--outline" @click="goMap">Карта навыков</button>
                  </div>
                </template>
                <template v-else>
                  <h2 class="hero__title" id="pr-hero-title">{{ doneTitle }}</h2>
                  <p class="hero__text">План завершён {{ fmtDate(plan.completed_at) }}. Подтвердите новый уровень оценкой или постройте план к следующей позиции.</p>
                  <div class="hero__actions">
                    <button type="button" class="pill pill--light" @click="goSkills"><Icon name="clipboard-check" />Пройти оценку заново</button>
                    <button type="button" class="pill pill--outline" @click="goPlan">Новый план</button>
                  </div>
                </template>
              </div>
              <dash-ring class="hero__ring" :value="progress.percent" label="плана" aria="Выполнение плана" />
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
                <li v-for="s in nextSteps" :key="s.skill.code" class="agenda__item">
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
              <button type="button" class="agenda__all" @click="toSteps">Все шаги<Icon name="chevron-right" /></button>
            </section>
          </div>

          <section v-if="isActive && progress.lagging" class="card dash-note dash-note--warn" role="status" aria-labelledby="pr-lag-title">
            <div class="dash-note__head"><Icon name="circle-alert" /><h2 class="card__title" id="pr-lag-title">Вы отстаёте от плана</h2></div>
            <p>Срок шага «{{ nextStep ? nextStep.skill.title : '' }}» прошёл {{ lagText }} назад - больше двух недель. Измените темп или пересчитайте сроки от сегодняшнего дня: выполненные шаги останутся как есть.</p>
            <div class="dash__actions"><button type="button" class="pill pill--dark" @click="openEdit"><Icon name="clock" />Изменить темп</button></div>
          </section>

          <div class="dash-grid dash-grid--tiles">
            <stat-tile icon="circle-check" tone="mastered" :value="progress.steps_done" label="Шагов выполнено" :sub="progress.percent + '% плана'" :share="progress.percent" />
            <stat-tile icon="list-checks" tone="in_progress" :value="pending.length" label="Шагов осталось" :sub="'всего ' + progress.steps_total" :share="progress.steps_total ? 100 - progress.percent : 0" />
            <stat-tile icon="clock" tone="in_progress" :value="progress.hours_left" label="Часов осталось" :sub="'из ' + plan.total_hours" :share="plan.total_hours ? Math.round(progress.hours_left / plan.total_hours * 100) : 0" />
            <stat-tile icon="trending-up" tone="accent" :value="readiness === null ? '-' : readiness + '%'" label="Готовность к позиции" sub="оценка и выполненные шаги" :share="readiness === null ? -1 : readiness" />
          </div>

          <section class="card card--strong" id="pr-steps" aria-labelledby="pr-steps-title">
            <div class="card__head card__head--wrap">
              <div>
                <h2 class="card__title" id="pr-steps-title">Шаги плана</h2>
                <p class="card__sub" v-if="isActive">Отмечайте шаги в любом порядке - уровень навыка и готовность пересчитаются. Снять отметку можно, пока план активен</p>
                <p class="card__sub" v-else>План выполнен - отметки зафиксированы</p>
              </div>
              <button v-if="isActive && !edit.open" type="button" class="link-btn" @click="openEdit"><Icon name="clock" />Изменить темп и порядок</button>
            </div>

            <section v-if="confirmLast" class="pconfirm" role="alertdialog" aria-labelledby="pr-last-title" aria-describedby="pr-last-text">
              <h3 class="card__title" id="pr-last-title">Отметить последний шаг?</h3>
              <p id="pr-last-text">«{{ confirmLast.skill.title }}» - последний невыполненный шаг. План перейдёт в статус «Выполнен», и отметки больше нельзя будет изменить.</p>
              <div class="dash__actions">
                <button type="button" class="pill pill--dark" id="pr-last-ok" @click="finishPlan">Завершить план</button>
                <button type="button" class="pill" @click="cancelLast">Отмена</button>
              </div>
            </section>
            <p class="field-error" role="alert" v-if="markError">{{ markError }}</p>

            <ol class="psteps">
              <li v-for="s in steps" :key="s.skill.code" class="pstep" :class="{ 'is-optional': s.optional, 'is-done': s.done }">
                <span class="pstep__num" aria-hidden="true"><Icon v-if="s.done" name="circle-check" /><template v-else>{{ s.order }}</template></span>
                <div class="pstep__body">
                  <div class="pstep__head">
                    <label class="pstep__check" v-if="isActive">
                      <input type="checkbox" class="checklist__box" :checked="s.done" :disabled="busy === s.skill.code" @change="toggle(s, $event)" />
                      <span class="pstep__title">{{ s.skill.title }}</span>
                    </label>
                    <h3 class="pstep__title" v-else>{{ s.skill.title }}</h3>
                    <span class="status status--not_required" v-if="s.optional">необязательный</span>
                    <span class="status status--gap" v-if="overdue(s)">срок прошёл</span>
                    <span class="pstep__due" v-if="s.done"><Icon name="circle-check" />выполнен {{ dateOf(s.done_at) }}</span>
                    <span class="pstep__due" v-else><Icon name="calendar" />до {{ fmtDate(s.due_date) }}</span>
                  </div>
                  <p class="pstep__meta">Уровень {{ s.level }} → {{ s.target_level }} · {{ hoursText(s.labor_hours) }} · {{ s.skill.section }}</p>
                  <p class="pstep__result" v-if="!s.done">{{ s.expected_result }}</p>
                </div>
              </li>
            </ol>
          </section>

          <section v-if="edit.open" id="pr-edit" class="card card--strong" aria-labelledby="pr-edit-title">
            <div class="card__head">
              <div>
                <h2 class="card__title" id="pr-edit-title">Изменить темп и порядок</h2>
                <p class="card__sub">Сроки невыполненных шагов считаются заново от сегодняшнего дня. Выполненные шаги не меняются</p>
              </div>
            </div>
            <div class="plan-params">
              <div class="plan-params__group" role="radiogroup" aria-label="Темп обучения">
                <span class="label">Темп</span>
                <div class="choices">
                  <label class="choice" v-for="p in PACES" :key="p.key" :class="{ 'is-active': editPreset === p.key }">
                    <input class="choice__input" type="radio" name="edit-pace" :checked="editPreset === p.key" @change="edit.pace = String(p.hours)" />
                    <span class="choice__body">
                      <span class="choice__title">{{ p.label }}</span>
                      <span class="choice__desc">{{ p.hours }} ч в неделю</span>
                    </span>
                  </label>
                  <label class="choice choice--input" :class="{ 'is-active': editPreset === 'custom', 'is-invalid': editPaceError }">
                    <span class="choice__body">
                      <span class="choice__title">Свой темп</span>
                      <span class="pace-input">
                        <input class="input" type="number" inputmode="numeric" :min="MIN_PACE" :max="MAX_PACE" step="1"
                          v-model="edit.pace" :aria-invalid="editPaceError ? 'true' : 'false'" aria-describedby="pr-pace-hint" aria-label="Часов в неделю" />
                        <span class="choice__desc">ч в неделю</span>
                      </span>
                    </span>
                  </label>
                </div>
                <p id="pr-pace-hint" class="field-error" role="alert" v-if="editPaceError">{{ editPaceError }}</p>
              </div>
            </div>

            <p class="field-error pdraft__error" role="alert" v-if="edit.error">{{ edit.error }}</p>
            <template v-if="edit.draft">
              <p class="pdraft__total" aria-live="polite">Новая дата цели - <strong>{{ fmtDate(edit.draft.target_date) }}</strong>, сейчас {{ fmtDate(plan.target_date) }}</p>
              <ol class="psteps">
                <li v-for="(s, i) in draftPending" :key="s.skill.code" class="pstep" :class="{ 'is-optional': s.optional }">
                  <span class="pstep__num" aria-hidden="true">{{ s.order }}</span>
                  <div class="pstep__body">
                    <div class="pstep__head">
                      <h3 class="pstep__title">{{ s.skill.title }}</h3>
                      <span class="status status--not_required" v-if="s.optional">необязательный</span>
                      <span class="pstep__due"><Icon name="calendar" />до {{ fmtDate(s.due_date) }}</span>
                      <span class="pstep__move" v-if="s.optional">
                        <button v-for="dir in [-1, 1]" :key="dir" type="button" class="icon-btn"
                          :aria-disabled="draftBlock(i, dir) ? 'true' : null" :aria-label="draftLabel(i, dir)"
                          :data-tip="draftBlock(i, dir) || null" @click="draftMove(i, dir)">
                          <Icon :name="dir < 0 ? 'arrow-up' : 'arrow-down'" />
                        </button>
                      </span>
                    </div>
                  </div>
                </li>
              </ol>
            </template>
            <div class="dash__foot">
              <button type="button" class="pill" @click="closeEdit">Отмена</button>
              <button type="button" class="pill pill--dark" :disabled="edit.saving || !!editPaceError || !edit.draft" @click="applyEdit"><Icon name="rotate-ccw" />{{ edit.saving ? 'Пересчитываем…' : 'Пересчитать план' }}</button>
            </div>
          </section>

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
              <div class="recs__chips" v-if="isActive && nextStep && nextStep.materials.length">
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
