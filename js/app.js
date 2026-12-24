(function () {
  'use strict';

  const REQUIRED_SCREENS = [
    'Onboarding',
    'Admin',
    'Manage',
    'Survey',
    'Result',
    'Compare',
    'Catalog',
    'Skills',
    'Roadmap',
    'Plan',
    'Knowledge',
    'Profile',
    'Support',
    'Auth',
    'AccountLink',
    'Privacy',
  ];

  function ensureGlobals() {
    const missing = [];
    if (!window.Vue) missing.push('Vue');
    if (!window.VueRouter) missing.push('VueRouter');
    if (!window.SkillPathComponents) missing.push('SkillPathComponents');
    if (!window.SkillPathStore) missing.push('SkillPathStore');
    if (!window.SkillPathDirections) missing.push('SkillPathDirections');
    if (!window.SkillPathUI) missing.push('SkillPathUI');
    if (!window.SkillPathAPI) missing.push('SkillPathAPI');
    if (!window.SkillPathAuth) missing.push('SkillPathAuth');
    if (!window.SkillPathIcons) missing.push('SkillPathIcons');
    if (window.SkillPathComponents) {
      REQUIRED_SCREENS.forEach((name) => {
        if (!window.SkillPathComponents[name]) missing.push('SkillPathComponents.' + name);
      });
    }
    if (missing.length) {
      throw new Error('Не хватает глобальных зависимостей: ' + missing.join(', '));
    }
  }

  ensureGlobals();

  const C = window.SkillPathComponents;

  // requiresAuth: экраны, доступные только после входа в аккаунт.
  const routes = [
    { path: '/', component: C.Home, meta: { title: 'SkillPath - ваш путь в IT' } },
    { path: '/auth', component: C.Auth, meta: { title: 'Вход и регистрация - SkillPath', guestOnly: true } },
    { path: '/forgot-password', component: C.AccountLink, meta: { title: 'Восстановление пароля - SkillPath' } },
    { path: '/reset-password', component: C.AccountLink, meta: { title: 'Новый пароль - SkillPath' } },
    { path: '/confirm-email', component: C.AccountLink, meta: { title: 'Подтверждение email - SkillPath' } },
    { path: '/survey', component: C.Survey, meta: { title: 'Выбор направления - SkillPath', requiresAuth: true } },
    { path: '/result', component: C.Result, meta: { title: 'Рекомендованные направления - SkillPath', requiresAuth: true } },
    { path: '/catalog', component: C.Catalog, meta: { title: 'Каталог направлений - SkillPath' } },
    { path: '/compare', component: C.Compare, meta: { title: 'Сравнение направлений - SkillPath' } },
    { path: '/skills', component: C.Skills, meta: { title: 'Оценка навыков - SkillPath', requiresAuth: true } },
    { path: '/roadmap', component: C.Roadmap, meta: { title: 'Карта навыков - SkillPath', requiresAuth: true } },
    { path: '/plan', component: C.Plan, meta: { title: 'Карьерный план - SkillPath', requiresAuth: true } },
    { path: '/progress', redirect: '/plan' },
    { path: '/knowledge', component: C.Knowledge, meta: { title: 'База знаний - SkillPath' } },
    { path: '/manage', component: C.Manage, meta: { title: 'Справочник - SkillPath', requiresAuth: true, role: 'content_manager' } },
    { path: '/admin', component: C.Admin, meta: { title: 'Панель администратора - SkillPath', requiresAuth: true, role: 'admin' } },
    { path: '/profile', component: C.Profile, meta: { title: 'Личный кабинет - SkillPath', requiresAuth: true } },
    { path: '/support', component: C.Support, meta: { title: 'Контакты и поддержка - SkillPath' } },
    { path: '/privacy', component: C.Privacy, meta: { title: 'Политика обработки персональных данных - SkillPath' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ];

  const router = VueRouter.createRouter({
    history: VueRouter.createWebHashHistory(),
    routes,
    scrollBehavior: (to, from, savedPosition) => {
      if (savedPosition) return savedPosition;
      if (to.path === '/catalog' && /^#direction-[a-z][a-z0-9-]*$/.test(to.hash)) {
        return { el: to.hash, top: 76 };
      }
      if (to.path === '/compare' && from.path === to.path) return false;
      return { top: 0 };
    },
  });

  // Без входа личные экраны недоступны: ведём на регистрацию и после неё возвращаем обратно.
  // Проверка маршрута управляет переходами. Права на сами данные проверяет сервер.
  router.beforeEach((to) => {
    const user = window.SkillPathAuth.auth.user;
    if (to.path === '/' && user?.role === 'content_manager') return { path: '/manage' };
    if (to.path === '/' && user?.role === 'admin') return { path: '/admin' };
    if (to.meta.requiresAuth && !user) {
      return { path: '/auth', query: { mode: 'register', redirect: to.fullPath } };
    }
    if (to.meta.role && user.role !== to.meta.role) return { path: '/' };
    if (to.meta.guestOnly && user) return { path: user.role === 'admin' ? '/admin' : user.role === 'content_manager' ? '/manage' : '/profile' };
    return true;
  });

  router.afterEach((to) => {
    document.title = (to.meta && to.meta.title) || 'SkillPath';
  });

  const Icon = window.SkillPathIcons.Icon;

  // Меню по группам. roles - кому видна группа (guest, user; в 8.1/8.2 добавятся content_manager и admin).
  const NAV = [
    { title: 'Контент', roles: ['content_manager'], items: [{ to: '/manage', label: 'Справочник', icon: 'book-open' }] },
    { title: 'Управление', roles: ['admin'], items: [{ to: '/admin', label: 'Панель администратора', icon: 'clipboard-check' }] },
    {
      title: 'Путь',
      roles: ['guest', 'user'],
      items: [
        { to: '/', label: 'Главная', icon: 'house' },
        { to: '/catalog', label: 'Направления', icon: 'compass' },
        { to: '/skills', label: 'Оценка навыков', icon: 'clipboard-check', roles: ['user'], hideWhen: 'assessed' },
        { to: '/roadmap', label: 'Карта навыков', icon: 'map', roles: ['user'], badge: 'readiness' },
        { to: '/plan', label: 'Карьерный план', icon: 'calendar-check', roles: ['user'] },
      ],
    },
    {
      title: 'Ресурсы',
      roles: ['guest', 'user'],
      items: [
        { to: '/knowledge', label: 'База знаний', icon: 'book-open' },
        { to: '/support', label: 'Поддержка', icon: 'life-buoy' },
      ],
    },
  ];

  const COLLAPSE_KEY = 'skillpath_sidebar';

  const App = {
    name: 'App',
    components: { Icon },
    setup() {
      const root = document.documentElement;
      const isDark = Vue.ref(root.getAttribute('data-theme') === 'dark');
      const auth = window.SkillPathAuth.auth;
      const route = VueRouter.useRoute();
      const router = VueRouter.useRouter();

      let saved = null;
      try { saved = localStorage.getItem(COLLAPSE_KEY); } catch (_) { /* без хранилища панель раскрыта */ }
      const collapsed = Vue.ref(saved === 'collapsed');
      const drawerOpen = Vue.ref(false);
      const search = Vue.ref('');
      const searchInput = Vue.ref(null);

      const role = Vue.computed(() => (auth.user ? auth.user.role || 'user' : 'guest'));
      // Оценка пройдена - пункт не нужен; «Оценить заново» остаётся на карте и в плане.
      const hidden = (item) => item.hideWhen === 'assessed' && !!(window.SkillPathStore.skillMap.data && window.SkillPathStore.skillMap.data.assessment);
      Vue.watch(() => auth.user, (u) => {
        const map = window.SkillPathStore.skillMap;
        if (u?.role === 'user' && !map.data && !map.loading) window.SkillPathStore.loadSkillMap();
      }, { immediate: true });
      const groups = Vue.computed(() =>
        NAV.filter((g) => g.roles.includes(role.value))
          .map((g) => ({ ...g, items: g.items.filter((i) => (!i.roles || i.roles.includes(role.value)) && !hidden(i)) }))
          .filter((g) => g.items.length)
      );

      function badgeFor(item) {
        if (item.badge !== 'readiness') return '';
        const map = window.SkillPathStore.skillMap;
        const r = map && map.data ? map.data.readiness : null;
        return typeof r === 'number' ? r + '%' : '';
      }

      const initials = Vue.computed(() => {
        const u = auth.user;
        const src = (u && (u.name || u.email)) || '';
        return src.trim().charAt(0).toUpperCase() || '?';
      });

      function isActive(to) {
        return to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(to + '/');
      }

      function toggleTheme() {
        isDark.value = !isDark.value;
        root.setAttribute('data-theme', isDark.value ? 'dark' : 'light');
        try {
          localStorage.setItem('skillpath_theme', isDark.value ? 'dark' : 'light');
        } catch (_) {
          /* хранилище недоступно - тема просто не запомнится */
        }
      }

      function toggleCollapsed() {
        collapsed.value = !collapsed.value;
        try { localStorage.setItem(COLLAPSE_KEY, collapsed.value ? 'collapsed' : 'open'); } catch (_) { /* не запомнится */ }
      }

      function focusSearch() {
        if (!auth.user) { router.push('/knowledge'); return; }
        if (collapsed.value) collapsed.value = false;
        if (window.matchMedia('(max-width: 899px)').matches) drawerOpen.value = true;
        Vue.nextTick(() => searchInput.value && searchInput.value.focus());
      }

      function submitSearch() {
        const q = search.value.trim();
        router.push({ path: '/knowledge', query: q ? { q } : {} });
        search.value = '';
      }

      function onKey(e) {
        if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K' || e.key === 'л' || e.key === 'Л')) {
          e.preventDefault();
          focusSearch();
        } else if (e.key === 'Escape' && drawerOpen.value) {
          drawerOpen.value = false;
        }
      }
      Vue.onMounted(() => document.addEventListener('keydown', onKey));
      Vue.onBeforeUnmount(() => document.removeEventListener('keydown', onKey));
      Vue.watch(() => route.fullPath, () => { drawerOpen.value = false; });

      function skipToContent() {
        const main = document.getElementById('main');
        if (!main) return;
        main.setAttribute('tabindex', '-1');
        main.focus();
      }
      // На главной свой подвал (Onboarding.js).
      const showFooter = Vue.computed(() => route.path !== '/');
      const isAuthPage = Vue.computed(() => route.path === '/auth');
      return {
        auth, groups, isDark, collapsed, drawerOpen, search, searchInput, initials,
        badgeFor, isActive, toggleTheme, toggleCollapsed, focusSearch, submitSearch, skipToContent, showFooter, isAuthPage,
      };
    },
    template: `
      <a class="skip-link" href="#main" @click.prevent="skipToContent">К содержимому</a>
      <div class="app" :class="{ 'is-collapsed': collapsed, 'is-drawer': drawerOpen, 'is-guest': !auth.user }">
        <header class="gbar" v-if="!auth.user">
          <router-link class="gbar__brand" to="/">
            <span class="brand__mark"><img src="./assets/logo-mark.svg" alt="" /></span>
            SkillPath
          </router-link>
          <nav class="gbar__nav" aria-label="Разделы для гостя" v-if="!isAuthPage">
            <router-link to="/catalog">Направления</router-link>
            <router-link to="/knowledge">База знаний</router-link>
            <router-link to="/support">Поддержка</router-link>
          </nav>
          <div class="gbar__side">
            <button class="gbar__theme" type="button" @click="toggleTheme" :aria-label="isDark ? 'Светлая тема' : 'Тёмная тема'"><Icon :name="isDark ? 'sun' : 'moon'" /></button>
            <router-link class="gbar__login" v-if="!isAuthPage" :to="{ path: '/auth', query: { mode: 'login' } }">Войти</router-link>
          </div>
        </header>
        <header class="mbar" v-if="auth.user">
          <button class="mbar__btn" type="button" @click="drawerOpen = true" aria-label="Открыть меню" :aria-expanded="drawerOpen ? 'true' : 'false'" aria-controls="sidebar">
            <Icon name="menu" />
          </button>
          <router-link class="mbar__brand" to="/">
            <span class="brand__mark"><img src="./assets/logo-mark.svg" alt="" /></span>
            SkillPath
          </router-link>
          <button class="mbar__btn" type="button" @click="focusSearch" aria-label="Поиск в базе знаний"><Icon name="search" /></button>
        </header>

        <Transition name="scrim">
          <div class="sb-scrim" v-if="drawerOpen" @click="drawerOpen = false" aria-hidden="true"></div>
        </Transition>

        <aside class="sb" id="sidebar" aria-label="Боковое меню" v-if="auth.user">
          <div class="sb__panel">
            <div class="sb__brand">
              <router-link class="brand" to="/" :title="collapsed ? 'SkillPath' : null">
                <span class="brand__mark"><img src="./assets/logo-mark.svg" alt="" /></span>
                <span class="brand__text">
                  <span class="brand__name">SkillPath</span>
                  <span class="brand__sub">Карьерный навигатор в IT</span>
                </span>
              </router-link>
              <button class="sb__close" type="button" @click="drawerOpen = false" aria-label="Закрыть меню"><Icon name="x" /></button>
            </div>

            <form class="sb__search" role="search" @submit.prevent="submitSearch">
              <label class="sb__field">
                <Icon name="search" />
                <span class="sr-only">Поиск в базе знаний</span>
                <input ref="searchInput" v-model="search" type="search" placeholder="Найти материал" autocomplete="off" :tabindex="collapsed ? -1 : null" />
                <kbd class="sb__kbd" aria-hidden="true">Ctrl K</kbd>
              </label>
              <button v-if="collapsed" class="sb__searchbtn" type="button" @click="focusSearch" aria-label="Поиск в базе знаний" title="Поиск в базе знаний"></button>
            </form>

            <nav class="sb__nav" aria-label="Основное меню">
              <div class="sb__group" v-for="g in groups" :key="g.title">
                <p class="sb__label">{{ g.title }}</p>
                <router-link
                  v-for="i in g.items"
                  :key="i.to"
                  :to="i.to"
                  class="sb__link"
                  :class="{ 'is-active': isActive(i.to) }"
                  :aria-current="isActive(i.to) ? 'page' : null"
                  :title="collapsed ? i.label : null"
                >
                  <Icon :name="i.icon" />
                  <span class="sb__text">{{ i.label }}</span>
                  <span class="sb__badge" v-if="badgeFor(i)">{{ badgeFor(i) }}</span>
                </router-link>
              </div>
            </nav>

            <div class="sb__foot">
              <button class="sb__link sb__theme" type="button" @click="toggleTheme" :title="collapsed ? (isDark ? 'Светлая тема' : 'Тёмная тема') : null">
                <Icon :name="isDark ? 'sun' : 'moon'" />
                <span class="sb__text">{{ isDark ? 'Светлая тема' : 'Тёмная тема' }}</span>
              </button>

              <router-link class="sb__user" to="/profile" :class="{ 'is-active': isActive('/profile') }" :title="collapsed ? 'Личный кабинет' : null">
                <span class="sb__avatar" aria-hidden="true">{{ initials }}</span>
                <span class="sb__who">
                  <span class="sb__name">{{ auth.user.name || 'Личный кабинет' }}</span>
                  <span class="sb__mail">{{ auth.user.email }}</span>
                </span>
              </router-link>
            </div>
          </div>
          <button class="sb__toggle" type="button" @click="toggleCollapsed" :aria-label="collapsed ? 'Развернуть меню' : 'Свернуть меню'" :aria-expanded="collapsed ? 'false' : 'true'">
            <Icon name="chevron-left" />
          </button>
        </aside>

        <div class="app__main">
          <router-view :key="$route.path" />
          <footer class="sitefooter" v-if="showFooter">
            <span>SkillPath</span>
            <router-link to="/privacy">Политика обработки персональных данных</router-link>
          </footer>
        </div>
      </div>
    `,
  };

  function mountApp() {
    const app = Vue.createApp(App);
    app.use(router);
    app.mount('#app');
  }

  const loader = document.querySelector('.sp-loader');

  function showLoadError(message) {
    const box = document.getElementById('app');
    box.innerHTML =
      '<div class="loading" role="alert">' +
      '<p>Не удалось загрузить справочник направлений.</p>' +
      '<p class="small"></p>' +
      '<button class="btn btn-primary" type="button">Повторить</button>' +
      '</div>';
    box.querySelector('.small').textContent = message;
    box.querySelector('button').addEventListener('click', start);
  }

  // Сначала справочник (нужен всем экранам и при разборе данных пользователя), затем сессия, затем приложение.
  function start() {
    window.spStarted = true;
    const box = document.getElementById('app');
    if (loader && !box.contains(loader)) box.replaceChildren(loader);
    window.SkillPathDirections.load()
      .then(() =>
        window.SkillPathAuth.init()
          .catch((e) => console.error('Auth init failed:', e))
          .then(mountApp)
      )
      .catch((e) => showLoadError(e && e.message ? e.message : String(e)));
  }

  start();
})();
