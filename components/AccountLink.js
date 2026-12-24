(function () {
  'use strict';
  window.SkillPathComponents = window.SkillPathComponents || {};
  window.SkillPathComponents.AccountLink = {
    name: 'AccountLink',
    setup() {
      const route = VueRouter.useRoute();
      const router = VueRouter.useRouter();
      const mode = Vue.computed(() => route.path.slice(1));
      const title = Vue.computed(() => mode.value === 'confirm-email' ? 'Подтверждение email' : 'Восстановление пароля');
      const form = Vue.reactive({ email: '', password: '', repeat: '' });
      const busy = Vue.ref(false), done = Vue.ref(false), error = Vue.ref(''), message = Vue.ref('');
      // Токен остаётся в памяти компонента, убирается из адресной строки.
      let token = typeof route.query.token === 'string' ? route.query.token : '';
      Vue.onMounted(() => { if (token) router.replace({ path: route.path, query: {} }); });
      Vue.watch(() => route.query.token, (value) => {
        if (typeof value !== 'string' || !value) return;
        token = value; done.value = false; error.value = ''; message.value = '';
        router.replace({ path: route.path, query: {} });
      });
      // Подтверждение почты и сброс пароля приходят на одну форму. Действие зависит от маршрута.
      async function submit() {
        error.value = ''; message.value = '';
        if (mode.value === 'reset-password' && form.password !== form.repeat) {
          error.value = 'Пароли не совпадают.'; return;
        }
        if (mode.value !== 'forgot-password' && !token) {
          error.value = 'В ссылке нет токена. Запросите новое письмо.'; return;
        }
        busy.value = true;
        try {
          let res;
          if (mode.value === 'forgot-password') res = await SkillPathAPI.forgotPassword({ email: form.email.trim() });
          else if (mode.value === 'confirm-email') res = await SkillPathAPI.confirmEmail({ token });
          else res = await SkillPathAPI.resetPassword({ token, password: form.password });
          if (res.error) { error.value = res.error.message; return; }
          message.value = res.data.message; done.value = true;
          token = ''; form.password = ''; form.repeat = '';
          if (mode.value === 'reset-password') await SkillPathAuth.localLogout();
        } finally { busy.value = false; }
      }
      return { mode, title, form, busy, done, error, message, submit };
    },
    template: `
      <main class="page auth-page" id="main">
        <section class="auth panel" aria-labelledby="account-link-title">
          <h1 class="auth__title" id="account-link-title">{{ title }}</h1>
          <form v-if="!done" @submit.prevent="submit">
            <div class="field" v-if="mode === 'forgot-password'">
              <label class="label" for="link-email">Email</label>
              <input id="link-email" class="input" type="email" autocomplete="email" v-model="form.email" maxlength="254" required />
            </div>
            <template v-if="mode === 'reset-password'">
              <div class="field"><label class="label" for="link-password">Новый пароль</label><input id="link-password" class="input" type="password" autocomplete="new-password" v-model="form.password" minlength="8" maxlength="128" required /></div>
              <p class="small">Не меньше 8 символов, буквы и цифры. Все сессии будут завершены.</p>
              <div class="field"><label class="label" for="link-repeat">Повторите пароль</label><input id="link-repeat" class="input" type="password" autocomplete="new-password" v-model="form.repeat" minlength="8" maxlength="128" required /></div>
            </template>
            <p v-if="mode === 'confirm-email'">Нажмите кнопку, чтобы подтвердить адрес электронной почты.</p>
            <button class="btn btn-primary btn-block" type="submit" :disabled="busy">{{ busy ? 'Подождите…' : mode === 'confirm-email' ? 'Подтвердить email' : mode === 'forgot-password' ? 'Отправить инструкцию' : 'Изменить пароль' }}</button>
          </form>
          <p v-if="error" class="form-error" role="alert">{{ error }}</p>
          <p v-if="message" role="status" aria-live="polite">{{ message }}</p>
          <p v-if="mode !== 'confirm-email'"><router-link to="/auth?mode=login">Войти</router-link> · <router-link v-if="mode === 'reset-password'" to="/forgot-password">Запросить новое письмо</router-link></p>
          <p v-if="mode === 'confirm-email'"><router-link to="/profile">Перейти в профиль</router-link></p>
        </section>
      </main>
    `,
  };
})();
