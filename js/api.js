(function () {
  'use strict';

  // REST API SkillPath (папка ./backend, FastAPI + PostgreSQL).
  // Браузер не подключается к БД напрямую: данные принимает API и сохраняет в PostgreSQL.
  // Адрес можно переопределить без правки файла: localStorage.setItem('skillpath_api_base_url', 'https://...').
  // Локально сайт работает с API на этом же компьютере. На размещённом сайте (Vercel и т. п.) используется
  // PRODUCTION_API_URL: впишите сюда https-адрес развёрнутого API (например, https://skillpath-api.onrender.com).
  const LOCAL_API_URL = 'http://127.0.0.1:8081';
  const PRODUCTION_API_URL = 'https://skillpath-api-71t6.onrender.com';
  const LS_BASE_URL_KEY = 'skillpath_api_base_url';
  const LS_TOKEN_KEY = 'skillpath_token';
  const TIMEOUT_MS = 60000;

  function defaultBaseUrl() {
    const host = window.location.hostname;
    return host === 'localhost' || host === '127.0.0.1' ? LOCAL_API_URL : PRODUCTION_API_URL;
  }

  function baseUrl() {
    let override = '';
    try {
      override = (localStorage.getItem(LS_BASE_URL_KEY) || '').trim();
    } catch (_) {
      override = '';
    }
    return String(override || defaultBaseUrl() || '').trim().replace(/\/$/, '');
  }

  function isLocal(base) {
    return base.startsWith('http://localhost') || base.startsWith('http://127.0.0.1');
  }

  function isConfigured() {
    const base = baseUrl();
    return !!base && (base.startsWith('https://') || isLocal(base));
  }

  function getConfigHelp() {
    const base = baseUrl();
    if (!base) return 'Адрес API не задан: впишите PRODUCTION_API_URL в js/api.js.';
    if (!base.startsWith('https://') && !isLocal(base)) {
      return 'Для production нужен HTTPS-адрес API (http допустим только для localhost).';
    }
    return '';
  }

  // ---- токен сессии ----
  function getToken() {
    try {
      return localStorage.getItem(LS_TOKEN_KEY) || '';
    } catch (_) {
      return '';
    }
  }
  function setToken(token) {
    try {
      if (token) localStorage.setItem(LS_TOKEN_KEY, token);
      else localStorage.removeItem(LS_TOKEN_KEY);
    } catch (_) {
      /* хранилище недоступно */
    }
  }

  function errorMessage(res, json) {
    if (json && typeof json.detail === 'string') return json.detail;
    if (json && json.detail && typeof json.detail.message === 'string') return json.detail.message;
    if (res.status === 422) return 'Проверьте введённые данные: email, пароль (от 8 символов, буквы и цифры), имя.';
    return 'Ошибка сервера (HTTP ' + res.status + ')';
  }

  // opts.keepalive - для отправки данных при закрытии вкладки.
  // Здесь для всех экранов собираем запрос и приводим ошибки API к общему формату.
  async function request(method, path, body, opts) {
    const options = opts || {};
    const base = baseUrl();
    const headers = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const token = getToken();
    if (token) headers.Authorization = 'Bearer ' + token;

    let res;
    try {
      res = await fetch(base + path, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        keepalive: !!options.keepalive,
        signal: AbortSignal.timeout ? AbortSignal.timeout(TIMEOUT_MS) : undefined,
      });
    } catch (e) {
      const message = e && e.name === 'TimeoutError'
        ? 'Сервер не отвечает дольше минуты. Попробуйте ещё раз.'
        : 'Нет связи с сервером (' + base + '). Проверьте, что API запущен: откройте ' + base + '/health.';
      return { data: null, error: { message, status: 0 } };
    }

    let json = null;
    try {
      json = res.status === 204 ? null : await res.json();
    } catch (_) {
      json = null;
    }

    if (!res.ok) {
      return { data: null, error: { message: errorMessage(res, json), status: res.status, detail: json && json.detail } };
    }
    return { data: json, error: null };
  }

  window.SkillPathAPI = {
    isConfigured,
    getConfigHelp,
    baseUrl,
    getToken,
    setToken,
    register: (payload) => request('POST', '/api/auth/register', payload),
    forgotPassword: (payload) => request('POST', '/api/auth/forgot-password', payload),
    confirmEmail: (payload) => request('POST', '/api/auth/confirm-email', payload),
    resetPassword: (payload) => request('POST', '/api/auth/reset-password', payload),
    resendConfirmation: () => request('POST', '/api/auth/resend-confirmation'),
    updateProfile: (payload) => request('PUT', '/api/me/profile', payload),
    changePassword: (payload) => request('POST', '/api/me/password', payload),
    login: (payload) => request('POST', '/api/auth/login', payload),
    logout: () => request('POST', '/api/auth/logout'),
    manageCatalogue: () => request('GET', '/api/manage/catalogue'),
    saveContentDraft: (body) => request('PUT', '/api/manage/drafts', body),
    publishContentDraft: (id, body) => request('POST', '/api/manage/drafts/' + id + '/publish', body),
    discardContentDraft: (id, revision) => request('DELETE', '/api/manage/drafts/' + id + '?revision=' + revision),
    contentVersions: (id, before) => request('GET', '/api/manage/directions/' + id + '/versions' + (before ? '?before=' + before : '')),
    contentVersion: (id, version) => request('GET', '/api/manage/directions/' + id + '/versions/' + version),
    adminList: (section, params) => request('GET', '/api/admin/' + section + '?' + params),
    adminChange: (id, action, role) => request(
      action === 'role' ? 'PATCH' : 'POST',
      '/api/admin/users/' + id + '/' + action,
      action === 'role' ? { role } : undefined,
    ),
    myTickets: (params) => request('GET', '/api/me/tickets?' + params),
    markTicketReplyRead: (id) => request('PUT', '/api/me/tickets/' + id + '/read'),
    adminTicket: (id, body) => request('PATCH', '/api/admin/tickets/' + id, body),
    publishFaq: (id, body) => request('PUT', '/api/admin/tickets/' + id + '/faq', body),
    getFaq: () => request('GET', '/api/faq'),
    adminReminders: () => request('POST', '/api/admin/reminders/send'),
    me: () => request('GET', '/api/me'),
    favorites: () => request('GET', '/api/me/favorites'),
    setFavorite: (id, saved) => request(saved ? 'PUT' : 'DELETE', '/api/me/favorites/' + id),
    getState: () => request('GET', '/api/me/state'),
    putState: (state, opts) => request('PUT', '/api/me/state', { state }, opts),
    deleteAccount: () => request('DELETE', '/api/me'),
    sendFeedback: (payload) => request('POST', '/api/feedback', payload),
    getDirectory: () => request('GET', '/api/directory'),
    getCurrentAssessment: () => request('GET', '/api/assessments/current'),
    completeAssessment: () => request('POST', '/api/assessments/current/complete'),
    getAssessments: () => request('GET', '/api/assessments'),
    getSkillMap: () => request('GET', '/api/skill-map'),
    previewPlan: (payload) => request('POST', '/api/plans/preview', payload),
    savePlan: (payload) => request('POST', '/api/plans', payload),
    getActivePlan: () => request('GET', '/api/plans/active'),
    markStep: (skill, done) => request('PUT', '/api/plans/active/steps/' + encodeURIComponent(skill), { done }),
    markTask: (id, done) => request('PUT', '/api/plans/active/tasks/' + id, { done }),
    recalculatePlan: (payload) => request('PATCH', '/api/plans/active', payload),
    saveAnswer: (skill, level) =>
      request('PUT', '/api/assessments/current/answers/' + encodeURIComponent(skill), { level }),
    matchDirections: (areaIds) => request('POST', '/api/directions/match', { area_ids: areaIds }),
    setDirection: (direction, areaIds) =>
      request('PUT', '/api/me/direction', areaIds ? { direction, area_ids: areaIds } : { direction }),
  };
})();
