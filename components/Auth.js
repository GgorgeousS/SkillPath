(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const PERSONAS = [
    { value: 'student', label: 'Студент IT-специальности' },
    { value: 'junior', label: 'Выпускник / джун' },
    { value: 'switcher', label: 'Перехожу в IT' },
    { value: 'specialist', label: 'Специалист (карьерный рост)' },
  ];

  const PERKS = [
    'Прогресс и план сохраняются и доступны с любого устройства',
    'Личный кабинет с историей обучения',
    'Roadmap и рекомендации строятся под вас',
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

      const mode = Vue.ref(route.query.mode === 'login' ? 'login' : 'register');
      const form = Vue.reactive({ name: '', email: '', password: '', persona_type: 'student', pd_consent: false });
      const showPassword = Vue.ref(false);
      const loading = Vue.ref(false);
      const error = Vue.ref('');

      const isRegister = Vue.computed(() => mode.value === 'register');
      const redirectTo = Vue.computed(() => safeRedirect(route.query.redirect));

      function setMode(m) {
        mode.value = m;
        error.value = '';
      }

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
          router.replace(redirectTo.value || (isRegister.value ? '/survey' : '/profile'));
        } finally {
          loading.value = false;
        }
      }

      return { PERSONAS, PERKS, mode, form, showPassword, loading, error, isRegister, setMode, submit };
    },
    template: `
      <main class="page" id="main">
        <div class="shell">
          <div class="phone">
            <div class="topbar">
              <button class="back" type="button" @click="$router.back()" aria-label="Назад">←</button>
              <div class="topbar-title">SkillPath</div>
              <div class="topbar-right" aria-hidden="true">
                <img class="logo-mini" src="./assets/logo-mark.png" alt="" />
              </div>
            </div>
            <p class="subtitle">{{ isRegister ? 'Создайте аккаунт, чтобы пройти опрос' : 'Войдите в личный кабинет' }}</p>

            <div class="content compact">
              <div class="auth">
                <aside class="auth__aside">
                  <div class="auth__aside-inner">
                    <span class="auth__kicker">SkillPath</span>
                    <h2 class="auth__headline">Ваш путь в IT — <span>под вашим контролем</span></h2>
                    <ul class="auth__perks">
                      <li v-for="p in PERKS" :key="p"><span class="auth__perk-icon" aria-hidden="true">✓</span>{{ p }}</li>
                    </ul>
                    <p class="auth__note">🔒 Пароль хранится на сервере только в зашифрованном виде.</p>
                  </div>
                </aside>

                <section class="auth__card panel" aria-labelledby="auth-title">
                  <div class="tabs" role="tablist" aria-label="Вход или регистрация">
                    <button type="button" role="tab" class="tabs__tab" :class="{ 'is-active': !isRegister }" :aria-selected="!isRegister ? 'true' : 'false'" @click="setMode('login')">Вход</button>
                    <button type="button" role="tab" class="tabs__tab" :class="{ 'is-active': isRegister }" :aria-selected="isRegister ? 'true' : 'false'" @click="setMode('register')">Регистрация</button>
                  </div>

                  <h1 class="h2 auth__title" id="auth-title">{{ isRegister ? 'Создать аккаунт' : 'С возвращением' }}</h1>

                  <form @submit.prevent="submit" novalidate>
                    <div class="field" v-if="isRegister">
                      <label class="label" for="a-name">Имя</label>
                      <div class="input-icon">
                        <span class="input-icon__icon" aria-hidden="true">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="7" r="4"></circle><path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"></path></svg>
                        </span>
                        <input id="a-name" class="input" type="text" autocomplete="given-name" v-model="form.name" />
                      </div>
                    </div>
                    <div class="field">
                      <label class="label" for="a-email">Email</label>
                      <div class="input-icon">
                        <span class="input-icon__icon" aria-hidden="true">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"></rect><path d="m2 7 10 6 10-6"></path></svg>
                        </span>
                        <input id="a-email" class="input" type="email" autocomplete="email" v-model="form.email" placeholder="you@example.com" />
                      </div>
                    </div>
                    <div class="field">
                      <label class="label" for="a-pass">Пароль</label>
                      <div class="input-icon">
                        <span class="input-icon__icon" aria-hidden="true">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="10" rx="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></svg>
                        </span>
                        <input
                          id="a-pass"
                          class="input"
                          :type="showPassword ? 'text' : 'password'"
                          :autocomplete="isRegister ? 'new-password' : 'current-password'"
                          v-model="form.password"
                          :aria-describedby="isRegister ? 'a-pass-hint' : null"
                        />
                        <button type="button" class="input-icon__toggle" @click="showPassword = !showPassword" :aria-pressed="showPassword" :aria-label="showPassword ? 'Скрыть пароль' : 'Показать пароль'">
                          <svg v-if="!showPassword" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7Z"></path><circle cx="12" cy="12" r="3"></circle></svg>
                          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-7 0-11-7-11-7a21.8 21.8 0 0 1 5.06-5.94M9.9 4.24A10.94 10.94 0 0 1 12 4c7 0 11 7 11 7a21.8 21.8 0 0 1-2.16 3.19M14.12 14.12a3 3 0 1 1-4.24-4.24"></path><line x1="1" y1="1" x2="23" y2="23"></line></svg>
                        </button>
                      </div>
                      <span class="small" id="a-pass-hint" v-if="isRegister">Не меньше 8 символов, буквы и цифры.</span>
                    </div>
                    <div class="field" v-if="isRegister">
                      <label class="label" for="a-persona">Кто вы</label>
                      <div class="input-icon">
                        <span class="input-icon__icon" aria-hidden="true">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="13" rx="2"></rect><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                        </span>
                        <select id="a-persona" class="select" v-model="form.persona_type">
                          <option v-for="p in PERSONAS" :key="p.value" :value="p.value">{{ p.label }}</option>
                        </select>
                      </div>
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
              </div>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
