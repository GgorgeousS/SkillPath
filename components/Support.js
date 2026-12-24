(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const FAQ = [
    {
      q: 'Сколько времени занимает первый опрос?',
      a: 'Обычно около 5 минут: нужно отметить интересные темы и получить рекомендованные направления.',
    },
    {
      q: 'Как считается процент готовности?',
      a: 'По последней завершённой оценке навыков и выполненным после неё шагам плана. Для каждого навыка, который нужен позиции, берётся доля требуемого уровня, которой вы достигли (уровень выше требуемого засчитывается как 100 %). Доли складываются с учётом веса навыка и делятся на сумму весов. Навыки, не нужные позиции, не учитываются; результат округляется до целого процента.',
    },
    {
      q: 'Как изменить темп обучения?',
      a: 'В разделе «Карьерный план» нажмите «Изменить план» и укажите, сколько часов в неделю готовы учиться. Сроки шагов пересчитаются, отметки о выполненных шагах останутся.',
    },
    {
      q: 'Можно ли сменить направление?',
      a: 'Да. Откройте «Направления», выберите другое и заново оцените навыки - после этого постройте план для нового направления.',
    },
    {
      q: 'Где хранятся мои данные?',
      a: 'В вашем аккаунте на сервере (база данных PostgreSQL): ответы, навыки, план, отметки заданий и история обучения. Пароль хранится только в зашифрованном виде. Данные доступны после входа с любого устройства.',
    },
    {
      q: 'Как удалить свои данные?',
      a: 'В личном кабинете нажмите «Удалить аккаунт». Вместе с аккаунтом удаляются оценки, план, история, связанные обращения и записи в журнале писем.',
    },
  ];

  window.SkillPathComponents.Support = {
    name: 'Support',
    setup() {

      const auth = SkillPathAuth.auth;
      const publishedFaq = Vue.ref([]);
      const faqError = Vue.ref('');
      const faq = Vue.computed(() => FAQ.concat(publishedFaq.value));
      async function loadFaq() {
        faqError.value = '';
        const res = await SkillPathAPI.getFaq();
        if (res.error) faqError.value = res.error.message;
        else publishedFaq.value = res.data.items;
      }
      Vue.onMounted(loadFaq);
      const form = Vue.reactive({
        name: (auth.user ? auth.user.name : ''),
        email: (auth.user && auth.user.email) || '',
        subject: '',
        message: '',
      });
      const status = Vue.ref({ type: 'idle', message: '' });
      const isSending = Vue.ref(false);

      const canSend = Vue.computed(() => {
        const email = form.email.trim();
        return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) && form.subject.trim().length >= 3 && form.message.trim().length >= 5;
      });

      // Новое сообщение создаёт обращение. В список частых вопросов оно автоматически не попадает.
      async function send() {
        status.value = { type: 'idle', message: '' };
        if (!canSend.value) {
          status.value = { type: 'error', message: 'Укажите email, тему (от 3 символов) и сообщение (от 5 символов).' };
          return;
        }
        if (!SkillPathAPI.isConfigured()) {
          status.value = { type: 'error', message: 'Сервис обратной связи сейчас недоступен. Попробуйте позже.' };
          return;
        }

        isSending.value = true;
        try {
          const res = await SkillPathAPI.sendFeedback({
            name: form.name.trim() || 'Аноним',
            email: form.email.trim(),
            subject: form.subject.trim(),
            message: form.message.trim(),
          });
          if (res.error) {
            status.value = { type: 'error', message: 'Не удалось отправить сообщение: ' + res.error.message };
            return;
          }
          status.value = { type: 'success', message: 'Обращение № ' + res.data.id + ' принято. Статус: «Новое».' };
          form.subject = '';
          form.message = '';
        } catch (e) {
          status.value = { type: 'error', message: e.message || String(e) };
        } finally {
          isSending.value = false;
        }
      }

      return { faq, faqError, loadFaq, form, status, isSending, send, auth };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <header>
            <h1 class="view__title">Поддержка</h1>
          </header>
          <div class="cols2">
            <section aria-labelledby="faq-title">
              <h2 class="sheet__title" id="faq-title">Частые вопросы</h2>
              <ul class="rows">
                <li v-for="item in faq" :key="item.id ?? item.q">
                  <details class="kb"><summary><b>{{ item.q }}</b></summary><p>{{ item.a }}</p></details>
                </li>
              </ul>
              <p v-if="faqError" role="status">Не удалось загрузить новые вопросы.
                <button class="link-btn" type="button" @click="loadFaq">Повторить</button>
              </p>
            </section>

            <section class="sheet" aria-labelledby="fb-title">
              <h2 class="sheet__title" id="fb-title">Написать нам</h2>
              <div class="field">
                <label class="label" for="fb-name">Имя</label>
                <input id="fb-name" class="input" type="text" autocomplete="name" v-model="form.name" />
              </div>
              <div class="field">
                <label class="label" for="fb-email">Email для ответа</label>
                <input id="fb-email" class="input" type="email" autocomplete="email" v-model="form.email" placeholder="you@example.com" />
              </div>
              <div class="field">
                <label class="label" for="fb-subject">Тема</label>
                <input id="fb-subject" class="input" type="text" maxlength="120" v-model="form.subject" />
              </div>
              <div class="field">
                <label class="label" for="fb-msg">Сообщение</label>
                <textarea id="fb-msg" class="input textarea" rows="5" maxlength="2000" v-model="form.message"></textarea>
              </div>

              <div v-if="status.type !== 'idle'" class="note" :class="status.type" :role="status.type === 'error' ? 'alert' : 'status'">
                {{ status.message }}
                <router-link v-if="status.type === 'success' && auth.user" :to="{ path: '/profile', query: { section: 'tickets' } }">Мои обращения</router-link>
              </div>

              <div class="view__actions">
                <button class="btn btn-primary" type="button" :disabled="isSending" @click="send">
                  {{ isSending ? 'Отправка…' : 'Отправить' }}
                </button>
              </div>
            </section>
          </div>
        </div>
      </main>
    `,
  };
})();
