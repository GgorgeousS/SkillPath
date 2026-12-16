(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const PERSONAS = [
    { value: 'student', label: 'Студент IT-специальности' },
    { value: 'junior', label: 'Выпускник / джун' },
    { value: 'switcher', label: 'Перехожу в IT' },
    { value: 'specialist', label: 'Специалист (карьерный рост)' },
  ];

  const SYNC_TEXT = {
    idle: '',
    saving: 'Сохраняем…',
    saved: 'Сохранено',
    error: 'Не удалось сохранить - попробуем ещё раз автоматически',
  };

  const CHART_LIMIT = 8;

  // Личный кабинет: готовность, цифры плана, динамика (ПЛ4), история и данные аккаунта.
  window.SkillPathComponents.Profile = {
    name: 'Profile',
    components: {
      Gauge: window.SkillPathComponents.Gauge,
      StateBlock: window.SkillPathComponents.StateBlock,
    },
    setup() {
      const router = VueRouter.useRouter();
      const route = VueRouter.useRoute();
      const ticketStatuses = { new: 'Новое', in_progress: 'В работе', closed: 'Закрыто' };
      const tickets = Vue.ref([]);
      const ticketError = Vue.ref('');
      const ticketsLoading = Vue.ref(false);
      const moreTickets = Vue.ref(false);
      const ticketsSection = Vue.ref(null);

      async function loadTickets(append = false) {
        if (ticketsLoading.value) return;
        ticketsLoading.value = true;
        ticketError.value = '';
        const params = new URLSearchParams({ limit: 20 });
        if (append) params.set('before', tickets.value[tickets.value.length - 1].id);
        try {
          const result = await SkillPathAPI.myTickets(params);
          if (result.error) {
            ticketError.value = result.error.message;
            return;
          }
          tickets.value = append ? tickets.value.concat(result.data.items) : result.data.items;
          moreTickets.value = result.data.items.length === 20;
        } finally {
          ticketsLoading.value = false;
        }
      }

      Vue.onMounted(() => {
        loadTickets();
        if (route.query.section === 'tickets') ticketsSection.value?.focus();
      });
      const state = SkillPathStore.state;
      const auth = SkillPathAuth.auth;
      const D = window.SkillPathDirections;
      const map = SkillPathStore.skillMap;
      const activePlan = SkillPathStore.activePlan;
      const time = window.SkillPathTime;

      const displayName = Vue.computed(() => (state.profile.name || (auth.user && auth.user.name) || '').trim());
      const directionKey = Vue.computed(() => state.selected_direction || '');

      const assessments = Vue.ref([]);
      const assessmentsError = Vue.ref('');
      async function loadAssessments() {
        const res = await window.SkillPathAPI.getAssessments();
        if (res.error) {
          assessmentsError.value = res.error.message;
          return;
        }
        assessments.value = res.data.assessments;
      }
      Vue.onMounted(() => {
        loadAssessments();
        SkillPathStore.loadSkillMap();
        SkillPathStore.loadActivePlan();
      });

      // Готовность берётся из карты навыков - так же, как на карте и в меню.
      const hasMap = Vue.computed(() => !!(map.data && map.data.assessment));
      const readiness = Vue.computed(() => (hasMap.value ? map.data.readiness : null));
      const role = Vue.computed(() => [
        directionKey.value ? D.title(directionKey.value) : '',
        map.data && map.data.position ? map.data.position.title : '',
      ].filter(Boolean).join(' · '));

      const figures = Vue.computed(() => {
        const p = activePlan.data;
        if (!p) return [];
        return [
          { label: 'шагов выполнено', value: p.progress.steps_done + ' из ' + p.progress.steps_total },
          { label: 'цель по плану', value: time.formatDate(p.target_date, { day: 'numeric', month: 'long' }) },
          { label: 'часов в неделю', value: p.pace },
        ];
      });

      const nextAction = Vue.computed(() => {
        if (!directionKey.value) return { icon: 'compass', title: 'Направление не выбрано', label: 'Выбрать направление', to: '/survey' };
        if (map.data && !hasMap.value) return { icon: 'clipboard-check', title: 'Навыки ещё не оценены', label: 'Оценить навыки', to: '/skills' };
        if (hasMap.value && activePlan.loaded && !activePlan.data) return { icon: 'calendar-check', title: 'Плана пока нет', label: 'Построить план', to: '/plan' };
        return null;
      });

      // ПЛ4: динамика готовности по завершённым оценкам направления.
      const chart = Vue.computed(() => assessments.value
        .filter((a) => a.direction.code === directionKey.value && a.readiness !== null)
        .slice(0, CHART_LIMIT)
        .reverse()
        .map((a) => ({ id: a.id, value: a.readiness, when: time.formatDate(a.completed_at, { day: 'numeric', month: 'short' }) })));

      const history = Vue.computed(() => {
        const done = assessments.value.map((a) => ({
          ts: a.completed_at,
          text: 'Оценка: ' + a.direction.title + (a.position ? ', ' + a.position.title : '') + ' - ' + a.readiness + '\u00a0%',
        }));
        const events = (state.history || []).filter((e) => e.type !== 'skills');
        return done.concat(events)
          .sort((a, b) => Date.parse(b.ts) - Date.parse(a.ts))
          .map((e) => ({ ...e, when: time.formatDate(e.ts) }));
      });

      const syncText = Vue.computed(() => SYNC_TEXT[auth.sync] || '');
      const busy = Vue.ref(false);
      const error = Vue.ref('');

      async function logout() {
        busy.value = true;
        await SkillPathAuth.logout();
        busy.value = false;
        router.push('/');
      }

      async function deleteAccount() {
        error.value = '';
        if (!window.confirm('Удалить аккаунт и все ваши данные (ответы, план, историю)? Это действие необратимо.')) return;
        busy.value = true;
        const res = await SkillPathAuth.deleteAccount();
        busy.value = false;
        if (res.error) {
          error.value = 'Не удалось удалить аккаунт: ' + res.error.message;
          return;
        }
        router.push('/');
      }

      return {
        state, auth, PERSONAS, displayName, directionKey, role, readiness, figures, nextAction,
        chart, history, assessmentsError, syncText, busy, error, logout, deleteAccount,
        ticketStatuses, tickets, ticketError, ticketsLoading, moreTickets, ticketsSection, loadTickets,
      };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <header class="who">
            <gauge v-if="readiness !== null" :value="readiness" label="Готовность к позиции" />
            <div class="who__text">
              <h1 class="view__title">{{ displayName || 'Личный кабинет' }}</h1>
              <p class="view__sub" v-if="role">{{ role }}</p>
              <p class="view__sub">{{ auth.user && auth.user.email }}</p>
            </div>
            <router-link v-if="directionKey" class="btn btn-quiet" to="/survey">Изменить направление</router-link>
            <dl class="figures" v-if="figures.length">
              <div v-for="f in figures" :key="f.label"><dt>{{ f.label }}</dt><dd>{{ f.value }}</dd></div>
            </dl>
          </header>

          <state-block v-if="nextAction" :icon="nextAction.icon" :title="nextAction.title">
            <router-link class="btn btn-primary" :to="nextAction.to">{{ nextAction.label }}</router-link>
          </state-block>

          <section class="sheet" v-if="chart.length > 1" aria-labelledby="cab-chart">
            <h2 class="sheet__title" id="cab-chart">Динамика готовности</h2>
            <ol class="spark">
              <li v-for="c in chart" :key="c.id"><span>{{ c.value }}%</span><i :style="{ height: c.value * 0.6 + '%' }" aria-hidden="true"></i><span>{{ c.when }}</span></li>
            </ol>
          </section>

          <section class="sheet" v-if="history.length || assessmentsError" aria-labelledby="cab-log">
            <h2 class="sheet__title" id="cab-log">История</h2>
            <p class="form-error" role="alert" v-if="assessmentsError">Не удалось загрузить историю оценок: {{ assessmentsError }}</p>
            <ol class="log" tabindex="0">
              <li v-for="(e, i) in history" :key="i"><span>{{ e.text }}</span><time>{{ e.when }}</time></li>
            </ol>
          </section>

          <section class="sheet tickets-sheet" aria-labelledby="cab-tickets" tabindex="-1" ref="ticketsSection">
            <h2 class="sheet__title" id="cab-tickets">Мои обращения</h2>
            <router-link class="btn btn-quiet" to="/support">Написать в поддержку</router-link>
            <p v-if="ticketsLoading" role="status">Загружаем обращения…</p>
            <p v-if="ticketError" class="form-error" role="alert">{{ ticketError }}</p>
            <button v-if="ticketError" class="btn btn-quiet" type="button" @click="loadTickets()">Повторить</button>
            <p v-if="!tickets.length && !ticketsLoading && !ticketError">У вас пока нет обращений.</p>
            <ul v-if="tickets.length" class="rows admin-rows">
              <li v-for="ticket in tickets" :key="ticket.id">
                <details>
                  <summary>№ {{ ticket.id }} · {{ ticket.subject }} · {{ ticketStatuses[ticket.status] }}</summary>
                  <p class="admin-email">{{ ticket.message }}</p>
                  <h3 v-if="ticket.answer">Ответ поддержки</h3>
                  <p v-if="ticket.answer" class="admin-email">{{ ticket.answer }}</p>
                  <p v-else>Ответа пока нет.</p>
                </details>
              </li>
            </ul>
            <button v-if="moreTickets" class="btn btn-quiet" type="button" :disabled="ticketsLoading" @click="loadTickets(true)">Показать ещё</button>
          </section>

          <section aria-labelledby="cab-data">
            <h2 class="sheet__title" id="cab-data">Мои данные</h2>
            <p class="view__sub" role="status" aria-live="polite" :class="{ 'form-error': auth.sync === 'error' }">{{ syncText }}</p>
            <div class="form-grid">
              <div class="field">
                <label class="label" for="p-name">Имя</label>
                <input id="p-name" class="input" type="text" autocomplete="given-name" v-model="state.profile.name" />
              </div>
              <div class="field">
                <label class="label" for="p-last">Фамилия</label>
                <input id="p-last" class="input" type="text" autocomplete="family-name" v-model="state.profile.last_name" />
              </div>
              <div class="field">
                <label class="label" for="p-phone">Телефон</label>
                <input id="p-phone" class="input" type="tel" autocomplete="tel" v-model="state.profile.phone" />
              </div>
              <div class="field">
                <label class="label" for="p-persona">Кто вы</label>
                <select id="p-persona" class="select" v-model="state.profile.persona_type">
                  <option v-for="p in PERSONAS" :key="p.value" :value="p.value">{{ p.label }}</option>
                </select>
              </div>
            </div>
          </section>

          <p class="form-error" role="alert" v-if="error">{{ error }}</p>
          <div class="account">
            <button class="btn btn-quiet" type="button" :disabled="busy" @click="logout">Выйти</button>
            <button class="text-link text-link--danger" type="button" :disabled="busy" @click="deleteAccount">Удалить аккаунт</button>
          </div>
        </div>
      </main>
    `,
  };
})();
