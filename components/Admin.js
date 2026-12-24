(function () {
  'use strict';

  const roles = { user: 'Пользователь', content_manager: 'Контент-менеджер', admin: 'Администратор' };
  const statuses = { active: 'Активна', unconfirmed: 'Не подтверждена', blocked: 'Заблокирована', deleted: 'Удалена' };
  const ticketStatuses = { new: 'Новое', in_progress: 'В работе', closed: 'Закрыто' };
  const deliveryStatuses = {
    logged: 'В журнале',
    sending: 'Ожидает результата',
    accepted: 'Принято почтовым сервисом',
    failed: 'Отправка не подтверждена',
  };
  const sections = { users: 'Пользователи', tickets: 'Обращения', emails: 'Письма', audit: 'Аудит' };
  const actions = {
    'account.role': 'Смена роли',
    'account.block': 'Блокировка',
    'account.unblock': 'Разблокировка',
    'reminders.send': 'Запуск напоминаний',
    'ticket.status': 'Статус обращения',
    'ticket.reply': 'Ответ на обращение',
    'faq.publish': 'Публикация в FAQ',
  };

  window.SkillPathComponents.Admin = {
    setup() {
      const api = window.SkillPathAPI;
      const section = Vue.ref('users');
      const query = Vue.ref('');
      const ticketStatus = Vue.ref('');
      const appliedQuery = Vue.ref('');
      const rows = Vue.ref([]);
      const loading = Vue.ref(false);
      const busy = Vue.ref(false);
      const error = Vue.ref('');
      const notice = Vue.ref('');
      const hasMore = Vue.ref(false);
      const pageSize = 30;
      function accountLink(row) {
        if (!['confirm_email', 'reset_password'].includes(row.kind) || typeof row.body !== 'string') return '';
        const match = row.body.match(/\/#\/(confirm-email|reset-password)\?token=[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])/);
        return match ? match[0] : '';
      }
      let requestId = 0;

      async function load(append = false) {
        const id = ++requestId;
        loading.value = true;
        error.value = '';
        if (!append) {
          rows.value = [];
          hasMore.value = false;
        }
        const params = new URLSearchParams({ limit: pageSize });
        if (section.value === 'users') params.set('q', appliedQuery.value);
        if (section.value === 'tickets' && ticketStatus.value) params.set('status', ticketStatus.value);
        if (append) params.set('before', rows.value[rows.value.length - 1].id);
        const result = await api.adminList(section.value, params);
        if (id !== requestId) return;
        loading.value = false;
        if (result.error) {
          error.value = result.error.message;
          return;
        }
        const items = result.data.items;
        rows.value = rows.value.concat(items.map((item) => ({ ...item, newRole: item.role, draftAnswer: '' })));
        hasMore.value = items.length === pageSize;
      }

      function open(next) {
        section.value = next;
        notice.value = '';
        load();
      }

      function search() {
        appliedQuery.value = query.value.trim();
        load();
      }

      async function perform(task, message) {
        if (busy.value) return;
        busy.value = true;
        error.value = notice.value = '';
        try {
          const result = await task();
          if (result.error) error.value = result.error.message;
          else {
            notice.value = message(result.data);
            await load();
          }
        } finally {
          busy.value = false;
        }
      }

      function change(row, action) {
        const label = { role: 'Изменить роль', block: 'Заблокировать', unblock: 'Разблокировать' }[action];
        if (!window.confirm(label + ' для ' + row.email + '?')) return;
        perform(() => api.adminChange(row.id, action, row.newRole), () => 'Изменение сохранено.');
      }

      function updateTicket(row, status) {
        const answer = status === 'closed' ? row.draftAnswer.trim() : null;
        if (status === 'closed' && !answer) return;
        perform(() => api.adminTicket(row.id, { status, answer }), () =>
          status === 'closed' ? 'Ответ сохранён. Обращение закрыто.' : 'Обращение взято в работу.');
      }

      // Публикация в FAQ делает ответ доступным гостям. Это отдельное действие после ответа пользователю.
      function publishFaq(row) {
        const question = row.faq_question?.trim() || '';
        const answer = row.faq_answer?.trim() || '';
        if (question.length < 3 || !answer) return;
        return perform(() => api.publishFaq(row.id, { question, answer }), () => 'Вопрос опубликован в FAQ.');
      }

      function reminders() {
        if (!window.confirm('Отправить еженедельные напоминания пользователям?')) return;
        perform(api.adminReminders, (result) =>
          'Обработано успешно: ' + result.sent + '. Пропущено: ' + result.skipped + '. Ошибок: ' + result.failed + '.');
      }

      const stamp = (value) => new Date(value).toLocaleString('ru-RU', {
        dateStyle: 'medium', timeStyle: 'short',
      });
      function detail(row) {
        if (row.action === 'account.role') return roles[row.details.before] + ' → ' + roles[row.details.after];
        if (row.action === 'reminders.send') return 'Добавлено: ' + row.details.sent + ', пропущено: ' + row.details.skipped + ', ошибок: ' + row.details.failed;
        return '';
      }
      Vue.onMounted(load.bind(null, false));
      return { roles, statuses, sections, actions, deliveryStatuses, section, query, rows, loading, busy,
        error, notice, hasMore, open, search, load, change, reminders, stamp, detail, accountLink,
        ticketStatuses, ticketStatus, updateTicket, publishFaq };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <h1 class="view__title">Панель администратора</h1>
          <nav class="view__actions" aria-label="Разделы панели">
            <button v-for="(label, key) in sections" :key="key" type="button" class="btn"
              :class="section === key ? 'btn-primary' : 'btn-quiet'" :aria-pressed="section === key"
              :disabled="busy" @click="open(key)">{{ label }}</button>
          </nav>
          <form v-if="section === 'users'" class="view__actions" @submit.prevent="search">
            <label for="admin-search">Поиск по имени или email</label>
            <input id="admin-search" type="search" class="input" v-model="query" maxlength="254" />
            <button type="submit" class="btn btn-primary" :disabled="busy">Найти</button>
          </form>
          <div v-if="section === 'tickets'" class="view__actions">
            <label for="admin-ticket-status">Статус</label>
            <select id="admin-ticket-status" class="select" v-model="ticketStatus" @change="load()" :disabled="busy">
              <option value="">Все</option>
              <option v-for="(label, code) in ticketStatuses" :key="code" :value="code">{{ label }}</option>
            </select>
          </div>
          <div v-if="section === 'emails'" class="view__actions">
            <button type="button" class="btn btn-primary" :disabled="busy" @click="reminders">Отправить напоминания сейчас</button>
          </div>
          <p v-if="notice" role="status">{{ notice }}</p>
          <p v-if="error" class="form-error" role="alert">{{ error }}</p>
          <p v-if="loading" role="status">Загружаем…</p>
          <p v-else-if="!rows.length && !error">Записей пока нет.</p>
          <section v-if="rows.length" class="sheet admin-sheet" :aria-label="sections[section]">
            <ul class="rows admin-rows">
              <li v-for="row in rows" :key="row.id">
                <template v-if="section === 'users'">
                  <strong>{{ row.name }}</strong>
                  <p>{{ row.email }}</p>
                  <div class="admin-user__meta">
                    <span :class="row.role === 'admin' ? 'admin-user__admin' : row.role === 'content_manager' ? 'admin-user__manager' : ''">{{ roles[row.role] || row.role }}</span>
                    <span :class="{ 'admin-user__blocked': row.status === 'blocked' }">{{ statuses[row.status] || row.status }}</span>
                  </div>
                  <p v-if="row.locked_until && Date.parse(row.locked_until) > Date.now()">Вход временно закрыт до {{ stamp(row.locked_until) }}</p>
                  <div v-if="row.status !== 'deleted'" class="view__actions">
                    <select class="select" v-model="row.newRole" :aria-label="'Роль ' + row.email" :disabled="busy">
                      <option v-for="(label, key) in roles" :value="key" :key="key">{{ label }}</option>
                    </select>
                    <button class="btn btn-quiet" type="button" :disabled="busy || row.role === row.newRole" @click="change(row, 'role')">Сохранить роль</button>
                    <button class="btn btn-quiet" type="button" :disabled="busy"
                      @click="change(row, row.status === 'blocked' ? 'unblock' : 'block')">{{ row.status === 'blocked' ? 'Разблокировать' : 'Заблокировать' }}</button>
                  </div>
                </template>
                <template v-else-if="section === 'tickets'">
                  <strong>№ {{ row.id }} · {{ row.subject }}</strong>
                  <p>{{ ticketStatuses[row.status] }} · {{ stamp(row.created_at) }}</p>
                  <p>{{ row.name }} · {{ row.email }}</p>
                  <p class="admin-email">{{ row.message }}</p>
                  <button v-if="row.status === 'new'" type="button" class="btn btn-quiet"
                    :disabled="busy" @click="updateTicket(row, 'in_progress')">Взять в работу</button>
                  <form v-else-if="row.status === 'in_progress'" @submit.prevent="updateTicket(row, 'closed')">
                    <div class="field">
                      <label class="label" :for="'ticket-answer-' + row.id">Ответ на обращение № {{ row.id }}</label>
                      <textarea :id="'ticket-answer-' + row.id" class="input textarea" rows="4" maxlength="4000" required v-model="row.draftAnswer"></textarea>
                    </div>
                    <button class="btn btn-primary" type="submit" :disabled="busy || !row.draftAnswer.trim()">Ответить и закрыть</button>
                  </form>
                  <template v-else-if="row.answer">
                    <strong>Ответ</strong>
                    <p class="admin-email">{{ row.answer }}</p>
                    <details>
                      <summary>{{ row.faq_id ? 'Изменить вопрос в FAQ' : 'Добавить вопрос в FAQ' }}</summary>
                      <form @submit.prevent="publishFaq(row)">
                        <p>Сформулируйте общий вопрос и ответ. Они появятся на публичной странице поддержки.</p>
                        <div class="field">
                          <label class="label" :for="'faq-question-' + row.id">Вопрос для FAQ</label>
                          <input :id="'faq-question-' + row.id" class="input" v-model="row.faq_question"
                            minlength="3" maxlength="160" required />
                        </div>
                        <div class="field">
                          <label class="label" :for="'faq-answer-' + row.id">Ответ для FAQ</label>
                          <textarea :id="'faq-answer-' + row.id" class="input textarea" v-model="row.faq_answer"
                            rows="4" maxlength="4000" required></textarea>
                        </div>
                        <button class="btn btn-primary" type="submit" :disabled="busy">Опубликовать в FAQ</button>
                      </form>
                    </details>
                  </template>
                </template>
                <template v-else-if="section === 'emails'">
                  <strong>{{ row.to_email }}</strong>
                  <p>{{ row.kind }} · {{ stamp(row.created_at) }}<template v-if="row.delivery_status"> · {{ deliveryStatuses[row.delivery_status] }}</template></p>
                  <details v-if="row.body !== null"><summary>{{ row.subject }}</summary><p class="admin-email">{{ row.body }}</p><a v-if="accountLink(row)" :href="accountLink(row)" target="_blank" rel="noopener noreferrer">Открыть ссылку из письма</a></details>
                </template>
                <template v-else>
                  <strong>{{ actions[row.action] || row.action }}</strong>
                  <p>{{ stamp(row.created_at) }} · {{ row.actor_id === null ? 'Автор отсутствует' : 'Автор № ' + row.actor_id }}</p>
                  <p v-if="row.entity_id !== null">Запись № {{ row.entity_id }}</p>
                  <p v-if="detail(row)">{{ detail(row) }}</p>
                </template>
              </li>
            </ul>
          </section>
          <button v-if="hasMore" type="button" class="btn btn-quiet" :disabled="busy || loading" @click="load(true)">Показать ещё</button>
        </div>
      </main>
    `,
  };
})();
