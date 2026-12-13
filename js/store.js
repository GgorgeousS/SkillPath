(function () {
  'use strict';

  const HISTORY_LIMIT = 100;

  function defaultState() {
    return {
      profile: {
        email: '',
        name: '',
        last_name: '',
        phone: '',
        persona_type: 'student',
      },
      survey: {
        interests: [],
      },
      recommended_directions: [],
      // Число совпадений с областями по коду направления (результат подбора).
      direction_matches: {},
      selected_direction: '',
      plan: {
        duration_months: 6,
        text: '',
        days: [],
        task_checks: {},
        saved_at: '',
        pace: 'normal',
      },
      history: [],
    };
  }

  // Приводит данные (например, полученные с сервера) к корректной структуре.
  function normalize(parsed) {
    if (!parsed || typeof parsed !== 'object') return defaultState();

    // Небольшая защита от поломанной структуры
    const state = defaultState();

    if (parsed.profile && typeof parsed.profile === 'object') {
      state.profile.email = String(parsed.profile.email || '');
      state.profile.name = String(parsed.profile.name || '');
      state.profile.last_name = String(parsed.profile.last_name || '');
      state.profile.phone = String(parsed.profile.phone || '');
      state.profile.persona_type = String(parsed.profile.persona_type || 'student');
    }
    if (parsed.survey && typeof parsed.survey === 'object') {
      // Области интересов - id из справочника; старые теги опроса (строки) отбрасываются.
      state.survey.interests = Array.isArray(parsed.survey.interests)
        ? parsed.survey.interests.filter((x) => Number.isInteger(x) && x > 0)
        : [];
    }
    const code = window.SkillPathDirections.normalizeCode;
    if (Array.isArray(parsed.recommended_directions)) {
      state.recommended_directions = parsed.recommended_directions.filter(Boolean).map(code);
    }
    if (parsed.direction_matches && typeof parsed.direction_matches === 'object') {
      Object.keys(parsed.direction_matches).forEach((k) => {
        const n = Number(parsed.direction_matches[k]);
        if (n > 0) state.direction_matches[code(k)] = n;
      });
    }
    if (typeof parsed.selected_direction === 'string') {
      state.selected_direction = code(parsed.selected_direction);
    }

    if (parsed.plan && typeof parsed.plan === 'object') {
      state.plan.duration_months = Number(parsed.plan.duration_months || 6) || 6;
      state.plan.text = String(parsed.plan.text || '');
      state.plan.days = Array.isArray(parsed.plan.days) ? parsed.plan.days : [];
      state.plan.task_checks = (parsed.plan.task_checks && typeof parsed.plan.task_checks === 'object')
        ? parsed.plan.task_checks
        : {};
      state.plan.saved_at = String(parsed.plan.saved_at || '');
      state.plan.pace = ['light', 'normal', 'intensive'].includes(parsed.plan.pace) ? parsed.plan.pace : 'normal';
    }

    if (Array.isArray(parsed.history)) {
      state.history = parsed.history
        .filter((e) => e && typeof e === 'object' && e.text)
        .map((e) => ({ ts: String(e.ts || ''), type: String(e.type || ''), text: String(e.text) }))
        .slice(-HISTORY_LIMIT);
    }
    return state;
  }

  // Данные пользователя живут на сервере (PostgreSQL) и загружаются после входа в аккаунт -
  // см. js/auth.js. В браузере они не хранятся, чтобы разные аккаунты не смешивались.
  const state = Vue.reactive(defaultState());

  function assign(fresh) {
    Object.keys(fresh).forEach((key) => {
      state[key] = fresh[key];
    });
  }

  function replaceState(parsed) {
    assign(normalize(parsed));
  }

  // История обучения для личного профиля. Подряд идущие одинаковые записи не дублируем.
  function logEvent(type, text) {
    const last = state.history[state.history.length - 1];
    if (last && last.type === type && last.text === text) return;
    state.history.push({ ts: new Date().toISOString(), type, text });
    if (state.history.length > HISTORY_LIMIT) {
      state.history.splice(0, state.history.length - HISTORY_LIMIT);
    }
  }

  // Карта навыков (ПЛ4) с сервера: статусы навыков по последней завершённой оценке. В user_state не сохраняется.
  const skillMap = Vue.reactive({ data: null, loading: false, error: null });
  let mapRequest = 0;

  async function loadSkillMap() {
    const my = ++mapRequest;
    skillMap.loading = true;
    skillMap.error = null;
    const res = await window.SkillPathAPI.getSkillMap();
    if (my !== mapRequest) return;
    skillMap.loading = false;
    if (res.error) {
      skillMap.error = res.error;
      skillMap.data = null;
      return;
    }
    skillMap.data = res.data;
  }

  // Активный карьерный план (ПЛ5) с сервера; legacy - сохранён только шаблонный план до задачи 4.1.
  const activePlan = Vue.reactive({ data: null, legacy: false, loaded: false, loading: false, error: null });
  let planRequest = 0;

  async function loadActivePlan() {
    const my = ++planRequest;
    activePlan.loading = true;
    activePlan.error = null;
    const res = await window.SkillPathAPI.getActivePlan();
    if (my !== planRequest) return;
    activePlan.loading = false;
    activePlan.loaded = true;
    if (res.error) {
      activePlan.error = res.error;
      return;
    }
    activePlan.data = res.data.plan;
    activePlan.legacy = !!res.data.legacy_plan;
  }

  function setActivePlan(plan) {
    planRequest++;
    Object.assign(activePlan, { data: plan, legacy: false, loaded: true, loading: false, error: null });
  }

  // Статус навыка на карте: mastered | in_progress | gap | not_required; '' - оценки нет.
  function skillStatus(code) {
    const d = skillMap.data;
    if (!d) return '';
    for (const sec of d.sections) {
      const s = sec.skills.find((x) => x.code === code);
      if (s) return s.status;
    }
    return '';
  }

  function reset() {
    assign(defaultState());
    mapRequest++;
    skillMap.data = null;
    skillMap.loading = false;
    skillMap.error = null;
    setActivePlan(null);
    activePlan.loaded = false;
  }

  // Направление, с которым работают экраны: выбранное, иначе первое рекомендованное, иначе первое в справочнике.
  function currentDirection() {
    const D = window.SkillPathDirections;
    const d = state.selected_direction || (state.recommended_directions || [])[0] || '';
    return D.info(d) ? d : D.defaultCode();
  }

  window.SkillPathStore = {
    state,
    reset,
    replaceState,
    logEvent,
    currentDirection,
    skillMap,
    loadSkillMap,
    skillStatus,
    activePlan,
    loadActivePlan,
    setActivePlan,
  };
})();
