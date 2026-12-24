(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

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
      const unreadReplies = Vue.ref(0);
      const unreadOnly = Vue.ref(false);
      const readingReply = Vue.ref(false);

      async function loadTickets(append = false) {
        if (ticketsLoading.value || readingReply.value) return;
        ticketsLoading.value = true;
        ticketError.value = '';
        const params = new URLSearchParams({ limit: 20 });
        if (unreadOnly.value) params.set('unread_only', 'true');
        if (append) params.set('before', tickets.value[tickets.value.length - 1].id);
        try {
          const result = await SkillPathAPI.myTickets(params);
          if (result.error) {
            ticketError.value = result.error.message;
            return;
          }
          tickets.value = append ? tickets.value.concat(result.data.items) : result.data.items;
          unreadReplies.value = result.data.unread_replies ?? 0;
          moreTickets.value = result.data.items.length === 20;
        } finally {
          ticketsLoading.value = false;
        }
      }

      function showTickets(onlyUnread) {
        ticketsSection.value?.focus();
        if (onlyUnread === unreadOnly.value) return;
        unreadOnly.value = onlyUnread;
        tickets.value = [];
        moreTickets.value = false;
        return loadTickets();
      }

      async function markReplyRead(ticket) {
        if (readingReply.value || ticketsLoading.value || !ticket.unread_reply) return;
        readingReply.value = true;
        ticketError.value = '';
        try {
          const result = await SkillPathAPI.markTicketReplyRead(ticket.id);
          if (result.error) {
            ticketError.value = result.error.message;
            return;
          }
          ticket.unread_reply = false;
          unreadReplies.value = Math.max(0, unreadReplies.value - 1);
        } finally {
          readingReply.value = false;
        }
      }

      Vue.onMounted(() => {
        if (!learner.value) return;
        loadTickets();
        if (route.query.section === 'tickets') ticketsSection.value?.focus();
      });
      const state = SkillPathStore.state;
      const auth = SkillPathAuth.auth;
      const learner = Vue.computed(() => auth.user?.role === 'user');
      const D = window.SkillPathDirections;
      const map = SkillPathStore.skillMap;
      const activePlan = SkillPathStore.activePlan;
      const time = window.SkillPathTime;

      const displayName = Vue.computed(() => ((auth.user && auth.user.name) || '').trim());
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
        if (!learner.value) return;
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
          { label: 'цель по плану', value: time.formatDate(p.daily_target_date || p.target_date, { day: 'numeric', month: 'long', year: 'numeric' }) },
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
      const profile = Vue.reactive({ name: auth.user ? auth.user.name : '', reminders_on: true });
      const emailVerified = Vue.ref(false);
      const profileReady = Vue.ref(false);
      const message = Vue.ref('');
      const password = Vue.reactive({ current_password: '', password: '', repeat: '' });
      Vue.onMounted(async () => {
        const res = await SkillPathAPI.me();
        if (res.error) { error.value = res.error.message; return; }
        Object.assign(profile, { name: res.data.name, reminders_on: res.data.reminders_on });
        emailVerified.value = res.data.email_verified;
        profileReady.value = true;
      });

      // Имя и напоминания сохраняются вместе. У смены пароля своя форма.
      async function saveProfile() {
        busy.value = true; error.value = ''; message.value = '';
        try {
          const res = await SkillPathAPI.updateProfile(profile);
          if (res.error) { error.value = res.error.message; return; }
          Object.assign(auth.user, res.data);
          profile.name = res.data.name;
          message.value = 'Данные сохранены.';
        } finally { busy.value = false; }
      }

      async function resendConfirmation() {
        busy.value = true; error.value = ''; message.value = '';
        try {
          const res = await SkillPathAPI.resendConfirmation();
          if (res.error) error.value = res.error.message;
          else message.value = res.data.message;
        } finally { busy.value = false; }
      }

      async function changePassword() {
        error.value = ''; message.value = '';
        if (password.password !== password.repeat) { error.value = 'Пароли не совпадают.'; return; }
        busy.value = true;
        try {
          const res = await SkillPathAPI.changePassword({ current_password: password.current_password, password: password.password });
          if (res.error) { error.value = res.error.message; return; }
          password.current_password = ''; password.password = ''; password.repeat = '';
          message.value = res.data.message;
        } finally { busy.value = false; }
      }

      async function logout() {
        busy.value = true;
        await SkillPathAuth.logout();
        busy.value = false;
        router.push('/');
      }

      async function deleteAccount() {
        error.value = '';
        if (!window.confirm('Удалить аккаунт, оценки, план, историю, связанные обращения и письма? Это действие необратимо.')) return;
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
        state, auth, learner, displayName, directionKey, role, readiness, figures, nextAction,
        chart, history, assessmentsError, syncText, busy, error, logout, deleteAccount,
        profile, profileReady, emailVerified, message, password, saveProfile, resendConfirmation, changePassword,
        ticketStatuses, tickets, ticketError, ticketsLoading, moreTickets, ticketsSection, loadTickets,
        unreadReplies, unreadOnly, readingReply, showTickets, markReplyRead,
      };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <header class="who">
            <gauge v-if="learner && readiness !== null" :value="readiness" label="Готовность к позиции" />
            <div class="who__text">
              <h1 class="view__title">{{ displayName || 'Личный кабинет' }}</h1>
              <p class="view__sub" v-if="learner && role">{{ role }}</p>
              <p class="view__sub">{{ auth.user && auth.user.email }}</p>
            </div>
            <router-link v-if="learner && directionKey" class="btn btn-quiet" to="/survey">Изменить направление</router-link>
            <dl class="figures" v-if="learner && figures.length">
              <div v-for="f in figures" :key="f.label"><dt>{{ f.label }}</dt><dd>{{ f.value }}</dd></div>
            </dl>
          </header>

          <div class="alert" v-if="learner && unreadReplies" role="status">
            <p><strong>Новых ответов поддержки: {{ unreadReplies }}</strong></p>
            <button type="button" class="btn btn-quiet" :disabled="ticketsLoading || readingReply" @click="showTickets(true)">Показать новые ответы</button>
          </div>

          <state-block v-if="learner && nextAction" :icon="nextAction.icon" :title="nextAction.title">
            <router-link class="btn btn-primary" :to="nextAction.to">{{ nextAction.label }}</router-link>
          </state-block>

          <section class="sheet" v-if="learner && chart.length > 1" aria-labelledby="cab-chart">
            <h2 class="sheet__title" id="cab-chart">Динамика готовности</h2>
            <ol class="spark">
              <li v-for="c in chart" :key="c.id"><span>{{ c.value }}%</span><i :style="{ height: c.value * 0.6 + '%' }" aria-hidden="true"></i><span>{{ c.when }}</span></li>
            </ol>
          </section>

          <section class="sheet" v-if="learner && (history.length || assessmentsError)" aria-labelledby="cab-log">
            <h2 class="sheet__title" id="cab-log">История</h2>
            <p class="form-error" role="alert" v-if="assessmentsError">Не удалось загрузить историю оценок: {{ assessmentsError }}</p>
            <ol class="log" tabindex="0">
              <li v-for="(e, i) in history" :key="i"><span>{{ e.text }}</span><time>{{ e.when }}</time></li>
            </ol>
          </section>

          <section v-if="learner" class="sheet tickets-sheet" aria-labelledby="cab-tickets" tabindex="-1" ref="ticketsSection">
            <h2 class="sheet__title" id="cab-tickets">Мои обращения</h2>
            <router-link class="btn btn-quiet" to="/support">Написать в поддержку</router-link>
            <button v-if="unreadOnly" type="button" class="btn btn-quiet" :disabled="ticketsLoading || readingReply" @click="showTickets(false)">Все обращения</button>
            <p v-if="ticketsLoading" role="status">Загружаем обращения…</p>
            <p v-if="ticketError" class="form-error" role="alert">{{ ticketError }}</p>
            <button v-if="ticketError" class="btn btn-quiet" type="button" @click="loadTickets()">Повторить</button>
            <p v-if="!tickets.length && !ticketsLoading && !ticketError">{{ unreadOnly ? 'Новых ответов нет.' : 'У вас пока нет обращений.' }}</p>
            <ul v-if="tickets.length" class="rows admin-rows">
              <li v-for="ticket in tickets" :key="ticket.id">
                <details>
                  <summary>№ {{ ticket.id }} · {{ ticket.subject }} · {{ ticketStatuses[ticket.status] }}<template v-if="ticket.unread_reply"> · Новый ответ</template></summary>
                  <p class="admin-email">{{ ticket.message }}</p>
                  <h3 v-if="ticket.answer">Ответ поддержки</h3>
                  <p v-if="ticket.answer" class="admin-email">{{ ticket.answer }}</p>
                  <p v-else>Ответа пока нет.</p>
                  <button v-if="ticket.unread_reply" class="btn btn-quiet" type="button" :disabled="readingReply || ticketsLoading" @click="markReplyRead(ticket)">Отметить прочитанным</button>
                </details>
              </li>
            </ul>
            <button v-if="moreTickets" class="btn btn-quiet" type="button" :disabled="ticketsLoading || readingReply" @click="loadTickets(true)">Показать ещё</button>
          </section>

          <section aria-labelledby="cab-data">
            <h2 class="sheet__title" id="cab-data">Мои данные</h2>
            <p class="view__sub" role="status" aria-live="polite" :class="{ 'form-error': auth.sync === 'error' }">{{ syncText }}</p>
            <p>{{ auth.user ? auth.user.email : '' }} · {{ profileReady ? (emailVerified ? 'Email подтверждён' : 'Email не подтверждён') : 'Загружаем…' }}</p>
            <button v-if="profileReady && !emailVerified" class="btn btn-quiet" type="button" :disabled="busy" @click="resendConfirmation">Отправить подтверждение повторно</button>
            <form @submit.prevent="saveProfile">
            <div class="form-grid">
              <div class="field">
                <label class="label" for="p-name">Имя</label>
                <input id="p-name" class="input" type="text" autocomplete="given-name" v-model="profile.name" maxlength="100" required />
              </div>
            </div>
            <p v-if="learner"><label><input type="checkbox" v-model="profile.reminders_on" /> Еженедельные напоминания о плане</label></p>
            <button class="btn btn-primary" type="submit" :disabled="busy || !profileReady">Сохранить данные</button>
            </form>
          </section>

          <section aria-labelledby="cab-password">
            <h2 class="sheet__title" id="cab-password">Смена пароля</h2>
            <form @submit.prevent="changePassword">
              <div class="field"><label class="label" for="p-current">Текущий пароль</label><input class="input" id="p-current" type="password" autocomplete="current-password" v-model="password.current_password" maxlength="128" required /></div>
              <div class="field"><label class="label" for="p-new">Новый пароль</label><input class="input" id="p-new" type="password" autocomplete="new-password" v-model="password.password" minlength="8" maxlength="128" required /></div>
              <p class="small">Не меньше 8 символов, буквы и цифры. Остальные сессии будут завершены.</p>
              <div class="field"><label class="label" for="p-repeat">Повторите новый пароль</label><input class="input" id="p-repeat" type="password" autocomplete="new-password" v-model="password.repeat" minlength="8" maxlength="128" required /></div>
              <button class="btn btn-primary" type="submit" :disabled="busy">Изменить пароль</button>
            </form>
          </section>

          <p role="status" aria-live="polite" v-if="message">{{ message }}</p>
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
