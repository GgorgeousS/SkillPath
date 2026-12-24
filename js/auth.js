(function () {
  'use strict';

  // Аккаунт пользователя и синхронизация его данных с сервером (PostgreSQL).
  //  - вход / регистрация / выход, токен сессии хранится в localStorage;
  //  - после входа данные загружаются с сервера в SkillPathStore;
  //  - любые изменения данных автоматически сохраняются на сервер (с небольшой задержкой).

  const PENDING_DIRECTION_KEY = 'skillpath_pending_direction';
  const SAVE_DELAY_MS = 800;
  const RETRY_DELAY_MS = 8000;

  // sync: 'idle' | 'saving' | 'saved' | 'error'
  const auth = Vue.reactive({ user: null, ready: false, sync: 'idle' });

  let applying = false; // true, пока данные с сервера загружаются в хранилище (не отправлять их обратно)
  let dirty = false;
  let saveTimer = null;
  let inflight = false;

  function store() {
    return window.SkillPathStore;
  }

  function snapshot() {
    return JSON.parse(JSON.stringify(Vue.toRaw(store().state)));
  }

  async function applyState(data) {
    applying = true;
    if (data) store().replaceState(data);
    else store().reset();
    await Vue.nextTick();
    await Vue.nextTick();
    applying = false;
  }

  // Разделяем черновики по пользователям, если за одним компьютером входят разные люди.
  function interestDraftKey(user) {
    return 'skillpath_interest_draft_' + user.id;
  }

  function pendingInterestDraft(user) {
    try {
      const draft = JSON.parse(sessionStorage.getItem(interestDraftKey(user)));
      return Array.isArray(draft) ? draft : null;
    } catch (_) {
      return null;
    }
  }

  function saveInterestDraft(interests) {
    if (auth.user) {
      try {
        sessionStorage.setItem(interestDraftKey(auth.user), JSON.stringify(interests));
      } catch (_) {
        // Автосохранение на сервер продолжает работать.
      }
    }
    store().state.survey.interests = interests;
  }

  async function pullState(me) {
    const res = await window.SkillPathAPI.getState();
    if (res.error) return res;
    const data = res.data?.state;
    await applyState(data);
    applying = true;
    const state = store().state;
    const pending = pendingInterestDraft(auth.user);
    if (me?.target_direction) state.selected_direction = me.target_direction;
    if (pending) state.survey.interests = pending;
    else if (!Array.isArray(data?.survey?.interests) && Array.isArray(me?.interest_areas)) {
      state.survey.interests = me.interest_areas.slice();
    }
    await Vue.nextTick();
    await Vue.nextTick();
    applying = false;
    dirty = false;
    auth.sync = 'idle';
    if (pending) scheduleSave();
    return res;
  }

  // ---- сохранение данных на сервер ----
  function scheduleSave() {
    if (applying || !auth.user) return;
    dirty = true;
    auth.sync = 'saving';
    clearTimeout(saveTimer);
    saveTimer = setTimeout(save, SAVE_DELAY_MS);
  }

  async function save() {
    clearTimeout(saveTimer);
    if (!auth.user || !dirty) return;
    if (inflight) {
      saveTimer = setTimeout(save, SAVE_DELAY_MS);
      return;
    }
    inflight = true;
    dirty = false; // изменения, сделанные во время запроса, снова выставят dirty
    const draftKey = interestDraftKey(auth.user);
    const data = snapshot();
    const res = await window.SkillPathAPI.putState(data);
    inflight = false;
    if (res.error) {
      if (res.error.status === 401) {
        await localLogout();
        return;
      }
      dirty = true;
      auth.sync = 'error';
      saveTimer = setTimeout(save, RETRY_DELAY_MS);
      return;
    }
    try {
      if (sessionStorage.getItem(draftKey) === JSON.stringify(data.survey.interests)) {
        sessionStorage.removeItem(draftKey);
      }
    } catch (_) {
      // Сервер уже подтвердил сохранение.
    }
    auth.sync = dirty ? 'saving' : 'saved';
  }

  // Последняя попытка сохранить данные при закрытии вкладки.
  function flushOnLeave() {
    if (!auth.user || !dirty) return;
    window.SkillPathAPI.putState(snapshot(), { keepalive: true });
    dirty = false;
  }

  // ---- вход / выход ----
  async function init() {
    if (!window.SkillPathAPI.getToken()) {
      auth.ready = true;
      return;
    }
    const me = await window.SkillPathAPI.me();
    if (me.error) {
      // 401 - токен недействителен; при сетевой ошибке токен оставляем, чтобы не разлогинить зря.
      if ([401, 403].includes(me.error.status)) window.SkillPathAPI.setToken('');
      auth.ready = true;
      return;
    }
    auth.user = me.data;
    await pullState(me.data);
    auth.ready = true;
  }

  function validCredentials(email, password) {
    return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(email || '').trim()) && String(password || '').length > 0;
  }

  async function register({ email, password, name, pd_consent }) {
    const res = await window.SkillPathAPI.register({
      email: String(email).trim(),
      password,
      name: String(name).trim(),
      pd_consent: pd_consent === true,
    });
    if (res.error) return { error: res.error };
    window.SkillPathAPI.setToken(res.data.token);
    auth.user = res.data.user;
    await applyState(null);
    applying = true;
    await Vue.nextTick();
    await Vue.nextTick();
    applying = false;
    dirty = true;
    await save(); // сразу создаём запись с данными нового пользователя
    return { user: res.data.user };
  }

  async function login({ email, password }) {
    const res = await window.SkillPathAPI.login({ email: String(email).trim(), password });
    if (res.error) return { error: res.error };
    window.SkillPathAPI.setToken(res.data.token);
    auth.user = res.data.user;
    const me = await window.SkillPathAPI.me();
    const pulled = await pullState(me.data);
    if (pulled.error) return { error: pulled.error };
    return { user: res.data.user };
  }

  async function localLogout() {
    clearTimeout(saveTimer);
    dirty = false;
    window.SkillPathAPI.setToken('');
    auth.user = null;
    auth.sync = 'idle';
    await applyState(null);
  }

  async function logout() {
    if (dirty) await save();
    await window.SkillPathAPI.logout(); // ошибку игнорируем: локально всё равно выходим
    await localLogout();
  }

  async function deleteAccount() {
    const res = await window.SkillPathAPI.deleteAccount();
    if (res.error) return { error: res.error };
    await localLogout();
    return {};
  }

  // Сохранение целевого направления (и областей из ПЛ1) в профиле; при ошибке выбор не меняется (ПЛ1 А5).
  async function saveDirection(direction, areaIds) {
    const res = await window.SkillPathAPI.setDirection(direction, areaIds);
    if (res.error) {
      if (res.error.status === 401) await localLogout();
      return { error: res.error };
    }
    store().state.selected_direction = direction;
    store().logEvent('direction', 'Выбрано направление: ' + window.SkillPathDirections.title(direction));
    return {};
  }

  // Направление, выбранное до входа (например, на экране сравнения), применяется после входа.
  function setPendingDirection(direction) {
    try {
      sessionStorage.setItem(PENDING_DIRECTION_KEY, direction);
    } catch (_) {
      /* ignore */
    }
  }
  function consumePendingDirection() {
    try {
      const d = sessionStorage.getItem(PENDING_DIRECTION_KEY) || '';
      sessionStorage.removeItem(PENDING_DIRECTION_KEY);
      return d;
    } catch (_) {
      return '';
    }
  }

  // Автосохранение при любом изменении данных.
  Vue.watch(store().state, scheduleSave, { deep: true });
  window.addEventListener('pagehide', flushOnLeave);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushOnLeave();
  });

  window.SkillPathAuth = {
    auth,
    init,
    register,
    login,
    logout,
    deleteAccount,
    localLogout,
    validCredentials,
    saveInterestDraft,
    setPendingDirection,
    consumePendingDirection,
    saveDirection,
    saveNow: save,
  };
})();
