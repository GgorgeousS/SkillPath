(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const STEPS = [
    { title: 'Направление', text: 'Отметьте интересы и получите 2-3 подходящих направления с примерами задач.' },
    { title: 'Оценка', text: 'Отметьте уровень каждого навыка и увидите готовность к позиции «Джун».' },
    { title: 'План', text: 'Шаги только по пробелам, срок считается по вашему темпу.' },
    { title: 'Шаги', text: 'Отмечайте изученное - готовность и дата цели обновляются сами.' },
  ];

  const STATE_TEXT = { done: 'освоено', progress: 'в процессе', gap: 'пробел' };

  // Пример карты на главной, не данные пользователя.
  const SAMPLE = [
    { title: 'HTML', state: 'done' },
    { title: 'CSS', state: 'done' },
    { title: 'JavaScript', state: 'done' },
    { title: 'Vue', state: 'progress' },
    { title: 'Git', state: 'gap' },
  ];

  // Главная страница = лендинг + онбординг: направление, оценка, план, шаги.
  window.SkillPathComponents.Onboarding = {
    name: 'Onboarding',
    setup() {
      const router = VueRouter.useRouter();
      const DIRECTIONS = SkillPathDirections.ALL.map(SkillPathDirections.info);

      const auth = SkillPathAuth.auth;
      const loggedIn = Vue.computed(() => !!auth.user);
      const activePlan = SkillPathStore.activePlan;
      Vue.onMounted(() => {
        if (loggedIn.value && !activePlan.loaded) SkillPathStore.loadActivePlan();
      });
      const hasProgress = Vue.computed(() => loggedIn.value && (!!activePlan.data || activePlan.legacy));

      // Опрос доступен только после входа: гостя ведём на регистрацию, а затем возвращаем к опросу.
      function start() {
        if (loggedIn.value) router.push('/survey');
        else router.push({ path: '/auth', query: { mode: 'register', redirect: '/survey' } });
      }
      function login() {
        router.push({ path: '/auth', query: { mode: 'login' } });
      }
      function cabinet() {
        router.push('/profile');
      }
      // Кнопка продолжения открывает план, где уже загружается прогресс.
      function resume() {
        router.push('/plan');
      }

      return { STEPS, SAMPLE, STATE_TEXT, DIRECTIONS, loggedIn, hasProgress, start, login, cabinet, resume };
    },
    template: `
      <main class="land" id="main">
        <section class="land-hero" aria-labelledby="land-title">
          <h1 class="land-title" id="land-title">Найдите своё направление в IT</h1>
          <p class="land-lead">Опрос на 5 минут, 2-3 подходящих направления и план под ваш темп.</p>
          <div class="land-actions">
            <button class="btn btn-primary land-btn" type="button" @click="start">{{ loggedIn ? 'Пройти опрос' : 'Начать' }}</button>
            <button v-if="!loggedIn" class="land-btn land-btn--quiet" type="button" @click="login">Войти</button>
            <button v-if="hasProgress" class="land-btn land-btn--quiet" type="button" @click="resume">Продолжить обучение</button>
            <button v-else-if="loggedIn" class="land-btn land-btn--quiet" type="button" @click="cabinet">Личный кабинет</button>
          </div>

          <figure class="trail">
            <figcaption class="trail__head">
              <span>Пример карты: Frontend</span>
              <strong>готовность 73 %</strong>
            </figcaption>
            <div class="trail__road">
              <svg class="trail__line trail__line--wide" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                <path d="M10 68 C20 68 20 22 30 22 S40 68 50 68 S60 22 70 22 S80 68 90 68" />
              </svg>
              <svg class="trail__line trail__line--tall" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                <path d="M16 10 C16 20 44 20 44 30 S16 40 16 50 S44 60 44 70 S16 80 16 90" />
              </svg>
              <ol class="trail__nodes">
                <li v-for="n in SAMPLE" :key="n.title" :class="'is-' + n.state">
                  <i aria-hidden="true"></i>
                  <span><b>{{ n.title }}</b><small>{{ STATE_TEXT[n.state] }}</small></span>
                </li>
              </ol>
            </div>
          </figure>
        </section>

        <section class="land-how" aria-labelledby="how-title">
          <h2 class="land-h2" id="how-title">Как это работает</h2>
          <ol class="land-steps">
            <li v-for="s in STEPS" :key="s.title">
              <h3>{{ s.title }}</h3>
              <p>{{ s.text }}</p>
            </li>
          </ol>
        </section>

        <section class="land-dirs" aria-labelledby="dirs-title">
          <h2 class="land-h2" id="dirs-title">Направления</h2>
          <ul>
            <li v-for="d in DIRECTIONS" :key="d"><router-link :to="{ path: '/catalog', hash: '#direction-' + d.code }">{{ d.title }}</router-link></li>
          </ul>
        </section>

        <footer class="land-footer">
          <span>SkillPath - ваш путь в IT</span>
          <nav aria-label="Дополнительные ссылки">
            <router-link to="/knowledge">База знаний</router-link>
            <router-link to="/catalog">Направления</router-link>
            <router-link to="/support">Поддержка</router-link>
            <router-link to="/privacy">Политика обработки персональных данных</router-link>
          </nav>
        </footer>
      </main>
    `,
  };
})();
