(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const PERSONAS = [
    { value: 'student', label: 'Студент IT-специальности' },
    { value: 'junior', label: 'Выпускник / джун' },
    { value: 'switcher', label: 'Перехожу в IT' },
    { value: 'specialist', label: 'Специалист (карьерный рост)' },
  ];

  // Как на backend (ГС1): хотя бы одна буква (латиница или кириллица) и одна цифра.
  const PASSWORD_LETTER = /[A-Za-zА-Яа-яЁё]/;
  const PASSWORD_DIGIT = /[0-9]/;

  // Возвращаем пользователя туда, куда он шёл, но только на внутренние страницы сайта.
  function safeRedirect(value) {
    const v = typeof value === 'string' ? value : '';
    return v.startsWith('/') && !v.startsWith('//') && !v.startsWith('/auth') ? v : '';
  }

  window.SkillPathComponents.Auth = {
    name: 'Auth',
    setup() {
      const route = VueRouter.useRoute();
      const router = VueRouter.useRouter();
      const Auth = window.SkillPathAuth;

      const form = Vue.reactive({ name: '', email: '', password: '', persona_type: 'student', pd_consent: false });
      const showPassword = Vue.ref(false);
      const loading = Vue.ref(false);
      const error = Vue.ref('');

      const isRegister = Vue.computed(() => route.query.mode !== 'login');
      const redirectTo = Vue.computed(() => safeRedirect(route.query.redirect));

      function setMode(m) {
        router.replace({ query: { ...route.query, mode: m } });
      }
      Vue.watch(isRegister, () => { error.value = ''; });

      function validate() {
        if (isRegister.value && form.name.trim().length < 1) return 'Укажите имя.';
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email.trim())) return 'Укажите корректный email.';
        if (isRegister.value && form.password.length < 8) return 'Пароль должен содержать не меньше 8 символов.';
        if (isRegister.value && !(PASSWORD_LETTER.test(form.password) && PASSWORD_DIGIT.test(form.password))) {
          return 'Пароль должен содержать буквы и цифры.';
        }
        if (!isRegister.value && !form.password) return 'Введите пароль.';
        if (isRegister.value && !form.pd_consent) return 'Нужно согласие на обработку персональных данных.';
        return '';
      }

      async function submit() {
        error.value = validate();
        if (error.value) return;
        if (!window.SkillPathAPI.isConfigured()) {
          error.value = window.SkillPathAPI.getConfigHelp() || 'Сервер не настроен (см. js/api.js).';
          return;
        }

        loading.value = true;
        try {
          const res = isRegister.value ? await Auth.register(form) : await Auth.login(form);
          if (res.error) {
            error.value = res.error.message;
            return;
          }

          // Направление, выбранное до входа (экран сравнения), применяем и ведём на оценку навыков.
          const pending = SkillPathDirections.normalizeCode(Auth.consumePendingDirection());
          if (pending) {
            const saved = await Auth.saveDirection(pending);
            if (saved.error) {
              error.value = 'Вход выполнен, но направление не сохранено: ' + saved.error.message + '. Выберите его ещё раз на экране сравнения.';
              return;
            }
            router.replace('/skills');
            return;
          }
          router.replace(redirectTo.value || (res.user.role === 'admin' ? '/admin' : res.user.role === 'content_manager' ? '/manage' : isRegister.value ? '/survey' : '/profile'));
        } finally {
          loading.value = false;
        }
      }

      return { PERSONAS, form, showPassword, loading, error, isRegister, setMode, submit };
    },
    template: `
      <main class="page auth-page" id="main">
        <section class="auth panel" aria-labelledby="auth-title">
          <h1 class="auth__title" id="auth-title">{{ isRegister ? 'Регистрация' : 'Вход' }}</h1>

          <form @submit.prevent="submit" novalidate>
            <div class="field" v-if="isRegister">
              <label class="label" for="a-name">Имя</label>
              <input id="a-name" class="input" type="text" autocomplete="given-name" v-model="form.name" />
            </div>
            <div class="field">
              <label class="label" for="a-email">Email</label>
              <input id="a-email" class="input" type="email" autocomplete="email" v-model="form.email" placeholder="you@example.com" />
            </div>
            <div class="field">
              <label class="label" for="a-pass">Пароль</label>
              <div class="pass">
                <input
                  id="a-pass"
                  class="input"
                  :type="showPassword ? 'text' : 'password'"
                  :autocomplete="isRegister ? 'new-password' : 'current-password'"
                  v-model="form.password"
                  :aria-describedby="isRegister ? 'a-pass-hint' : null"
                />
                <button type="button" class="pass__toggle" @click="showPassword = !showPassword" :aria-pressed="showPassword" :aria-label="showPassword ? 'Скрыть пароль' : 'Показать пароль'">
                  <svg v-if="!showPassword" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7Z"></path><circle cx="12" cy="12" r="3"></circle></svg>
                  <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-7 0-11-7-11-7a21.8 21.8 0 0 1 5.06-5.94M9.9 4.24A10.94 10.94 0 0 1 12 4c7 0 11 7 11 7a21.8 21.8 0 0 1-2.16 3.19M14.12 14.12a3 3 0 1 1-4.24-4.24"></path><line x1="1" y1="1" x2="23" y2="23"></line></svg>
                </button>
              </div>
              <span class="small" id="a-pass-hint" v-if="isRegister">Не меньше 8 символов, буквы и цифры. Пароль хранится на сервере только в зашифрованном виде.</span>
            </div>
            <div class="field" v-if="isRegister">
              <label class="label" for="a-persona">Кто вы</label>
              <select id="a-persona" class="select" v-model="form.persona_type">
                <option v-for="p in PERSONAS" :key="p.value" :value="p.value">{{ p.label }}</option>
              </select>
            </div>

            <div class="field auth__consent" v-if="isRegister">
              <input id="a-consent" type="checkbox" v-model="form.pd_consent" />
              <label for="a-consent" class="small">
                Я согласен(-на) на обработку персональных данных (email и имя) в соответствии с
                <router-link to="/privacy" target="_blank" rel="noopener">политикой обработки персональных данных</router-link>.
              </label>
            </div>

            <div v-if="error" class="note error" role="alert">{{ error }}</div>

            <div class="actions">
              <button class="btn btn-primary btn-block" type="submit" :disabled="loading">
                {{ loading ? 'Подождите…' : (isRegister ? 'Зарегистрироваться' : 'Войти') }}
              </button>
            </div>
          </form>

          <p class="small auth__switch">
            <template v-if="isRegister">Уже есть аккаунт? <button type="button" class="link-btn" @click="setMode('login')">Войти</button></template>
            <template v-else>Впервые здесь? <button type="button" class="link-btn" @click="setMode('register')">Создать аккаунт</button></template>
          </p>
        </section>
      </main>
    `,
  };
})();
